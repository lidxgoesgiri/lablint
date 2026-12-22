import { existsSync } from "node:fs";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { FINGERPRINTS } from "@/features/flags/format";
import type { Flag } from "@/lib/api/types";
import type { Batch } from "./batch";
import { BatchDashboard } from "./batch-dashboard";
import demo from "./fixtures/demo-batch.json";

// Each report's own engine output, as its result view shows it. What the page says is counted
// against these flags, not against the summary the page is built from.
const RUNS = import.meta.glob<{ id: string; flags: Flag[] }>("./fixtures/runs/*.json", { eager: true, import: "default" });
const reports = Object.values(RUNS).sort((a, b) => a.id.localeCompare(b.id));
const flags = reports.flatMap((report) => report.flags);

type Pick = (flag: Flag) => string | null;
const check: Pick = (flag) => flag.check;
// Only a mistake that alone reproduces the number is named (PRD 10.4).
const mistake: Pick = (flag) => (flag.fingerprint?.confidence === "likely" ? (flag.fingerprint.code ?? null) : null);
const MAPS: [name: string, pick: Pick][] = [
  ["Mistakes behind the numbers", mistake],
  ["Checks that fired", check],
];

/** The reports with a flag that `pick` reads `code` from, straight from the flags. */
const having = (pick: Pick, code: string) =>
  reports.filter((report) => report.flags.some((flag) => pick(flag) === code)).map((report) => report.id);

const show = () => render(<BatchDashboard batch={demo as Batch} />);
const rowsOf = (name: string) => within(screen.getByRole("list", { name })).getAllByRole("listitem");
const codeOf = (row: HTMLElement) => within(row).getByText(/^[A-M]-\d\d$/).textContent ?? "";
const text = (el: Element | null | undefined) => el?.textContent?.replace(/\s+/g, " ").trim();

afterEach(cleanup);

describe("the class error map", () => {
  it.each(MAPS)("%s: every code is there with the share of reports that the flags give it", (name, pick) => {
    show();
    const rows = rowsOf(name);
    const codes = new Set(flags.map(pick).filter((code) => code !== null));

    expect(rows.map(codeOf).sort()).toEqual([...codes].sort());
    for (const row of rows) {
      const count = having(pick, codeOf(row)).length;
      expect(within(row).getByText(`${count} of 20 reports`)).toBeTruthy();
      // One report is 5% of the 20.
      expect(within(row).getByText(`${count * 5}%`)).toBeTruthy();
    }
  });

  it("counts a report once however many of its flags share a code", () => {
    show();
    const row = (name: string, code: string) => rowsOf(name).find((r) => codeOf(r) === code) as HTMLElement;

    // Counted by hand: A-01 fires 11 times in 9 reports, and M-11 twice in bandul-16 alone.
    expect(within(row("Checks that fired", "A-01")).getByText("9 of 20 reports")).toBeTruthy();
    expect(within(row("Checks that fired", "A-01")).getByText("45%")).toBeTruthy();
    expect(within(row("Mistakes behind the numbers", "M-11")).getByText("1 of 20 reports")).toBeTruthy();
    expect(within(row("Mistakes behind the numbers", "M-10")).getByText("25%")).toBeTruthy();
    expect(within(row("Mistakes behind the numbers", "M-10")).getByText("Half range used as uncertainty")).toBeTruthy();
  });

  it("puts what most reports share first", () => {
    show();

    expect(rowsOf("Mistakes behind the numbers").map(codeOf).slice(0, 3)).toEqual(["M-10", "M-07", "M-08"]);
    expect(rowsOf("Checks that fired").map(codeOf).slice(0, 3)).toEqual(["B-01", "A-01", "A-02"]);
  });

  it.each(MAPS)("%s: every row links to example reports that really have that code", (name, pick) => {
    show();

    for (const row of rowsOf(name)) {
      const withCode = having(pick, codeOf(row)).map((id) => `/runs/demo-batch-${id}`);
      const examples = within(row)
        .getAllByRole("link")
        .map((link) => link.getAttribute("href"));

      expect(examples.length).toBeGreaterThan(0);
      expect(withCode).toEqual(expect.arrayContaining(examples));
    }
  });
});

describe("the table of reports", () => {
  it("has a row for each of the 20 reports, linked to that report's result view", () => {
    show();
    const rows = within(screen.getByRole("table", { name: "Reports" })).getAllByRole("row").slice(1);

    expect(rows).toHaveLength(20);
    rows.forEach((row, i) => {
      const link = within(row).getByRole("link", { name: reports[i].id });
      expect(link.getAttribute("href")).toBe(`/runs/demo-batch-${reports[i].id}`);
    });
  });

  it("gives each report the flags its result view shows", () => {
    show();
    const rows = within(screen.getByRole("table", { name: "Reports" })).getAllByRole("row").slice(1);

    rows.forEach((row, i) => {
      const own = reports[i].flags;
      const count = (severity: Flag["severity"]) => own.filter((flag) => flag.severity === severity).length;
      const counted = [
        [count("error"), "error", "errors"],
        [count("warning"), "warning", "warnings"],
        [count("info"), "info", "info"],
      ] as const;

      // What a screen reader is told; the bare digit beside each icon is for the eye.
      expect(within(row).queryAllByText(/^\d+ (errors?|warnings?|info)$/).map(text)).toEqual(
        counted.filter(([n]) => n > 0).map(([n, one, many]) => `${n} ${n === 1 ? one : many}`),
      );
      // One line per flag, in the order of the result view.
      expect(within(row).getAllByText(/^[A-H]-\d\d$/).map(text)).toEqual(own.map(check));
      const named = own.map(mistake).filter((code) => code !== null);
      for (const code of new Set(named)) {
        expect(within(row).getAllByText(FINGERPRINTS[code])).toHaveLength(named.filter((c) => c === code).length);
      }
    });
  });

  it("counts one error and one warning for bandul-01, and names its dropped power factor", () => {
    show();
    // Read by hand from the report's result view: B-01 (error, M-01) and H-01 (warning).
    const row = screen.getByRole("row", { name: /^bandul-01\b/ });

    expect(within(row).getByText("1 error")).toBeTruthy();
    expect(within(row).getByText("1 warning")).toBeTruthy();
    expect(within(row).queryByText(/info$/)).toBeNull();
    expect(within(row).getByText("Power factor dropped")).toBeTruthy();
    expect(within(row).getByText(/Precision beyond instrument resolution/)).toBeTruthy();
  });
});

it("totals the batch as the flags do", () => {
  show();
  const figure = (label: string) => text(screen.getByText(label, { selector: "dt" }).nextElementSibling);
  const count = (severity: Flag["severity"]) => flags.filter((flag) => flag.severity === severity).length;

  expect(figure("Reports checked")).toBe(String(reports.length));
  expect(figure("Reports with a flag")).toBe(String(reports.filter((report) => report.flags.length > 0).length));
  expect(figure("Flags")).toBe(String(flags.length));
  expect(figure("Errors")).toBe(String(count("error")));
  expect(figure("Warnings")).toBe(String(count("warning")));
  expect(figure("Info")).toBe(String(count("info")));
  // Counted by hand from the 20 reports.
  expect([figure("Reports checked"), figure("Flags"), figure("Errors")]).toEqual(["20", "41", "31"]);
});

it("says that the batch is synthetic sample data and how it was made", () => {
  show();
  const note = text(screen.getByRole("note"));

  expect(screen.getByRole("heading", { level: 1, name: "Class dashboard" })).toBeTruthy();
  expect(note).toMatch(/synthetic/i);
  expect(note).toMatch(/no student wrote/i);
  expect(note).toMatch(/no AI model/i);
  expect(note).toContain(`engine ${demo.engine_version}`);
});

it("offers the CSV export that ships with the app", () => {
  show();
  const link = screen.getByRole("link", { name: /CSV/ });

  expect(link.getAttribute("href")).toBe("/batches/demo/export.csv");
  expect(link.hasAttribute("download")).toBe(true);
  expect(existsSync(`public${link.getAttribute("href")}`)).toBe(true);
});
