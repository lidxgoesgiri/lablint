"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, CircleAlert, FileText, ShieldAlert, Table2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { AI_PROVIDERS } from "@/config/providers";
import { runsApi } from "@/lib/api/runs";
import { isAsleep } from "@/lib/api/runs-http";
import { spring } from "@/lib/motion-tokens";
import { cn } from "@/lib/utils";
import { labsQuery, modelsQuery } from "./queries";
import { SAMPLES, type Sample } from "./sample";
import { validateFiles } from "./validate";

/**
 * Upload without login (ADR-14): one report plus optional data files, a lab profile,
 * and the privacy consent that must be ticked before anything is sent (FR-UP-6).
 */
export function UploadForm() {
  const router = useRouter();
  const labs = useQuery(labsQuery);
  const models = useQuery(modelsQuery);
  // The API's free host sleeps when idle: a wait this long is it waking up, so say so.
  const waking = useSlow(labs.isPending, 4000);
  const [report, setReport] = useState<File | null>(null);
  const [data, setData] = useState<File[]>([]);
  const [lab, setLab] = useState<string>("");
  const [chosen, setChosen] = useState<string | null>(null);
  // The recommended model shows as picked until the visitor picks one. Only a pick is sent: the API
  // runs a named model alone, and without a name it may go on to its next model when one cannot answer.
  const model = chosen ?? models.data?.find((m) => m.recommended)?.id ?? models.data?.[0]?.id;
  // The step holds its place while the list loads, so the steps below do not jump when it arrives.
  const offersModels = models.isPending || (models.data?.length ?? 0) > 0;
  const [consent, setConsent] = useState(false);
  const [progress, setProgress] = useState(0);
  const [touched, setTouched] = useState(false);
  const [leaving, startLeaving] = useTransition();
  const ids = { report: useId(), data: useId(), lab: useId(), model: useId(), consent: useId() };

  const fileProblems = validateFiles(report, data);
  const labProblems = lab ? [] : ["Choose the lab this report is for."];
  // Nothing is uploaded without consent (FR-UP-6): submit stops here and says what is missing.
  const consentProblems = consent ? [] : ["Tick the box to confirm that your upload has no personal data."];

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
      return runsApi.createSubmission({ uploadIds, lab, consent, model: chosen ?? undefined });
    },
    // This route stays mounted, hidden, behind the run page. Emptied in the same transition as the
    // navigation, the form is fresh for the next report and never looks empty while it is still shown.
    onSuccess: (s) =>
      startLeaving(() => {
        setReport(null);
        setData([]);
        setConsent(false);
        setTouched(false);
        setProgress(0);
        router.push(`/runs/${s.run_id}`);
      }),
  });
  const busy = submit.isPending || leaving;

  // The sample goes through the same slot, checks and consent as a report the visitor chose.
  const sample = useMutation({
    mutationFn: async (s: Sample) => {
      const res = await fetch(s.url);
      if (!res.ok) throw new Error(`sample: HTTP ${res.status}`);
      return new File([await res.arrayBuffer()], s.name);
    },
    onSuccess: (file, s) => {
      setReport(file);
      setLab(s.lab);
    },
  });

  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        setTouched(true);
        const firstProblem = fileProblems.length
          ? ids.report
          : labProblems.length
            ? `${ids.lab}-0`
            : consentProblems.length
              ? ids.consent
              : null;
        if (!firstProblem) return submit.mutate();
        // Send keyboard and screen reader users straight to the first thing to fix.
        document.getElementById(firstProblem)?.focus();
      }}
      className="space-y-4"
    >
      <Step n={1} title="Add your files" problems={touched ? fileProblems : []}>
        <Dropzone
          id={ids.report}
          label="Lab report"
          hint={"DOCX or PDF with a text layer, up to 10\u00a0MB"}
          accept=".docx,.pdf"
          icon={<FileText className="size-5" />}
          files={report ? [report] : []}
          onChange={(files) => setReport(files[0] ?? null)}
          onRemove={() => setReport(null)}
        />
        <Dropzone
          id={ids.data}
          label="Raw data (optional)"
          hint="XLSX or CSV. Skip it if the data table is already in the report."
          accept=".xlsx,.csv"
          multiple
          icon={<Table2 className="size-5" />}
          files={data}
          onChange={(files) => setData((prev) => [...prev, ...files])}
          onRemove={(i) => setData((prev) => prev.filter((_, j) => j !== i))}
        />
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 pt-2 pb-2 text-[0.8125rem] text-muted-foreground">
          <p>
            No report at hand? Try a synthetic one: a pendulum report with three planted mistakes, a projectile worksheet
            for the general lab, or an Ohm&apos;s law report without mistakes.
          </p>
          <div className="flex flex-wrap gap-2">
            {SAMPLES.map((s) => (
              <Button
                key={s.url}
                type="button"
                variant="outline"
                size="sm"
                disabled={sample.isPending}
                onClick={() => sample.mutate(s)}
              >
                {s.label}
              </Button>
            ))}
          </div>
          {sample.isError && (
            <p role="alert" className="text-sev-error">
              The sample report could not be loaded.
            </p>
          )}
        </div>
      </Step>

      <Step
        n={2}
        title="Choose the lab"
        hint="The lab profile sets details such as instrument resolution. Pick General physics lab for any other experiment."
        problems={touched ? labProblems : []}
      >
        <div role="radiogroup" aria-label="Lab" className="grid gap-2 sm:grid-cols-2">
          {labs.isPending && <div className="skeleton h-14 rounded-2xl" />}
          {waking && (
            <p role="status" className="px-2 text-sm text-muted-foreground sm:col-span-2">
              The server is waking up. After a quiet spell this can take up to a minute.
            </p>
          )}
          {labs.data?.map((l, i) => {
            const checked = lab === l.id;
            return (
              <label
                key={l.id}
                className={cn(
                  "hover-wash press relative flex cursor-pointer items-center gap-3 rounded-2xl border p-4 has-focus-visible:ring-2 has-focus-visible:ring-ring",
                  checked ? "border-primary/60 bg-surface-raised" : "border-border bg-well",
                )}
              >
                {/* The real input covers the card (hence `relative` on the label), so the whole card is the click and touch target. */}
                <input
                  id={`${ids.lab}-${i}`}
                  type="radio"
                  name="lab"
                  value={l.id}
                  checked={checked}
                  onChange={() => setLab(l.id)}
                  className="absolute inset-0 size-full cursor-pointer opacity-0"
                />
                <span
                  aria-hidden
                  className={cn("flex size-5 shrink-0 items-center justify-center rounded-full border", checked ? "border-primary" : "border-input")}
                >
                  <span
                    className={cn(
                      "size-2.5 rounded-full bg-primary transition-transform duration-(--dur-instant) ease-out",
                      checked ? "scale-100" : "scale-0",
                    )}
                  />
                </span>
                <span className="text-[0.9375rem] font-medium">{l.title}</span>
              </label>
            );
          })}
          {labs.isError &&
            (isAsleep(labs.error) ? (
              <p className="px-2 text-sm text-muted-foreground sm:col-span-2">The labs load once the server is awake.</p>
            ) : (
              <p className="px-2 text-sm text-sev-error">Labs could not be loaded. Reload the page to try again.</p>
            ))}
        </div>
      </Step>

      {offersModels && (
        <Step
          n={3}
          title="Choose the AI model"
          hint="The model only reads your report. Whichever you pick, the engine does the checking."
        >
          {/* One column: a model name and its badge need the width to stay on one line. */}
          <div role="radiogroup" aria-label="AI model" className="grid gap-2">
            {models.isPending && <div className="skeleton h-14 rounded-2xl" />}
            {models.data?.map((m, i) => {
              const checked = model === m.id;
              return (
                <label
                  key={m.id}
                  className={cn(
                    "hover-wash press relative flex cursor-pointer items-center gap-3 rounded-2xl border p-4 has-focus-visible:ring-2 has-focus-visible:ring-ring",
                    checked ? "border-primary/60 bg-surface-raised" : "border-border bg-well",
                  )}
                >
                  <input
                    id={`${ids.model}-${i}`}
                    type="radio"
                    name="model"
                    value={m.id}
                    checked={checked}
                    onChange={() => setChosen(m.id)}
                    className="absolute inset-0 size-full cursor-pointer opacity-0"
                  />
                  <span
                    aria-hidden
                    className={cn("flex size-5 shrink-0 items-center justify-center rounded-full border", checked ? "border-primary" : "border-input")}
                  >
                    <span
                      className={cn(
                        "size-2.5 rounded-full bg-primary transition-transform duration-(--dur-instant) ease-out",
                        checked ? "scale-100" : "scale-0",
                      )}
                    />
                  </span>
                  <span translate="no" className="tabular min-w-0 flex-1 text-sm font-medium break-words">
                    {m.name}
                  </span>
                  {m.recommended && (
                    <span className="shrink-0 rounded-full border border-primary/40 px-2 py-0.5 text-xs text-primary">
                      Recommended
                    </span>
                  )}
                </label>
              );
            })}
          </div>
        </Step>
      )}

      <Step
        n={offersModels ? 4 : 3}
        title="Privacy"
        icon={<ShieldAlert aria-hidden className="size-4 text-sev-warning" />}
        warning
        problems={touched ? consentProblems : []}
      >
        <div className="space-y-2 px-4 pb-3 text-[0.9375rem] leading-relaxed">
          <p>
            This demo sends the text of your report to an AI model at {AI_PROVIDERS}. The provider may store what
            it receives or use it for training. <strong className="font-semibold">Do not upload anything with personal data</strong>{" "}
            such as names, student IDs or signatures. Use a copy without them, or a synthetic report.
          </p>
          <p className="text-[0.8125rem] text-muted-foreground">
            Uploaded files are deleted within 24{"\u00a0"}hours. Anyone with the link to a run can open it.
          </p>
        </div>
        <label
          htmlFor={ids.consent}
          className={cn(
            "hover-wash press relative flex cursor-pointer items-center gap-3 rounded-2xl border p-4 has-focus-visible:ring-2 has-focus-visible:ring-ring",
            consent ? "border-primary/60 bg-surface-raised" : "border-border bg-well",
          )}
        >
          <input
            id={ids.consent}
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="absolute inset-0 size-full cursor-pointer opacity-0"
          />
          <span
            aria-hidden
            className={cn(
              "flex size-5 shrink-0 items-center justify-center rounded-md border",
              consent ? "border-primary bg-primary text-primary-foreground" : "border-input bg-surface",
            )}
          >
            <Check
              strokeWidth={3}
              className={cn("size-3.5 transition-transform duration-(--dur-instant) ease-out", consent ? "scale-100" : "scale-0")}
            />
          </span>
          <span className="text-[0.9375rem]">I understand, and my upload contains no personal data.</span>
        </label>
      </Step>

      {submit.isError && (
        <p role="alert" className="flex items-center gap-2 px-2 text-sm text-sev-error">
          <CircleAlert aria-hidden className="size-4 shrink-0" />
          {submit.error.message}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-x-4 gap-y-3 pt-3">
        <Button type="submit" size="lg" disabled={busy}>
          {submit.isPending ? "Uploading…" : "Check my report"}
        </Button>
        {busy && (
          <div className="flex min-w-48 flex-1 items-center gap-3">
            <progress
              value={progress}
              max={1}
              aria-label="Upload progress"
              className="h-1.5 w-full overflow-hidden rounded-full [&::-moz-progress-bar]:bg-primary [&::-webkit-progress-bar]:bg-muted [&::-webkit-progress-value]:bg-primary"
            />
            <span className="tabular text-xs text-muted-foreground">{Math.round(progress * 100)}%</span>
          </div>
        )}
      </div>
    </form>
  );
}

/** True once `pending` has lasted `ms` without a break. */
function useSlow(pending: boolean, ms: number): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => setSlow(true), ms);
    return () => clearTimeout(timer);
  }, [pending, ms]);
  return pending && slow;
}

/** One numbered step: a card shell with its controls as wells inside (concentric 28 / 20px radii). */
function Step({
  n,
  title,
  hint,
  icon,
  warning,
  problems = [],
  children,
}: {
  n: number;
  title: string;
  hint?: string;
  icon?: React.ReactNode;
  warning?: boolean;
  problems?: string[];
  children: React.ReactNode;
}) {
  const id = useId();
  return (
    <div
      role="group"
      aria-labelledby={id}
      className={cn(
        "rounded-3xl border bg-surface p-2 shadow-(--shadow-surface)",
        warning ? "border-sev-warning/35" : "border-border",
      )}
    >
      <div className="flex items-start gap-3 px-4 pt-3 pb-4">
        <span
          aria-hidden
          className="tabular mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border border-border bg-surface-raised text-xs text-muted-foreground"
        >
          {n}
        </span>
        <div>
          <h2 id={id} className="flex items-center gap-2 text-lg">
            {title}
            {icon}
          </h2>
          {hint && <p className="mt-0.5 text-sm text-muted-foreground">{hint}</p>}
        </div>
      </div>
      <div className="space-y-2">{children}</div>
      {problems.length > 0 && (
        <ul role="alert" className="space-y-1 px-4 pt-3 pb-2 text-[0.8125rem] text-sev-error">
          {problems.map((p) => (
            <li key={p} className="flex items-start gap-2">
              <CircleAlert aria-hidden className="mt-0.5 size-3.5 shrink-0" />
              {p}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Dropzone({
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
  onRemove: (index: number) => void;
}) {
  return (
    <div>
      <div className="hover-wash relative flex items-center gap-3 rounded-2xl border border-dashed border-input bg-well p-4 has-focus-visible:ring-2 has-focus-visible:ring-ring">
        <span aria-hidden className="surface-raised flex size-10 shrink-0 items-center justify-center rounded-xl text-muted-foreground">
          {icon}
        </span>
        <div className="min-w-0 flex-1">
          <label htmlFor={id} className="block text-[0.9375rem] font-medium">
            {label}
          </label>
          <p id={`${id}-hint`} className="text-[0.8125rem] text-muted-foreground">
            {hint}
          </p>
        </div>
        <span aria-hidden className="hidden shrink-0 rounded-full border border-border-strong px-3 py-1.5 text-[0.8125rem] font-medium sm:block">
          {files.length && !multiple ? "Replace" : "Browse"}
        </span>
        {/* The native input covers the zone: click, keyboard and drag-and-drop all work without extra code. */}
        <input
          id={id}
          type="file"
          accept={accept}
          multiple={multiple}
          aria-describedby={`${id}-hint`}
          onChange={(e) => {
            onChange([...(e.target.files ?? [])]);
            e.target.value = "";
          }}
          className="absolute inset-0 size-full cursor-pointer opacity-0"
        />
      </div>
      <ul className="space-y-1 empty:hidden">
        <AnimatePresence initial={false}>
          {files.map((f, i) => (
            <motion.li
              key={`${f.name}-${f.size}-${i}`}
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={spring.snappy}
              className="mt-1 flex items-center gap-2 rounded-xl bg-surface-raised py-1.5 pr-1.5 pl-3 text-[0.8125rem]"
            >
              <Check aria-hidden className="size-3.5 shrink-0 text-ok" />
              <span className="min-w-0 flex-1 truncate">{f.name}</span>
              <span className="tabular shrink-0 text-xs text-muted-foreground">
                {(f.size / 1024 / 1024).toFixed(2)}
                {"\u00a0"}MB
              </span>
              <Button type="button" variant="ghost" size="icon-xs" aria-label={`Remove ${f.name}`} onClick={() => onRemove(i)}>
                <X aria-hidden />
              </Button>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
    </div>
  );
}
