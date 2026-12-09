"""Arize Phoenix with SambaCloud: tracing, LLM-as-a-judge evals and experiments, against a local Phoenix server.

    python main.py trace       # OpenAI SDK calls to SambaCloud, traced into Phoenix
    python main.py judge       # LLM-as-a-judge over a small dataframe
    python main.py annotate    # judge the traced spans and write the scores back to Phoenix
    python main.py experiment  # dataset + experiment with a SambaCloud task and a SambaCloud judge
    python main.py all         # the four steps, in that order
"""

import argparse
import asyncio
import os
import time
from collections.abc import Callable
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from openai.types.chat import ChatCompletionToolParam
from openinference.instrumentation.openai import OpenAIInstrumentor
from phoenix.client import Client
from phoenix.evals import (
    LLM,
    ClassificationEvaluator,
    async_evaluate_dataframe,
    bind_evaluator,
    create_classifier,
    evaluate_dataframe,
)
from phoenix.evals.utils import to_annotation_dataframe
from phoenix.otel import register

load_dotenv()

# Every request that carries your SambaCloud key goes to this URL and nowhere else. It is passed to every client
# explicitly: a client created without a base URL defaults to api.openai.com, and would send the key there.
SAMBANOVA_BASE_URL = 'https://api.sambanova.ai/v1'

# `or` rather than a getenv default: a blank `SAMBANOVA_MODEL=` in .env is set but empty, and would otherwise be used.
MODEL = os.getenv('SAMBANOVA_MODEL') or 'MiniMax-M3.1-Flash'
PHOENIX_ENDPOINT = (os.getenv('PHOENIX_ENDPOINT') or 'http://localhost:6006').rstrip('/')  # no '//v1/traces'
PROJECT_NAME = os.getenv('PHOENIX_PROJECT_NAME') or 'sambacloud-tracing'


def sambanova_api_key() -> str:
    key = os.getenv('SAMBANOVA_API_KEY')
    if not key:
        raise SystemExit('SAMBANOVA_API_KEY is not set. Copy .env.example to .env and add your key.')
    return key


def one_line(text: str | None, limit: int = 160) -> str:
    return ' '.join((text or '').split())[:limit]


def no_scores_message(results: pd.DataFrame, name: str) -> str:
    """Why the judge returned nothing. The execution-details column is missing when the evaluator itself failed."""
    details = results.get(f'{name}_execution_details')
    why = details.tolist() if details is not None else 'no execution details were returned'
    return f'The judge returned no scores: {why}'


def judge_llm() -> LLM:
    """The judge is an ordinary SambaCloud model: provider='openai' picks the OpenAI client, base_url aims it."""
    return LLM(provider='openai', model=MODEL, base_url=SAMBANOVA_BASE_URL, api_key=sambanova_api_key())


# --- Step 1: tracing -----------------------------------------------------------------------------------------------

GET_WEATHER: ChatCompletionToolParam = {
    'type': 'function',
    'function': {
        'name': 'get_weather',
        'description': 'Get the current weather for a city',
        'parameters': {'type': 'object', 'properties': {'city': {'type': 'string'}}, 'required': ['city']},
    },
}


def trace() -> None:
    provider = register(
        project_name=PROJECT_NAME,
        endpoint=f'{PHOENIX_ENDPOINT}/v1/traces',
        protocol='http/protobuf',
        set_global_tracer_provider=False,  # phoenix.evals also writes spans to a global provider. Keep the judges out.
        verbose=False,
    )
    # This patches the OpenAI SDK, so every call below becomes a span without any tracing code of its own.
    # (register(auto_instrument=True) does the same. Explicit is used here so the patch can be removed again.)
    instrumentor_class: Any = OpenAIInstrumentor  # Any: the class is untyped, and mypy --strict rejects calling it
    instrumentor = instrumentor_class()
    instrumentor.instrument(tracer_provider=provider)
    client = OpenAI(base_url=SAMBANOVA_BASE_URL, api_key=sambanova_api_key())

    try:
        # MiniMax models reason before they answer, and reasoning tokens count against max_tokens. Keep it generous.
        # The prompts avoid asking the model about itself: it answers such questions from its training, not from
        # what is serving it.
        chat = client.chat.completions.create(
            model=MODEL,
            temperature=1,
            max_tokens=2000,
            messages=[{'role': 'user', 'content': 'Explain what distributed tracing is in two sentences.'}],
        )
        print('chat   :', one_line(chat.choices[0].message.content))
        if chat.usage:
            print('usage  :', f'{chat.usage.prompt_tokens} prompt + {chat.usage.completion_tokens} completion tokens')

        stream = client.chat.completions.create(
            model=MODEL,
            temperature=1,
            max_tokens=2000,
            stream=True,
            stream_options={'include_usage': True},
            messages=[{'role': 'user', 'content': 'Name three uses of a trace, in one sentence.'}],
        )
        print('stream :', one_line(''.join(c.choices[0].delta.content or '' for c in stream if c.choices)))

        tool_reply = client.chat.completions.create(
            model=MODEL,
            temperature=1,
            max_tokens=2000,
            tools=[GET_WEATHER],
            messages=[{'role': 'user', 'content': "What's the weather in Paris?"}],
        )
        calls = tool_reply.choices[0].message.tool_calls or []
        for call in calls:
            if call.type == 'function':
                print('tool   :', call.function.name, call.function.arguments)
        if not calls:
            print('tool   : the model answered in text and made no tool call')
    finally:
        # Also on a failed call, so the error span is exported and the SDK is left unpatched.
        provider.force_flush()  # spans are exported in batches; make sure the last ones leave before the script exits
        # With `python main.py all` the later steps run in this process. Remove the patch so their calls, which are
        # not what this step is about, do not end up in the traced project.
        instrumentor.uninstrument()
    print(f'traces : {PHOENIX_ENDPOINT} -> project "{PROJECT_NAME}"')


# --- Step 2: LLM-as-a-judge ----------------------------------------------------------------------------------------

CORRECTNESS_TEMPLATE = """You are judging whether an answer is correct.
[Question]: {question}
[Answer]: {answer}
Respond "correct" if the answer is factually right and addresses the question, otherwise "incorrect"."""

QA_ROWS = [
    {'question': 'What is the capital of France?', 'answer': 'Paris'},
    {'question': 'What is the capital of France?', 'answer': 'Berlin'},
    {'question': 'What is 2+2?', 'answer': '4'},
    {'question': 'Who wrote Hamlet?', 'answer': 'Charles Dickens'},
]


def judge() -> None:
    correctness = ClassificationEvaluator(
        name='correctness',
        prompt_template=CORRECTNESS_TEMPLATE,
        llm=judge_llm(),
        choices={'correct': 1.0, 'incorrect': 0.0},
    )
    rows = pd.DataFrame(QA_ROWS)
    results = evaluate_dataframe(dataframe=rows, evaluators=[correctness], hide_tqdm_bar=True)

    if 'correctness_score' not in results.columns:
        # The judge failed on every row. The execution details say why (see Troubleshooting in the README).
        raise SystemExit(no_scores_message(results, 'correctness'))

    print(f'judge model: {MODEL}')
    for i, row in rows.iterrows():
        verdict = results.loc[i, 'correctness_score']  # a dict: name, score, label, explanation, metadata
        if not isinstance(verdict, dict):
            print(f'  {row["question"]:<34} {row["answer"]:<16} -> no verdict, see correctness_execution_details')
            continue
        print(f'  {row["question"]:<34} {row["answer"]:<16} -> {verdict["label"]:<9} score={verdict["score"]}')
        print(f'      {one_line(verdict["explanation"], 110)}')


# --- Step 3: judge the traced spans --------------------------------------------------------------------------------

HELPFULNESS_TEMPLATE = """Request payload: {question}
Response payload: {answer}
Is the response a helpful, on-topic reply to the request? Answer helpful or unhelpful."""


def fetch_llm_spans(client: Client, wait_seconds: int = 30) -> pd.DataFrame:
    """Spans arrive a moment after the script that made them exits, so poll briefly before giving up."""
    deadline = time.monotonic() + wait_seconds
    while True:
        spans = client.spans.get_spans_dataframe(project_identifier=PROJECT_NAME)
        if len(spans) and 'span_kind' in spans.columns:
            llm_spans = spans[spans['span_kind'] == 'LLM'].copy()
            if len(llm_spans):
                return llm_spans
        if time.monotonic() > deadline:
            raise SystemExit(f'No LLM spans in project "{PROJECT_NAME}". Run `python main.py trace` first.')
        time.sleep(2)


def judgeable_spans(spans: pd.DataFrame) -> pd.DataFrame:
    """Keep the LLM spans that have both an input and an output. A failed call (401, 404 model_not_found) leaves a
    span with no output: judging it would grade the text 'nan', so it is skipped and reported instead."""
    needed = ['attributes.input.value', 'attributes.output.value']
    missing = [column for column in needed if column not in spans.columns]
    if missing:
        raise SystemExit(f'The LLM spans have no {missing} column. Did the calls in `python main.py trace` fail?')
    usable = spans.dropna(subset=needed).copy()
    if skipped := len(spans) - len(usable):
        print(f'skipping {skipped} span(s) with no input or output (a failed call leaves none)')
    if not len(usable):
        raise SystemExit('None of the LLM spans has an output to judge. Run `python main.py trace` and check it.')
    return usable


def annotate() -> None:
    client = Client(base_url=PHOENIX_ENDPOINT)
    spans = judgeable_spans(fetch_llm_spans(client))
    # The evaluator fills {question} and {answer} from columns of the same names.
    spans['question'] = spans['attributes.input.value'].astype(str).str.slice(0, 600)
    spans['answer'] = spans['attributes.output.value'].astype(str).str.slice(0, 1500)

    helpfulness = ClassificationEvaluator(
        name='helpfulness',
        prompt_template=HELPFULNESS_TEMPLATE,
        llm=judge_llm(),
        choices={'helpful': 1.0, 'unhelpful': 0.0},
    )
    results = asyncio.run(
        async_evaluate_dataframe(dataframe=spans, evaluators=[helpfulness], concurrency=3, hide_tqdm_bar=True)
    )
    if 'helpfulness_score' not in results.columns:
        raise SystemExit(no_scores_message(results, 'helpfulness'))

    # Turns the score columns into the shape Phoenix expects, indexed by span id, then attaches them to the spans.
    annotations = to_annotation_dataframe(dataframe=results)
    client.spans.log_span_annotations_dataframe(dataframe=annotations)

    print(f'{len(annotations)} span annotations written to project "{PROJECT_NAME}"')
    for _, row in annotations.iterrows():
        span = str(row['context.span_id'])[:8]
        print(f'  span {span}  {row["annotation_name"]}  {row["label"]}  score={row["score"]}')


# --- Step 4: dataset and experiment --------------------------------------------------------------------------------

CAPITALS = [
    {'input': {'question': 'What is the capital of France?'}, 'output': {'expected_answer': 'Paris'}},
    {'input': {'question': 'What is the capital of Japan?'}, 'output': {'expected_answer': 'Tokyo'}},
    {'input': {'question': 'What is the capital of Brazil?'}, 'output': {'expected_answer': 'Brasilia'}},
]

CAPITALS_JUDGE_TEMPLATE = """Compare the provided answer to the reference answer.
Label true if it names the same city, in any wording. Label false otherwise.
Reference answer: {{reference}}
Provided answer: {{output}}"""


def experiment() -> None:
    phoenix = Client(base_url=PHOENIX_ENDPOINT)
    sambanova = OpenAI(base_url=SAMBANOVA_BASE_URL, api_key=sambanova_api_key())

    # A new dataset per run keeps repeat runs independent.
    stamp = time.strftime('%Y%m%d-%H%M%S')
    dataset = phoenix.datasets.create_dataset(name=f'capitals-qa-{stamp}', examples=CAPITALS)

    judge_model = create_classifier(
        name='correctness',
        llm=judge_llm(),
        prompt_template=CAPITALS_JUDGE_TEMPLATE,
        choices={'true': 1.0, 'false': 0.0},
    )
    # The template uses {{reference}} and {{output}}. Map them onto the dataset example and the task's return value.
    correctness = bind_evaluator(evaluator=judge_model, input_mapping={'reference': 'reference.expected_answer'})

    def task(input: dict[str, Any]) -> str:  # Phoenix passes the example's input here
        reply = sambanova.chat.completions.create(
            model=MODEL,
            temperature=1,
            max_tokens=2000,
            messages=[{'role': 'user', 'content': input['question'] + ' Answer with the city name only.'}],
        )
        content = reply.choices[0].message.content
        if content is None:
            # A reasoning model can spend all of max_tokens on reasoning. Raising makes Phoenix record a task error
            # instead of handing the judge the text 'None' to mark incorrect.
            raise ValueError('The model returned no text. Its reasoning may have used all of max_tokens.')
        return content

    ran = phoenix.experiments.run_experiment(
        dataset=dataset,
        task=task,
        evaluators=[correctness],
        experiment_name=f'{MODEL}-capitals-{stamp}',
    )

    questions = {example['id']: example['input']['question'] for example in dataset.examples}
    verdicts: dict[str, Any] = {
        run.experiment_run_id: run.result for run in ran['evaluation_runs'] if isinstance(run.result, dict)
    }
    scores = []
    failed = 0
    print(f'\nexperiment {ran["experiment_id"]} on dataset {dataset.name}')
    for task_run in ran['task_runs']:
        question = questions[task_run['dataset_example_id']]
        if task_run.get('error'):
            # Phoenix still sends a failed run to the judge. Show the task error, and keep the run out of the mean.
            failed += 1
            print(f'  {question:<34} task error: {one_line(str(task_run["error"]), 80)}')
            continue
        verdict = verdicts.get(task_run['id'], {})
        scores.append(verdict.get('score') or 0.0)
        print(f'  {question:<34} {task_run["output"]!s:<10} -> {verdict.get("label")}')
    if scores:
        print(f'mean correctness: {sum(scores) / len(scores):.2f} over {len(scores)} examples')
    else:
        print('no task run succeeded, so there is no mean correctness. See the experiment in Phoenix.')
    if failed:
        print(f'{failed} task run(s) failed and are not counted.')
    print(f'open {PHOENIX_ENDPOINT}/datasets to compare experiments')


# --- Entry point ---------------------------------------------------------------------------------------------------

STEPS: dict[str, Callable[[], None]] = {
    'trace': trace,
    'judge': judge,
    'annotate': annotate,
    'experiment': experiment,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('step', choices=[*STEPS, 'all'])
    args = parser.parse_args()
    for name in STEPS if args.step == 'all' else [args.step]:
        print(f'\n== {name} ==')
        STEPS[name]()


if __name__ == '__main__':
    main()
