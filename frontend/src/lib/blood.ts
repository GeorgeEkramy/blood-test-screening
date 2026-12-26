/** The catalogue of tests, as the server describes it. */
import { useQuery } from "@tanstack/react-query";
import { get } from "./api";
import type { Sex, Test } from "./types";
import { decimal } from "./format";

export function useTests() {
  return useQuery({ queryKey: ["reference"], queryFn: () => get<Test[]>("/reference"), staleTime: Infinity });
}

/** The unit as people write it ("urea mmol/L" is only a name the server tells apart). */
export const unitName = (unit: string) => unit.replace(/^urea /, "");

/** "12 – 15.5 g/dL", "< 200 mg/dL"; empty when there is no usual range. Numbers keep their order in Arabic. */
export function usualRange(test: Test, sex: Sex, limits: [number | null, number | null] = test[sex]) {
  const [low, high] = limits;
  if (low === null && high === null) return "";
  const range = low === null ? `< ${decimal(high!)}` : high === null ? `> ${decimal(low)}` : `${decimal(low)} – ${decimal(high)}`;
  return `\u2066${range} ${unitName(test.unit)}\u2069`;
}
