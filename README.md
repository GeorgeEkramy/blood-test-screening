# Hemoscope

**Type or paste a routine blood test. See what it shows, what may be hiding, and which test to ask for next.**

[![CI](https://github.com/GeorgeEkramy/blood-test-screening/actions/workflows/ci.yml/badge.svg)](https://github.com/GeorgeEkramy/blood-test-screening/actions/workflows/ci.yml)
[![Security](https://github.com/GeorgeEkramy/blood-test-screening/actions/workflows/security.yml/badge.svg)](https://github.com/GeorgeEkramy/blood-test-screening/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Try it: <https://hemoscope-blood-test.vercel.app>**: reading a test needs no account, and
[*Try the demo*](https://hemoscope-blood-test.vercel.app/login) opens made-up saved tests and the admin screens.

> **Not a medical device.** It suggests which test is worth asking a doctor about. It does not diagnose, and
> it never says that somebody is healthy.

![A walkthrough of Hemoscope: a pasted report is read, its results show what may be hiding and which test to ask for, heart risk is worked out, saved results are compared over time, the measured figures are shown, and a test is read in Arabic in the dark theme](docs/demo.webp)

[The same in full quality (MP4, about a minute)](docs/demo.mp4). Recorded from the live site by
[`deploy/record_demo.py`](deploy/record_demo.py); record it again when the app changes.

![A blood test read: what it shows, which tests to ask for, and what may be hiding](docs/screenshots/result.png)

| Over time | In Arabic, right to left | On a phone |
|---|---|---|
| <img src="docs/screenshots/history.png" alt="Haemoglobin over four saved tests"> | <img src="docs/screenshots/result-arabic.png" alt="The same reading in Arabic"> | <img src="docs/screenshots/phone.png" alt="The reading on a small screen" width="200"> |

## Contents

- [The problem](#the-problem)
- [Who it is for](#who-it-is-for)
- [What it does](#what-it-does)
- [How good is it](#how-good-is-it)
- [Heart risk](#heart-risk)
- [The data](#the-data)
- [Run it](#run-it)
- [API](#api)
- [Security and privacy](#security-and-privacy)
- [Scale and cloud](#scale-and-cloud)
- [Languages and accessibility](#languages-and-accessibility)
- [Tests](#tests)
- [Limits](#limits)

## The problem

A blood count is cheap and ordered all the time. It holds hints that are easy to miss: empty iron stores
change the size of red cells **before** haemoglobin falls low enough to be called anaemia. The usual habit,
"check iron only if anaemic", finds well under two thirds of the people who lack it.

## Who it is for

| Person | What they get |
|---|---|
| Somebody holding their own lab report | Plain words in their language, and what to ask the doctor for |
| Family doctor or clinic | A short list of which confirming tests are worth ordering |
| Clinic software | The same reading over a FHIR R4 endpoint |
| Anyone tracking a condition | Saved tests and a chart of each number over time |

## What it does

```mermaid
flowchart LR
    in["Blood test<br/>typed or pasted"] --> rules["Written rules<br/>anaemia type, kidney, liver,<br/>sugar, urgent results"]
    in --> screens["Screening models<br/>iron, diabetes,<br/>liver, vitamin D"]
    rules --> out["What it shows<br/>possible reasons"]
    screens --> out2["likely · cannot tell · unlikely"]
    out --> next["Which test to ask for next"]
    out2 --> next
```

- **Reads a PDF or a pasted report** in the browser, with English and Arabic test names and either system of
  units. The file never leaves the device.
- **Says what a pattern can mean** and which test tells the possibilities apart (for small red cells: ferritin,
  then haemoglobin electrophoresis, because thalassaemia trait is common and iron would not help it).
- **Estimates what nobody measured**, and says "cannot tell" when it cannot.
- **Explains itself**: which inputs moved each estimate, and how common the problem was in the test group.
- **Says what each result is**, in one plain sentence, beside the ones outside the usual range.
- **Flags results that cannot wait.**
- **Reminds you** to test again: a calendar file, made on your device.
- **Moves the anaemia limit** for pregnancy (by trimester), smoking and the altitude you live at, with the
  World Health Organization's 2024 tables.
- **Keeps a history** if you want an account; reading a test needs none.
- **Says whether a change is real**: two results are compared against how much that test moves on its own in
  one healthy person (the reference change value).
- **Estimates 10-year heart and stroke risk** for ages 40 to 80, for any of 195 countries.

## How good is it

Each screen was tuned on older survey rounds and measured **once** on a later round it never saw.

| Screen | From a blood count | With chemistry | Simple rule it is compared with |
|---|---|---|---|
| Iron deficiency (women 18-49) | 0.90 | **0.92** | only if anaemic |
| Undiagnosed diabetes | 0.81 | **0.95** | glucose alone, 0.91 |
| Liver scarring | 0.76 | **0.79** | FIB-4 score, 0.60 |
| Vitamin D deficiency | not offered | **0.79** | body mass index alone, 0.57 |
| Vitamin B12 deficiency | not offered | not offered | best attempt 0.68 |

ROC AUC: the chance that a person with the problem is ranked above one without it (0.5 is guessing).

![How well each screen ranks people](docs/figures/accuracy.png)

**Testing the same number of people as the usual rule, how many more are found?**

![Cases found by the rule and by the screen](docs/figures/workload.png)

<details>
<summary>Are the chances it gives true? Is acting on it better than testing everybody? Does it work for every group?</summary>

![Calibration](docs/figures/calibration.png)
![Decision curves](docs/figures/decisions.png)
![Results by group](docs/figures/groups.png)

</details>

Honest reading of these:

- Chances run **high** for iron and vitamin D in the newest round, and **low** at the small end for liver
  scarring: the order of people holds, the percentages are rough.
- The liver screen misses about a third of cases in people under 40.
- Without a glucose result the diabetes screen is a weak hint.
- Vitamin D and liver estimates are useful for deciding whom to test, not for deciding anything else.
- B12 cannot be seen in these results, so the app does not pretend to.

Full detail: [model card](docs/model-card.md) · [notebooks](notebooks/).

## Heart risk

The chance of a heart attack or stroke in the next 10 years, with the
[World Health Organization's 2019 equations](https://doi.org/10.1016/S2214-109X(19)30318-3): age, sex, blood
pressure, smoking, and either total cholesterol and diabetes, or body mass index. They are not a model of this
project. The country chooses which of WHO's 21 regions' rates apply.

**Checked against WHO's printed charts:** all 2,100 cells of the two charts for North Africa and the Middle
East (with and without cholesterol) come out exactly as printed.

It applies to people who have not already had a heart attack or stroke.

![A 10-year heart risk shown as 24 people out of 100](docs/screenshots/heart.png)

## The data

[NHANES](https://wwwn.cdc.gov/nchs/nhanes/), the US health survey, is one of the few public sources where the
**same person** has a routine blood test and the expensive settling test.

| Screen | Label | Trained on | Tested on |
|---|---|---|---|
| Iron | ferritin | 2003-2010, 2015-2020 | 2021-2023 |
| Vitamin D | 25-OH vitamin D | 2011-2018 | 2021-2023 |
| Diabetes | HbA1c, previously undiagnosed | 1999-2020 | 2021-2023 |
| Liver | elastography | 2017-2020 | 2021-2023 |
| B12 | B12 | 2003-2012 | 2013-2014 |

Two traps are handled in code: the 2017-2020 file **contains** the 2017-2018 round under new ID numbers, and the
newest round measured ferritin only in women of 18-49. See [data/README.md](data/README.md).

| Why a blood count can point at empty iron stores | How the results move together |
|---|---|
| ![Red cell size and width](docs/figures/signal.png) | ![Correlation heatmap](docs/figures/correlation.png) |

## Run it

With Docker (three API replicas behind nginx, PostgreSQL, Redis):

```bash
cp .env.example .env   # fill in the three secrets: openssl rand -hex 32
docker compose up --build
# http://localhost:8080
```

For development:

```bash
pip install -e ".[train,dev]"
uvicorn --factory app.main:create_app --reload   # API on :8000
cd frontend && npm ci && npm run dev             # web app on :5173
```

Reproduce the models:

```bash
python -m hemoscope_ml.download --out data/raw/nhanes
python -m hemoscope_ml.train --data data/raw/nhanes
python -m hemoscope_ml.figures --data data/raw/nhanes
```

## API

| Method and path | Sign-in | What |
|---|---|---|
| `POST /api/v1/assess` | none | Read a blood test. Nothing is stored |
| `GET /api/v1/reference` | none | Tests, units, usual ranges, LOINC codes |
| `GET /api/v1/model` | none | Measured results of every screen |
| `POST /api/v1/heart` | none | 10-year heart and stroke risk. Nothing is stored |
| `GET /api/v1/heart/countries` | none | Countries it has figures for |
| `POST /api/v1/fhir/assess` | session or API key | FHIR R4 Bundle in, RiskAssessment and DetectedIssue out |
| `/api/v1/reports` | session | Save, list, export (CSV), delete |

```bash
curl -s http://localhost:8080/api/v1/assess -H 'Content-Type: application/json' -d '{
  "age": 30, "sex": "female",
  "values": {"hgb": {"value": 102, "unit": "g/L"}, "mcv": {"value": 68}, "rbc": {"value": 5.6}}}'
```

```json
{"urgency": "watch",
 "findings": [{"code": "anaemia_small",
               "causes": ["thalassaemia_trait", "iron_deficiency", "chronic_disease"],
               "tests": ["ferritin", "electrophoresis"]}],
 "computed": {"mentzer": 12.14}, "next_tests": ["ferritin", "electrophoresis"], "...": "..."}
```

## Security and privacy

- Reading a test **stores nothing**, and request bodies never reach the logs.
- Saved values are **encrypted at rest**; each account sees only its own, administrators included.
- The optional **public demo** shows made-up tests and can save or delete nothing, because every visitor shares it.
- Argon2id passwords, rotating refresh tokens in `HttpOnly` cookies, optional two-step sign-in (TOTP),
  recovery codes, scoped API keys, audit log.
- Rate limits per address and per user, counted across instances (in Redis, or in the database where there is
  none); 1 MB body cap; strict Content-Security-Policy.
- CI runs CodeQL, Bandit, `pip-audit`, `npm audit`, gitleaks, Trivy, Checkov and an OWASP ZAP scan.

[Threat model](docs/security/threat-model.md) · [Review checklist](docs/security/code-review-checklist.md) ·
[Report a vulnerability](SECURITY.md)

## Scale and cloud

```mermaid
flowchart LR
    person([Person]) -->|types or pastes| web[React web app]
    clinic([Clinic software]) -->|FHIR R4 bundle| api
    web -->|values only| api[FastAPI]
    subgraph server[API replica, stateless]
        api --> rules[written rules]
        api --> screens[screening models]
    end
    api -->|saved tests, encrypted| db[(PostgreSQL)]
    api -->|rate-limit counters| redis[(Redis)]
    train[training job] -->|sealed model files| screens
```

The API holds no state, so it scales by adding replicas. CI kills one during a run and checks that the site
stays up. A [load test](loadtest/) with 30 clients sending without pause, on a 4-vCPU GitHub runner:

| API replicas | Requests per second | 95 % answered within | Failed requests |
|---|---|---|---|
| 1 | 95 | 680 ms | 0 of 8,525 |
| 3 | 218 | 280 ms | 0 of 19,440 |

Every replica shared the same four processors, so this shows that replicas add capacity, not what a cloud
deployment would reach.

Terraform for [AWS](infra/aws) (ECS Fargate, ALB, WAF, RDS, ElastiCache), [Azure](infra/azure) (Container
Apps, Front Door, PostgreSQL) and [GCP](infra/gcp) (Cloud Run, Cloud Armor, Cloud SQL), each checked by
`terraform test` against mocked providers. See [infra/README.md](infra/README.md).

## Languages and accessibility

English, العربية, Deutsch, Español, Français, हिन्दी, Italiano, Português, Русский, 中文, with right-to-left
layout for Arabic. Audited in CI against the WCAG 2.2 A, AA and AAA rules that a machine can check, down to a
320 px screen, in light and dark themes. That does not replace testing with a screen reader by a person.

Reading a blood test has no country setting: what differs between countries there is the **unit** on the report,
and each result has its own unit selector. The heart risk estimate does depend on where a person lives, so it
asks, and lists every country the World Health Organization's equations cover.

## Tests

```bash
ruff check . && ruff format --check .
PYTHONPATH=backend:ml pytest
cd frontend && npx tsc --noEmit && npx eslint . && npx vitest run
python deploy/smoke_test.py http://localhost:8080      # a running site, over HTTP
python deploy/a11y_audit.py http://localhost:8080 frontend/node_modules/axe-core/axe.min.js
python deploy/record_demo.py                              # record the README's video from the live site
```

## Limits

- Learnt from adults in the United States. **Not validated** on any other population or laboratory.
- Not for children or pregnancy (the screens switch off; the anaemia limit changes).
- Usual ranges are typical adult ones; the range printed on your report takes precedence.
- Not certified as a medical device.

[Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md) · [MIT licence](LICENSE)
