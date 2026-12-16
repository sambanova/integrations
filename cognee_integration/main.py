"""Cognee on SambaCloud: build a knowledge graph with structured output, then search it.

The LLM (graph extraction as structured output, and every answer) runs on SambaCloud.
The embedder is fastembed on your machine, NOT SambaCloud: SambaCloud serves no embedding model.

    python main.py
"""

import asyncio
import os
import warnings
from collections import Counter
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

HERE = Path(__file__).resolve().parent

DEFAULT_MODEL = 'MiniMax-M3.1-Flash'
DEFAULT_BASE_URL = 'https://api.sambanova.ai/v1'
DEFAULT_EMBEDDING_MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
DEFAULT_EMBEDDING_DIMENSIONS = '384'  # must equal the embedding model's output size

DATASET = 'brightwave'
DOCUMENTS = [
    'Ada Reyes is the CTO of Brightwave Labs. Brightwave Labs is headquartered in Lisbon '
    'and builds a vector database called Lumen. Ada Reyes joined the company in March 2022.',
    'Lumen was released in version 2.0 in June 2024. Lumen 2.0 added hybrid search and is '
    'written in Rust. Brightwave Labs acquired the startup Nimbus Graph in 2023, and Nimbus '
    "Graph's founder, Tomas Weber, now leads the Lumen storage team.",
]
QUESTION = 'Who leads the Lumen storage team, and what did they found?'

# Searches that answer with the LLM, then searches that only retrieve. All were run against SambaCloud.
COMPLETION_SEARCHES = ['GRAPH_COMPLETION', 'RAG_COMPLETION', 'HYBRID_COMPLETION', 'GRAPH_COMPLETION_COT', 'TEMPORAL']
RETRIEVAL_SEARCHES = ['CHUNKS', 'SUMMARIES', 'CHUNKS_LEXICAL']


def require_env(name: str) -> str:
    value = os.getenv(name, '').strip()
    if not value:
        raise SystemExit(f'{name} is not set. Copy .env.example to .env and add your key.')
    return value


def configure() -> None:
    """Map this example's variables onto the ones Cognee reads. Must run before Cognee is imported."""
    state_dir = Path(os.getenv('COGNEE_STATE_DIR', '.cognee'))
    if not state_dir.is_absolute():
        state_dir = HERE / state_dir

    settings = {
        # LLM: SambaCloud, through Cognee's "custom" provider (any OpenAI-compatible endpoint).
        # The "openai/" prefix tells LiteLLM which client to use. Without it the request never reaches SambaCloud.
        'LLM_PROVIDER': 'custom',
        'LLM_MODEL': f'openai/{os.getenv("SAMBANOVA_MODEL", DEFAULT_MODEL)}',
        'LLM_ENDPOINT': os.getenv('SAMBANOVA_BASE_URL', DEFAULT_BASE_URL),  # must end in /v1
        'LLM_API_KEY': require_env('SAMBANOVA_API_KEY'),
        'LLM_TEMPERATURE': os.getenv('LLM_TEMPERATURE', '1'),
        # Embeddings: local fastembed, NOT SambaCloud.
        'EMBEDDING_PROVIDER': os.getenv('EMBEDDING_PROVIDER', 'fastembed'),
        'EMBEDDING_MODEL': os.getenv('EMBEDDING_MODEL', DEFAULT_EMBEDDING_MODEL),
        'EMBEDDING_DIMENSIONS': os.getenv('EMBEDDING_DIMENSIONS', DEFAULT_EMBEDDING_DIMENSIONS),
        # Keep every file Cognee writes inside this folder instead of ~/.cognee or the installed package.
        'DATA_ROOT_DIRECTORY': str(state_dir / 'data'),
        'SYSTEM_ROOT_DIRECTORY': str(state_dir / 'system'),
        'COGNEE_LOGS_DIR': str(state_dir / 'logs'),
        'FASTEMBED_CACHE_PATH': str(state_dir / 'fastembed'),
        'HF_HOME': str(state_dir / 'huggingface'),
        'HF_HUB_DISABLE_PROGRESS_BARS': '1',
        'LOG_LEVEL': os.getenv('LOG_LEVEL', 'ERROR'),
        'TELEMETRY_DISABLED': os.getenv('TELEMETRY_DISABLED', '1'),
    }
    os.environ.update(settings)


def first_hit(results: list[Any]) -> tuple[int, str]:
    """Return how many hits a search found and the top one as one printable line.

    Each item is {"dataset_name": ..., "search_result": [...]}. The completion types put the answer string there.
    CHUNKS, SUMMARIES and CHUNKS_LEXICAL put payload dicts with a "text" field.
    """
    hits = results[0]['search_result']
    top = hits[0]['text'] if isinstance(hits[0], dict) else hits[0]
    return len(hits), ' '.join(str(top).split())[:150]


async def check_structured_output() -> None:
    """Ask the configured model for the same schema cognify uses, outside the pipeline."""
    from cognee.infrastructure.llm.LLMGateway import LLMGateway
    from cognee.shared.data_models import KnowledgeGraph

    graph = await LLMGateway.acreate_structured_output(
        DOCUMENTS[1], 'Extract a knowledge graph of the entities and relationships in the text.', KnowledgeGraph
    )
    print(f'structured output: valid KnowledgeGraph with {len(graph.nodes)} nodes and {len(graph.edges)} edges')


async def build_memory(cognee: Any) -> None:
    await cognee.forget(everything=True)  # start clean so reruns are reproducible
    await cognee.add(DOCUMENTS, dataset_name=DATASET)
    await cognee.add(str(HERE / 'sample_notes.txt'), dataset_name=DATASET)  # a file works too
    print('add: 2 texts and 1 file')
    await cognee.cognify(datasets=[DATASET])
    print('cognify: done')


async def inspect_graph() -> None:
    """Print what cognify extracted. Cognee keeps one graph per dataset and user, so scope the context first."""
    from cognee.context_global_variables import set_database_global_context_variables
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.modules.data.methods import get_authorized_existing_datasets
    from cognee.modules.users.methods import get_default_user

    user = await get_default_user()
    dataset = (await get_authorized_existing_datasets([DATASET], 'read', user))[0]
    async with set_database_global_context_variables(dataset.id, user.id):
        nodes, edges = await (await get_graph_engine()).get_graph_data()
    entities = sorted({str(node[1].get('name')) for node in nodes if node[1].get('type') == 'Entity'})
    relationships = Counter(str(edge[2]) for edge in edges)
    print(f'graph: {len(nodes)} nodes, {len(edges)} edges')
    print(f'entities: {", ".join(entities)}')
    print(f'relationships: {", ".join(sorted(relationships))}')


async def search_memory(cognee: Any) -> None:
    from cognee import SearchType

    print(f'question: {QUESTION}')
    for name in COMPLETION_SEARCHES + RETRIEVAL_SEARCHES:
        results = await cognee.search(query_text=QUESTION, query_type=SearchType[name], datasets=[DATASET])
        count, top = first_hit(results)
        print(f'search {name} ({count} hit{"s" if count != 1 else ""}): {top}')


async def remember_and_improve(cognee: Any) -> None:
    await cognee.remember('Priya Nair prefers Markdown over reStructuredText.', dataset_name='notes')
    recalled = await cognee.recall(query_text='What does Priya Nair prefer?', datasets=['notes'])
    print(f'recall: {" ".join(recalled[0].text.split())}')
    report = await cognee.improve(dataset='notes')
    print('improve: ' + ', '.join(f'{stage.stage}={stage.status}' for stage in report.stages))


async def run() -> None:
    # Imported here, after configure(), because Cognee reads its settings from the environment.
    import cognee

    await check_structured_output()
    await build_memory(cognee)
    await inspect_graph()
    await search_memory(cognee)
    await remember_and_improve(cognee)


def main() -> None:
    warnings.filterwarnings('ignore')
    configure()
    asyncio.run(run())


if __name__ == '__main__':
    main()
