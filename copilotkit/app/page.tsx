"use client";
import { useState } from "react";
import { z } from "zod";
import { CopilotSidebar, useAgentContext, useDefaultRenderTool, useFrontendTool } from "@copilotkit/react-core/v2";

export default function Page() {
  const [todos, setTodos] = useState<string[]>(["Write the SambaNova integration guide"]);

  // Read-only app context the model can use in its answers. Data that a tool
  // changes during the run (like the task list) is left out on purpose: the
  // context is refreshed after each tool call, and a reasoning model can read
  // the refreshed list as "this item was already there".
  useAgentContext({
    description: "The signed-in user and their workspace",
    value: { user: { name: "Priya", plan: "Pro" }, workspace: "Acme Corp", timezone: "America/Los_Angeles" },
  });

  // A frontend tool: the model calls it and the handler runs in the browser.
  useFrontendTool({
    name: "addTodo",
    description: "Add one item to the user's task list shown on the page",
    parameters: z.object({ title: z.string().describe("The text of the task") }),
    handler: async ({ title }) => {
      setTodos((t) => [...t, title]);
      return `Added "${title}" to the list.`;
    },
  });

  // Shows a small card in the chat for every tool call (otherwise CopilotKit
  // logs a "no renderer is registered" warning in development).
  useDefaultRenderTool();

  return (
    <main>
      <h1>Task list</h1>
      <ul>
        {todos.map((t, i) => (
          <li key={i}>{t}</li>
        ))}
      </ul>
      <CopilotSidebar agentId="default" defaultOpen />
    </main>
  );
}
