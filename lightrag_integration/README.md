# SambaNova + LightRAG: a knowledge graph built and queried by a SambaCloud model

[LightRAG](https://github.com/HKUDS/LightRAG) is a graph-based retrieval-augmented generation (RAG) framework. When you
insert text, it asks a language model to pull out entities and relationships and saves them as a knowledge graph. When
you ask a question, it searches that graph, the original text chunks, or both, and a language model writes the answer.

This example runs LightRAG with a SambaCloud chat model. It indexes a short text file, asks the same question in every
query mode, streams an answer, and retrieves context without writing an answer. A second script drives a running
`lightrag-server` over its REST API.

LightRAG needs two models, and SambaNova covers one of them:

- **Chat model: SambaCloud** (`MiniMax-M3.1-Flash` by default). It extracts entities and relationships while
  inserting, pulls keywords out of your question, and writes the answer.
- **Embedding model: not SambaCloud.** SambaCloud serves chat models, not embeddings, so this example runs a small
  embedding model on your own machine ([fastembed](https://github.com/qdrant/fastembed), `BAAI/bge-small-en-v1.5`).
  It needs no key. If your organization runs a SambaStack instance with an embedding model, see
  [Use an embedding model on a SambaStack instance](#use-an-embedding-model-on-a-sambastack-instance).

## Prerequisites

- Python 3.11 or later (`lightrag-hku` 1.5.8 requires it)
- A SambaNova API key from [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=lightrag&utm_medium=external&utm_campaign=cloud_signup)
- About 1 GB of free disk space for the packages and the local embedding model (about 65 MB, downloaded on first run)

## Setup

```bash
git clone https://github.com/sambanova/integrations.git
cd integrations/lightrag_integration
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

The first install downloads a lot of packages and can take several minutes. Open `.env` and add your key. The other
settings are optional:

| Variable | Default | |
| --- | --- | --- |
| `SAMBANOVA_API_KEY` | | required |
| `SAMBANOVA_MODEL` | `MiniMax-M3.1-Flash` | any [SambaCloud model](https://docs.sambanova.ai/docs/en/models/sambacloud-models) |
| `WORKING_DIR` | `./rag_storage` | where LightRAG saves the graph and vectors |
| `LIGHTRAG_LOG_LEVEL` | `ERROR` | set `INFO` to watch the extraction and every request |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | local [fastembed](https://qdrant.github.io/fastembed/examples/Supported_Models/) model, not SambaCloud |
| `EMBEDDING_DIM` | `384` | output size of the embedding model, must match it |
| `LIGHTRAG_URL` | `http://127.0.0.1:9621` | where `server_demo.py` finds the server |
| `EMBEDDINGS_PORT` | `8790` | port of `local_embeddings_server.py` |

## Run

### Library

```bash
python main.py
```

The first run also downloads the embedding model. A run of the code in this folder printed:

```text
Chat model: MiniMax-M3.1-Flash on https://api.sambanova.ai/v1
Embedding model: BAAI/bge-small-en-v1.5 (384 dimensions), running locally, not on SambaCloud

Indexed data/harbor.txt in 26 s: 21 entities, 34 relationships

Question: Who funds the research vessel, and which team uses it?

=== naive (3 s) ===
## Funding and Use of the Research Vessel

**Funder:** The **Pacific Conservation Fund** also finances the station's research vessel, the **RV Halcyon**. Notably, the same fund is the primary sponsor of the Kelp Restoration Project, led by Dr. Elena Vasquez.

**Team using it:** The vessel is used by **Marcus Chen's team — the Oregon State Diving Team** (of the Oregon State Diving Team, which works closely with the Kelp Restoration Project) — for **offshore surveys**. This is the same team that s ...

=== local (6 s) ===
## Funder and User of the Research Vessel

**Funding:** The **Pacific Conservation Fund** finances the research vessel, the **RV Halcyon**. The same funding organization also provides funding for the **Kelp Restoration Project**, making it a key supporter of both the vessel and the science conducted from the station.

**User:** The vessel is used by the **Oregon State Diving Team**, led by **Marcus Chen**, which takes it out for **offshore surveys** along the Oregon coast. In addition to offshor ...

=== global (7 s) ===
## Funding of the Research Vessel

The research vessel of the Northwind Harbor coastal research station — the **RV Halcyon** — is financed by the **Pacific Conservation Fund**. The same funding organization also provides the funding for the **Kelp Restoration Project**, making it a key supporter of the station's marine research.

## Team That Uses the Vessel

The **Oregon State Diving Team**, led by **Marcus Chen**, uses the RV Halcyon for its **offshore surveys** along the Oregon coast. This di ...

=== hybrid (5 s) ===
## Funding and Use of the Research Vessel

**Funding:** The research vessel **RV Halcyon** is financed by the **Pacific Conservation Fund**, the same funding organization that supports the Kelp Restoration Project. The Halcyon is the vessel of the **Northwind Harbor** coastal research station, which is run by the Tidewater Institute (a non-profit based in Portland, Oregon) and was founded in 2009 by marine biologist Dr. Elena Vasquez.

**Team using it:** The vessel is used by the **Oregon State ...

=== mix (6 s) ===
**Funding:** The research vessel **RV Halcyon** is financed by the **Pacific Conservation Fund**, the same funder that supports the Kelp Restoration Project.

**Team using it:** The vessel is used by **Marcus Chen's Oregon State Diving Team** for offshore surveys along the Oregon coast. The RV Halcyon is the research vessel of the Northwind Harbor coastal research station, a station founded in 2009 by Dr. Elena Vasquez and run by the Tidewater Institute.

**Related use:** Beyond the diving team' ...

=== hybrid, streamed ===
**Dr. Amara Okafor** leads the Coral Nursery Initiative, which was launched in 2021 by the Northwind Harbor coastal research station under her direction.

Supporting details from the context:

- **Launch and leadership:** Northwind Harbor launched the Coral Nursery Initiative in 2021 under the direction of Dr. Amara Okafor, a marine biologist who also supervises a group of six graduate students.
- **Background:** Dr. Okafor previously worked alongside Dr. Elena Vasquez at the Tidewater Institute, the non-profit organization based in Portland, Oregon that runs the Northwind Harbor station.
- **Collaboration:** The Coral Nursery Initiative shares its sensor data with the Kelp Restoration Project, which is led by Dr. Elena Vasquez.
- **Publication:** Both programs publish their findings through the Tidewater Institute's open data portal.
- **Field work:** Dr. Okafor's temperature sensors were carried by the research vessel RV Halcyon (financed by the Pacific Conservation Fund) to eleven monitoring sites along the Oregon coast during the 2023 marine heatwave.

### References

- [1] Northwind Harbor Coastal Research Station and Its Research Programs
[13 pieces streamed]

=== local, context only ===
Retrieved 12143 characters of graph context, no answer.
```

Insert takes about half a minute for this short file, and each query a few seconds. Entity and relationship counts
vary from run to run because the model is sampled at temperature 1. Run the script again and LightRAG recognizes the
document as already indexed and reuses the stored graph, so the second run skips the insert. To index your own text,
use `python main.py --file my_notes.txt`.

### Server

`lightrag-server` needs an embedding endpoint it can call over HTTP. This example includes a local stand-in
(`local_embeddings_server.py`) that serves the OpenAI embeddings route from the same local model. It is not
SambaCloud and not a SambaNova service. It exists so you can try the server without a SambaStack instance.

Use three terminals, each with the virtual environment active.

```bash
# Terminal 1: the local embeddings stand-in
python local_embeddings_server.py
```

```bash
# Terminal 2: the server. It reads server/.env from the directory you start it in.
cd server
cp .env.example .env
export LLM_BINDING_API_KEY="your-sambacloud-api-key"   # or set it in server/.env
lightrag-server
```

```bash
# Terminal 3: insert, wait, then query in every mode
python server_demo.py
```

`server_demo.py` printed:

```text
Server: healthy, chat model MiniMax-M3.1-Flash on https://api.sambanova.ai/v1
Embeddings: BAAI/bge-small-en-v1.5 on http://127.0.0.1:8790/v1 (not SambaCloud)

Insert: success, track_id insert_20261216_120342_2c25b958
Document processed, 1 chunk(s), error_msg: None

Question: Who funds the research vessel, and which team uses it?

=== naive (3 s) ===
**Funding:** The **Pacific Conservation Fund** finances the research vessel **RV Halcyon**, in addition to funding the Kelp Restoration Project.

**Team using it:** The vessel is operated by **Marcus Chen's team — the Oregon State Diving Team** — which uses it for offshore surveys (the same team that conducts monthly kelp bed surveys using autonomous underwater vehicles).

**Additional detail:** D ...

=== local (5 s) ===
## Who Funds the Research Vessel

The **Pacific Conservation Fund** finances the research vessel **RV Halcyon**, which is the vessel of the coastal research station Northwind Harbor. The same funder also supports the **Kelp Restoration Project**, led by Dr. Elena Vasquez, so the fund backs both the science program and the ship that supports it.

## Which Team Uses It

The **Oregon State Diving Tea ...

=== global (5 s) ===
## Who Funds the Research Vessel

The **Pacific Conservation Fund** finances the research vessel **RV Halcyon**. The same organization also funds the **Kelp Restoration Project**, making it a key supporter of Northwind Harbor's marine ecology research along the Oregon coast.

## Which Team Uses It

The **Oregon State Diving Team**, led by **Marcus Chen**, uses the RV Halcyon for **offshore surveys ...

=== hybrid (5 s) ===
## Funding and Use of the RV Halcyon

**Funding:** The **Pacific Conservation Fund** finances the research vessel **RV Halcyon** [1]. The same funder also supports the **Kelp Restoration Project**, which the vessel's users work alongside [1].

**Team using it:** The **Oregon State Diving Team**, led by **Marcus Chen**, uses the RV Halcyon for its **offshore surveys** of kelp beds along the Oregon ...

=== mix (5 s) ===
## Funding and Use of the Research Vessel

**The funder:** The **Pacific Conservation Fund** finances the research vessel **RV Halcyon**. The same funding organization also funds the **Kelp Restoration Project**, which Dr. Elena Vasquez leads.

**The team that uses it:** The **Oregon State Diving Team**, led by **Marcus Chen**, uses the RV Halcyon for **offshore surveys** of kelp beds and coastal ...

=== bypass (7 s) ===
I don't have any prior context for "the research vessel," so I can't be certain which one you mean. Here's the most likely candidate, plus a few other common ones:

**Most likely: R/V *Nautilus***
- **Funded by:** Schmidt Ocean Institute (Eric and Wendy Schmidt), as a private philanthropic grant
- **Used by:** The Ocean Exploration Trust team, led by Dr. Robert Ballard; the ship is also home to a ...

=== /query/data, local ===
23 entities, 41 relationships, 1 chunk(s)

=== /query/stream, hybrid ===
**Dr. Amara Okafor** leads the Coral Nursery Initiative, serving as its director. The program was launched in 2021 by Northwind Harbor, the coastal research station along the Oregon coast that was founded in 2009 by marine biologist Dr. Elena Vasquez and is run by the Tidewater Institute, a non-profit based in Portland, Oregon.

A few additional details about Dr. Okafor and the initiative:

- **Background:** She previously worked alongside Dr. Elena Vasquez at the Tidewater Institute before taking the helm of the Coral Nursery Initiative.
- **Team:** She supervises a group of six graduate students who work within the initiative.
- **Data sharing:** The initiative collects sensor data and shares it with the Kelp Restoration Project, which is also led by Dr. Vasquez. Both programs publish their findings through the Tidewater Institute's open data portal.
- **Field work:** During the 2023 marine heatwave, Dr. Okafor's temperature sensors were carried by the research vessel RV Halcyon to eleven monitoring sites along the Oregon coast.

### References

- [1] harbor.txt
[13 lines streamed, the first holds the references]
```

`bypass` skips retrieval and sends the question straight to the model, so it works as a control: with no index, the
model cannot answer this question, which shows the other modes were answering from the inserted text.

The server listens on `127.0.0.1` here. With no `HOST` set it listens on all network interfaces, and it prints a
security warning because no authentication is configured, so keep `HOST=127.0.0.1` while you experiment.

## How it works

```text
data/harbor.txt ──► LightRAG insert ──► chat model (SambaCloud): entities + relationships ──► knowledge graph
                         │                                                                         │
                         └──► embedding model (local, NOT SambaCloud) ──► vectors ◄────────────────┤
                                                                                                   │
question ──► chat model: keywords ──► graph / vector search (naive, local, global, hybrid, mix) ──► chat model: answer
```

The core of `main.py`, trimmed. `llm_model_func` is where LightRAG meets SambaCloud:

```python
async def llm_model_func(prompt, system_prompt=None, history_messages=None, **kwargs):
    kwargs.setdefault('temperature', 1)  # MiniMax models are meant to be sampled at temperature 1
    return await openai_complete_if_cache(
        model, prompt, system_prompt=system_prompt, history_messages=history_messages or [],
        api_key=api_key, base_url='https://api.sambanova.ai/v1', **kwargs,
    )

rag = LightRAG(
    working_dir=working_dir,
    llm_model_func=llm_model_func,
    embedding_func=EmbeddingFunc(embedding_dim=384, max_token_size=512, func=embed),  # embed() is local
)
await rag.initialize_storages()
await rag.ainsert(text)
answer = await rag.aquery(question, param=QueryParam(mode='hybrid'))
```

A few details worth knowing:

- **Query modes.** `naive` searches text chunks by vector similarity with no graph and makes one chat call. `local`
  matches entities, `global` follows relationships and themes, `hybrid` combines those two, and `mix` combines the graph
  with the chunks. Every mode except `naive` makes two chat calls: one to extract keywords from the question, then the
  answer.
- **Forward `**kwargs`.** LightRAG passes extra arguments to the model function, such as `keyword_extraction`, which
  `openai_complete_if_cache` accepts.
- **The graph is tied to the embedding model.** Switching the embedding model or its dimension on an existing
  `WORKING_DIR` raises `VectorSpaceMismatchError`. Use a new `WORKING_DIR` when you switch.
- **Size.** Insert time grows with the text. A 7,800-word set of documentation pages (44 chunks) took about nine to ten
  minutes with LightRAG's default of four concurrent requests. Insert once and reuse `rag_storage/`.
- **Temperature.** `main.py` sets temperature 1 for the MiniMax default. At temperature 0 the sample file also indexed
  and answered correctly in testing, so this is a recommendation for MiniMax models rather than a hard requirement.
- **Another chat model.** `gemma-4-31B-it` also worked in testing and builds a sparser graph (about a dozen entities
  from the sample, against 21 to 29 for `MiniMax-M3.1-Flash`) roughly three times faster. Set `SAMBANOVA_MODEL` to try it.

## Use an embedding model on a SambaStack instance

If your organization runs a SambaStack instance that serves an embedding model such as `E5-Mistral-7B-Instruct`, the
server can use it instead of the local stand-in. SambaStack embeddings follow the OpenAI embeddings format, which is the
format LightRAG's `openai` embedding binding expects.

**This was not run against a SambaStack instance**, because none was available while writing this example. The values
come from the SambaNova [embeddings page](https://docs.sambanova.ai/docs/en/features/embeddings) and LightRAG's
configuration reference. Test them on your instance before you rely on them. In `server/.env`, replace the embedding
block:

```bash
EMBEDDING_BINDING=openai
EMBEDDING_BINDING_HOST=your-sambastack-base-url
EMBEDDING_BINDING_API_KEY=your-sambastack-api-key
EMBEDDING_MODEL=E5-Mistral-7B-Instruct
EMBEDDING_DIM=4096
```

Use a new working directory, because vectors of different sizes cannot share one. If the endpoint rejects the request
format, LightRAG requests base64 vectors by default and `EMBEDDING_USE_BASE64=false` switches it to plain floats.

## Troubleshooting

- **`404 page not found`, with the request URL `https://api.sambanova.ai/chat/completions`**: the base URL lacks `/v1`.
  It must be `https://api.sambanova.ai/v1`.
- **`401 Incorrect API key provided`**: if the request URL starts with `https://api.sambanova.ai/v1`, the key is wrong.
  Copy it again from the [SambaCloud portal](https://cloud.sambanova.ai/apis). If it starts with
  `https://api.openai.com`, no `base_url` was passed and the OpenAI client used its own default host.
- **`404 The model ... does not exist or you do not have access to it`**: the `SAMBANOVA_MODEL` ID is mistyped or
  retired. Check it against the [SambaCloud models](https://docs.sambanova.ai/docs/en/models/sambacloud-models).
- **`SAMBANOVA_API_KEY is not set`**: create `.env` from `.env.example` in this folder and add the key.
- **`VectorSpaceMismatchError`**: the `WORKING_DIR` was built with a different embedding model or dimension. Use a new
  `WORKING_DIR`, or delete the old one if its data is disposable.
- **`ValueError: embedding_func is required for vector storage`**: LightRAG needs an embedding model as well as a chat
  model. Pass an `EmbeddingFunc` as `main.py` does.
- **`ERROR: OpenAI API Timeout Error: Request timed out.`**: a single request to the chat model timed out. It appeared
  in some runs of this example, and the run finished normally with correct answers, so LightRAG recovered. If it
  repeats, retry the run. The server also has an `LLM_TIMEOUT` setting for the request timeout, which this example
  did not test.
- **The server accepts an insert, then the document status is `failed` with `'OPENAI_API_KEY'`**: `LLM_BINDING_API_KEY`
  is not set. The server does not check it at startup, and `/health` reports healthy. The insert request also returns
  `success` before any processing, so always read `/documents/track_status/<track_id>`, as `server_demo.py` does.
- **`EMBEDDING_MODEL is not set. The server refuses to start without it.`**: set `EMBEDDING_BINDING`,
  `EMBEDDING_BINDING_HOST`, `EMBEDDING_MODEL` and `EMBEDDING_DIM` together in `server/.env`.
- **`track_status` returns an empty `documents` list just after an insert**: the document is not registered yet. Wait a
  moment and ask again. `server_demo.py` does.
- **`json.loads` fails on a `track_status` response with `Invalid control character`**: `content_summary` can hold a raw
  newline from your text. Parse with `json.loads(text, strict=False)`, as `server_demo.py` does.
- **`Duplicate document detected` or `No new unique documents were found`** (at `LIGHTRAG_LOG_LEVEL=WARNING` or lower):
  you inserted text the working directory already holds. Nothing is wrong, the stored graph is reused.
