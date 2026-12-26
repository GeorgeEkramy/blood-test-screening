/** Saved blood tests: how one number moved over time, and every report. */
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { UrgencyBadge } from "../components/Results";
import { SeriesChart } from "../components/SeriesChart";
import { Button, Card, Empty, ErrorNote, Loading, PageHeader, Select, Table } from "../components/ui";
import * as api from "../lib/api";
import { unitName, useTests } from "../lib/blood";
import { changes } from "../lib/change";
import { dayOf, decimal, percent, whole } from "../lib/format";
import { notify } from "../lib/notify";
import type { Report, Test } from "../lib/types";
import { testName } from "../lib/words";
import { t } from "../i18n";

const DAY = 86_400_000;
const PAGE = 100;

export default function History() {
  const [person, setPerson] = useState<string | null>(null); // null: everybody
  const people = useQuery({ queryKey: ["reports", "people"], queryFn: () => api.get<string[]>("/reports/people") });
  const reports = useQuery({
    queryKey: ["reports", person],
    queryFn: () => api.get<{ items: Report[]; total: number }>(`/reports?limit=${PAGE}${person === null ? "" : `&person=${encodeURIComponent(person)}`}`),
  });
  const tests = useTests();

  const problem = reports.error ?? people.error ?? tests.error;
  if (problem) return <ErrorNote error={problem} onRetry={() => void reports.refetch()} />;
  if (!reports.data || !tests.data) return <Loading />;
  const { items, total } = reports.data;
  const nameOf = (name: string) => name || t("No name");

  return (
    <>
      <PageHeader
        title={t("My results")}
        subtitle={t("{count} saved blood tests", { count: whole(total) })}
        actions={
          total > 0 && (
            <Button onClick={() => void api.download("/reports/export.csv", "blood-tests.csv").catch((error) => notify({ error }))}>
              <Download aria-hidden className="size-4" /> {t("Export CSV")}
            </Button>
          )
        }
      />
      {(people.data?.length ?? 0) > 1 && (
        <div className="mb-4 max-w-xs">
          <Select label={t("Whose results")} value={person === null ? "*" : `=${person}`} onChange={(e) => setPerson(e.target.value === "*" ? null : e.target.value.slice(1))}>
            <option value="*">{t("Everyone")}</option>
            {people.data!.map((name) => (
              <option key={name} value={`=${name}`}>
                {nameOf(name)}
              </option>
            ))}
          </Select>
        </div>
      )}

      {items.length === 0 ? (
        <Card>
          <Empty title={t("Nothing saved yet")}>
            <Link to="/" className="inline-flex min-h-11 items-center font-medium text-brand underline">
              {t("Read a blood test and save it")}
            </Link>
          </Empty>
        </Card>
      ) : (
        <div className="space-y-4">
          {/* Two people's numbers on one line would mean nothing. */}
          {new Set(items.map((r) => r.person)).size === 1 ? (
            <>
              {items.length > 1 && <SinceLast reports={items} tests={tests.data} />}
              <Trend reports={items} tests={tests.data} />
            </>
          ) : (
            <Card>
              <p className="text-sm">{t("Choose one person to see how their numbers changed.")}</p>
            </Card>
          )}
          <Card title={t("Saved tests")}>
            <Table caption={t("Saved tests")} head={[t("Date"), t("Name"), t("Status"), t("Results")]}>
              {items.map((report) => (
                <tr key={report.id}>
                  <td>
                    <Link to={`/history/${report.id}`} className="inline-flex min-h-11 items-center font-medium whitespace-nowrap text-brand underline">
                      {dayOf(new Date(report.taken_on))}
                    </Link>
                  </td>
                  <td className="wrap-anywhere">{nameOf(report.person)}</td>
                  <td>
                    <UrgencyBadge urgency={report.urgency} />
                  </td>
                  <td>{whole(Object.keys(report.values).length)}</td>
                </tr>
              ))}
            </Table>
          </Card>
        </div>
      )}
    </>
  );
}

/** The newest saved test against the one before it: the list arrives newest first. */
function SinceLast({ reports, tests }: { reports: Report[]; tests: Test[] }) {
  const [after, before] = [reports[0]!, reports[1]!];
  const found = changes(before, after, tests);
  if (!found.length) return null;
  return (
    <Card title={t("Since the test before")} hint={t("Compared with {date}. A change is marked when it is bigger than the body and the laboratory usually vary on their own.", { date: dayOf(new Date(before.taken_on)) })}>
      <Table caption={t("Since the test before")} head={[t("Test"), t("Before"), t("Now"), t("Change"), t("Meaning")]}>
        {found.map((change) => (
          <tr key={change.key}>
            <th scope="row" className="px-3 py-2.5 text-start font-medium">
              {testName(change.key)}
            </th>
            <td>{decimal(change.before)}</td>
            <td>{decimal(change.after)}</td>
            <td dir="ltr" className="whitespace-nowrap">
              {change.percent > 0 ? "+" : ""}
              {percent(change.percent / 100)}
            </td>
            <td className={change.real ? "font-semibold" : "text-ink-soft"}>{change.real ? t("Real change") : t("Usual variation")}</td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}

function Trend({ reports, tests }: { reports: Report[]; tests: Test[] }) {
  // Only what was measured more than once can move.
  const moving = tests.filter((test) => reports.filter((r) => test.key in r.values).length > 1);
  const [chosen, setChosen] = useState("");
  const test = moving.find((m) => m.key === chosen) ?? moving[0];
  if (!test) {
    return (
      <Card title={t("Over time")}>
        <p className="text-sm">{t("Save a second test with the same result to see how it changed.")}</p>
      </Card>
    );
  }
  const points = reports
    .filter((r) => test.key in r.values)
    .map((r) => ({ day: Date.parse(r.taken_on) / DAY, value: r.values[test.key]!, male: r.male }))
    .sort((a, b) => a.day - b.day);
  const [first, last] = [points[0]!, points.at(-1)!];
  const [low, high] = test[last.male ? "male" : "female"];
  const date = (day: number) => dayOf(new Date(day * DAY));
  const unit = unitName(test.unit);
  const levels = [
    ...(low === null ? [] : [{ value: low, label: t("Dashed line: usual lowest, {value}", { value: `\u2066${decimal(low)} ${unit}\u2069` }) }]),
    ...(high === null ? [] : [{ value: high, label: t("Dashed line: usual highest, {value}", { value: `\u2066${decimal(high)} ${unit}\u2069` }) }]),
  ];
  return (
    <Card title={t("Over time")}>
      <div className="mb-3 max-w-xs">
        <Select label={t("Test")} value={test.key} onChange={(e) => setChosen(e.target.value)}>
          {moving.map((m) => (
            <option key={m.key} value={m.key}>
              {testName(m.key)}
            </option>
          ))}
        </Select>
      </div>
      <SeriesChart
        x={points.map((p) => p.day)}
        y={points.map((p) => p.value)}
        xLabel={t("Date")}
        xFormat={date}
        levels={levels}
        summary={t("{test}: {first} on {from}, {last} on {to}.", {
          test: testName(test.key),
          first: decimal(first.value),
          from: date(first.day),
          last: decimal(last.value),
          to: date(last.day),
        })}
      />
    </Card>
  );
}
