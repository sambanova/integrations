# SambaNova + Arize Phoenix: trace, judge and experiment with SambaCloud models

[Arize Phoenix](https://arize.com/docs/phoenix) is an open-source observability and evaluation tool for LLM
applications. This example runs a Phoenix server on your machine and uses it in three ways, all with a SambaCloud
model:

- **Tracing.** Calls made with the OpenAI SDK (a plain chat, a streamed chat and a tool call) show up in Phoenix as
  traces, with the model name, token counts and the full input and output.
- **LLM-as-a-judge.** A SambaCloud model scores answers with `phoenix.evals`, first over a small table and then over
  the traces from the first step, writing each verdict back to Phoenix as an annotation.
- **Experiments.** A Phoenix dataset of questions is answered by a SambaCloud model and scored by a SambaCloud judge.

Everything is in one file, [`main.py`](./main.py), with one subcommand per step.

## Prerequisites

- Python 3.11 or later (Phoenix 22 supports 3.11 to 3.15; the run below used 3.12)
- A SambaNova API key from [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=phoenix&utm_medium=external&utm_campaign=cloud_signup)
- Port 6006 free on your machine (Phoenix's web UI and trace endpoint)

You do not need a Phoenix or Arize account. The Phoenix server comes from `requirements.txt` and runs locally.

## Setup

```bash
git clone https://github.com/sambanova/integrations.git
cd integrations/arize_phoenix_integration
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and add your SambaNova key. The other settings are optional:

| Variable | Default | |
| --- | --- | --- |
| `SAMBANOVA_API_KEY` | | required |
| `SAMBANOVA_MODEL` | `MiniMax-M3.1-Flash` | any [SambaCloud model](https://docs.sambanova.ai/cloud/docs/get-started/supported-models) |
| `PHOENIX_ENDPOINT` | `http://localhost:6006` | where your Phoenix server listens |
| `PHOENIX_PROJECT_NAME` | `sambacloud-tracing` | the Phoenix project the traces go to |

A blank value, such as `SAMBANOVA_MODEL=`, uses the default.

The SambaCloud base URL, `https://api.sambanova.ai/v1`, is a constant in `main.py` and is passed to every client
explicitly. Your key is only ever sent there.

## Run

Start Phoenix in its own terminal and leave it running. The first start takes up to a minute while it prepares its
database. When it prints `Uvicorn running on http://127.0.0.1:6006`, it is ready:

```bash
source .venv/bin/activate
phoenix serve
```

Then, in the first terminal, run the steps in order. `python main.py all` runs all four. They are shown one by one
here so each output sits next to the command that produced it.

```bash
python main.py trace
```

```text
== trace ==
chat   : Distributed tracing is a technique for following a single request as it travels through a system of multiple services, using a unique trace ID and per-hop spans
usage  : 206 prompt + 91 completion tokens
stream : In computing, a trace is used to debug a program by stepping through its execution, to profile performance and log system calls, and to follow data as it moves 
tool   : get_weather {"city": "Paris"}
traces : http://localhost:6006 -> project "sambacloud-tracing"
```

Open http://localhost:6006 and select the `sambacloud-tracing` project. It holds three `ChatCompletion` traces, one
per call above. Each one shows the model, the prompt and the answer, and the prompt, completion and total token
counts.

```bash
python main.py judge
```

```text
== judge ==
judge model: MiniMax-M3.1-Flash
  What is the capital of France?     Paris            -> correct   score=1.0
      The answer 'Paris' is factually correct: Paris is the capital of France, and it directly addresses the questio
  What is the capital of France?     Berlin           -> incorrect score=0.0
      The capital of France is Paris. Berlin is the capital of Germany, so the answer given is factually wrong.
  What is 2+2?                       4                -> correct   score=1.0
      The answer 4 is mathematically correct for 2+2 and directly addresses the question.
  Who wrote Hamlet?                  Charles Dickens  -> incorrect score=0.0
      Hamlet was written by William Shakespeare, not Charles Dickens. Dickens wrote works such as Oliver Twist and A
```

```bash
python main.py annotate
```

```text
== annotate ==
3 span annotations written to project "sambacloud-tracing"
  span 1a304245  helpfulness  helpful  score=1.0
  span de82eafb  helpfulness  helpful  score=1.0
  span 49156d85  helpfulness  helpful  score=1.0
```

Back in the project, each of the three traces now carries a `helpfulness` annotation with its label, score and the
judge's explanation.

```bash
python main.py experiment
```

```text
== experiment ==
🧪 Experiment started.
📺 View dataset experiments: http://localhost:6006/datasets/RGF0YXNldDox/experiments
🔗 View this experiment: http://localhost:6006/datasets/RGF0YXNldDox/compare?experimentId=RXhwZXJpbWVudDox
✅ Task runs completed.
🧠 Evaluation started.
Experiment completed: 3 task runs, 1 evaluator runs, 3 evaluations

experiment RXhwZXJpbWVudDox on dataset capitals-qa-20261209-140059
  What is the capital of Brazil?     Brasília   -> true
  What is the capital of Japan?      Tokyo      -> true
  What is the capital of France?     Paris      -> true
mean correctness: 1.00 over 3 examples
open http://localhost:6006/datasets to compare experiments
```

Open the `compare` link, or http://localhost:6006/datasets, to see the dataset, the three task runs and the
`correctness` score on each. The `running tasks` and `running experiment evaluations` progress bars go to stderr, so
they are left out above. Each run creates a new dataset, named with a timestamp, so you can run it again.

Run the four steps again with `python main.py all`, which finishes in under a minute. Each `trace` run adds three
more spans to the project, and `annotate` judges every LLM span in it, so after two runs it reports six annotations.

## How it works

```text
main.py trace      OpenAI SDK ──► SambaCloud   (base_url=https://api.sambanova.ai/v1)
                       │
                       └─ OpenInference instrumentation ── spans ──► Phoenix (project sambacloud-tracing)

main.py judge      phoenix.evals LLM(provider='openai', base_url=SambaCloud) ──► SambaCloud ──► labels + scores

main.py annotate   Phoenix spans ──► judge (SambaCloud) ──► annotations written back to the same spans

main.py experiment Phoenix dataset ──► task (SambaCloud) ──► evaluator (SambaCloud judge) ──► experiment in Phoenix
```

The core of `main.py`, trimmed:

```python
# Tracing: patch the OpenAI SDK, then use it as usual, with SambaCloud as the base URL.
provider = register(project_name='sambacloud-tracing', endpoint='http://localhost:6006/v1/traces',
                    protocol='http/protobuf', set_global_tracer_provider=False)
OpenAIInstrumentor().instrument(tracer_provider=provider)
client = OpenAI(base_url='https://api.sambanova.ai/v1', api_key=api_key)

# Judge: a phoenix.evals LLM that is also just the OpenAI client pointed at SambaCloud.
llm = LLM(provider='openai', model='MiniMax-M3.1-Flash', base_url='https://api.sambanova.ai/v1', api_key=api_key)
correctness = ClassificationEvaluator(name='correctness', prompt_template=TEMPLATE, llm=llm,
                                      choices={'correct': 1.0, 'incorrect': 0.0})
results = evaluate_dataframe(dataframe=rows, evaluators=[correctness])

# Experiment: Phoenix calls task() once per dataset example and hands each answer to the evaluators.
experiment = phoenix.experiments.run_experiment(dataset=dataset, task=task, evaluators=[correctness])
```

A few details worth knowing:

- **Reasoning models.** `MiniMax-M3.1-Flash` reasons before it answers, and reasoning tokens count against
  `max_tokens`. The calls here allow 2000, and the judge sets no cap. A cap of 20 made the judge fail (see
  Troubleshooting).
- **The judge needs structured output.** `ClassificationEvaluator` asks the model for a label and an explanation in a
  structured format, so a judge model has to support structured output or tool calling. `MiniMax-M3.1-Flash` does.
  Check the [model capability table](https://docs.sambanova.ai/cloud/docs/get-started/supported-models) before you
  switch `SAMBANOVA_MODEL`. Only `MiniMax-M3.1-Flash` was run for this example.
- **Why the tracer is not global.** With a global tracer provider, `phoenix.evals` also records its own spans for every
  judge call. `trace` keeps the provider local and removes the OpenAI patch when it finishes, so `annotate` judges the
  three chat spans and not the judge's own calls.
- **Annotations.** `to_annotation_dataframe` turns the judge's results into the columns Phoenix expects, keyed by span
  id, and `log_span_annotations_dataframe` attaches them to the traced calls.
- **The Phoenix Playground** is configured in the Phoenix UI, not in this code: add a custom provider under
  Settings, AI Providers, with the base URL `https://api.sambanova.ai/v1` and your key. The Arize Phoenix page in the
  SambaNova docs walks through it.

## Troubleshooting

- **`SAMBANOVA_API_KEY is not set`**: create `.env` from `.env.example` in this folder and add the key. A
  `SAMBANOVA_API_KEY` that is already set in your shell, even to an empty value, takes priority over `.env`, so
  `unset SAMBANOVA_API_KEY` if you keep getting this with a filled-in `.env`.
- **`401 Incorrect API key provided: sk-...` with a link to `platform.openai.com`**: the request went to OpenAI, not
  SambaCloud. A client or `LLM(...)` created without `base_url` defaults to `https://api.openai.com/v1`. Pass
  `base_url='https://api.sambanova.ai/v1'`, as `main.py` does for every client. Never send your SambaCloud key to any
  other host.
- **`401 ... "code": "invalid_api_key"` from SambaCloud**: the key is wrong or expired. Create a new one in
  [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=phoenix&utm_medium=external&utm_campaign=cloud_signup).
- **`404 page not found`**: the base URL must be exactly `https://api.sambanova.ai/v1`. The client adds the endpoint
  path itself, so an ending of `/chat/completions` or a missing `/v1` both return a 404 from SambaCloud.
- **`404 model_not_found`**: model IDs are case-sensitive. `minimax-m3.1-flash` fails, `MiniMax-M3.1-Flash` works.
- **`httpx.ConnectError: Connection refused` from `annotate`**: Phoenix is not running at
  `PHOENIX_ENDPOINT`. Start it with `phoenix serve` and wait for the `Uvicorn running` line.
- **`No LLM spans in project "sambacloud-tracing"`**: `annotate` has nothing to judge. Run `python main.py trace`
  first, with Phoenix running. Spans can take a few seconds to appear, and `annotate` waits up to 30 seconds.
- **`The judge returned no scores`, with `failed with both structured output and tool calling`**: the judge's answer
  was cut off before it finished. `MiniMax-M3.1-Flash` is a reasoning model, and its reasoning counts against
  `max_tokens`. With `max_tokens=20` the evaluator retried 11 times and then failed, and a raw request to SambaCloud
  with a forced `tool_choice` and the same cap returned `400 ... the model output contains zero valid function call`.
  With `max_tokens=100` it passed. Remove the cap or raise it. Setting `reasoning_effort` to `low` did not fix the
  20-token raw request.
- **The answer names a different model**: a model's description of itself is not a record of which model ran, so a
  reply about itself may name another model. This is why the prompts here do not ask. Look at the span's model name in
  Phoenix instead.
- **`annotate` says `skipping N span(s) with no input or output`, or `The LLM spans have no ... column`**: a call in
  `trace` failed (a wrong key, a `404 model_not_found`), and a failed call leaves a span without an output. `annotate`
  judges only the spans that have one. Fix the error `trace` printed and run it again.
- **`experiment` prints `task error: The model returned no text`**: a reasoning model used all of `max_tokens` on
  reasoning and returned no text. Phoenix records it as a task error, and the run is left out of the mean. Raise
  `max_tokens` in `task`.
- **The first `phoenix serve` is slow or `main.py` cannot connect right after starting it**: the first start runs
  database migrations and took about 40 seconds. Wait for `Uvicorn running on http://127.0.0.1:6006`.

If you use the Phoenix Playground, these three come up there rather than in `main.py`:

- **`400 unsupported_model ... on Response API`**: the custom provider's **API Type** defaults to `Responses`, and
  SambaCloud's `/v1/responses` does not serve every model (`GLM-5.3` returned this error). Edit the provider, set
  **API Type** to `Chat Completions` and click **Update Provider**. The key field can stay blank, since Phoenix keeps
  the saved key.
- **The provider's **Test** button says `Credentials Valid` for a wrong key**: it did with a dummy key, because
  SambaCloud's model list endpoint answers without authentication. The real failure appears on the first Playground
  run, so run one to confirm the key.
- **The model picker lists only OpenAI model names**: Phoenix fills a custom provider's list from the built-in list for
  its SDK. Type the SambaCloud model ID in the **Search or enter model name** box and choose the entry marked
  **(custom)**.
