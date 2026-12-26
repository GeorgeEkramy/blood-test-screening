import { describe, expect, it } from "vitest";
import { readReport } from "../lib/paste";

describe("reading a pasted report", () => {
  it("takes the result, not the reference range, and keeps similar names apart", () => {
    const read = readReport(`
      Haemoglobin (Hb)            10.2   g/dL    12.0 - 15.5
      MCH                         21.4   pg      27 - 33
      MCHC                        31,2   g/dL    32 - 36
      Mean Corpuscular Volume     68 fL
      Platelet Count              250,000 /uL
      TLC                         7.2 x10^3/uL
      Glycated haemoglobin HbA1c  5.4 %
    `);

    expect(read).toEqual({
      hgb: { value: 10.2, unit: null },
      mch: { value: 21.4, unit: null },
      mchc: { value: 31.2, unit: null },
      mcv: { value: 68, unit: null },
      platelets: { value: 250, unit: null },
      wbc: { value: 7.2, unit: null },
      hba1c: { value: 5.4, unit: null },
    });
  });

  it("names the unit when the laboratory uses another one", () => {
    const read = readReport("Hemoglobin 102 g/L\nGlucose 5.4 mmol/L\nUrea 6 mmol/L\nVitamin D (25-OH) 45 nmol/L\nVitamin B12: 180 pmol/L");

    expect(read.hgb).toEqual({ value: 102, unit: "g/L" });
    expect(read.glucose).toEqual({ value: 5.4, unit: "mmol/L" });
    expect(read.urea).toEqual({ value: 6, unit: "urea mmol/L" });
    expect(read.vitamin_d).toEqual({ value: 45, unit: "nmol/L" });
    expect(read.b12).toEqual({ value: 180, unit: "pmol/L" });
  });

  it("leaves out what it would get wrong", () => {
    const read = readReport("Neutrophils 4.2 x10^9/L\nHDL cholesterol 55 mg/dL\nTotal iron binding capacity 320\nName: Mona\nAge 34");

    expect(read).toEqual({});
  });

  it("reads Arabic names and digits", () => {
    expect(readReport("الهيموجلوبين ١٠٫٥\nفيريتين 8 ng/ml")).toEqual({
      hgb: { value: 10.5, unit: null },
      ferritin: { value: 8, unit: null },
    });
  });
});
