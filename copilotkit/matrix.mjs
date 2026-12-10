// Runs each SambaCloud model through the running app's AG-UI endpoint and prints one
// row per model. The app talks to SambaCloud, so this script needs no API key and
// never sees one. Start the app first (`npm run dev`, or `npm run build && npm start`).
//
//   node matrix.mjs                      # all four models, http://localhost:3000
//   node matrix.mjs GLM-5.3              # one model
//   BASE_URL=http://localhost:3111 node matrix.mjs
import { randomUUID } from "node:crypto";
import { deflateSync, crc32 } from "node:zlib";

const BASE_URL = (process.env.BASE_URL || "http://localhost:3000").replace(/\/$/, "");
const MODELS = ["MiniMax-M3.1-Flash", "GLM-5.3", "gemma-4-31B-it", "gpt-oss-120b"];

const TOOL = {
  name: "addTodo",
  description: "Add one item to the user's task list shown on the page",
  parameters: { type: "object", properties: { title: { type: "string", description: "The text of the task" } }, required: ["title"] },
};
const CONTEXT = [
  { description: "The signed-in user and their workspace", value: JSON.stringify({ user: { name: "Priya", plan: "Pro" }, workspace: "Acme Corp" }) },
];

// A 64x64 solid red PNG, built here so the image check does not depend on a file.
function redPng(size = 64) {
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type), data]);
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([length, body, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr.set([8, 2, 0, 0, 0], 8); // 8-bit RGB
  const row = Buffer.concat([Buffer.from([0]), Buffer.from(Array(size).fill([255, 0, 0]).flat())]);
  const raw = Buffer.concat(Array(size).fill(row));
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

// One AG-UI run: POST the input, read the server-sent events, collect text, tool calls and errors.
async function run(agentId, messages, { tools = [], context = [] } = {}) {
  const body = { threadId: randomUUID(), runId: randomUUID(), state: {}, messages, tools, context, forwardedProps: {} };
  const out = { text: "", calls: [], error: null };
  try {
    const res = await fetch(`${BASE_URL}/api/copilotkit/agent/${encodeURIComponent(agentId)}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(240_000),
    });
    if (!res.ok) {
      out.error = `HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`;
      return out;
    }
    let buffer = "";
    for await (const part of res.body.pipeThrough(new TextDecoderStream())) {
      buffer += part;
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        const event = JSON.parse(line.slice(5));
        if (event.type === "TEXT_MESSAGE_CONTENT") out.text += event.delta;
        else if (event.type === "TOOL_CALL_START") out.calls.push({ id: event.toolCallId, name: event.toolCallName, args: "" });
        else if (event.type === "TOOL_CALL_ARGS") out.calls.at(-1).args += event.delta;
        else if (event.type === "RUN_ERROR") out.error = event.message || JSON.stringify(event);
      }
    }
  } catch (err) {
    out.error = `${err.name}: ${err.message}`;
  }
  return out;
}

const user = (content) => ({ id: randomUUID(), role: "user", content });
const oneLine = (s, n = 100) => s.replace(/\s+/g, " ").trim().slice(0, n);

async function probe(model) {
  const results = {};
  results.chat = await run(model, [user("What are your capabilities?")]);

  const ask = user('Add "Buy oat milk" to my list.');
  results.tool = await run(model, [ask], { tools: [TOOL] });
  const call = results.tool.calls.find((c) => c.name === "addTodo");
  if (call) {
    // Send the tool result back, as the browser does after the handler has run.
    results.followup = await run(
      model,
      [
        ask,
        { id: randomUUID(), role: "assistant", toolCalls: [{ id: call.id, type: "function", function: { name: "addTodo", arguments: call.args || "{}" } }] },
        { id: randomUUID(), role: "tool", toolCallId: call.id, content: 'Added "Buy oat milk" to the list.' },
      ],
      { tools: [TOOL] },
    );
  }

  results.context = await run(model, [user("Which plan and workspace am I on? Answer in one sentence.")], { context: CONTEXT });

  const image = { type: "image", source: { type: "data", value: redPng().toString("base64"), mimeType: "image/png" } };
  results.image = await run(model, [user([{ type: "text", text: "What color is this image? Answer with one word." }, image])]);
  return [model, results];
}

const models = process.argv.slice(2).length ? process.argv.slice(2) : MODELS;
const all = Object.fromEntries(await Promise.all(models.map(probe)));

const verdict = (r, ok) => (!r ? "skipped" : r.error ? "ERROR" : ok(r) ? "ok" : "unexpected");
const rows = Object.entries(all).map(([model, r]) => ({
  model,
  chat: verdict(r.chat, (x) => x.text.trim().length > 0),
  "tool call": verdict(r.tool, (x) => x.calls.some((c) => c.name === "addTodo" && /oat milk/i.test(c.args))),
  "tool result": verdict(r.followup, (x) => x.text.trim().length > 0),
  context: verdict(r.context, (x) => /pro/i.test(x.text) && /acme/i.test(x.text)),
  image: r.image.error ? (/text only|image/i.test(r.image.error) ? "rejected" : "ERROR") : /red/i.test(r.image.text) ? "ok (Red)" : "unexpected",
}));
const columns = Object.keys(rows[0]);
const widths = columns.map((c) => Math.max(c.length, ...rows.map((r) => r[c].length)));
const line = (cells) => cells.map((v, i) => v.padEnd(widths[i])).join("  ").trimEnd();
console.log(line(columns));
console.log(line(widths.map((w) => "-".repeat(w))));
for (const r of rows) console.log(line(columns.map((c) => r[c])));

for (const [model, r] of Object.entries(all)) {
  console.log(`\n${model}`);
  for (const [name, x] of Object.entries(r)) {
    const detail = x.error ? `error: ${oneLine(x.error, 160)}` : x.calls.length ? `tool ${x.calls[0].name}(${oneLine(x.calls[0].args, 60)})` : `text: ${oneLine(x.text)}`;
    console.log(`  ${name.padEnd(8)} ${detail}`);
  }
}

// Image support is a model property (text-only models reject image parts), so it is
// reported but does not fail the run. Everything else must work on every model.
const failed = rows.filter((r) => [r.chat, r["tool call"], r["tool result"], r.context].some((v) => v !== "ok"));
if (failed.length) {
  console.error(`\nFAILED: ${failed.map((r) => r.model).join(", ")}`);
  process.exit(1);
}
