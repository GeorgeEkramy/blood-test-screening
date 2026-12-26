/** Whether two results of one test differ by more than the body and the laboratory vary on their own. */
import type { Report, Test } from "./types";

/**
 * The reference change value at 95%, in %: 1.96 · √2 · √(CVa² + CVi²), with the laboratory's own error CVa taken as
 * half of the within-person variation CVi, which is the accepted "desirable" precision.
 */
export const referenceChange = (variation: number) => 1.96 * Math.SQRT2 * Math.hypot(variation, variation / 2);

export interface Change {
  key: string;
  before: number;
  after: number;
  percent: number;
  real: boolean;
}

/** Every test in both reports that has a published variation, the real changes first. */
export function changes(before: Report, after: Report, tests: Test[]): Change[] {
  return tests
    .flatMap((test) => {
      const [from, to] = [before.values[test.key], after.values[test.key]];
      if (from === undefined || to === undefined || from === 0 || test.variation === null) return [];
      const percent = ((to - from) / from) * 100;
      return [{ key: test.key, before: from, after: to, percent, real: Math.abs(percent) > referenceChange(test.variation) }];
    })
    .sort((a, b) => Number(b.real) - Number(a.real));
}
