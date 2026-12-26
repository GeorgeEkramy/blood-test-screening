# Model card: Hemoscope screens

## What they are for

Choosing **whom to send for a confirming test**. Each screen estimates, from a routine blood test, the chance that
a settling test nobody has run would be positive. The output is one of *likely*, *cannot tell* or *unlikely*, with
the chance and the inputs that moved it.

**Not for** diagnosis, treatment decisions, ruling a disease out in somebody with symptoms, children, pregnancy, or
any group outside those below.

| Screen | Settling test | Offered to | Needs at least |
|---|---|---|---|
| Iron deficiency | ferritin below 15 µg/L | women 18-49 | haemoglobin, MCV |
| Vitamin D deficiency | 25-OH vitamin D below 12 ng/mL | adults | haemoglobin and a chemistry panel |
| Undiagnosed diabetes | HbA1c 6.5% or more | adults never told they have it | haemoglobin (glucose for the chemistry model) |
| Liver scarring | elastography 8 kPa or more | adults | platelets (AST, ALT for the chemistry model) |

Vitamin B12 deficiency was tried and **is not offered**.

## Model and method

- LightGBM, one model with blood count only and one with a chemistry panel (used from 6 chemistry results).
- Missing values are left missing: a test that was not done is not guessed.
- Settings chosen by 5-fold cross-validation on the training rounds, then Platt calibration on the out-of-fold
  chances.
- *Unlikely* is below the chance that still catches 90% of cases; *likely* is above the chance that 95% of people
  without the problem stay under.
- A screen is shipped only if its **cross-validated** ROC AUC reaches 0.70. The later round plays no part in that
  decision.
- Settings: [`ml/configs/screens.yaml`](../ml/configs/screens.yaml).

## Data

NHANES, adults of 18 and over, not pregnant, with a blood count. See [data/README.md](../data/README.md).
Labels come from laboratory or elastography measurements, not from questionnaires (except that people already told
they have diabetes are left out of the diabetes screen).

## Results on a later survey round

| Screen | Inputs | Trained on (cases) | Tested on (cases) | CV AUC | Test AUC (95% interval) | Average precision |
|---|---|---|---|---|---|---|
| Iron | count | 9,011 (1,519) | 1,298 (175) | 0.873 | 0.902 (0.873-0.926) | 0.69 |
| Iron | chemistry | | | 0.897 | 0.920 (0.896-0.941) | 0.73 |
| Vitamin D | chemistry | 21,293 (1,772) | 5,765 (319) | 0.740 | 0.785 (0.759-0.809) | 0.22 |
| Diabetes | count | 48,516 (1,569) | 5,126 (152) | 0.816 | 0.810 (0.781-0.836) | 0.11 |
| Diabetes | chemistry | | | 0.948 | 0.949 (0.934-0.966) | 0.63 |
| Liver | count | 7,463 (746) | 5,267 (643) | 0.802 | 0.757 (0.737-0.777) | 0.35 |
| Liver | chemistry | | | 0.844 | 0.788 (0.769-0.807) | 0.44 |
| B12 (rejected) | chemistry | 14,157 (314) | 5,381 (106) | 0.672 | 0.683 (0.634-0.734) | 0.05 |

### What the two marks mean in practice

| Screen (best inputs) | Called *unlikely* | Cases among them missed | Called *likely* | Of those, have it |
|---|---|---|---|---|
| Iron | 55% of women | 6 of 100 | 15% | 63 of 100 |
| Vitamin D | 41% | 7 of 100 | 7% | 24 of 100 |
| Diabetes | 75% | 6 of 100 | 10% | 26 of 100 |
| Liver | 55% | 20 of 100 | 9% | 50 of 100 |

*Likely* is a reason to test, not an answer: for vitamin D and diabetes most people it names do **not** have the
problem, because the problem is rare.

### Against the rules in use

| Screen | Rule | Rule finds | Screen finds, testing as many people |
|---|---|---|---|
| Iron | test only when anaemic (15% tested) | 59 of 100 | 70 of 100 |
| Liver | FIB-4 of 1.3 or more (32% tested) | 44 of 100 | 70 of 100 |

| Screen | Rule | Rule AUC | Screen AUC |
|---|---|---|---|
| Diabetes | glucose alone | 0.91 | 0.95 |
| Vitamin D | body mass index alone | 0.57 | 0.79 |

FIB-4 was designed to find more advanced fibrosis than the 8 kPa used here, mainly in people already known to have
liver disease; in a general population it is being used outside that purpose.

## Calibration

![Calibration](figures/calibration.png)

- **Iron** and **vitamin D** run high: in the newest round, fewer people had the problem than the chance suggests.
- **Liver** runs low at the small end: a chance of 2% there was nearer 4%.
- Diabetes is close.

## Subgroups

![Results by group](figures/groups.png)

Groups with fewer than 15 cases are not scored. Weak spots, at the *unlikely* mark:

| Screen | Group | Cases still caught |
|---|---|---|
| Liver | age 18-39 | 63 of 100 (aim: 90) |
| Liver | Mexican American | 67 of 100 |
| Liver | other, including Asian | 71 of 100 |
| Vitamin D | age 60+ | 78 of 100 |

So an *unlikely* for liver scarring in a younger person means little.

## Limits and risks

- One country's population, laboratories and machines. **Not validated anywhere else.** Vitamin D, diabetes and
  iron all differ between populations, so both ranking and calibration should be checked locally before any
  clinical use.
- Ethnicity is not an input.
- Iron is limited to women 18-49 because the test round measured ferritin in nobody else. 15 µg/L is the World Health Organization's
  limit for healthy adults. It is strict, and some clinical guidelines use higher ones, so early deficiency is missed.
- A laboratory that reports different units or uses a different analyser can shift results.
- **Automation risk:** a person may read *unlikely* as "healthy". The app says it is not, and shows the chance
  next to the word.

## Heart risk: not a model of this project

The 10-year heart attack and stroke risk is the World Health Organization's published equations (Kaptoge et al.,
2019), recalibrated by their authors to 21 regions with 2017 rates. This project checks that it computes them
as printed (2,100 of 2,100 chart cells for one region); it has not validated how well they predict for any
person or population. Rates have moved since 2017, and regions hide differences between their countries.

## Reproduce

```bash
python -m hemoscope_ml.download --out data/raw/nhanes
python -m hemoscope_ml.train --data data/raw/nhanes
python -m hemoscope_ml.figures --data data/raw/nhanes
```

Model files carry a SHA-256 in `artifacts/screens/`; the service refuses to load one that does not match.
