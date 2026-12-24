// A stand-in for OpenRouter, so the live suite never calls a real model.
// It speaks just enough of the chat completions API for the backend's extraction step.
//
// For the synthetic pendulum showcase report it answers with that report's true claim graph, as
// the backend's own integration tests do, and it finds no wrong formula in it. For any other
// document it answers 400, which the backend turns into a failed extraction: the path where
// claims are entered by hand.
import { readFileSync } from "node:fs";
import { createServer } from "node:http";

const PORT = Number(process.argv[2] ?? 8099);
const DEMO = new URL("../../../../samples/synthetic/demo/", import.meta.url);

// The true graph of a sample in the shape the model must answer in: every field present.
function answerFor(name) {
  const { graph } = JSON.parse(readFileSync(new URL(name, DEMO), "utf8"));
  const blanks = {
    quantities: { unit: null, values: null, value: null, uncertainty: null },
    formulas: {},
    claims: { uncertainty: null, unit: null, x: null, y: null },
    statements: { reference: null },
  };
  const answer = Object.fromEntries(
    Object.entries(blanks).map(([key, blank]) => [key, graph[key].map((item) => ({ ...blank, ...item }))]),
  );
  // The generator computed these; the report itself does not state them.
  for (const quantity of answer.quantities) if (quantity.kind === "data_column") quantity.uncertainty = null;
  return answer;
}

const pendulum = JSON.stringify(answerFor("demo-bandul.json"));
const noWrongFormula = JSON.stringify({ review: [], mistakes: [] });

// Completions asked for so far: lets a test tell an extraction answered from the cache from a new one.
let calls = 0;

createServer((request, response) => {
  const send = (status, body) => {
    response.writeHead(status, { "Content-Type": "application/json" });
    response.end(JSON.stringify(body));
  };
  if (request.method === "GET") return send(200, { status: "ok", calls });
  calls += 1;
  let body = "";
  request.on("data", (chunk) => (body += chunk));
  request.on("end", () => {
    const { model = "fixture", messages = [], response_format } = JSON.parse(body || "{}");
    const document = messages.map((message) => message.content).join("\n");
    // A line only the pendulum showcase report has.
    if (!document.includes("String length")) return send(400, { error: { message: "no fixture answer for this document" } });
    const content = JSON.stringify(response_format ?? {}).includes('"mistakes"') ? noWrongFormula : pendulum;
    send(200, {
      id: "fixture",
      object: "chat.completion",
      created: 0,
      model,
      choices: [{ index: 0, message: { role: "assistant", content }, finish_reason: "stop" }],
      usage: { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0 },
    });
  });
}).listen(PORT, "127.0.0.1");
