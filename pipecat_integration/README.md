<a href="https://sambanova.ai/">
<picture>
 <source media="(prefers-color-scheme: dark)" srcset="../images/SambaNova-light-logo-1.png" height="60">
  <img alt="SambaNova logo" src="../images/SambaNova-dark-logo-1.png" height="60">
</picture>
</a>

Pipecat SambaNova
=====================

Welcome to the the Pipecat @SambaNova integration!

Table of Contents:

- [1. Overview](#overview)
- [2. Setup](#setup)
- [3. Installation](#installation)
- [4. Run it](#run-it)
- [5. Troubleshooting](#troubleshooting)
- [6. References](#references)

## 1. Overview

[Pipecat](https://www.pipecat.ai/) is a framework for building voice-enabled, real-time, multimodal AI applications.

Pipecat is an open source Python framework that handles the complex orchestration of AI services, network transport, audio processing, and multimodal interactions. “Multimodal” means you can use any combination of audio, video, images, and/or text in your interactions. And “real-time” means that things are happening quickly enough that it feels conversational - a “back-and-forth” with a bot, not submitting a query and waiting for results.

The flow of interactions in a Pipecat application is typically straightforward:

- The bot says something.
- The user says something.
- The bot says something.
- The user says something.

This continues until the conversation naturally ends. While this flow seems simple, making it feel natural requires sophisticated real-time processing.

For more details, please refer to the following resources:
- [Pipecat Overview](https://docs.pipecat.ai/getting-started/overview).
- [Pipecat Core Concepts](https://docs.pipecat.ai/getting-started/core-concepts).
- [Pipecat Quickstart](https://docs.pipecat.ai/getting-started/quickstart).

## 2. Setup

1. LLM service.
    Add your `SAMBANOVA_API_KEY` to the `.env` file. The example uses `MiniMax-M3.1-Flash` by default.
    Set `SAMBANOVA_MODEL` to try another model, for example `GLM-5.3`, `gemma-4-31B-it` or `gpt-oss-120b`.

    > [!TIP]
    > Get your SambaNova API key [here](https://cloud.sambanova.ai/apis?utm_source=pipecat&utm_medium=external&utm_campaign=cloud_signup).

2. Speech services.
    SambaCloud's public API has no speech-to-text model, so this example uses [Deepgram](https://deepgram.com/)
    for both speech-to-text and text-to-speech. Add your `DEEPGRAM_API_KEY` to the `.env` file.

    Copy `.env.example` to `.env` and fill in both keys.

3. Transport.
    Transports are the means by which Pipecat clients communicate with their bot services.
    They handle both message exchange between client and server and real-time media transport.
    The Pipecat runner picks the transport for each connection. `bot()` in `main.py` defines the settings for `webrtc`
    (`SmallWebRTCTransport`, for local development and testing) and `daily` (`DailyTransport`, for production with
    global, low-latency infrastructure through [Daily.co](https://www.daily.co/)).

## 3. Installation

Ensure you have Python 3.11 or 3.12 installed. The example was tested with Pipecat 1.17.0 on Python 3.12.
All the packages are listed in the `requirements.txt` file in this directory.

```bash
cd integrations/pipecat_integration
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## 4. Run it

```bash
python main.py
```

The first start takes up to a minute while Pipecat loads its models. When the server is up, open
http://localhost:7860 in your browser, click connect, and allow the microphone.

The bot greets you and invites you to ask about the weather in any city, in Celsius or Fahrenheit.
Ask something like "What is the weather in Tokyo in Celsius?". The bot says "Let me check on that" (once per question),
calls the `get_current_weather` function, and answers out loud. The function is a stand-in that always
returns sunny weather at 20 degrees Celsius (68 degrees Fahrenheit), so replace it with a real weather API.

`MiniMax-M3.1-Flash`, `GLM-5.3` and `gpt-oss-120b` reason before they answer, and on a call that time is silence.
For these three models `main.py` passes `reasoning_effort: low` to SambaCloud to keep the pause before the first word
short. Other models, such as `gemma-4-31B-it`, do not get the setting. To use another reasoning model, add its exact ID
to `REASONING_MODELS` in `main.py`.

## 5. Troubleshooting

- `ModuleNotFoundError: No module named 'pipecat.examples'` or `... 'sambanova.stt'`: you are running code written
  for an older Pipecat. Use the `main.py` in this directory with `pipecat-ai==1.17.0`.
- `DEEPGRAM_API_KEY is not set` or `SAMBANOVA_API_KEY is not set`: copy `.env.example` to `.env` and add the keys.
  `python main.py` checks both when it starts and names each one that is missing, so you see this before you open the
  browser.
- A 400 error that mentions the `developer` role: `gemma-4-31B-it` rejects that role. Keep the kick-off message in
  `main.py` as a `user` message.
- A 404 `model_not_found`: model IDs are case-sensitive. Use the exact ID from the
  [SambaCloud models](https://docs.sambanova.ai/docs/en/models/sambacloud-models) page.

## 6. References
For more details, please refer to the [Pipecat docs](https://docs.pipecat.ai/), the
[SambaNova @Pipecat LLM docs](https://docs.pipecat.ai/server/services/llm/sambanova) and the
[SambaNova integration guide for Pipecat](https://docs.sambanova.ai/docs/en/integrations/pipecat).
