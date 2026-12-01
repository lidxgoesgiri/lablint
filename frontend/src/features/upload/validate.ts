// Client-side checks from FR-UP-1. The backend checks file contents again; this only saves a round trip.
export const MAX_FILE = 10 * 1024 * 1024;
export const MAX_TOTAL = 25 * 1024 * 1024;

const ext = (name: string) => name.slice(name.lastIndexOf(".") + 1).toLowerCase();

export function validateFiles(report: File | null, data: File[]): string[] {
  const problems: string[] = [];
  if (!report) problems.push("Choose a lab report (DOCX or PDF).");
  else if (!["docx", "pdf"].includes(ext(report.name))) problems.push(`${report.name}: the report must be a DOCX or PDF.`);
  for (const f of data) {
    if (!["xlsx", "csv"].includes(ext(f.name))) problems.push(`${f.name}: data files must be XLSX or CSV.`);
  }
  for (const f of [...(report ? [report] : []), ...data]) {
    if (f.size > MAX_FILE) problems.push(`${f.name} is larger than 10\u00a0MB.`);
  }
  const total = [...(report ? [report] : []), ...data].reduce((s, f) => s + f.size, 0);
  if (total > MAX_TOTAL) problems.push("All files together must stay under 25\u00a0MB.");
  return problems;
}
