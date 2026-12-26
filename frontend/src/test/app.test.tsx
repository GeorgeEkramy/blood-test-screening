import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { Toaster } from "../components/feedback";
import { AuthProvider } from "../lib/auth";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const SESSION = { access_token: "t", username: "mona", role: "analyst" };

type Sent = { url: string; method: string; body: unknown };

/** A server that knows the given answers, keyed by the end of the address; everything sent is kept. */
function server(answers: Record<string, unknown>, signedIn = true) {
  const sent: Sent[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    sent.push({ url, method: init?.method ?? "GET", body });
    if (url.endsWith("/auth/refresh")) return signedIn ? json(SESSION) : json({}, 401);
    const found = Object.entries(answers).find(([end]) => url.split("?")[0]!.endsWith(end));
    if (!found) return json({ message: "That could not be found. It may have been removed." }, 404);
    return found[1] instanceof Response ? found[1].clone() : typeof found[1] === "string" ? new Response(found[1]) : json(found[1]);
  }));
  return sent;
}

function renderApp(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
          <Toaster />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const test = (key: string, name: string, group: string, unit: string, units: string[] = [unit]) => ({ key, name, group, unit, units, male: [13, 17.5], female: [12, 15.5] });
const REFERENCE = [
  test("hgb", "Haemoglobin", "count", "g/dL", ["g/dL", "g/L"]),
  test("mcv", "Mean cell volume (MCV)", "count", "fL"),
  test("rbc", "Red blood cells", "count", "million/µL"),
  test("mch", "Mean cell haemoglobin (MCH)", "count", "pg"),
  test("rdw", "Red cell width (RDW)", "count", "%"),
  test("platelets", "Platelets", "count", "1000/µL"),
  test("wbc", "White blood cells", "count", "1000/µL"),
  test("glucose", "Glucose (not fasting)", "chemistry", "mg/dL", ["mg/dL", "mmol/L"]),
];
const ASSESSMENT = {
  urgency: "watch",
  flags: [{ analyte: "hgb", status: "low", low: 12, high: 15.5 }],
  findings: [{ code: "anaemia_small", urgency: "watch", analytes: ["hgb", "mcv"], causes: ["iron_deficiency", "thalassaemia_trait"], tests: ["ferritin", "electrophoresis"] }],
  screens: [{ target: "iron", test: "ferritin", probability: 0.62, band: "likely", usual: 0.13, variant: "count", reasons: [["mcv", 1.2], ["age", -0.3]] }],
  computed: { mentzer: 12.14 },
  next_tests: ["ferritin", "electrophoresis"],
  haemoglobin_limit: null,
};
const REPORT = (id: number, taken_on: string, hgb: number) => ({ id, person: "", taken_on, urgency: "watch", values: { hgb }, age: 30, male: false, pregnant: false, created_at: `${taken_on}T10:00:00Z` });

/** Rules a browser without layout can judge; contrast and size are fixed by the styles. */
async function problems() {
  const found = await axe.run(document.body, { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } });
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

describe("reading a blood test", () => {
  it("works without an account: fills an example, sends it, and says what to test next", async () => {
    const sent = server({ "/reference": REFERENCE, "/assess": ASSESSMENT }, false);
    renderApp("/");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Fill in an example" }));
    await user.type(screen.getByLabelText("Age"), "30");
    await user.click(screen.getByRole("button", { name: "Read my results" }));

    expect(await screen.findByRole("heading", { name: "What this blood test says" })).toHaveFocus();
    expect(screen.getByText("The protein in red cells that carries oxygen.")).toBeVisible(); // what a flagged test is
    expect(screen.getByText("Anaemia with small red cells")).toBeInTheDocument();
    expect(screen.getByText("Possible reasons: lack of iron or thalassaemia trait (inherited, usually harmless)")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Iron deficiency" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create a free account to keep your results" })).toBeInTheDocument();
    const body = sent.find((s) => s.url.endsWith("/assess"))!.body as { age: number; values: Record<string, unknown> };
    expect(body.age).toBe(30);
    expect(body.values.hgb).toEqual({ value: 10.2 });
    expect(await problems()).toEqual([]);
  });

  it("reads a pasted report and keeps the unit it was in", async () => {
    const sent = server({ "/reference": REFERENCE, "/assess": ASSESSMENT }, false);
    renderApp("/");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Text of your report"), "Haemoglobin 102 g/L{enter}MCV 68 fL");
    await user.click(screen.getByRole("button", { name: "Read the numbers" }));
    expect(screen.getByText("Read 2 results. Check each one against your report.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Age"), "41");
    await user.click(screen.getByRole("button", { name: "Read my results" }));
    await screen.findByRole("heading", { name: "What this blood test says" });
    expect((sent.find((s) => s.url.endsWith("/assess"))!.body as { values: unknown }).values).toEqual({ hgb: { value: 102, unit: "g/L" }, mcv: { value: 68 } });
  });

  it("asks for a number where a word was typed", async () => {
    server({ "/reference": REFERENCE }, false);
    renderApp("/");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Haemoglobin"), "low");
    await user.type(screen.getByLabelText("Age"), "30");
    await user.click(screen.getByRole("button", { name: "Read my results" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Haemoglobin must be a number.");
  });
});

describe("saved results", () => {
  it("shows how a number moved and links to every test", async () => {
    server({ "/reference": REFERENCE, "/reports/people": [""], "/reports": { items: [REPORT(2, "2026-05-01", 11.8), REPORT(1, "2026-01-01", 10.2)], total: 2 } });
    renderApp("/history");
    expect(await screen.findByText(/Haemoglobin: 10.2 on .* 11.8 on/)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /2026/ })).toHaveLength(2);
    expect(await problems()).toEqual([]);
  });

  it("needs an account", async () => {
    server({ "/auth/options": { demo: true, signup: true } }, false);
    renderApp("/history");
    expect(await screen.findByRole("heading", { name: "Sign in to Hemoscope" })).toBeInTheDocument();
  });
});

describe("accounts", () => {
  it("says what was wrong with a sign-in", async () => {
    server({ "/auth/options": { demo: true, signup: true }, "/auth/login": json({ message: "The username or password is not correct." }, 401) }, false);
    renderApp("/login");
    const user = userEvent.setup();
    expect(await screen.findByRole("button", { name: "Try the demo" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Username"), "admin");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The username or password is not correct.");
    expect(await problems()).toEqual([]);
  });

  it("still says the account was deleted after moving to the sign-in page", async () => {
    server({ "/auth/two-step": { enabled: false }, "/auth/keys": [], "/auth/delete": new Response(null, { status: 204 }) });
    renderApp("/account");
    const user = userEvent.setup();
    await screen.findByRole("button", { name: "Delete my account" });
    await user.type(screen.getAllByLabelText("Current password").at(-1)!, "a-long-enough-password");
    await user.click(screen.getByLabelText("I understand this cannot be undone"));
    await user.click(screen.getByRole("button", { name: "Delete my account" }));
    // The form shows before the address changes, and a new page clears messages: look only after both.
    await waitFor(() => expect(document.title).toBe("Sign in · Hemoscope"));
    expect(screen.getByText("Your account was deleted.")).toBeInTheDocument();
  });
});

describe("heart risk", () => {
  it("sends what was typed and says the chance in plain words", async () => {
    const answer = { risk: 0.22, measure: "cholesterol", without_smoking: 0.14, at_pressure_120: 0.17 };
    const sent = server({ "/heart/countries": ["DE", "EG"], "/heart": answer }, false);
    renderApp("/heart");
    const user = userEvent.setup();
    await user.selectOptions(await screen.findByLabelText("Country"), "DE");
    await user.type(screen.getByLabelText("Age"), "60");
    await user.type(screen.getByLabelText("Blood pressure, top number (mmHg)"), "١٥٠");
    await user.type(screen.getByLabelText("Cholesterol, total"), "213");
    await user.click(screen.getByLabelText("I smoke"));
    await user.click(screen.getByRole("button", { name: "Work out my risk" }));

    expect(await screen.findByRole("heading", { name: "Your result" })).toHaveFocus();
    expect(screen.getByText("About 22 in 100 people like you will have a heart attack or stroke in the next 10 years.")).toBeVisible();
    expect(screen.getByText("Very high")).toBeVisible();
    expect(screen.getByText("Not smoking: 14 in 100")).toBeVisible();
    expect(sent.find((s) => s.method === "POST" && s.url.endsWith("/heart"))!.body).toEqual({
      country: "DE",
      age: 60,
      sex: "female",
      pressure: 150,
      smoker: true,
      diabetes: false,
      cholesterol: { value: 213, unit: "mg/dL" },
    });
    expect(await problems()).toEqual([]);
  });
});
