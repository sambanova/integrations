import { BuiltInAgent, CopilotRuntime, createCopilotRuntimeHandler } from "@copilotkit/runtime/v2";
import { createOpenAI } from "@ai-sdk/openai";

const DEFAULT_MODEL = process.env.SAMBANOVA_MODEL || "MiniMax-M3.1-Flash";

// The four public SambaCloud models that `npm run matrix` exercises. Each one is
// also registered as an agent under its own id, next to the "default" agent that
// the page talks to.
const MATRIX_MODELS = ["MiniMax-M3.1-Flash", "GLM-5.3", "gemma-4-31B-it", "gpt-oss-120b"];

const SYSTEM_PROMPT =
  "You are an assistant embedded in a task-list app. When the user asks you to add a task, " +
  "call the addTodo tool. Use the app context you are given to answer questions about the user and their workspace. " +
  "Keep answers short.";

function buildHandler(apiKey: string) {
  // Point the OpenAI provider at SambaCloud. The key is read from the server
  // environment only and is never sent to the browser.
  const sambanova = createOpenAI({ apiKey, baseURL: "https://api.sambanova.ai/v1" });

  const agentFor = (modelId: string) =>
    new BuiltInAgent({
      // .chat() uses the Chat Completions API, which is what SambaCloud serves.
      model: sambanova.chat(modelId),
      prompt: SYSTEM_PROMPT,
      maxSteps: 5,
      // Leave room for reasoning: a small limit can leave a reasoning model with an empty answer.
      maxOutputTokens: 4000,
    });

  const agents: Record<string, BuiltInAgent> = { default: agentFor(DEFAULT_MODEL) };
  for (const id of new Set([...MATRIX_MODELS, DEFAULT_MODEL])) agents[id] = agentFor(id);

  return createCopilotRuntimeHandler({ runtime: new CopilotRuntime({ agents }), basePath: "/api/copilotkit" });
}

// Built on the first request rather than at import time, so `next build` works
// without a key. An unset key is reported here instead of falling back to
// OPENAI_API_KEY, which the AI SDK would otherwise pick up.
let handler: ((request: Request) => Promise<Response>) | undefined;

async function route(request: Request): Promise<Response> {
  const apiKey = process.env.SAMBANOVA_API_KEY;
  if (!apiKey) {
    return Response.json({ error: "SAMBANOVA_API_KEY is not set. Copy .env.example to .env and add your key." }, { status: 500 });
  }
  handler ??= buildHandler(apiKey);
  return handler(request);
}

export const GET = route;
export const POST = route;
export const PATCH = route;
export const DELETE = route;
