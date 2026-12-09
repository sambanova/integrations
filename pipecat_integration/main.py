#
# Copyright (c) 2024–2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""A voice weather agent: SambaCloud for the LLM, Deepgram for speech, Pipecat to run the pipeline.

    python main.py

Open http://localhost:7860 in a browser, allow the microphone, and ask about the weather in any city.
"""

import os
import time
from typing import Any

from dotenv import load_dotenv
from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMRunFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.sambanova.llm import SambaNovaLLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams
from pipecat.workers.runner import WorkerRunner

load_dotenv(override=True)

MODEL = os.getenv('SAMBANOVA_MODEL') or 'MiniMax-M3.1-Flash'

# Models that reason before they answer and were checked to accept reasoning_effort on SambaCloud. On a call the time
# spent reasoning is silence, so these are asked to keep it short. Other models do not get the setting.
REASONING_MODELS = frozenset({'MiniMax-M3.1-Flash', 'GLM-5.3', 'gpt-oss-120b'})

# The two keys the example cannot run without. They are checked when the program starts, because run_bot only runs
# once a browser connects, and by then the server is already up and the failure is hard to see.
REQUIRED_ENV = ('SAMBANOVA_API_KEY', 'DEEPGRAM_API_KEY')

# "Let me check on that" is said once per question. A question that reaches the bot as two turns would otherwise make
# the bot say it twice in a row.
FILLER_COOLDOWN_S = 10.0

# Every word the model writes is spoken, so it is asked to write for the ear.
SYSTEM_PROMPT = (
    'You are a friendly voice assistant and an expert in meteorology. '
    'Introduce yourself in one sentence, then invite the user to ask about the weather in any city, '
    'in Celsius or Fahrenheit. When they ask, call the weather tool and answer in one or two short sentences. '
    'Your words are spoken aloud, so use no markdown, lists, emoji or special characters. '
    'After you answer, stop and wait for the next question.'
)

WEATHER_TOOL = FunctionSchema(
    name='get_current_weather',
    description='Get the current weather in a city',
    properties={
        'location': {'type': 'string', 'description': 'The city and country, for example Paris, France.'},
        'format': {
            'type': 'string',
            'enum': ['celsius', 'fahrenheit'],
            'description': "The temperature unit. Infer it from the user's location unless they say otherwise.",
        },
    },
    required=['location', 'format'],
)


def check_env() -> None:
    """Stop at startup, with a plain message, when a key is missing."""
    missing = [name for name in REQUIRED_ENV if not os.getenv(name, '').strip()]
    if missing:
        lines = [f'{name} is not set. Copy .env.example to .env and add your key.' for name in missing]
        raise SystemExit('\n'.join(lines))


def require_env(name: str) -> str:
    value = os.getenv(name, '').strip()
    if not value:
        raise RuntimeError(f'{name} is not set. Copy .env.example to .env and add your key.')
    return value


class Filler:
    """Says "Let me check on that" while a function call runs, at most once per FILLER_COOLDOWN_S."""

    def __init__(self, tts: Any) -> None:
        self._tts = tts
        self._last_spoken: float | None = None

    async def on_function_calls_started(self, service: Any, function_calls: Any) -> None:
        now = time.monotonic()
        if self._last_spoken is not None and now - self._last_spoken < FILLER_COOLDOWN_S:
            return
        self._last_spoken = now
        await self._tts.queue_frame(TTSSpeakFrame('Let me check on that.'))


async def get_current_weather(params: FunctionCallParams) -> None:
    """Stand-in for a real weather API: always returns the same conditions."""
    # A model may ignore the enum's casing and send "Fahrenheit".
    unit = str(params.arguments.get('format', 'celsius')).strip().lower()
    temperature = '68 degrees Fahrenheit' if unit == 'fahrenheit' else '20 degrees Celsius'
    await params.result_callback({'conditions': 'sunny', 'temperature': temperature})


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments) -> None:
    logger.info('Starting bot')

    # Speech to text. SambaCloud's public API has no speech model, so Deepgram does this part.
    stt = DeepgramSTTService(api_key=require_env('DEEPGRAM_API_KEY'))
    tts = DeepgramTTSService(
        api_key=require_env('DEEPGRAM_API_KEY'),
        settings=DeepgramTTSService.Settings(voice='aura-2-thalia-en'),
    )

    llm = SambaNovaLLMService(
        api_key=require_env('SAMBANOVA_API_KEY'),
        settings=SambaNovaLLMService.Settings(
            model=MODEL,
            temperature=0.7,
            max_tokens=1024,
            system_instruction=SYSTEM_PROMPT,
            extra={'reasoning_effort': 'low'} if MODEL in REASONING_MODELS else {},
        ),
    )
    llm.register_function('get_current_weather', get_current_weather)

    llm.add_event_handler('on_function_calls_started', Filler(tts).on_function_calls_started)

    context = LLMContext(tools=ToolsSchema(standard_tools=[WEATHER_TOOL]))
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    worker = PipelineWorker(pipeline, params=PipelineParams(enable_metrics=True, enable_usage_metrics=True))

    async def on_client_connected(transport: Any, client: Any) -> None:
        logger.info('Client connected')
        # Do not use the developer role here: gemma-4-31B-it rejects it with a 400.
        context.add_message({'role': 'user', 'content': 'Say hello and introduce yourself.'})
        await worker.queue_frames([LLMRunFrame()])

    transport.add_event_handler('on_client_connected', on_client_connected)

    async def on_client_disconnected(transport: Any, client: Any) -> None:
        logger.info('Client disconnected')
        await worker.cancel()

    transport.add_event_handler('on_client_disconnected', on_client_disconnected)

    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)
    await runner.run()


async def bot(runner_args: RunnerArguments) -> None:
    """Entry point the Pipecat runner calls for every connection."""
    transport_params = {
        'daily': lambda: DailyParams(audio_in_enabled=True, audio_out_enabled=True),
        'webrtc': lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    }
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)


if __name__ == '__main__':
    check_env()

    from pipecat.runner.run import main

    main()
