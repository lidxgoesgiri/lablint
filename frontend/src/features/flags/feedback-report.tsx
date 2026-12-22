"use client";

import { Check, CircleAlert, Copy, Download, Printer } from "lucide-react";
import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { type Feedback, feedbackFilename, feedbackMarkdown } from "./feedback-export";

/** Copy, download or print what the results page says: for an LMS comment box, a repo or a binder. */
export function FeedbackActions({ feedback, filename }: { feedback: Feedback; filename: string }) {
  const [result, setResult] = useState<"copied" | "failed" | null>(null);
  useEffect(() => {
    if (!result) return;
    const t = setTimeout(() => setResult(null), result === "copied" ? 1500 : 2000);
    return () => clearTimeout(t);
  }, [result]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(feedbackMarkdown(feedback));
      setResult("copied");
    } catch {
      // The browser may refuse: no permission, a page without focus, or no clipboard at all over plain http.
      setResult("failed");
    }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([feedbackMarkdown(feedback)], { type: "text/markdown;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = feedbackFilename(filename);
    a.click();
    // Safari reads the file after the click returns; a URL revoked on the next task fails the download.
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  };

  return (
    <div role="toolbar" aria-label="Export feedback" className="flex flex-wrap gap-0.5">
      <Action onClick={copy} label={result === "copied" ? "Copied" : result === "failed" ? "Copy failed" : "Copy feedback"}>
        {result === "copied" ? (
          <Check aria-hidden className="size-3.5 text-ok" />
        ) : result === "failed" ? (
          <CircleAlert aria-hidden className="size-3.5 text-sev-error" />
        ) : (
          <Copy aria-hidden className="size-3.5" />
        )}
      </Action>
      <Action onClick={download} label="Download .md">
        <Download aria-hidden className="size-3.5" />
      </Action>
      <Action onClick={() => window.print()} label="Print / PDF">
        <Printer aria-hidden className="size-3.5" />
      </Action>
      <span className="sr-only" aria-live="polite">
        {result === "copied" ? "Feedback copied to clipboard as Markdown" : result === "failed" ? "Copy failed" : ""}
      </span>
    </div>
  );
}

function Action({ onClick, label, children }: { onClick: () => void; label: string; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="hover-wash press inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-[0.8125rem] text-muted-foreground hover:text-foreground"
    >
      {children}
      {label}
    </button>
  );
}

/** True while the browser prints, from the button or its own menu: the report below lives in the DOM only then. */
export function usePrinting() {
  const [printing, setPrinting] = useState(false);
  useEffect(() => {
    // The report must be in the DOM before the browser lays the page out for print, so no batching.
    const before = () => flushSync(() => setPrinting(true));
    const after = () => setPrinting(false);
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);
  return printing;
}

/** The report Print / PDF puts on paper: every flag open, black on white. Never shown on screen. */
export function PrintableFeedback({ feedback }: { feedback: Feedback }) {
  return (
    <article className="print-report hidden text-[11pt] leading-snug text-black print:block">
      <h1 className="text-[18pt]">{feedback.title}</h1>
      <p className="mt-1">{feedback.summary}</p>
      {feedback.items.map((item, i) => (
        <section key={i} className="mt-5 break-inside-avoid-page">
          <h2 className="text-[13pt]">
            {i + 1}. {item.heading} ({item.severity})
          </h2>
          {(item.reported || item.against) && (
            <p className="tabular mt-1">
              Reported: {item.reported ?? "–"} · {item.against?.label ?? "Expected"}: {item.against?.value ?? "–"}
            </p>
          )}
          {item.fingerprint && <p className="mt-1">Error fingerprint: {item.fingerprint}</p>}
          <p className="mt-1.5">{item.explanation}</p>
          <p className="mt-1.5 font-medium">Calculation trace</p>
          <ol className="mt-0.5 list-decimal pl-6 text-[9.5pt]">
            {item.trace.map((s, j) => (
              <li key={j}>
                <span className="font-medium">{s.name}</span>
                {s.detail && <span className="tabular">: {s.detail}</span>}
              </li>
            ))}
          </ol>
        </section>
      ))}
      {feedback.notChecked.length > 0 && (
        <section className="mt-5 break-inside-avoid-page">
          <h2 className="text-[13pt]">Not checked</h2>
          <ul className="mt-1 list-disc pl-6">
            {feedback.notChecked.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        </section>
      )}
      <p className="mt-6 text-[9pt]">Checked with LabLint. Every number above is recomputed from the report&apos;s own data.</p>
    </article>
  );
}
