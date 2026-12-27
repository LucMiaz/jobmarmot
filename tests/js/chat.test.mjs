/** Which pages get what the application has left for a chat. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { sameSite } from "../../extension/lib/chat.js";

test("only the site of the chat", () => {
  const yes = [
    ["https://chatgpt.com/", "https://chatgpt.com/c/123"],
    ["https://chat.mistral.ai/chat", "https://chat.mistral.ai/work"],
    ["https://www.example.org/", "https://chat.example.org/x"],
    ["http://localhost:3000/", "http://localhost:3000/c/1"],
    ["http://10.0.0.1/", "http://10.0.0.1/chat"],
  ];
  const no = [
    ["https://claude.ai/new", "https://mistral.ai/"],
    ["https://claude.ai/new", "https://claude.ai.example.org/"],
    ["http://10.0.0.1/", "http://7.7.0.1/"],
    ["https://claude.ai/new", undefined],
    ["https://claude.ai/new", "about:blank"],
    ["about:blank", "about:blank"],
  ];
  for (const [a, b] of yes) assert.ok(sameSite(a, b), `${a} ${b}`);
  for (const [a, b] of no) assert.ok(!sameSite(a, b), `${a} ${b}`);
});
