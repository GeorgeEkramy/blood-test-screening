import { describe, expect, it } from "vitest";
import { readReport } from "../lib/paste";
import { toLines } from "../lib/pdf";

const at = (str: string, x: number, y: number) => ({ str, transform: [1, 0, 0, 1, x, y] });

describe("the text of a PDF report", () => {
  it("puts a table's cells back on one line, top line first", () => {
    const lines = toLines([at("fL", 300, 680), at("68", 200, 681), at("MCV", 50, 680), at("Haemoglobin", 50, 700), at("10.2", 200, 700), at("g/dL", 300, 699), at(" ", 90, 700)]);

    expect(lines).toEqual(["Haemoglobin 10.2 g/dL", "MCV 68 fL"]);
    expect(readReport(lines.join("\n"))).toEqual({ hgb: { value: 10.2, unit: null }, mcv: { value: 68, unit: null } });
  });

  it("reads an Arabic line from the right", () => {
    const lines = toLines([at("12 - 15", 50, 700), at("10.2", 200, 700), at("هيموجلوبين", 400, 700)]);

    expect(lines).toEqual(["هيموجلوبين 10.2 12 - 15"]);
    expect(readReport(lines[0]!).hgb!.value).toBe(10.2);
  });
});
