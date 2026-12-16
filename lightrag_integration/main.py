"""LightRAG with a SambaCloud chat model and a LOCAL embedding model.

LightRAG needs two models. SambaCloud serves the chat model, which extracts entities and relationships while
inserting, extracts keywords from your question, and writes the answer. SambaCloud serves no embedding model, so the
vectors come from a small model that runs on this machine (fastembed). That embedding model is NOT SambaCloud.

    python main.py                       # index data/harbor.txt, then query it in every mode
    python main.py --file my_notes.txt   # index your own text file instead
"""

import argparse
import asyncio
import logging
import os
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Literal

import numpy as np
from dotenv import load_dotenv
from fastembed import TextEmbedding
from lightrag import LightRAG, QueryParam
from lightrag.llm.openai import openai_complete_if_cache
from lightrag.utils import EmbeddingFunc, setup_logger

load_dotenv()

BASE_URL = 'https://api.sambanova.ai/v1'  # must end in /v1
DEFAULT_MODEL = 'MiniMax-M3.1-Flash'
DEFAULT_EMBEDDING_MODEL = 'BAAI/bge-small-en-v1.5'
DEFAULT_EMBEDDING_DIM = '384'  # must match the embedding model's output size

Mode = Literal['naive', 'local', 'global', 'hybrid', 'mix']
MODES: tuple[Mode, ...] = ('naive', 'local', 'global', 'hybrid', 'mix')
QUESTION = 'Who funds the research vessel, and which team uses it?'
PREVIEW_CHARS = 500


def require_env(name: str) -> str:
    value = os.getenv(name, '').strip()
    if not value:
        raise SystemExit(f'{name} is not set. Copy .env.example to .env and add your key.')
    return value


def build_llm_func(model: str, api_key: str) -> Any:
    async def llm_model_func(
        prompt: str,
        system_prompt: str | None = None,
        history_messages: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> str:
        # MiniMax models are meant to be sampled at temperature 1.
        kwargs.setdefault('temperature', 1)
        # LightRAG also passes keyword_extraction, which openai_complete_if_cache accepts, so forward **kwargs.
        result: str = await openai_complete_if_cache(
            model,
            prompt,
            system_prompt=system_prompt,
            history_messages=history_messages or [],
            api_key=api_key,
            base_url=BASE_URL,
            **kwargs,
        )
        return result

    return llm_model_func


def build_embedding_func(model_name: str, dim: int) -> EmbeddingFunc:
    embedder = TextEmbedding(model_name=model_name)

    async def embed(texts: list[str]) -> Any:
        return np.array(list(embedder.embed(texts)), dtype=np.float32)

    return EmbeddingFunc(embedding_dim=dim, max_token_size=512, func=embed)


def graph_size(working_dir: str) -> tuple[int, int]:
    """Count the nodes and edges LightRAG saved, straight from its graphml file."""
    graph = Path(working_dir) / 'graph_chunk_entity_relation.graphml'
    root = ET.parse(graph).getroot()
    return len(root.findall('.//{*}node')), len(root.findall('.//{*}edge'))


def preview(text: str) -> str:
    text = text.strip()
    return text if len(text) <= PREVIEW_CHARS else text[:PREVIEW_CHARS].rstrip() + ' ...'


async def run(path: Path) -> None:
    api_key = require_env('SAMBANOVA_API_KEY')
    model = os.getenv('SAMBANOVA_MODEL', DEFAULT_MODEL)
    working_dir = os.getenv('WORKING_DIR', './rag_storage')
    embedding_model = os.getenv('EMBEDDING_MODEL', DEFAULT_EMBEDDING_MODEL)
    embedding_dim = int(os.getenv('EMBEDDING_DIM', DEFAULT_EMBEDDING_DIM))

    # Quiet by default. Set LIGHTRAG_LOG_LEVEL=INFO to watch the extraction and every request.
    log_level = os.getenv('LIGHTRAG_LOG_LEVEL', 'ERROR').upper()
    setup_logger('lightrag', level=log_level)
    for name in ('', 'httpx', 'httpx2', 'nano-vectordb'):
        logging.getLogger(name).setLevel(log_level)
    print(f'Chat model: {model} on {BASE_URL}')
    print(f'Embedding model: {embedding_model} ({embedding_dim} dimensions), running locally, not on SambaCloud')

    rag = LightRAG(
        working_dir=working_dir,
        llm_model_func=build_llm_func(model, api_key),
        llm_model_name=model,
        embedding_func=build_embedding_func(embedding_model, embedding_dim),
    )
    await rag.initialize_storages()
    try:
        started = time.monotonic()
        await rag.ainsert(path.read_text())
        nodes, edges = graph_size(working_dir)
        print(f'\nIndexed {path} in {time.monotonic() - started:.0f} s: {nodes} entities, {edges} relationships')

        print(f'\nQuestion: {QUESTION}')
        for mode in MODES:
            started = time.monotonic()
            answer = await rag.aquery(QUESTION, param=QueryParam(mode=mode, enable_rerank=False))
            assert isinstance(answer, str)
            print(f'\n=== {mode} ({time.monotonic() - started:.0f} s) ===\n{preview(answer)}')

        print('\n=== hybrid, streamed ===')
        stream = await rag.aquery(
            'Who leads the Coral Nursery Initiative?',
            param=QueryParam(mode='hybrid', stream=True, enable_rerank=False),
        )
        assert not isinstance(stream, str)
        pieces = 0
        async for piece in stream:
            pieces += 1
            print(piece, end='', flush=True)
        print(f'\n[{pieces} pieces streamed]')

        context = await rag.aquery(
            'Who leads the Coral Nursery Initiative?',
            param=QueryParam(mode='local', only_need_context=True, enable_rerank=False),
        )
        assert isinstance(context, str)
        print(f'\n=== local, context only ===\nRetrieved {len(context)} characters of graph context, no answer.')
    finally:
        await rag.finalize_storages()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--file', type=Path, default=Path('data/harbor.txt'), help='text file to index')
    args = parser.parse_args()
    asyncio.run(run(args.file))


if __name__ == '__main__':
    main()
