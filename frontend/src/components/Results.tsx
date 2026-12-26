/** What one blood test says: what to ask for next, what the numbers show, and what may be hiding. */
import { ArrowDown, ArrowUp, CalendarPlus, Info, Printer, ShieldAlert, Stethoscope } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { saveFile } from "../lib/api";
import { usualRange } from "../lib/blood";
import { reminder } from "../lib/calendar";
import { chance, decimal, listOf } from "../lib/format";
import type { Assessment, Band, Finding, Flag, Screen, Sex, Test, Urgency } from "../lib/types";
import { ABOUT, BANDS, CAUSES, FINDINGS, SCREENS, testName, URGENCY } from "../lib/words";
import { msg, t } from "../i18n";
import { Badge, Bar, Button, Card, Select, Table } from "./ui";

export const URGENCY_TONE = { high: "danger", watch: "warn", ok: "ok" } as const;
export const UrgencyBadge = ({ urgency }: { urgency: Urgency }) => <Badge tone={URGENCY_TONE[urgency]}>{t(URGENCY[urgency])}</Badge>;

const BAND_TONE: Record<Band, "danger" | "warn" | "neutral"> = { likely: "danger", uncertain: "warn", unlikely: "neutral" };
const BAND_HELP: Record<Band, string> = {
  likely: msg("Likely enough that the test is worth asking for."),
  uncertain: msg("These results cannot settle it either way. Only the test can."),
  unlikely: msg("Unlikely from these results. This does not rule it out."),
};
const STATUS: Record<Flag["status"], string> = {
  low: msg("Low"),
  high: msg("High"),
  critical_low: msg("Dangerously low"),
  critical_high: msg("Dangerously high"),
};
const DOT: Record<Finding["urgency"], string> = { high: "border-danger", watch: "border-warn", info: "border-line" };

interface Props {
  assessment: Assessment;
  tests: Record<string, Test>;
  sex: Sex;
  pregnant: boolean;
}

const LATER = [
  { months: 1, label: msg("In 1 month") },
  { months: 3, label: msg("In 3 months") },
  { months: 6, label: msg("In 6 months") },
  { months: 12, label: msg("In 1 year") },
];

/** A calendar file, so that the repeat test is not forgotten. It is made on this device. */
function Reminder({ tests }: { tests: string[] }) {
  const [months, setMonths] = useState(3);
  const title = tests.length ? t("Blood test: {tests}", { tests: listOf(tests.map(testName)) }) : t("Repeat blood test");
  return (
    <div className="flex flex-wrap items-end gap-3">
      <Select label={t("Remind me to test again")} value={months} onChange={(e) => setMonths(Number(e.target.value))}>
        {LATER.map((later) => (
          <option key={later.months} value={later.months}>
            {t(later.label)}
          </option>
        ))}
      </Select>
      <Button onClick={() => saveFile(new Blob([reminder(title, months)], { type: "text/calendar" }), "blood-test.ics")}>
        <CalendarPlus aria-hidden className="size-4" /> {t("Add to my calendar")}
      </Button>
    </div>
  );
}

export function Results({ assessment, tests, sex, pregnant }: Props) {
  const { urgency, findings, screens, next_tests, flags, computed } = assessment;
  const heading = useRef<HTMLHeadingElement>(null);
  // The answer appears below the form: take keyboard and screen reader users to it.
  useEffect(() => heading.current?.focus(), [assessment]);

  return (
    <div className="space-y-4">
      <Card className="border-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 ref={heading} tabIndex={-1} className="text-lg font-semibold">
            {t("What this blood test says")}
          </h2>
          <UrgencyBadge urgency={urgency} />
        </div>
        {next_tests.length > 0 ? (
          <>
            <p className="mt-3 flex items-center gap-2 text-sm font-medium">
              <Stethoscope aria-hidden className="size-5 shrink-0 text-brand" />
              {t("Worth asking your doctor for, most useful first:")}
            </p>
            <ol className="mt-2 flex flex-wrap gap-2">
              {next_tests.map((key) => (
                <li key={key} className="rounded-full border border-brand px-3 py-1.5 text-sm font-medium">
                  {testName(key)}
                </li>
              ))}
            </ol>
          </>
        ) : (
          <p className="mt-3 text-sm">{t("No further test is suggested by these numbers.")}</p>
        )}
        <p className="mt-3 flex items-start gap-2 text-sm text-ink-soft">
          <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
          {t("This is not a diagnosis. Only a doctor, who knows you, can say what is wrong. If you feel very unwell, get help now.")}
        </p>
        <div className="mt-3 flex flex-wrap items-end gap-3 print:hidden">
          <Button onClick={() => window.print()}>
            <Printer aria-hidden className="size-4" /> {t("Print for your doctor")}
          </Button>
          <Reminder tests={next_tests} />
        </div>
      </Card>

      {findings.length > 0 && (
        <Card title={t("What the numbers show")}>
          <ul className="space-y-3">
            {findings.map((finding) => (
              <li key={finding.code} className={`border-s-4 ps-3 ${DOT[finding.urgency]}`}>
                <p className="flex items-start gap-2 font-medium">
                  {finding.urgency === "high" && <ShieldAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-danger" />}
                  {t(FINDINGS[finding.code] ?? finding.code)}
                </p>
                {finding.analytes.length > 0 && <p className="text-sm text-ink-soft">{t("From: {tests}", { tests: listOf(finding.analytes.map(testName)) })}</p>}
                {finding.causes.length > 0 && <p className="text-sm">{t("Possible reasons: {causes}", { causes: listOf(finding.causes.map((c) => t(CAUSES[c] ?? c)), "disjunction") })}</p>}
                {finding.tests.length > 0 && <p className="text-sm">{t("To tell them apart: {tests}", { tests: listOf(finding.tests.map(testName)) })}</p>}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card title={t("What may be hiding")} hint={t("Problems a routine test cannot see, estimated from people who had both tests.")}>
        {screens.length > 0 ? (
          <ul className="grid gap-4 md:grid-cols-2">
            {screens.map((screen) => (
              <ScreenItem key={screen.target} screen={screen} />
            ))}
          </ul>
        ) : (
          <p className="text-sm">
            {pregnant
              ? t("The screens learnt from adults who were not pregnant, so they are not shown.")
              : t("Nothing to estimate: either the settling tests are already here, or haemoglobin and MCV are missing.")}
          </p>
        )}
      </Card>

      {assessment.haemoglobin_limit !== null && (
        <p className="rounded-xl border border-line bg-surface p-4 text-sm">
          {t("Anaemia is judged here as haemoglobin below {limit} g/dL, adjusted for what you told us (World Health Organization, 2024).", {
            limit: decimal(assessment.haemoglobin_limit, 1),
          })}
        </p>
      )}

      {flags.length > 0 && (
        <Card title={t("Outside the usual range")} hint={t("The range printed on your own report takes precedence.")}>
          <Table caption={t("Outside the usual range")} head={[t("Test"), t("Result"), t("Usual range")]}>
            {flags.map((flag) => (
              <tr key={flag.analyte}>
                <th scope="row" className="px-3 py-2.5 text-start font-medium">
                  {testName(flag.analyte)}
                  <About of={flag.analyte} />
                </th>
                <td>
                  <span className="inline-flex items-center gap-1 whitespace-nowrap">
                    {flag.status.endsWith("low") ? <ArrowDown aria-hidden className="size-4" /> : <ArrowUp aria-hidden className="size-4" />}
                    {t(STATUS[flag.status])}
                  </span>
                </td>
                <td>{tests[flag.analyte] ? usualRange(tests[flag.analyte]!, sex, [flag.low, flag.high]) : ""}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {Object.keys(computed).length > 0 && (
        <Card title={t("Worked out from your results")}>
          <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(computed).map(([key, value]) => (
              <div key={key}>
                <dt className="text-ink-soft">{testName(key)}</dt>
                <dd className="tabular font-mono text-lg font-semibold">{decimal(value)}</dd>
                <dd>
                  <About of={key} />
                </dd>
              </div>
            ))}
          </dl>
        </Card>
      )}
    </div>
  );
}

/** What the test is, for somebody who has only the short name on their report. */
const About = ({ of }: { of: string }) => (ABOUT[of] ? <span className="block text-xs font-normal text-ink-soft">{t(ABOUT[of])}</span> : null);

function ScreenItem({ screen }: { screen: Screen }) {
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium">{t(SCREENS[screen.target] ?? screen.target)}</h3>
        <Badge tone={BAND_TONE[screen.band]}>{t(BANDS[screen.band])}</Badge>
      </div>
      <p className="tabular mt-2 font-mono text-2xl font-semibold">{chance(screen.probability)}</p>
      <p className="text-sm text-ink-soft">{t("Among the people it was tested on, {usual} had it.", { usual: chance(screen.usual) })}</p>
      <div className="mt-2">
        <Bar share={screen.probability} color={screen.band === "likely" ? "var(--danger)" : "var(--brand)"} />
      </div>
      <p className="mt-2 text-sm">{t(BAND_HELP[screen.band])}</p>
      <p className="mt-2 text-sm font-medium">{t("Settled by: {test}", { test: testName(screen.test) })}</p>
      <ul className="mt-1 text-sm text-ink-soft">
        {screen.reasons.map(([feature, push]) => (
          <li key={feature} className="flex items-center gap-1.5">
            {push > 0 ? <ArrowUp aria-hidden className="size-3.5 shrink-0" /> : <ArrowDown aria-hidden className="size-3.5 shrink-0" />}
            {push > 0 ? t("Raises the chance: {input}", { input: testName(feature) }) : t("Lowers the chance: {input}", { input: testName(feature) })}
          </li>
        ))}
      </ul>
    </li>
  );
}
