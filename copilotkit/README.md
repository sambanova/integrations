<a href="https://sambanova.ai/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/SambaNova-light-logo-1.png" height="60">
  <img alt="SambaNova logo" src="../images/SambaNova-dark-logo-1.png" height="60">
</picture>
</a>

# SambaNova + CopilotKit: an in-app copilot on SambaCloud

A small Next.js task-list app with a [CopilotKit](https://www.copilotkit.ai) chat sidebar whose model runs on
SambaCloud. The page gives the model two things: app context (`useAgentContext`) and a tool that changes the page
(`useFrontendTool`). The runtime route points CopilotKit's built-in agent at `https://api.sambanova.ai/v1`. A
second script, `matrix.mjs`, sends the same checks to four SambaCloud models through the runtime's AG-UI
endpoint, with no browser.

## Prerequisites

- Node.js 20.9 or later (the minimum for Next.js 16; this example was run on Node 24.21.0 with npm 11)
- A SambaNova API key from [SambaCloud](https://cloud.sambanova.ai/apis?utm_source=copilotkit&utm_medium=external&utm_campaign=cloud_signup)

CopilotKit needs no account or key of its own for this example.

## Setup

```bash
git clone https://github.com/sambanova/integrations.git
cd integrations/copilotkit
npm ci
cp .env.example .env
```

Open `.env` and add your SambaNova key. The model is optional:

| Variable | Default | |
| --- | --- | --- |
| `SAMBANOVA_API_KEY` | | required |
| `SAMBANOVA_MODEL` | `MiniMax-M3.1-Flash` | model behind the sidebar; any chat model on [SambaCloud](https://docs.sambanova.ai/cloud/docs/get-started/supported-models) |

The key is read by the Next.js server only. It is never sent to the browser, and `.env` is ignored by git.

`npm ci` installs the exact versions in `package-lock.json`: `@copilotkit/react-core` and `@copilotkit/runtime`
1.91.0, `@ai-sdk/openai` 3.0.147, `next` 16.5.1, `react` 19.3.1, `zod` 3.25.76. Do not add the `ai` package yourself:
the CopilotKit runtime installs the version it needs.

## Run

```bash
npm run build
npm start
```

Open http://localhost:3000. The sidebar opens by itself. Ask "What are your capabilities?", then "Add buy oat milk
to my list" and watch the list on the page grow, then "Which plan am I on?" for an answer taken from the app
context. `npm run dev` works the same way and also shows CopilotKit's development warnings.

To check SambaCloud without a browser, send one AG-UI run to the runtime with `curl`, then run the model matrix
from a second terminal. Neither command needs your key: it stays in the server.

```bash
curl -N -X POST http://localhost:3000/api/copilotkit/agent/default/run \
  -H "Content-Type: application/json" -H "Accept: text/event-stream" \
  -d '{"threadId":"t1","runId":"r1","state":{},"messages":[{"id":"m1","role":"user","content":"What are your capabilities?"}],"tools":[],"context":[],"forwardedProps":{}}'

npm run matrix
```

Output of one run from a clean `npm ci`, trimmed where a line is long. The `curl` output is cut at 170 characters
per event and the matrix prints only the first words of each answer, so your wording will differ:

```text
$ npm ci
added 1174 packages, and audited 1175 packages in 19s
(npm also lists audit findings for CopilotKit's transitive dependencies here)

$ npm run build

> copilotkit-sambanova@0.0.0 build
> next build

▲ Next.js 16.5.1 (Turbopack)
- Environments: .env
✓ Running next.config.mjs took 19ms

  Creating an optimized production build ...
✓ Compiled successfully in 7.4s
  Running TypeScript ...
  Finished TypeScript in 1292ms ...
  Collecting page data using 5 workers ...
  Generating static pages using 5 workers (0/3) ...
✓ Generating static pages using 5 workers (3/3) in 376ms
  Finalizing page optimization ...

Route (app)
┌ ○ /
├ ○ /_not-found
└ ƒ /api/copilotkit/[[...slug]]


○  (Static)   prerendered as static content
ƒ  (Dynamic)  server-rendered on demand

$ npm start

> copilotkit-sambanova@0.0.0 start
> next start

▲ Next.js 16.5.1
- Local:         http://localhost:3000
✓ Ready in 205ms
✓ Running next.config.mjs took 40ms

$ curl -N -X POST http://localhost:3000/api/copilotkit/agent/default/run ...
data: {"type":"RUN_STARTED","threadId":"t1","runId":"r1","protocolVersion":"1.0","input":{"threadId":"t1","runId":"r1","state":{},"messages":[{"id":"m1","role":"user","co
data: {"type":"TEXT_MESSAGE_START","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","role":"assistant"}
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":"I'm your assistant inside this task-list"}
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":" app. I can:\n\n- **Add tasks** — create new to-dos for you\n-"}
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":" **Read your workspace** — answer questions about your tasks, their statu
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":"Update tasks** — rename, edit descriptions, change status/priority, resch
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":" or remove tasks** — mark things done or delete them\n- **Manage lists/pr
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":"ize tasks into groups if the app supports them\n\nI work by reading and w
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":" directly. Just tell me what you need, e.g. \"add a task to file the taxe
data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1","delta":" by Friday\" or \"show me what's overdue.\""}
data: {"type":"TEXT_MESSAGE_END","messageId":"b831f326-6a57-4d31-a8cb-2b36ce0676a1"}
data: {"type":"RUN_FINISHED","metadata":{"finishReason":"stop"},"threadId":"t1","runId":"r1","usage":[{"provider":"openai.chat","model":"MiniMax-M3.1-Flash","inputTokens"

$ npm run matrix

model               chat  tool call  tool result  context  image
------------------  ----  ---------  -----------  -------  --------
MiniMax-M3.1-Flash  ok    ok         ok           ok       ok (Red)
GLM-5.3             ok    ok         ok           ok       rejected
gemma-4-31B-it      ok    ok         ok           ok       ok (Red)
gpt-oss-120b        ok    ok         ok           ok       rejected

MiniMax-M3.1-Flash
  chat     text: I'm an assistant embedded in your task-list app. Here's what I can do: - **Manage your task list** —
  tool     tool addTodo({"title": "Buy oat milk"})
  followup text: Added "Buy oat milk" to your list. 🛒
  context  text: You're on the Pro plan in the Acme Corp workspace.
  image    text: Red

GLM-5.3
  chat     text: I'm an assistant embedded in your task-list app. Here's what I can do: - **Add tasks** — just tell m
  tool     tool addTodo({"title":"Buy oat milk"})
  followup text: Added "Buy oat milk" to your list. 🥛
  context  text: You're on the Pro plan in the Acme Corp workspace.
  image    error: Encountered issue at messages index 1, specifically at content index 1. The value of key 'type' is not part of the allowed values for text only models. This val

gemma-4-31B-it
  chat     text: I can help you manage your task list by adding new tasks and answering questions about your current 
  tool     tool addTodo({"title":"Buy oat milk"})
  followup text: Added "Buy oat milk" to your list.
  context  text: You are on the Pro plan in the Acme Corp workspace.
  image    text: Red

gpt-oss-120b
  chat     text: I can add tasks to your to‑do list, answer questions about you and your workspace, and keep our conv
  tool     tool addTodo({"title": "Buy oat milk"})
  followup text: Added "Buy oat milk" to your list.
  context  text: You’re on the **Pro** plan in the **Acme Corp** workspace.
  image    error: Encountered issue at messages index 1, specifically at content index 1. The value of key 'type' is not part of the allowed values for text only models. This val
```

How to read the matrix: for every model it runs a plain question, a frontend tool call (`addTodo`) and the
follow-up request that carries the tool result back, a question answered from the app context, and an image
question. The first four columns must be `ok` on every model, or the script exits with status 1. Image input is a
property of the model, so it is reported and does not fail the run: `GLM-5.3` and `gpt-oss-120b` are text-only
and SambaCloud rejects the image, while `MiniMax-M3.1-Flash` and `gemma-4-31B-it` read it. The script uses
`http://localhost:3000`; point it somewhere else with `BASE_URL=http://localhost:3111 npm run matrix`, and pass
model names to run a subset: `node matrix.mjs GLM-5.3`.

Timing varies a lot with load. While this example was written, one `curl` run took about a minute and the full
matrix took between about 1 and 3.5 minutes. `MiniMax-M3.1-Flash` is a reasoning model, so it thinks before it
answers.

## How it works

```text
browser                              Next.js server                              SambaCloud
CopilotSidebar  -- AG-UI (SSE) -->   /api/copilotkit  -- chat completions -->    api.sambanova.ai/v1
 useAgentContext   messages, tools,   CopilotRuntime     (stream: true, tools)
 useFrontendTool   context            BuiltInAgent
  (handler runs  <-- tool call ----                   <-- tokens, tool calls --
   in the browser)
```

The runtime route (`app/api/copilotkit/[[...slug]]/route.ts`), trimmed:

```ts
const sambanova = createOpenAI({ apiKey, baseURL: "https://api.sambanova.ai/v1" });

const agent = new BuiltInAgent({
  model: sambanova.chat("MiniMax-M3.1-Flash"),   // .chat() = the Chat Completions API
  prompt: SYSTEM_PROMPT,
  maxSteps: 5,
  maxOutputTokens: 4000,
});

const runtime = new CopilotRuntime({ agents: { default: agent } });
const handler = createCopilotRuntimeHandler({ runtime, basePath: "/api/copilotkit" });
```

The page (`app/page.tsx`), trimmed:

```tsx
useAgentContext({ description: "The signed-in user and their workspace", value: { user: { name: "Priya", plan: "Pro" } } });

useFrontendTool({
  name: "addTodo",
  description: "Add one item to the user's task list shown on the page",
  parameters: z.object({ title: z.string() }),
  handler: async ({ title }) => { setTodos((t) => [...t, title]); return `Added "${title}" to the list.`; },
});
```

A few details worth knowing:

- **The route is built on the first request.** `next build` therefore works without a key, and a missing
  `SAMBANOVA_API_KEY` returns a JSON error (HTTP 500) instead of letting the AI SDK fall back to `OPENAI_API_KEY`.
- **Every model has its own agent.** The route registers `default` (the model in `SAMBANOVA_MODEL`) plus one agent
  per model in the matrix, named after the model, so `matrix.mjs` can call `/api/copilotkit/agent/<model>/run`.
- **Keep tool-changed data out of `useAgentContext`.** CopilotKit re-sends the context after a tool runs. When the
  context included the task list, the model read the refreshed list as "that item was already there". The context
  in this example holds stable facts only (user, plan, workspace).
- **`maxOutputTokens: 4000`.** Reasoning tokens count against the limit, and `MiniMax-M3.1-Flash` returned an empty
  answer with no error at 150.
- **`useDefaultRenderTool()`** draws a small card for every tool call, which also silences a development warning.
- **Not covered here.** Server tools, generative UI, human in the loop and shared agent state are CopilotKit
  features this example does not exercise.

## Troubleshooting

- **`SAMBANOVA_API_KEY is not set`** (a JSON error with HTTP 500): create `.env` from `.env.example` in this folder
  and restart the server. Next.js reads `.env` at start.
- **`Incorrect API key provided: ...` and the key in `.env` is right**: Next.js does not override a variable that is
  already set in your shell, so an old `SAMBANOVA_API_KEY` exported in your terminal wins over `.env`. Run
  `unset SAMBANOVA_API_KEY` (or `env -u SAMBANOVA_API_KEY npm start`) and start again. A masked key in the message
  (`*****`) means SambaCloud answered, so the base URL is right and the key is not accepted.
- **`Incorrect API key provided: sk-... You can find your API key at https://platform.openai.com`**: the request went
  to OpenAI, because no base URL was set. This example sets `baseURL` in the route. If you change it, keep
  `https://api.sambanova.ai/v1`. To tell which host answered without risking your real key, test with a
  placeholder such as `sk-dummy-0000`.
- **``The model `...` does not exist or you do not have access to it.``**: the model id in `SAMBANOVA_MODEL` is
  misspelled or not available to your key. Ids are case sensitive. Pick one from the
  [SambaCloud models](https://docs.sambanova.ai/cloud/docs/get-started/supported-models).
- **The answer is empty and there is no error**: reasoning models spend the output limit on reasoning first. Raise
  `maxOutputTokens` in the route.
- **`Encountered issue at messages index 1 ... not part of the allowed values for text only models`**: an image went
  to a text-only model. Use `MiniMax-M3.1-Flash` or `gemma-4-31B-it` for images.
- **`Failed to parse tool call from MiniMax M3 output`**: an intermittent error in the model's tool-call output. It
  showed once in about 20 runs and did not reproduce in 16 more. Send the message again.
- **The assistant says the item you just added was already on the list**: see "Keep tool-changed data out of
  `useAgentContext`" above.
- **`[CopilotKit] The agent called the tool "addTodo", and no renderer is registered for it`**: a development
  warning only. The page already calls `useDefaultRenderTool()`; register `useRenderTool` for a custom card.
- **`Unsupported model GLM-5.3 on Response API`**: you are using CopilotKit's deprecated `OpenAIAdapter`, which
  calls `/v1/responses`. Use the built-in agent with `.chat(...)` as this example does.
- **`[CopilotKit] Listing and clearing threads need a caller identity`**: printed once in the server log. Chat, tools
  and context are unaffected. Pass `identifyUser` to `CopilotRuntime` if you use the thread endpoints.
- **`npm run matrix` reports `fetch failed`**: the app is not running on `BASE_URL`. Start it first.
