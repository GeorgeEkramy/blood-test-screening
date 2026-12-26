import { describe, expect, it } from "vitest";
import { changes, referenceChange } from "../lib/change";
import type { Report, Test } from "../lib/types";

const test = (key: string, variation: number | null) => ({ key, variation }) as Test;
const report = (values: Record<string, number>) => ({ values }) as Report;

describe("a change between two blood tests", () => {
  it("is about three times the day-to-day variation before it means something", () => {
    expect(referenceChange(2.85)).toBeCloseTo(8.83, 1);
  });

  it("tells a real rise in haemoglobin from a small one, and puts it first", () => {
    const tests = [test("mcv", 1.4), test("hgb", 2.85), test("b12", null)];
    const found = changes(report({ hgb: 10, mcv: 80, b12: 200 }), report({ hgb: 11.5, mcv: 81, b12: 900 }), tests);

    expect(found.map((c) => [c.key, c.real])).toEqual([
      ["hgb", true],
      ["mcv", false],
    ]);
    expect(found[0]!.percent).toBeCloseTo(15);
  });
});
