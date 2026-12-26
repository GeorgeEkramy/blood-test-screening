/** The front page: type or paste a blood test, get what it shows and what to test next. No account needed. */
import { useMutation } from "@tanstack/react-query";
import { ClipboardPaste, Eraser, FlaskConical, HeartPulse } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { Results } from "../components/Results";
import { SaveReport } from "../components/SaveReport";
import { Button, Card, cx, ErrorNote, Field, Loading, PageHeader, Select } from "../components/ui";
import * as api from "../lib/api";
import { unitName, usualRange, useTests } from "../lib/blood";
import { AppError } from "../lib/errors";
import { whole } from "../lib/format";
import { readReport, toNumber } from "../lib/paste";
import { pdfText } from "../lib/pdf";
import type { Assessment, Sex, Test } from "../lib/types";
import { TESTS, testName } from "../lib/words";
import { msg, t } from "../i18n";
import type { HeartStart } from "./Heart";

export interface Reading {
  age: number;
  sex: Sex;
  pregnant: boolean;
  trimester?: number;
  cigarettes: number;
  elevation: number;
  values: Record<string, { value: number; unit?: string }>;
}

type Entry = { value: string; unit?: string };

const GROUPS = [
  { group: "count", title: msg("Blood count (CBC)") },
  { group: "chemistry", title: msg("Chemistry: sugar, kidneys, liver, salts") },
  { group: "confirm", title: msg("Other tests you already have") },
] as const;

// A made-up person with small red cells: shows what the page does without anybody's real results.
const EXAMPLE = { hgb: "10.2", mcv: "68", rbc: "5.6", mch: "21", rdw: "16.8", platelets: "310", wbc: "6.5" };

export default function Check() {
  const tests = useTests();
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<Sex>("female");
  const [pregnant, setPregnant] = useState(false);
  const [trimester, setTrimester] = useState("");
  const [cigarettes, setCigarettes] = useState("0");
  const [elevation, setElevation] = useState("");
  const [height, setHeight] = useState("");
  const [weight, setWeight] = useState("");
  const [entries, setEntries] = useState<Record<string, Entry>>({});
  const [pasted, setPasted] = useState("");
  const [note, setNote] = useState("");
  const [problem, setProblem] = useState<AppError | null>(null);
  const read = useMutation({ mutationFn: (body: Reading) => api.post<Assessment>("/assess", body) });
  const pdf = useMutation({ mutationFn: pdfText });

  if (tests.error) return <ErrorNote error={tests.error} onRetry={() => void tests.refetch()} />;
  if (!tests.data) return <Loading />;
  const byKey = Object.fromEntries(tests.data.map((test) => [test.key, test]));

  const set = (key: string, change: Partial<Entry>) => setEntries((all) => ({ ...all, [key]: { ...{ value: "" }, ...all[key], ...change } }));

  function paste(text: string) {
    const found: Record<string, Entry> = {};
    for (const [key, { value, unit }] of Object.entries(readReport(text))) {
      // A unit the app does not know would be read as the usual one, silently wrong: leave the result out.
      if (byKey[key] && (unit === null || byKey[key].units.includes(unit))) found[key] = { value: String(value), unit: unit ?? undefined };
    }
    setEntries((all) => ({ ...all, ...found }));
    const count = Object.keys(found).length;
    setNote(count ? t("Read {count} results. Check each one against your report.", { count: whole(count) }) : t("No results were recognised. Type them below instead."));
  }

  function choose(input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = ""; // the same file can be chosen again
    if (!file) return;
    setNote("");
    pdf.mutate(file, {
      onSuccess: (text) => {
        setPasted(text);
        paste(text);
      },
    });
  }

  function clear() {
    setEntries({});
    setPasted("");
    setNote("");
    setProblem(null);
    read.reset();
    pdf.reset();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    setProblem(null);
    const values: Reading["values"] = {};
    for (const [key, { value, unit }] of Object.entries(entries)) {
      if (!value.trim()) continue;
      const number = toNumber(value);
      if (!Number.isFinite(number)) return setProblem(new AppError(msg("{field} must be a number."), { field: TESTS[key]! }));
      values[key] = { value: number, unit };
    }
    const metres = toNumber(height) / 100;
    const bmi = toNumber(weight) / (metres * metres);
    if (bmi >= 8 && bmi <= 130) values.bmi = { value: Math.round(bmi * 10) / 10 };
    if (!Object.keys(values).some((key) => key !== "bmi")) return setProblem(new AppError(msg("Enter at least one result.")));
    const metresUp = elevation.trim() ? toNumber(elevation) : 0;
    if (!Number.isFinite(metresUp)) return setProblem(new AppError(msg("{field} must be a number."), { field: msg("Altitude of your home in metres (optional)") }));
    const expecting = sex === "female" && pregnant;
    read.mutate({
      age: Number(age),
      sex,
      pregnant: expecting,
      trimester: expecting && trimester ? Number(trimester) : undefined,
      cigarettes: Number(cigarettes),
      elevation: Math.round(metresUp),
      values,
    });
  }

  const heartStart = (reading: Reading): HeartStart => ({
    age: String(reading.age),
    sex: reading.sex,
    smoker: reading.cigarettes > 0,
    cholesterol: entries.cholesterol?.value,
    unit: entries.cholesterol?.unit,
    height,
    weight,
  });

  return (
    <>
      <PageHeader
        title={t("Read a blood test")}
        subtitle={t("See what your results show, what may be hiding, and which test to ask for next. Nothing is stored unless you save it.")}
        actions={
          <>
            <Button onClick={() => setEntries(Object.fromEntries(Object.entries(EXAMPLE).map(([key, value]) => [key, { value }])))}>
              <FlaskConical aria-hidden className="size-4" /> {t("Fill in an example")}
            </Button>
            <Button onClick={clear}>
              <Eraser aria-hidden className="size-4" /> {t("Clear")}
            </Button>
          </>
        }
      />
      <form onSubmit={submit} noValidate={false} className="space-y-4 print:hidden">
        <Card title={t("Paste your report")} hint={t("Choose the PDF, or copy the text of your report and paste it here. It is read on this device and not sent anywhere.")}>
          <label className="mb-3 block text-sm font-medium">
            {t("PDF of your report")}
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={(event) => choose(event.target)}
              className="mt-1 block min-h-11 w-full text-base file:me-3 file:min-h-11 file:cursor-pointer file:rounded-lg file:border file:border-line file:bg-raised file:px-4 file:font-medium file:text-ink sm:text-sm"
            />
          </label>
          {pdf.error && (
            <div className="mb-3">
              <ErrorNote error={pdf.error} />
            </div>
          )}
          <label htmlFor="pasted" className="sr-only">
            {t("Text of your report")}
          </label>
          <textarea
            id="pasted"
            rows={4}
            dir="auto"
            value={pasted}
            onChange={(event) => setPasted(event.target.value)}
            className="w-full rounded-lg border border-line bg-surface p-3 font-mono text-base sm:text-sm"
            placeholder={"Haemoglobin 10.2 g/dL\nMCV 68 fL"}
          />
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <Button onClick={() => paste(pasted)} disabled={!pasted.trim()} busy={pdf.isPending}>
              <ClipboardPaste aria-hidden className="size-4" /> {t("Read the numbers")}
            </Button>
            <p role="status" className="text-sm">
              {note}
            </p>
          </div>
        </Card>

        <Card title={t("About the person")}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Field label={t("Age")} type="number" inputMode="numeric" min={18} max={120} required value={age} onChange={(e) => setAge(e.target.value)} hint={t("Adults only")} />
            <Select label={t("Sex")} value={sex} onChange={(e) => setSex(e.target.value as Sex)}>
              <option value="female">{t("Female")}</option>
              <option value="male">{t("Male")}</option>
            </Select>
            <Field label={t("Height in cm (optional)")} inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value)} />
            <Field label={t("Weight in kg (optional)")} inputMode="decimal" value={weight} onChange={(e) => setWeight(e.target.value)} />
            <Select label={t("Smoking")} value={cigarettes} onChange={(e) => setCigarettes(e.target.value)}>
              <option value="0">{t("I do not smoke")}</option>
              <option value="1">{t("Fewer than 10 cigarettes a day")}</option>
              <option value="10">{t("10 to 19 cigarettes a day")}</option>
              <option value="20">{t("20 cigarettes a day or more")}</option>
            </Select>
            <Field
              label={t("Altitude of your home in metres (optional)")}
              inputMode="numeric"
              value={elevation}
              onChange={(e) => setElevation(e.target.value)}
              hint={t("Leave empty if you live below 500 metres")}
            />
          </div>
          {sex === "female" && (
            <label className="mt-2 flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5 shrink-0" checked={pregnant} onChange={(e) => setPregnant(e.target.checked)} />
              {t("Pregnant now")}
            </label>
          )}
          {sex === "female" && pregnant && (
            <Select label={t("Months of pregnancy")} value={trimester} onChange={(e) => setTrimester(e.target.value)}>
              <option value="">{t("Not sure")}</option>
              <option value="1">{t("First 3 months")}</option>
              <option value="2">{t("Months 4 to 6")}</option>
              <option value="3">{t("Months 7 to 9")}</option>
            </Select>
          )}
        </Card>

        {GROUPS.map(({ group, title }) => {
          const members = tests.data.filter((test) => test.group === group);
          const filled = members.filter((test) => entries[test.key]?.value).length;
          return (
            <details key={group} open={group === "count" || filled > 0} className="rounded-xl border border-line bg-surface">
              <summary className="flex min-h-12 cursor-pointer flex-wrap items-center gap-2 px-4 py-2 font-semibold">
                {t(title)}
                {filled > 0 && <span className="rounded-full bg-raised px-2 py-0.5 text-xs font-medium">{t("{count} filled", { count: whole(filled) })}</span>}
              </summary>
              <div className="grid gap-x-4 gap-y-3 border-t border-line p-4 sm:grid-cols-2 xl:grid-cols-3">
                {members.map((test) => (
                  <ValueBox key={test.key} test={test} sex={sex} entry={entries[test.key]} change={(change) => set(test.key, change)} />
                ))}
              </div>
            </details>
          );
        })}

        {(problem ?? read.error) && <ErrorNote error={problem ?? read.error} />}
        <Button type="submit" variant="primary" busy={read.isPending} className="w-full sm:w-auto">
          {t("Read my results")}
        </Button>
      </form>

      {read.data && read.variables && (
        <div className="mt-6 space-y-4">
          <Results assessment={read.data} tests={byKey} sex={read.variables.sex} pregnant={read.variables.pregnant} />
          {read.variables.age >= 40 && read.variables.age <= 80 && !read.variables.pregnant && (
            <Card title={t("Also from these numbers")} className="print:hidden">
              <Link to="/heart" state={heartStart(read.variables)} className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-brand px-4 text-sm font-medium hover:bg-raised">
                <HeartPulse aria-hidden className="size-4 text-brand" /> {t("See your 10-year heart risk")}
              </Link>
            </Card>
          )}
          <SaveReport reading={read.variables} />
        </div>
      )}
    </>
  );
}

function ValueBox({ test, sex, entry, change }: { test: Test; sex: Sex; entry?: Entry; change: (change: Partial<Entry>) => void }) {
  const id = `value-${test.key}`;
  const range = usualRange(test, sex);
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {testName(test.key)}
      </label>
      <div className="flex gap-2">
        <input
          id={id}
          inputMode="decimal"
          autoComplete="off"
          dir="ltr"
          value={entry?.value ?? ""}
          onChange={(event) => change({ value: event.target.value })}
          aria-describedby={`${id}-hint`}
          className={cx("min-h-11 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-base sm:text-sm")}
        />
        {test.units.length > 1 ? (
          <select
            aria-label={t("Unit for {test}", { test: testName(test.key) })}
            value={entry?.unit ?? test.unit}
            onChange={(event) => change({ unit: event.target.value === test.unit ? undefined : event.target.value })}
            dir="ltr"
            className="min-h-11 w-28 shrink-0 rounded-lg border border-line bg-surface px-1 text-base sm:text-sm"
          >
            {test.units.map((unit) => (
              <option key={unit} value={unit}>
                {unitName(unit)}
              </option>
            ))}
          </select>
        ) : (
          <span dir="ltr" className="flex w-28 shrink-0 items-center text-sm text-ink-soft">
            {test.unit}
          </span>
        )}
      </div>
      <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
        {range ? t("Usual: {range}", { range }) : "\u00a0"}
      </p>
    </div>
  );
}
