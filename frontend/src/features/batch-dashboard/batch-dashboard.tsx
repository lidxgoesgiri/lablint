import { Download, FlaskConical } from "lucide-react";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { CHECKS, FINGERPRINTS, SEVERITIES } from "@/features/flags/format";
import { SEVERITY_ICON, SEVERITY_TEXT } from "@/features/flags/severity";
import type { Severity } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import type { Batch, CodeCount } from "./batch";
import { batchRunId } from "./runs";

const TOTAL: Record<Severity, string> = { error: "Errors", warning: "Warnings", info: "Info" };
const COUNTED: Record<Severity, [one: string, many: string]> = {
  error: ["error", "errors"],
  warning: ["warning", "warnings"],
  info: ["info", "info"],
};
// Example reports shown per kind of error. The table below lists every report.
const EXAMPLES = 3;

const chip =
  "hover-wash press tabular inline-flex h-7 items-center rounded-full border border-border-strong bg-surface px-2.5 text-xs text-foreground";

/**
 * The class dashboard of one batch (FR-BT-1): totals, the class error map and the reports. The
 * counts are the ones the seed step wrote into the batch; this only turns them into shares and
 * tallies each report's own flags per severity.
 */
export function BatchDashboard({ batch }: { batch: Batch }) {
  const { summary } = batch;
  return (
    <div className="mx-auto w-full max-w-7xl px-4 pt-10 pb-24 sm:px-6 sm:pt-14">
      <header className="flex flex-wrap items-end justify-between gap-x-10 gap-y-6">
        <div className="min-w-0">
          <p className="mb-5 inline-flex items-center rounded-full border border-border bg-surface px-3 py-1 text-[0.8125rem] text-muted-foreground">
            {batch.lab}: {summary.reports} synthetic reports
          </p>
          <h1 className="text-4xl sm:text-5xl">Class dashboard</h1>
          <p className="type-lead mt-4 max-w-2xl text-muted-foreground">
            Which mistakes a class shares, and which reports show them. Open a report to see each flag with its
            calculation trace.
          </p>
        </div>
        <a
          href={`/batches/${batch.id}/export.csv`}
          download={`lablint-${batch.id}-batch.csv`}
          className={buttonVariants({ variant: "outline", size: "lg" })}
        >
          <Download aria-hidden />
          Export CSV
        </a>
      </header>

      <div role="note" aria-labelledby="sample-title" className="surface mt-10 flex gap-4 rounded-3xl p-5 sm:p-6">
        <FlaskConical aria-hidden className="mt-0.5 size-5 shrink-0 text-sev-info" />
        <div className="text-sm leading-relaxed text-muted-foreground">
          <h2 id="sample-title" className="text-base text-foreground">
            Sample data, not a real class
          </h2>
          <p className="mt-1.5 max-w-3xl">
            These {summary.reports} reports are synthetic (IDs bandul-01 to bandul-20, from the Indonesian word for
            pendulum). A generator wrote them and planted known mistakes in them, so no student wrote any of them.
          </p>
          <p className="mt-2 max-w-3xl">
            <strong className="font-medium text-foreground">How this batch was made.</strong> LabLint read each DOCX
            file. The numbers a report states were taken from the generator&apos;s own record of that report instead of
            from the AI reading step, so no AI model was called. The checks were then run ahead of time by engine{" "}
            {batch.engine_version}, and this page shows that output as it is.
          </p>
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <Tile label="Reports checked" value={summary.reports} />
        <Tile label="Reports with a flag" value={summary.flagged} />
        <Tile label="Flags" value={summary.flags} />
        {SEVERITIES.map((severity) => (
          <Tile key={severity} label={TOTAL[severity]} value={summary.severity[severity]} severity={severity} />
        ))}
      </dl>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
        <ErrorMap
          id="mistakes-title"
          title="Mistakes behind the numbers"
          hint="Reports where one known mistake reproduces the number the report states."
          rows={summary.fingerprints}
          names={FINGERPRINTS}
          total={summary.reports}
        />
        <ErrorMap
          id="checks-title"
          title="Checks that fired"
          hint="Reports with at least one flag from each check."
          rows={summary.checks}
          names={CHECKS}
          total={summary.reports}
        />
      </div>

      <section aria-labelledby="reports-title" className="surface mt-4 rounded-3xl">
        <div className="p-5 sm:p-7 sm:pb-5">
          <h2 id="reports-title" className="text-2xl">
            Reports
          </h2>
          <p className="mt-1.5 text-sm text-muted-foreground">One line per flag. Open a report for the full result.</p>
        </div>
        {/* Rows stack on a phone. The roles are spelled out so the table stays a table once its display changes. */}
        <table role="table" aria-labelledby="reports-title" className="w-full text-left text-sm max-sm:block">
          <thead role="rowgroup" className="max-sm:sr-only">
            <tr role="row" className="border-y border-border text-xs text-faint">
              <th role="columnheader" scope="col" className="py-2.5 pr-3 pl-7 font-medium">
                Report
              </th>
              <th role="columnheader" scope="col" className="px-3 py-2.5 font-medium">
                Flags
              </th>
              <th role="columnheader" scope="col" className="py-2.5 pr-7 pl-3 font-medium">
                What was flagged
              </th>
            </tr>
          </thead>
          <tbody role="rowgroup" className="max-sm:block">
            {batch.reports.map((report) => (
              <tr
                role="row"
                key={report.id}
                className="border-b border-border align-top last:border-0 max-sm:grid max-sm:grid-cols-[1fr_auto] max-sm:items-center max-sm:gap-y-3 max-sm:border-t max-sm:border-b-0 max-sm:px-5 max-sm:py-4"
              >
                <th role="rowheader" scope="row" className="font-normal sm:py-3.5 sm:pr-3 sm:pl-7">
                  <Link href={`/runs/${batchRunId(report.id)}`} className={chip}>
                    {report.id}
                  </Link>
                </th>
                <td role="cell" className="sm:px-3 sm:py-3.5">
                  <ul className="flex h-7 items-center gap-3">
                    {SEVERITIES.map((severity) => {
                      const n = report.flags.filter((flag) => flag.severity === severity).length;
                      const Icon = SEVERITY_ICON[severity];
                      return n === 0 ? null : (
                        <li key={severity} className="flex items-center gap-1">
                          <Icon aria-hidden className={cn("size-3.5", SEVERITY_TEXT[severity])} />
                          <span aria-hidden className="tabular">
                            {n}
                          </span>
                          <span className="sr-only">{`${n} ${COUNTED[severity][n === 1 ? 0 : 1]}`}</span>
                        </li>
                      );
                    })}
                  </ul>
                </td>
                <td role="cell" className="max-sm:col-span-2 sm:py-3.5 sm:pr-7 sm:pl-3">
                  <ul className="space-y-1.5 sm:pt-1">
                    {report.flags.map((flag, i) => (
                      <li key={i} className="flex gap-2.5 leading-snug">
                        <span className="tabular mt-px shrink-0 text-xs text-faint">{flag.check}</span>
                        <span className="text-muted-foreground">
                          {CHECKS[flag.check]}
                          {flag.fingerprint && (
                            <>
                              {": "}
                              <span className="text-foreground">{FINGERPRINTS[flag.fingerprint]}</span>
                            </>
                          )}
                        </span>
                      </li>
                    ))}
                  </ul>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function Tile({ label, value, severity }: { label: string; value: number; severity?: Severity }) {
  const Icon = severity && SEVERITY_ICON[severity];
  return (
    <div className="surface flex flex-col justify-between gap-3 rounded-2xl p-4 sm:p-5">
      <dt className="flex items-center gap-1.5 text-[0.8125rem] text-muted-foreground">
        {Icon && <Icon aria-hidden className={cn("size-3.5 shrink-0", SEVERITY_TEXT[severity])} />}
        {label}
      </dt>
      <dd className="text-3xl leading-none font-semibold tracking-tight">{value}</dd>
    </div>
  );
}

/** A ranked list of codes, each with the share of reports that carry it and a few of those reports. */
function ErrorMap({
  id,
  title,
  hint,
  rows,
  names,
  total,
}: {
  id: string;
  title: string;
  hint: string;
  rows: CodeCount[];
  names: Record<string, string>;
  total: number;
}) {
  return (
    <section aria-labelledby={id} className="surface rounded-3xl p-5 sm:p-7">
      <h2 id={id} className="text-2xl">
        {title}
      </h2>
      <p className="mt-1.5 text-sm text-muted-foreground">{hint}</p>
      <ol aria-labelledby={id} className="mt-7 space-y-6">
        {rows.map((row) => {
          const count = row.report_ids.length;
          const percent = (100 * count) / total;
          return (
            <li key={row.code}>
              <div className="flex items-baseline justify-between gap-4">
                <p className="flex min-w-0 gap-2.5 text-sm leading-snug">
                  <span className="tabular mt-px shrink-0 text-xs text-faint">{row.code}</span>
                  <span>{names[row.code]}</span>
                </p>
                <p className="tabular shrink-0 text-sm font-medium">{`${Math.round(percent)}%`}</p>
              </div>
              {/* The share is printed beside it, so the bar itself says nothing to a screen reader. */}
              <div aria-hidden className="mt-2.5 h-2 overflow-hidden rounded-full bg-primary/10">
                <div className="h-full rounded-full bg-primary" style={{ width: `${percent}%` }} />
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-xs text-muted-foreground">
                <span className="mr-1">{`${count} of ${total} reports`}</span>
                {row.report_ids.slice(0, EXAMPLES).map((reportId) => (
                  <Link key={reportId} href={`/runs/${batchRunId(reportId)}`} className={chip}>
                    {reportId}
                  </Link>
                ))}
                {count > EXAMPLES && <span>{`and ${count - EXAMPLES} more`}</span>}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
