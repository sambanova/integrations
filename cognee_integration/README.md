# SambaNova + Cognee: a knowledge graph built and queried on SambaCloud

[Cognee](https://www.cognee.ai/) is an open-source memory engine for AI agents. It turns documents into a knowledge
graph plus a vector index, then answers questions over both. This example ingests a few documents, asks SambaCloud to
extract the graph as structured output, prints what was extracted, and runs several kinds of search over it.

**The LLM runs on SambaCloud. The embedder does not.** Cognee embeds every chunk, entity and query, and
[SambaCloud serves no embedding model](https://docs.sambanova.ai/docs/en/features/embeddings). This example uses
[fastembed](https://github.com/qdrant/fastembed) on your machine for that half. If your organization has a SambaStack
instance that serves an embedding model, you could use it as the embedder instead; that path was not tested here.

## Prerequisites

- Python 3.10 to 3.14 (Cognee's supported range; this example was run on 3.12)
- A SambaNova API key from [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=cognee&utm_medium=external&utm_campaign=cloud_signup)
- No Cognee key and no database to install: Cognee keeps SQLite, LanceDB and an embedded graph store as files in this folder
- Internet access on the first run, to download the embedding model (about 90 MB)

## Setup

```bash
git clone https://github.com/sambanova/integrations.git
cd integrations/cognee_integration
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

The install pulls about 170 packages (roughly 1.4 GB in the virtual environment) and takes several minutes.

Open `.env` and add your key. The other settings are optional:

| Variable | Default | |
| --- | --- | --- |
| `SAMBANOVA_API_KEY` | | required |
| `SAMBANOVA_MODEL` | `MiniMax-M3.1-Flash` | any [SambaCloud model](https://docs.sambanova.ai/docs/en/models/sambacloud-models) |
| `SAMBANOVA_BASE_URL` | `https://api.sambanova.ai/v1` | must end in `/v1` |
| `LLM_TEMPERATURE` | `1` | sampling temperature; Cognee sends none to a hosted provider unless you set one |
| `EMBEDDING_PROVIDER` | `fastembed` | local embedder, not SambaCloud |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | |
| `EMBEDDING_DIMENSIONS` | `384` | must equal the embedding model's output size |
| `COGNEE_STATE_DIR` | `.cognee` | where Cognee keeps its databases, logs and model caches; relative paths start in this folder |
| `TELEMETRY_DISABLED` | `1` | Cognee sends anonymous usage telemetry unless this is set; set it to an empty value to turn it back on |

## Run

```bash
python main.py
```

The first run downloads the embedding model, so it takes about three minutes. Later runs skip the download. The script
starts from an empty memory every time. The four `table already exists` lines are Cognee's own database setup messages.

```text
structured output: valid KnowledgeGraph with 10 nodes and 10 edges
sync_operations table already exists, skipping creation
principal_configuration table already exists, skipping creation
session_records table already exists, skipping creation
session_model_usage table already exists, skipping creation
add: 2 texts and 1 file
cognify: done
graph: 37 nodes, 59 edges
entities: ada reyes, brightwave labs, hybrid search, lisbon, lumen, lumen 2.0, lumen docs team, lumen storage team, markdown, nimbus graph, priya nair, release notes, restructuredtext, rust, tomas weber
relationships: acquired, acquired_at, added, builds, contains, founded, has_version, headquartered_in, is_a, is_cto_of, is_part_of, joined_at, leads, made_from, manages, part_of, prefers, prefers_over, publishes, released_at, written_in
question: Who leads the Lumen storage team, and what did they found?
search GRAPH_COMPLETION (1 hit): Tomas Weber leads the Lumen storage team. He is the founder of Nimbus Graph, the startup that Brightwave Labs acquired in 2023.
search RAG_COMPLETION (1 hit): Tomas Weber leads the Lumen storage team. He founded Nimbus Graph, the startup that Brightwave Labs acquired in 2023.
search HYBRID_COMPLETION (1 hit): **Tomas Weber** leads the Lumen storage team (the team within Lumen, a vector database built by Brightwave Labs). He is the **founder of Nimbus Graph*
search GRAPH_COMPLETION_COT (1 hit): **Tomas Weber** leads the Lumen storage team, and he founded **Nimbus Graph**. **Verified facts, with exact source statements:** | Fact | Source (node
search TEMPORAL (1 hit): **Tomas Weber** leads the Lumen storage team, and he founded **Nimbus Graph**. Verified against the context: - "Tomas Weber now leads the Lumen storag
search CHUNKS (3 hits): Lumen was released in version 2.0 in June 2024. Lumen 2.0 added hybrid search and is written in Rust. Brightwave Labs acquired the startup Nimbus Grap
search SUMMARIES (3 hits): software: lumen softwareversion: lumen 2.0 Timestamp: 2024-06, 2023 technology: hybrid search programminglanguage: rust organization: brightwave labs,
search CHUNKS_LEXICAL (3 hits): Lumen was released in version 2.0 in June 2024. Lumen 2.0 added hybrid search and is written in Rust. Brightwave Labs acquired the startup Nimbus Grap
recall: Priya Nair prefers Markdown over reStructuredText.
improve: feedback_weights=skipped, persist_session_qa=skipped, persist_agent_traces=skipped, extract_agent_context=skipped, distill_sessions=skipped, update_user_preferences=skipped, build_truth_subspace=skipped, review_conflicts=already_completed, global_context_index=completed
```

The wording of the answers and the exact entities, relationships and counts change from run to run, because they come
from a language model. What stays the same is that every answer names Tomas Weber and Nimbus Graph, which appear only
in the sample text, so the answers come from the graph and not from the model's own knowledge.

## How it works

```text
documents ──► cognee.add ──► cognee.cognify ──► knowledge graph (SQLite + LanceDB + embedded graph, in .cognee/)
                                │      │
              SambaCloud LLM ◄──┘      └──► local fastembed (NOT SambaCloud)
              extracts nodes and edges     embeds chunks, entities, summaries

question ──► cognee.search ──► retrieve from graph or chunks ──► SambaCloud LLM writes the answer
```

`configure()` in `main.py` maps this example's variables onto the ones Cognee reads, before Cognee is imported:

```python
'LLM_PROVIDER': 'custom',  # Cognee's provider for any OpenAI-compatible endpoint
'LLM_MODEL': f'openai/{model}',  # the openai/ prefix is required
'LLM_ENDPOINT': 'https://api.sambanova.ai/v1',
'LLM_API_KEY': api_key,
'EMBEDDING_PROVIDER': 'fastembed',  # local, NOT SambaCloud
'EMBEDDING_DIMENSIONS': '384',
```

The pipeline itself is five calls:

```python
await cognee.add(DOCUMENTS, dataset_name=DATASET)        # text, or a file path
await cognee.cognify(datasets=[DATASET])                 # the LLM returns the graph as structured output
results = await cognee.search(query_text=QUESTION, query_type=SearchType.GRAPH_COMPLETION, datasets=[DATASET])
await cognee.remember('Priya Nair prefers Markdown.', dataset_name='notes')   # add + cognify in one call
recalled = await cognee.recall(query_text='What does Priya Nair prefer?', datasets=['notes'])
```

A few details worth knowing:

- **Search types.** `GRAPH_COMPLETION`, `RAG_COMPLETION`, `HYBRID_COMPLETION`, `GRAPH_COMPLETION_COT` and `TEMPORAL`
  answer with the LLM. `CHUNKS`, `SUMMARIES` and `CHUNKS_LEXICAL` only retrieve and make no LLM call. All but
  `CHUNKS_LEXICAL` need the embedder. `CYPHER` and `NATURAL_LANGUAGE` are disabled by default.
- **Structured output.** Cognee's default structured-output path worked on `MiniMax-M3.1-Flash` and on `gpt-oss-120b`,
  `GLM-5.3` and `gemma-4-31B-it`. If you set `STRUCTURED_OUTPUT_FRAMEWORK=instructor`, avoid
  `LLM_INSTRUCTOR_MODE=json_schema_mode` with `MiniMax-M3.1-Flash`: it returns a valid graph with no relationships.
- **Reading the graph.** Cognee keeps one graph per dataset and user, so `inspect_graph()` scopes the database
  context to the dataset before it calls `get_graph_engine()`. Without that the graph reads as empty.
- **`memify`.** Cognee 1.6.13 marks `cognee.memify` deprecated. This example calls `cognee.improve`, which
  `cognee.remember` also runs for you.
- **Pinned versions.** Cognee's API and defaults change between releases. `requirements.txt` pins the versions this
  example was run with.

## Troubleshooting

- **`SAMBANOVA_API_KEY is not set`**: create `.env` from `.env.example` in this folder and add the key.
- **`ProviderConfigMismatchError: Embeddings are not configured`**: the `EMBEDDING_*` variables are missing. SambaCloud
  serves no embedding model, so Cognee refuses to fall back to OpenAI. Restore the defaults in `.env.example`.
- **`NotFoundError` (404) during `cognify`**: `SAMBANOVA_BASE_URL` is missing `/v1`.
- **`AuthenticationError: Incorrect API key provided`**: SambaCloud rejected the key, and LiteLLM reports it in OpenAI's
  wording. Copy the key again from the [SambaCloud portal](https://cloud.sambanova.ai/apis?utm_source=cognee&utm_medium=external&utm_campaign=cloud_signup).
- **`LLM connection test timed out after 30s`**: the model name reached Cognee without the `openai/` prefix, so LiteLLM
  could not pick a client. `main.py` adds the prefix for you, so this only appears if you set `LLM_MODEL` yourself.
- **`ValueError: A vector of 384 numbers cannot be cut to ...`**: `EMBEDDING_DIMENSIONS` does not match the embedding
  model. After changing embedders, delete the `.cognee/` folder so the vector store is recreated at the new size.
- **`InstructorNotInstalledError`**: you set `STRUCTURED_OUTPUT_FRAMEWORK=instructor`. Run `pip install "cognee[instructor]"`
  or remove the variable.
- **`SearchTypeDisabledError` for `CYPHER` or `NATURAL_LANGUAGE`**: they are off by default for security. Set
  `ALLOW_CYPHER_QUERY=true` only when every user of your deployment is trusted. This example did not test them enabled.
- **Embedding requests to SambaCloud return `404 model_not_found`**: expected, SambaCloud serves no embedding model.
