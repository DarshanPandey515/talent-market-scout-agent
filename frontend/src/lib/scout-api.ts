import type { Run } from "./scout-types";
import { readSSE } from "./sse";
const base = import.meta.env.VITE_API_BASE_URL || "";
export async function getRun(id: string): Promise<Run> {
  const response = await fetch(`${base}/api/runs/${id}/`, {
    credentials: "include",
  });
  if (!response.ok) throw new Error("Could not restore this search.");
  return response.json();
}
export async function* sendRun(path: string, body: object) {
  const response = await fetch(`${base}${path}`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error =
      response.headers.get("content-type")?.includes("json") ||
      response.headers.get("content-type")?.includes("event-stream")
        ? await response.json().catch(() => ({}))
        : {};
    throw new Error(
      typeof error.error === "string"
        ? error.error
        : "The request could not be accepted.",
    );
  }
  if (
    !response.body ||
    !response.headers.get("content-type")?.includes("text/event-stream")
  ) {
    throw new Error("The server did not return an activity stream.");
  }
  yield* readSSE(response.body);
}
