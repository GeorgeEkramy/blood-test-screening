/** Keep a reading, to see later how the numbers move. Signing in is only needed for this. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import type { FormEvent } from "react";
import { Link } from "react-router";
import * as api from "../lib/api";
import { useAuth } from "../lib/auth";
import type { ReportDetail } from "../lib/types";
import type { Reading } from "../pages/Check";
import { t } from "../i18n";
import { Button, Card, ErrorNote, Field } from "./ui";

/** Today where the person is, as a date box wants it. */
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10);

export function SaveReport({ reading }: { reading: Reading }) {
  const { session } = useAuth();
  const queries = useQueryClient();
  const save = useMutation({
    mutationFn: (body: Reading & { person: string; taken_on: string }) => api.post<ReportDetail>("/reports", body),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["reports"] }),
  });

  if (!session) {
    return (
      <Card className="print:hidden">
        <p className="text-sm">{t("Want to see how your numbers change over time?")}</p>
        <Link to="/register" className="inline-flex min-h-11 items-center text-sm font-medium text-brand underline">
          {t("Create a free account to keep your results")}
        </Link>
      </Card>
    );
  }

  if (session.username === "demo-visitor") {
    return (
      <Card className="print:hidden">
        <p className="text-sm">{t("The demo is shared, so nothing can be saved in it. Create your own account to keep your results.")}</p>
      </Card>
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save.mutate({ ...reading, person: String(form.get("person")), taken_on: String(form.get("taken_on")) });
  }

  return (
    <Card title={t("Keep these results")} hint={t("Saved encrypted. Only you can see them.")} className="print:hidden">
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        <Field label={t("Whose results (optional)")} name="person" maxLength={64} pattern="[^<>]*" />
        <Field label={t("Date of the blood test")} name="taken_on" type="date" required defaultValue={today()} max={today()} min="1950-01-01" />
        <Button type="submit" busy={save.isPending}>
          <Save aria-hidden className="size-4" /> {t("Save")}
        </Button>
      </form>
      {save.error && (
        <div className="mt-3">
          <ErrorNote error={save.error} />
        </div>
      )}
      <p role="status" className="mt-2 text-sm">
        {save.data && (
          <>
            {t("Saved.")}{" "}
            <Link to="/history" className="inline-flex min-h-11 items-center font-medium text-brand underline">
              {t("See all my results")}
            </Link>
          </>
        )}
      </p>
    </Card>
  );
}
