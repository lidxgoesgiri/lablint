// Client-side checks from FR-UP-1. The backend checks file contents again; this only saves a round trip.
export const MAX_FILE = 10 * 1024 * 1024;
export const MAX_TOTAL = 25 * 1024 * 1024;
// A submission is one report plus at most this many data files (backend routes/submissions.py).
export const MAX_DATA_FILES = 5;

const ext = (name: string) => name.slice(name.lastIndexOf(".") + 1).toLowerCase();

export function validateFiles(report: File | null, data: File[]): string[] {
  const problems: string[] = [];
  if (!report) problems.push("Choose a lab report (DOCX or PDF).");
  else if (!["docx", "pdf"].includes(ext(report.name))) problems.push(`${report.name}: the report must be a DOCX or PDF.`);
  for (const f of data) {
    if (!["xlsx", "csv"].includes(ext(f.name))) problems.push(`${f.name}: data files must be XLSX or CSV.`);
  }
  if (data.length > MAX_DATA_FILES) problems.push(`Upload at most ${MAX_DATA_FILES} data files.`);
  for (const f of [...(report ? [report] : []), ...data]) {
    // The API refuses an empty file, and then with no word on which one.
    if (f.size === 0) problems.push(`${f.name} is empty.`);
    else if (f.size > MAX_FILE) problems.push(`${f.name} is larger than 10\u00a0MB.`);
  }
  const total = [...(report ? [report] : []), ...data].reduce((s, f) => s + f.size, 0);
  if (total > MAX_TOTAL) problems.push("All files together must stay under 25\u00a0MB.");
  return problems;
}
