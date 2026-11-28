import createClient from "openapi-fetch";
import type { paths } from "./schema";

// Same-origin requests: /api/* is rewritten to the backend by next.config.ts (ADR-10).
export const api = createClient<paths>({ baseUrl: "", credentials: "include" });
