/** One saved blood test, read again with today's rules and models. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { Results } from "../components/Results";
import { Button, Card, ErrorNote, Loading, PageHeader, Table } from "../components/ui";
import * as api from "../lib/api";
import { unitName, useTests } from "../lib/blood";
import { dayOf, decimal } from "../lib/format";
import { notify } from "../lib/notify";
import type { ReportDetail } from "../lib/types";
import { testName } from "../lib/words";
import { msg, t } from "../i18n";

export default function Report() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queries = useQueryClient();
  const report = useQuery({ queryKey: ["reports", "one", id], queryFn: () => api.get<ReportDetail>(`/reports/${Number(id)}`) });
  const tests = useTests();
  const [busy, setBusy] = useState(false);

  const problem = report.error ?? tests.error;
  if (problem) return <ErrorNote error={problem} onRetry={() => void report.refetch()} />;
  if (!report.data || !tests.data) return <Loading />;
  const { taken_on, person, values, male, pregnant, age, assessment } = report.data;
  const byKey = Object.fromEntries(tests.data.map((test) => [test.key, test]));

  async function erase() {
    if (!window.confirm(t("Delete this saved test? This cannot be undone."))) return;
    setBusy(true);
    try {
      await api.remove(`/reports/${Number(id)}`);
      queries.removeQueries({ queryKey: ["reports"] });
      void navigate("/history", { state: { message: msg("The saved test was deleted.") } });
    } catch (error) {
      notify({ error });
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title={t("Blood test of {date}", { date: dayOf(new Date(taken_on)) })}
        subtitle={[person, male ? t("Male") : t("Female"), t("age {age}", { age: decimal(age) })].filter(Boolean).join(" · ")}
        actions={
          <>
            <Link to="/history" className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-medium print:hidden">
              <ArrowLeft aria-hidden className="size-4 rtl:-scale-x-100" /> {t("My results")}
            </Link>
            <Button variant="danger" busy={busy} onClick={() => void erase()} className="print:hidden">
              <Trash2 aria-hidden className="size-4" /> {t("Delete")}
            </Button>
          </>
        }
      />
      <div className="space-y-4">
        <Results assessment={assessment} tests={byKey} sex={male ? "male" : "female"} pregnant={pregnant} />
        <Card title={t("What was entered")}>
          <Table caption={t("What was entered")} head={[t("Test"), t("Result")]}>
            {Object.entries(values).map(([key, value]) => (
              <tr key={key}>
                <th scope="row" className="px-3 py-2.5 text-start font-medium">
                  {testName(key)}
                </th>
                <td dir="ltr" className="text-start">
                  {decimal(value, 3)} {byKey[key] ? unitName(byKey[key].unit) : ""}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </>
  );
}
