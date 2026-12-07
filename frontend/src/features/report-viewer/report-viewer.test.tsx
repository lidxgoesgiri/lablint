import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DocumentModel } from "@/lib/api/types";
import { ReportViewer } from "./report-viewer";

const doc: DocumentModel = {
  version: 1,
  source: { kind: "docx", filename: "report.docx", sha256: "x" },
  locale: "en",
  elements: [
    { id: "p-1", type: "paragraph", text: "<img src=x onerror=alert(1)> g = 9.35 ± 0.03" },
    { id: "p-2", type: "paragraph", text: "Conclusion: agrees" },
    {
      id: "t-1",
      type: "table",
      rows: [
        [{ id: "t-1:r0:c0", text: "T (s)", unit: "s" }],
        [{ id: "t-1:r1:c0", text: "1,82" }],
      ],
    },
  ],
};

afterEach(cleanup);

describe("ReportViewer", () => {
  it("renders report content as text, never as HTML", () => {
    const { container } = render(<ReportViewer document={doc} marks={{}} />);
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText(/<img src=x onerror=alert\(1\)>/)).toBeTruthy();
    expect(screen.getByRole("cell", { name: "1,82" })).toBeTruthy();
  });

  it("makes marked anchors buttons labelled with their severity", () => {
    const onSelect = vi.fn();
    render(
      <ReportViewer
        document={doc}
        marks={{ "p-1": { label: "Error B-01", severity: "error" } }}
        selectedId="p-1"
        onSelect={onSelect}
      />,
    );
    const mark = screen.getByRole("button", { name: /^Error B-01/ });
    expect(mark.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(mark);
    expect(onSelect).toHaveBeenCalledWith("p-1");
    // Unmarked paragraphs stay plain text.
    expect(screen.queryByRole("button", { name: /Conclusion/ })).toBeNull();
  });

  it("renders an uncached spreadsheet formula with a single leading equals sign", () => {
    const sheet: DocumentModel = {
      version: 1,
      source: { kind: "xlsx", filename: "data.xlsx", sha256: "y" },
      locale: "en",
      elements: [
        {
          id: "t-1",
          type: "table",
          rows: [
            [
              { id: "t-1:r0:c0", text: "v^2" },
              { id: "t-1:r0:c1", text: "sum" },
            ],
            [
              { id: "t-1:r1:c0", text: "", formula: "=C3^2" },
              { id: "t-1:r1:c1", text: "", formula: "A1+B1" },
            ],
          ],
        },
      ],
    };
    render(<ReportViewer document={sheet} marks={{}} />);
    expect(screen.getByRole("cell", { name: "=C3^2" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "=A1+B1" })).toBeTruthy();
  });
});
