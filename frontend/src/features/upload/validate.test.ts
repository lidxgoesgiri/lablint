import { describe, expect, it } from "vitest";
import { validateFiles } from "./validate";

const file = (name: string, content = "x") => new File([content], name);
const csvs = (n: number) => Array.from({ length: n }, (_, i) => file(`data-${i + 1}.csv`));

// The API takes one report and at most five data files, and none of them empty (routes/submissions.py, uploads.py).
describe("validateFiles", () => {
  it("takes at most five data files with the report", () => {
    expect(validateFiles(file("report.docx"), csvs(5))).toEqual([]);
    expect(validateFiles(file("report.docx"), csvs(6))).toEqual(["Upload at most 5 data files."]);
  });

  it("refuses an empty file", () => {
    expect(validateFiles(file("report.pdf", ""), [file("data.csv", "")])).toEqual(["report.pdf is empty.", "data.csv is empty."]);
  });
});
