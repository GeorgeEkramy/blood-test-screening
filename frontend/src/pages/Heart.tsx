/** Ten-year risk of a heart attack or stroke: the World Health Organization's equations, for one's own country. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { HeartPulse } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router";
import { Badge, Button, Card, cx, ErrorNote, Field, Loading, PageHeader, Select } from "../components/ui";
import * as api from "../lib/api";
import { countryOptions, guessCountry } from "../lib/countries";
import { AppError } from "../lib/errors";
import { whole } from "../lib/format";
import { toNumber } from "../lib/paste";
import type { Sex } from "../lib/types";
import { testName } from "../lib/words";
import { locale, msg, t } from "../i18n";

/** What a blood test read on the front page already told us. */
export interface HeartStart {
  age?: string;
  sex?: Sex;
  smoker?: boolean;
  cholesterol?: string;
  unit?: string;
  height?: string;
  weight?: string;
}

interface Answer {
  risk: number;
  measure: "cholesterol" | "bmi";
  without_smoking: number | null;
  at_pressure_120: number | null;
}

// The bands of WHO's charts, by the number of people in 100.
const BANDS = [
  { under: 5, label: msg("Low"), tone: "ok" },
  { under: 10, label: msg("Moderate"), tone: "warn" },
  { under: 20, label: msg("High"), tone: "warn" },
  { under: 30, label: msg("Very high"), tone: "danger" },
  { under: 101, label: msg("Extremely high"), tone: "danger" },
] as const;

export default function Heart() {
  const start = (useLocation().state ?? {}) as HeartStart;
  const countries = useQuery({ queryKey: ["heart-countries"], queryFn: () => api.get<string[]>("/heart/countries"), staleTime: Infinity });
  const [country, setCountry] = useState("");
  const [age, setAge] = useState(start.age ?? "");
  const [sex, setSex] = useState<Sex>(start.sex ?? "female");
  const [pressure, setPressure] = useState("");
  const [smoker, setSmoker] = useState(start.smoker ?? false);
  const [diabetes, setDiabetes] = useState(false);
  const [cholesterol, setCholesterol] = useState(start.cholesterol ?? "");
  const [unit, setUnit] = useState(start.unit ?? "mg/dL");
  const [height, setHeight] = useState(start.height ?? "");
  const [weight, setWeight] = useState(start.weight ?? "");
  const [problem, setProblem] = useState<AppError | null>(null);
  const ask = useMutation({ mutationFn: (body: object) => api.post<Answer>("/heart", body) });

  if (countries.error) return <ErrorNote error={countries.error} onRetry={() => void countries.refetch()} />;
  if (!countries.data) return <Loading />;
  const chosen = country || guessCountry(countries.data);

  function submit(event: FormEvent) {
    event.preventDefault();
    setProblem(null);
    const top = toNumber(pressure);
    if (!Number.isFinite(top)) return setProblem(new AppError(msg("{field} must be a number."), { field: msg("Blood pressure (top number)") }));
    const fat = cholesterol.trim() ? toNumber(cholesterol) : undefined;
    if (fat !== undefined && !Number.isFinite(fat)) return setProblem(new AppError(msg("{field} must be a number."), { field: msg("Cholesterol, total") }));
    const metres = toNumber(height) / 100;
    const bmi = Math.round((toNumber(weight) / (metres * metres)) * 10) / 10;
    ask.mutate({
      country: chosen,
      age: Number(age),
      sex,
      pressure: Math.round(top),
      smoker,
      diabetes,
      cholesterol: fat === undefined ? undefined : { value: fat, unit },
      bmi: bmi >= 10 && bmi <= 80 ? bmi : undefined,
    });
  }

  return (
    <>
      <PageHeader title={t("Heart risk in 10 years")} subtitle={t("The chance of a heart attack or stroke, from the World Health Organization's equations for your country. Nothing is stored.")} />
      <form onSubmit={submit} className="space-y-4">
        <Card>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Select label={t("Country")} value={chosen} onChange={(e) => setCountry(e.target.value)}>
              {countryOptions(countries.data, locale()).map(({ code, name }) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </Select>
            <Field label={t("Age")} type="number" inputMode="numeric" min={40} max={80} required value={age} onChange={(e) => setAge(e.target.value)} hint={t("Ages 40 to 80")} />
            <Select label={t("Sex")} value={sex} onChange={(e) => setSex(e.target.value as Sex)}>
              <option value="female">{t("Female")}</option>
              <option value="male">{t("Male")}</option>
            </Select>
            <Field
              label={t("Blood pressure, top number (mmHg)")}
              inputMode="numeric"
              required
              value={pressure}
              onChange={(e) => setPressure(e.target.value)}
              hint={t("The first of the two numbers: the 130 in 130/85")}
            />
            <Field label={testName("cholesterol")} inputMode="decimal" value={cholesterol} onChange={(e) => setCholesterol(e.target.value)} hint={t("If you do not know it, give height and weight")} />
            <Select label={t("Unit for {test}", { test: testName("cholesterol") })} value={unit} onChange={(e) => setUnit(e.target.value)} dir="ltr">
              <option value="mg/dL">mg/dL</option>
              <option value="mmol/L">mmol/L</option>
            </Select>
            <Field label={t("Height in cm (optional)")} inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value)} />
            <Field label={t("Weight in kg (optional)")} inputMode="decimal" value={weight} onChange={(e) => setWeight(e.target.value)} />
          </div>
          <div className="mt-2 flex flex-wrap gap-x-6">
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5 shrink-0" checked={smoker} onChange={(e) => setSmoker(e.target.checked)} />
              {t("I smoke")}
            </label>
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5 shrink-0" checked={diabetes} onChange={(e) => setDiabetes(e.target.checked)} />
              {t("A doctor has told me I have diabetes")}
            </label>
          </div>
          <p className="mt-2 text-sm text-ink-soft">{t("This does not apply if you have already had a heart attack or stroke or have heart disease: your risk is then already high.")}</p>
        </Card>
        {(problem ?? ask.error) && <ErrorNote error={problem ?? ask.error} />}
        <Button type="submit" variant="primary" busy={ask.isPending} className="w-full sm:w-auto">
          <HeartPulse aria-hidden className="size-4" /> {t("Work out my risk")}
        </Button>
      </form>
      {ask.data && <Result answer={ask.data} />}
    </>
  );
}

const inHundred = (risk: number) => Math.round(risk * 100);

function Result({ answer }: { answer: Answer }) {
  const heading = useRef<HTMLHeadingElement>(null);
  // The answer appears below the form: take keyboard and screen reader users to it.
  useEffect(() => heading.current?.focus(), [answer]);
  const count = inHundred(answer.risk);
  const band = BANDS.find((b) => count < b.under)!;
  return (
    <div className="mt-6 space-y-4">
      <Card className="border-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 ref={heading} tabIndex={-1} className="text-lg font-semibold">
            {t("Your result")}
          </h2>
          <Badge tone={band.tone}>{t(band.label)}</Badge>
        </div>
        <p className="mt-3 text-lg">
          {count
            ? t("About {count} in 100 people like you will have a heart attack or stroke in the next 10 years.", { count: whole(count) })
            : t("Fewer than 1 in 100 people like you will have a heart attack or stroke in the next 10 years.")}
        </p>
        {/* A picture of the sentence above, so it says nothing more to a screen reader. */}
        <div aria-hidden dir="ltr" className="mt-3 grid w-fit grid-cols-10 gap-1">
          {Array.from({ length: 100 }, (_, person) => (
            <span key={person} className={cx("size-3 rounded-full border sm:size-3.5", person < count ? "border-danger bg-danger forced-colors:bg-[CanvasText]" : "border-ink-soft")} />
          ))}
        </div>
        {answer.measure === "bmi" && <p className="mt-3 text-sm text-ink-soft">{t("Worked out from height and weight, as no cholesterol was given. A cholesterol test makes it more exact.")}</p>}
        <p className="mt-3 text-sm text-ink-soft">{t("World Health Organization equations (2019), set to the rates of your part of the world, as its printed charts are.")}</p>
      </Card>
      {(answer.without_smoking !== null || answer.at_pressure_120 !== null) && (
        <Card title={t("What would be different")}>
          <ul className="list-disc space-y-1 ps-5">
            {answer.without_smoking !== null && <li>{t("Not smoking: {count} in 100", { count: whole(inHundred(answer.without_smoking)) })}</li>}
            {answer.at_pressure_120 !== null && <li>{t("A top blood pressure of 120: {count} in 100", { count: whole(inHundred(answer.at_pressure_120)) })}</li>}
          </ul>
          <p className="mt-3 text-sm text-ink-soft">{t("These compare people with different habits and numbers. Stopping or lowering them takes time to pay off; ask your doctor what is safe for you.")}</p>
        </Card>
      )}
    </div>
  );
}
