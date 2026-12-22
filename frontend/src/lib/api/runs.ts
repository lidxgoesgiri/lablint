import { httpRunsApi } from "./runs-http";
import { isSeeded, mockRunsApi } from "./runs-mock";
import type { ClaimGraph, Claims, CreatedSubmission, DocumentModel, Flag, Lab, Match, Model, Run } from "./types";

export type UploadProgress = (fraction: number) => void;

export interface RunsApi {
  /** Asks an API that is asleep to start. Resolves when it answers (true) or its host refuses (false). */
  wake(): Promise<boolean>;
  listLabs(): Promise<Lab[]>;
  /** Models to pick from, the recommended one first. Empty when the API offers no choice. */
  listModels(): Promise<Model[]>;
  /** Uploads one file through a tokenized slot (FR-UP-1, ADR-11) and returns its upload id. */
  upload(file: File, onProgress?: UploadProgress): Promise<string>;
  createSubmission(input: { uploadIds: string[]; lab: string; consent: boolean; model?: string }): Promise<CreatedSubmission>;
  getRun(id: string): Promise<Run>;
  getDocument(id: string): Promise<DocumentModel>;
  getClaims(id: string): Promise<Claims>;
  saveClaims(id: string, graph: ClaimGraph): Promise<ClaimGraph>;
  confirm(id: string): Promise<Run>;
  getFlags(id: string): Promise<Flag[]>;
  /** The results that came out as stated. Null for a run that was checked before the API kept them. */
  getMatches(id: string): Promise<Match[] | null>;
}

// The typed fake, built from engine fixtures, stands in while no API is configured: plain
// `pnpm dev`, unit tests and the offline e2e suite. See apiMock in config/env.ts for the rule.
export const USE_MOCK_API = process.env.NEXT_PUBLIC_API_MOCK !== "false";

// The run behind "See an example" and the reports of the demo batch are engine output that ships
// with the app, so they are read from the fixtures even when everything else goes to the API.
const source = (id: string) => (isSeeded(id) ? mockRunsApi : httpRunsApi);
const liveRunsApi: RunsApi = {
  ...httpRunsApi,
  getRun: (id) => source(id).getRun(id),
  getDocument: (id) => source(id).getDocument(id),
  getClaims: (id) => source(id).getClaims(id),
  getFlags: (id) => source(id).getFlags(id),
  getMatches: (id) => source(id).getMatches(id),
};

export const runsApi: RunsApi = USE_MOCK_API ? mockRunsApi : liveRunsApi;
