import type { RunsApi } from "./runs";
import type { ClaimGraph, Problem, RejectedItem } from "./types";

// Same-origin requests: /api/* is rewritten to the backend by next.config.ts (ADR-10).
// shortcut: plain fetch with contract types; switch to the typed `api` client once schema.d.ts has these paths.
const BASE = "/api/v1";

// The file itself goes straight to the API when its public origin is known (ADR-11): hosting
// proxies cap the size of a request body. Without it, the upload takes the rewrite like the rest.
const UPLOAD_ORIGIN = (process.env.NEXT_PUBLIC_API_ORIGIN ?? "").replace(/\/$/, "");

/** The API's own address, past the rewrite: asking for it wakes an API that is asleep (see WakeServer). */
export const HEALTH_URL = `${UPLOAD_ORIGIN}${BASE}/health`;

// Browsers report no type for some files (a CSV on Windows, for one). The API needs one, and
// the same one for the slot and for the file.
const TYPES: Record<string, string> = {
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  pdf: "application/pdf",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  csv: "text/csv",
};
const typeOf = (file: File) =>
  file.type || TYPES[file.name.split(".").pop()?.toLowerCase() ?? ""] || "application/octet-stream";

export class ApiError extends Error {
  constructor(readonly problem: Problem) {
    super(problem.detail ?? problem.title);
  }
}

/** Whether the API's host refused the request because the API is asleep (see WakeServer). */
export const isAsleep = (error: unknown) => error instanceof ApiError && error.problem.code === "server_asleep";

// A proxy in front of a sleeping or failing API answers with a page, and a dropped connection with
// nothing at all. Neither carries words for the visitor, so these stand in. Status 0: no answer.
function unworded(status: number): Problem {
  // The API words its own limits. A bare 429 is its host, which refused to wake it for this request.
  if (status === 429)
    return { type: "about:blank", title: "The server is asleep. Try again once it is awake.", status, code: "server_asleep" };
  const title =
    status === 0
      ? "The server could not be reached. Check your connection and try again."
      : status >= 502 && status <= 504
        ? "The server is not answering right now. Try again in a moment."
        : `The server answered with an error (${status}). Try again in a moment.`;
  return { type: "about:blank", title, status };
}

/** The API's own problem (RFC 9457) with the status it came with, or `fallback` when the body is none. */
function problemOf(body: unknown, status: number, fallback: Problem): Problem {
  const p = body as Partial<Problem> | null;
  return typeof p?.detail === "string" || typeof p?.title === "string" ? ({ ...p, status } as Problem) : fallback;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    credentials: "include",
    ...init,
    headers: init?.body ? { "Content-Type": "application/json", ...init.headers } : init?.headers,
  }).catch(() => {
    throw new ApiError(unworded(0));
  });
  if (!res.ok) throw new ApiError(problemOf(await res.json().catch(() => null), res.status, unworded(res.status)));
  return (await res.json()) as T;
}

function put(url: string, file: File, type: string, onProgress?: (f: number) => void): Promise<void> {
  // XHR because fetch has no upload progress events.
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", type);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.onload = () => {
      if (xhr.status < 300) return resolve();
      // The API refuses a file body in its own words, as any other request (a size or an expired link).
      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        // Not JSON: a page from a proxy, or no body at all.
      }
      reject(new ApiError(problemOf(body, xhr.status, { type: "about:blank", title: "Upload failed", status: xhr.status })));
    };
    xhr.onerror = () => reject(new ApiError({ type: "about:blank", title: "Upload failed", status: 0 }));
    xhr.send(file);
  });
}

const run = (id: string, rest = "") => `/runs/${encodeURIComponent(id)}${rest}`;

let waking: Promise<boolean> | undefined;

export const httpRunsApi: RunsApi = {
  // Straight from the browser: the API's host limits wake-ups per caller, and the rewrite calls for
  // many sites from one address. One request at a time, as a second one would count against the first.
  wake: () =>
    (waking ??= fetch(HEALTH_URL)
      .then(
        (res) => res.ok,
        () => false,
      )
      .finally(() => {
        waking = undefined;
      })),
  listLabs: () => call("/labs"),
  listModels: () => call("/models"),
  async upload(file, onProgress) {
    const type = typeOf(file);
    const slot = await call<{ id: string; upload_url: string }>("/uploads", {
      method: "POST",
      body: JSON.stringify({ filename: file.name, content_type: type, size: file.size }),
    });
    await put(`${UPLOAD_ORIGIN}${slot.upload_url}`, file, type, onProgress);
    return slot.id;
  },
  createSubmission: ({ uploadIds, lab, consent, model }) =>
    call("/submissions", {
      method: "POST",
      body: JSON.stringify({ upload_ids: uploadIds, lab, privacy_consent: consent, model }),
    }),
  getRun: (id) => call(run(id)),
  getDocument: (id) => call(run(id, "/document")),
  // The API wraps the graph with its version and source, next to the items its validators rejected.
  getClaims: async (id) => {
    const out = await call<{ graph: ClaimGraph; rejected_items: RejectedItem[] }>(run(id, "/claims"));
    return { graph: out.graph, rejected: out.rejected_items };
  },
  saveClaims: async (id, graph) =>
    (await call<{ graph: ClaimGraph }>(run(id, "/claims"), { method: "PUT", body: JSON.stringify({ graph }) })).graph,
  confirm: (id) => call(run(id, "/confirm"), { method: "POST" }),
  getFlags: (id) => call(run(id, "/flags")),
  getMatches: (id) => call(run(id, "/matches")),
};
