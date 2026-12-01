"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { FileText, ShieldAlert, Table2, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { runsApi } from "@/lib/api/runs";
import { cn } from "@/lib/utils";
import { validateFiles } from "./validate";

/**
 * Upload without login (ADR-14): one report plus optional data files, a lab profile,
 * and the privacy consent that must be ticked before anything is sent (FR-UP-6).
 */
export function UploadForm() {
  const router = useRouter();
  const labs = useQuery({ queryKey: ["labs"], queryFn: () => runsApi.listLabs() });
  const [report, setReport] = useState<File | null>(null);
  const [data, setData] = useState<File[]>([]);
  const [lab, setLab] = useState<string>("");
  const [consent, setConsent] = useState(false);
  const [progress, setProgress] = useState(0);
  const [touched, setTouched] = useState(false);
  const ids = { report: useId(), data: useId(), consent: useId(), errors: useId() };

  const problems = validateFiles(report, data);
  if (!lab) problems.push("Choose the lab this report is for.");
  if (!consent) problems.push("Tick the privacy box to continue.");

  const submit = useMutation({
    mutationFn: async () => {
      const files = [report as File, ...data];
      const total = files.reduce((s, f) => s + f.size, 0) || 1;
      let done = 0;
      const uploadIds: string[] = [];
      for (const file of files) {
        uploadIds.push(await runsApi.upload(file, (f) => setProgress((done + f * file.size) / total)));
        done += file.size;
      }
      return runsApi.createSubmission({ uploadIds, lab, consent });
    },
    onSuccess: (s) => router.push(`/runs/${s.run_id}`),
  });

  return (
    <form
      noValidate
      aria-describedby={touched && problems.length ? ids.errors : undefined}
      onSubmit={(e) => {
        e.preventDefault();
        setTouched(true);
        if (problems.length === 0) submit.mutate();
      }}
      className="space-y-6"
    >
      <fieldset className="space-y-3 rounded-xl border border-border bg-card p-5">
        <legend className="px-1 text-sm font-medium">1. Files</legend>
        <FilePicker
          id={ids.report}
          label="Lab report"
          hint="DOCX or PDF with a text layer, up to 10 MB"
          accept=".docx,.pdf"
          icon={<FileText aria-hidden className="size-4" />}
          files={report ? [report] : []}
          onChange={(files) => setReport(files[0] ?? null)}
        />
        <FilePicker
          id={ids.data}
          label="Raw data (optional)"
          hint="XLSX or CSV. Skip it if the data table is already in the report."
          accept=".xlsx,.csv"
          multiple
          icon={<Table2 aria-hidden className="size-4" />}
          files={data}
          onChange={(files) => setData((prev) => [...prev, ...files])}
          onRemove={(i) => setData((prev) => prev.filter((_, j) => j !== i))}
        />
      </fieldset>

      <fieldset className="space-y-3 rounded-xl border border-border bg-card p-5">
        <legend className="px-1 text-sm font-medium">2. Lab</legend>
        <p className="text-xs text-muted-foreground">The lab profile sets things like instrument resolution.</p>
        <div role="radiogroup" aria-label="Lab" className="grid gap-2 sm:grid-cols-2">
          {labs.isPending && <div className="skeleton h-12 rounded-lg" />}
          {labs.data?.map((l) => (
            <label
              key={l.id}
              className={cn(
                "flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-3 text-sm transition-colors duration-(--dur-instant) has-focus-visible:ring-2 has-focus-visible:ring-ring",
                lab === l.id ? "border-ring/60 bg-accent" : "border-border hover:bg-accent/60",
              )}
            >
              <input type="radio" name="lab" value={l.id} checked={lab === l.id} onChange={() => setLab(l.id)} className="accent-(--primary)" />
              {l.title}
            </label>
          ))}
          {labs.isError && <p className="text-sm text-sev-error">Labs could not be loaded.</p>}
        </div>
      </fieldset>

      <fieldset className="space-y-3 rounded-xl border border-sev-warning/40 bg-sev-warning/5 p-5">
        <legend className="flex items-center gap-2 px-1 text-sm font-medium">
          <ShieldAlert aria-hidden className="size-4 text-sev-warning" /> 3. Privacy
        </legend>
        <p className="text-sm">
          This demo reads reports with a free AI model through OpenRouter. Free model providers may store what they
          receive or use it for training. <strong>Do not upload anything with personal data</strong> such as names,
          student IDs or signatures. Use a copy without them, or a synthetic report.
        </p>
        <p className="text-xs text-muted-foreground">
          Uploaded files are deleted within 24 hours. Anyone with the link to a run can open it.
        </p>
        <label htmlFor={ids.consent} className="flex items-start gap-3 text-sm">
          <input
            id={ids.consent}
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-0.5 size-4 accent-(--primary)"
          />
          I understand, and my upload contains no personal data.
        </label>
      </fieldset>

      {touched && problems.length > 0 && (
        <ul id={ids.errors} role="alert" className="space-y-1 text-sm text-sev-error">
          {problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
      {submit.isError && (
        <p role="alert" className="text-sm text-sev-error">
          {submit.error.message}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-4">
        <Button type="submit" size="lg" disabled={!consent || submit.isPending || submit.isSuccess}>
          {submit.isPending ? "Uploading…" : "Check my report"}
        </Button>
        {(submit.isPending || submit.isSuccess) && (
          <div className="flex min-w-48 flex-1 items-center gap-3">
            <progress value={progress} max={1} aria-label="Upload progress" className="h-1.5 w-full overflow-hidden rounded-full [&::-webkit-progress-bar]:bg-muted [&::-webkit-progress-value]:bg-primary [&::-moz-progress-bar]:bg-primary" />
            <span className="tabular text-xs text-muted-foreground">{Math.round(progress * 100)}%</span>
          </div>
        )}
      </div>
    </form>
  );
}

function FilePicker({
  id,
  label,
  hint,
  accept,
  multiple,
  icon,
  files,
  onChange,
  onRemove,
}: {
  id: string;
  label: string;
  hint: string;
  accept: string;
  multiple?: boolean;
  icon: React.ReactNode;
  files: File[];
  onChange: (files: File[]) => void;
  onRemove?: (index: number) => void;
}) {
  return (
    <div>
      <label htmlFor={id} className="flex items-center gap-2 text-sm">
        {icon}
        {label}
      </label>
      <p id={`${id}-hint`} className="mb-2 text-xs text-muted-foreground">
        {hint}
      </p>
      <input
        id={id}
        type="file"
        accept={accept}
        multiple={multiple}
        aria-describedby={`${id}-hint`}
        onChange={(e) => {
          onChange([...(e.target.files ?? [])]);
          if (multiple) e.target.value = "";
        }}
        className="block w-full text-sm text-muted-foreground file:mr-3 file:rounded-md file:border file:border-border file:bg-accent file:px-3 file:py-1.5 file:text-foreground"
      />
      {files.length > 0 && (
        <ul className="mt-2 space-y-1">
          {files.map((f, i) => (
            <li key={`${f.name}-${i}`} className="flex items-center justify-between gap-2 rounded-md bg-background/60 px-2 py-1 text-xs">
              <span className="truncate">{f.name}</span>
              <span className="flex items-center gap-2">
                <span className="tabular text-muted-foreground">{(f.size / 1024 / 1024).toFixed(2)} MB</span>
                {onRemove && (
                  <button type="button" aria-label={`Remove ${f.name}`} onClick={() => onRemove(i)} className="rounded p-0.5 hover:bg-accent">
                    <X aria-hidden className="size-3.5" />
                  </button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
