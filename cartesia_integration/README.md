# SambaNova + Cartesia: hear the answer while it is being written

A terminal chat where every answer is spoken. SambaNova streams the reply a few
tokens at a time, each piece goes straight into a [Cartesia](https://cartesia.ai)
websocket, and the speech plays as it arrives. You hear the start of the answer
before the model has finished writing the end of it.

No voice framework is involved: this is the handoff that frameworks such as
[Pipecat](../pipecat_integration/README.md) and [LiveKit](../livekit/README.md)
do for you, written out in one file so you can see it.

## Prerequisites

- Python 3.11 or later
- A SambaNova API key from [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=cartesia&utm_medium=external&utm_campaign=cloud_signup)
- A Cartesia API key from the [Cartesia playground](https://play.cartesia.ai/keys)
- Speakers or headphones
- On Debian or Ubuntu, PortAudio: `sudo apt install libportaudio2` (macOS and Windows need nothing extra)

## Setup

```bash
git clone https://github.com/sambanova/integrations.git
cd integrations/cartesia_integration
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and add your two keys. The other settings are optional:

| Variable | Default | |
| --- | --- | --- |
| `SAMBANOVA_API_KEY` | | required |
| `CARTESIA_API_KEY` | | required |
| `SAMBANOVA_MODEL` | `MiniMax-M3.1-Flash` | any [SambaCloud model](https://docs.sambanova.ai/cloud/docs/get-started/supported-models) |
| `CARTESIA_MODEL` | `sonic-3.6` | |
| `CARTESIA_VOICE_ID` | `6ccbfb76-1fc6-48f7-b71d-91ac6298247b` | any voice from the [Cartesia voice library](https://play.cartesia.ai/voices) |

## Run

```bash
python main.py
```

```text
Connected to Cartesia in 1760 ms. Model: MiniMax-M3.1-Flash.
Type a question and press Enter. Ctrl-C stops an answer, "exit" quits.

you > why is the sky blue?

  The sky looks blue because of Rayleigh scattering. Sunlight is made up of all colors, and when it hits the tiny gas molecules in the air, those molecules scatter short wavelengths much more strongly than long ones. Blue light has a short wavelength, so it gets bounced around in every direction across the sky — which is why you see blue no matter which way you look.

A couple of fun details: violet light scatters even more than blue, but the sun produces less of it and our eyes are more sensitive to blue, so blue wins. And at sunrise or sunset, sunlight travels through much more atmosphere, so nearly all the blue scatters away and you're left with the red and orange.

  first token   1925 ms   (SambaNova inference: 421 ms)
  first sound   2284 ms   (Cartesia)
  audio 41.3 s generated in 5.7 s  (7.3x realtime)
```

- **first token**: when the first word of the answer reached your machine. In brackets is SambaNova's own
  measurement, which has no network in it; the difference is the round trip, and it varies with your
  connection.
- **first sound**: when the first audio arrived. This is how long you wait before hearing anything.
- **realtime**: seconds of speech produced per second of waiting. Above 1x, speech never runs ahead of the text.

The Cartesia connection is opened once at startup and reused, which is what a real voice app does, so its
handshake is not counted in these numbers.

## How it works

```text
you type ─► SambaNova (stream=True) ── text ──► printed
                                     └─ text ──► Cartesia websocket context ── audio ──► speakers
```

The core of `main.py`, trimmed:

```python
stream = await llm.chat.completions.create(model=model, messages=history, stream=True)
async for chunk in stream:
    text = chunk.choices[0].delta.content if chunk.choices else None
    if text:
        await ctx.push(text)          # Cartesia starts speaking from the first words
await ctx.no_more_inputs()

async for event in ctx.receive():     # runs at the same time, in its own task
    if event.type == 'chunk':
        speaker.buffer.add(event.audio)
```

A few details worth knowing:

- **Reasoning models.** The default, `MiniMax-M3.1-Flash`, is a reasoning model, like `GLM-5.3` and
  `gpt-oss-120b`. It thinks first, and that time is silence. For these three model IDs the request sets
  `reasoning_effort='low'`, which SambaCloud accepts for each of them. It switches `GLM-5.3`'s reasoning off and
  shortens `MiniMax-M3.1-Flash`'s. Only the answer itself (`delta.content`) is ever spoken. On SambaCloud these models
  send their reasoning in a separate `reasoning` field of the stream, never inside `content`.
  `gemma-4-31B-it` does not reason, so it needs no setting.
- **English only.** The voice is asked for English (`language='en'` in `main.py`). An answer in another language
  is still read out, but with an English accent. Cartesia supports other languages: change `language` and pick a
  voice for it.
- **One context per answer.** Everything pushed into a Cartesia context is spoken as one utterance, so the
  voice stays natural across the pieces.
- **Stopping.** Ctrl-C stops the audio at once. If the answer was still being generated, the Cartesia context is
  cancelled too, so Cartesia stops generating, and the partial answer is left out of the conversation history.

## Troubleshooting

- **`PortAudio is not installed`**: on Debian or Ubuntu, `sudo apt install libportaudio2`.
- **`Could not open an audio output device`**: check that an output device is connected and selected.
  Over SSH or in a container there is usually none.
- **`SAMBANOVA_API_KEY is not set`**: create `.env` from `.env.example` in this folder and add the key.
- **`Cartesia: …`**: the message is Cartesia's. A wrong `CARTESIA_VOICE_ID` or a plan without access to
  `CARTESIA_MODEL` are the usual causes.
- **`You need to install cartesia[websockets]`**: install from `requirements.txt`, which includes that extra.
- **Silence before the first word**: the model is probably reasoning first. `main.py` already asks
  `MiniMax-M3.1-Flash`, `GLM-5.3` and `gpt-oss-120b` for `reasoning_effort='low'`. For a quicker start, switch to
  `GLM-5.3`, where that setting turns the reasoning off, or to `gemma-4-31B-it`, which does not reason. If you use
  another reasoning model, check in a raw stream that its thinking arrives outside `content`, then add its exact ID
  to `REASONING_MODELS` in `main.py`.
