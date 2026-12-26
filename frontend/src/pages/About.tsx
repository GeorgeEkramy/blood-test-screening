/** How well each screen did on people it never saw, against the simple rule it has to beat, and what it cannot do. */
import { useQuery } from "@tanstack/react-query";
import { Card, ErrorNote, Loading, PageHeader, Table } from "../components/ui";
import { get } from "../lib/api";
import { whole } from "../lib/format";
import type { Models, Target } from "../lib/types";
import { PEOPLE, RULES, SCREENS } from "../lib/words";
import { msg, t } from "../i18n";

const VARIANTS = { count: msg("From a blood count alone"), full: msg("With a chemistry panel too") } as const;

const LIMITS = [
  msg("Learnt from adults in the United States. It has not been checked on your laboratory or your country."),
  msg("Not for children or pregnancy."),
  msg("Usual ranges are typical adult ones. The range printed on your report takes precedence."),
  msg("It suggests which test to ask for. It never says that you are healthy."),
];

/** A share as "83 of 100": easier to take in than a percentage of a percentage. */
const of100 = (share: number) => whole(share * 100);

export default function About() {
  const models = useQuery({ queryKey: ["model"], queryFn: () => get<Models>("/model") });
  return (
    <>
      <PageHeader title={t("How good is it")} subtitle={t("Each screen was measured once, on people from a later survey round that it never saw.")} />
      <div className="space-y-4">
        {models.error && <ErrorNote error={models.error} onRetry={() => void models.refetch()} />}
        {models.isPending && <Loading />}
        {Object.entries(models.data?.targets ?? {}).map(([name, target]) => (
          <ScreenCard key={name} name={name} target={target} />
        ))}
        {Object.entries(models.data?.not_offered ?? {}).map(([name, target]) => (
          <Card key={name} title={t(SCREENS[name] ?? name)}>
            <p className="text-sm">
              {t("Not offered. A blood count and chemistry rank a person who has it above one who does not only {times} times in 100, too close to guessing.", {
                times: of100(Math.max(...Object.values(target.rejected).map((v) => v.metrics.cv_auc))),
              })}
            </p>
          </Card>
        ))}
        <Card title={t("What it cannot do")}>
          <ul className="list-disc space-y-1 ps-5 text-sm">
            {LIMITS.map((limit) => (
              <li key={limit}>{t(limit)}</li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}

function ScreenCard({ name, target }: { name: string; target: Target }) {
  const { baseline } = target;
  const rule = t(RULES[baseline.rule] ?? baseline.rule);
  const best = target.variants.full ?? target.variants.count;
  return (
    <Card title={t(SCREENS[name] ?? name)}>
      <p className="text-sm">
        {t("Learnt from {people} adults, {cases} of whom had it. Checked on {tested} later adults.", {
          people: whole(target.trained_on.people),
          cases: whole(target.trained_on.cases),
          tested: whole(target.tested_on.people),
        })}
      </p>
      {target.only.max_age !== undefined && (
        <p className="mt-1 text-sm font-medium">{t("Offered only to women aged 18 to {age}: that is who it could be checked on.", { age: whole(target.only.max_age) })}</p>
      )}
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        {(["count", "full"] as const).map((variant) => {
          const measured = target.variants[variant]?.metrics;
          if (!measured) return null;
          return (
            <section key={variant} className="rounded-lg border border-line p-3 text-sm">
              <h3 className="font-semibold">{t(VARIANTS[variant])}</h3>
              <p className="tabular mt-1 font-mono text-2xl font-semibold">{t("{times} of 100", { times: of100(measured.auc) })}</p>
              <p>{t("times it ranks a person who has it above one who does not.")}</p>
              <ul className="mt-2 list-disc space-y-1 ps-5">
                <li>{t("It calls {missed} of 100 who have it unlikely.", { missed: of100(1 - measured.at_low.sensitivity) })}</li>
                <li>{t("Of 100 it calls likely, {right} have it.", { right: of100(measured.at_high.ppv) })}</li>
              </ul>
            </section>
          );
        })}
      </div>
      <p className="mt-3 text-sm text-ink-soft">
        {baseline.sensitivity !== undefined
          ? t("For comparison: {rule} finds {found} of 100 cases.", { rule, found: of100(baseline.sensitivity) })
          : t("For comparison: {rule} ranks them correctly {times} times in 100.", { rule, times: of100(baseline.auc ?? 0.5) })}
        {best?.metrics.at_rule_workload && (
          <> {t("Testing the same number of people as that rule, the screen finds {found} of 100.", { found: of100(best.metrics.at_rule_workload.sensitivity) })}</>
        )}
      </p>
      {best && (
        <details className="mt-2">
          <summary className="flex min-h-11 cursor-pointer items-center text-sm font-medium">{t("Does it work as well for everybody?")}</summary>
          <Table caption={t("Results by group")} head={[t("Group"), t("People"), t("With the problem"), t("Ranked correctly, of 100")]}>
            {best.metrics.groups.map((group) => (
              <tr key={group.group}>
                <th scope="row" className="px-3 py-2.5 text-start font-medium">
                  {t(PEOPLE[group.group] ?? group.group)}
                </th>
                <td>{whole(group.people)}</td>
                <td>{whole(group.cases)}</td>
                <td>{of100(group.auc)}</td>
              </tr>
            ))}
          </Table>
        </details>
      )}
    </Card>
  );
}
