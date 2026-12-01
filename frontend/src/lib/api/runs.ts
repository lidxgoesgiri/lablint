import { httpRunsApi } from "./runs-http";
import { mockRunsApi } from "./runs-mock";
import type { ClaimGraph, CreatedSubmission, DocumentModel, Flag, Lab, Run } from "./types";

export type UploadProgress = (fraction: number) => void;

export interface RunsApi {
  listLabs(): Promise<Lab[]>;
  /** Uploads one file through a tokenized slot (FR-UP-1, ADR-11) and returns its upload id. */
  upload(file: File, onProgress?: UploadProgress): Promise<string>;
  createSubmission(input: { uploadIds: string[]; lab: string; consent: boolean }): Promise<CreatedSubmission>;
  getRun(id: string): Promise<Run>;
  getDocument(id: string): Promise<DocumentModel>;
  getClaims(id: string): Promise<ClaimGraph>;
  saveClaims(id: string, graph: ClaimGraph): Promise<ClaimGraph>;
  confirm(id: string): Promise<Run>;
  getFlags(id: string): Promise<Flag[]>;
}

// Until feat/runs-api lands the app runs on a typed fake built from engine fixtures.
// Switch to the real backend by setting NEXT_PUBLIC_API_MOCK=false (or changing this line).
export const USE_MOCK_API = process.env.NEXT_PUBLIC_API_MOCK !== "false";

export const runsApi: RunsApi = USE_MOCK_API ? mockRunsApi : httpRunsApi;
