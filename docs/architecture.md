# Architecture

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

A PDF or pasted report is read **in the browser**. Only the numbers the person has seen and kept are sent.

## One reading, two kinds of answer

```mermaid
sequenceDiagram
    participant W as Web app
    participant A as API
    participant R as Rules
    participant M as Screens
    W->>A: POST /api/v1/assess (age, sex, values and units)
    A->>A: convert to one unit per test, refuse impossible numbers
    A->>R: what the numbers show
    R-->>A: findings, possible causes, tests that tell them apart
    A->>M: what nobody has measured yet
    M-->>A: chance, likely / cannot tell / unlikely, what moved it
    A-->>W: codes and numbers, no sentences
    W->>W: say it in the reader's language
```

The two are kept apart on purpose:

| | Written rules | Screening models |
|---|---|---|
| Answers | What does a result I have mean? | Which test should I ask for that I do not have? |
| Source | Published limits and formulas (WHO, ADA, CKD-EPI, FIB-4) | People who had both the routine and the settling test |
| Can be wrong how | A limit that does not fit this person | A chance, not a fact |
| Silent for | Nothing | Pregnancy, groups it was never checked on, a test already given |

## Code layout

```text
ml/hemoscope_ml/    what the project knows
  analytes.py       the one list of tests: units, ranges, plausible limits, LOINC codes
  rules.py          the written reading
  heart.py          WHO's 10-year heart and stroke risk; heart_params.py is written by heart_data.py
  features.py       the inputs, identical in training and serving
  train.py          cross-validation, calibration, thresholds, measuring on a later round
  predict.py        serving the screens
  assess.py         rules and screens together
backend/app/        domain -> services -> infrastructure -> api, dependencies pointing inwards
frontend/src/       React, one page per task, ten languages
```

## Design decisions

- **One catalogue of tests.** Units, ranges and LOINC codes are written once; training, the API, the FHIR
  endpoint and the form all read them.
- **The server returns codes, not sentences**, so ten languages never drift apart in meaning.
- **Stored values are encrypted** (Fernet) and findings are recomputed when read, so a saved test benefits
  from a corrected rule.
- **Model files are LightGBM text**, with a SHA-256 each. Nothing is unpickled.
- **Replicas hold no state.** Sessions live in the database and limits in Redis, so any replica can answer.
