import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import ts from "typescript";
const source = readFileSync(new URL("./sse.ts", import.meta.url), "utf8");
const code = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText;
const { readSSE } = await import(
  `data:text/javascript;base64,${Buffer.from(code).toString("base64")}`
);

function stream(chunks) {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

test("reads split Unicode and CRLF events, and ignores heartbeat comments", async () => {
  const bytes = new TextEncoder().encode(
    ': heartbeat\r\n\r\nevent: activity\r\ndata: {"message":"Analysing München"}\r\n\r\nevent: result\ndata: {"status":"COMPLETED"}\n\n',
  );
  const result = [];
  for await (const item of readSSE(
    stream(Array.from(bytes, (byte) => new Uint8Array([byte]))),
  ))
    result.push(item);
  assert.deepEqual(result, [
    { event: "activity", data: { message: "Analysing München" } },
    { event: "result", data: { status: "COMPLETED" } },
  ]);
});

test("reads multiline data and terminal errors", async () => {
  const bytes = new TextEncoder().encode(
    'event: error\ndata: {\ndata: "status": "FAILED"\ndata: }\n\n',
  );
  const result = [];
  for await (const item of readSSE(stream([bytes]))) result.push(item);
  assert.equal(result[0].event, "error");
  assert.equal(result[0].data.status, "FAILED");
});

test("rejects truncated or invalid events", async () => {
  for (const text of [
    'event: result\ndata: {"status":"COMPLETED"}',
    "data: broken\n\n",
  ]) {
    await assert.rejects(async () => {
      for await (const item of readSSE(
        stream([new TextEncoder().encode(text)]),
      ))
        void item;
    });
  }
});
