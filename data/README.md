# Data

The data is not committed. One command fetches it (158 tables, 24 MB, no account needed):

```bash
python -m hemoscope_ml.download --out data/raw/nhanes
```

## Source

The [National Health and Nutrition Examination Survey](https://wwwn.cdc.gov/nchs/nhanes/) (NHANES) of the US
Centers for Disease Control and Prevention: a sample of the US population, examined and blood-tested in
two-year rounds from 1999. The download takes a parquet copy of the public CDC files
([jamesjiadazhan/NHANES](https://huggingface.co/datasets/jamesjiadazhan/NHANES), CC0) whose index names the CDC
file behind every table.

[`nhanes-manifest.json`](nhanes-manifest.json) records, for every table used, its round, the CDC address and the
SHA-256 of the file the published models were trained on.

The National Center for Health Statistics asks that these data be used for statistical analysis only, and that
nobody try to identify a participant.

## What each screen learns from

| Screen | Settling test (the label) | Learnt from | Measured once on |
|---|---|---|---|
| Iron deficiency (women 18-49) | ferritin below 15 µg/L | 2003-2010, 2015-2020 | 2021-2023 |
| Vitamin D deficiency | 25-OH vitamin D below 12 ng/mL | 2011-2018 | 2021-2023 |
| Undiagnosed diabetes | HbA1c 6.5% or more | 1999-2020 | 2021-2023 |
| Liver scarring | elastography 8 kPa or more | 2017-2020 | 2021-2023 |
| Vitamin B12 (not offered) | B12 below 200 pg/mL | 2003-2006, 2011-2012 | 2013-2014 |

Adults of 18 and over who were not pregnant and had a blood count.

## Two traps

- **2017-2020 contains 2017-2018** under new ID numbers. The loader refuses to load both.
- **2021-2023 measured ferritin in women of 18-49 only**, so the iron screen is limited to them.

Both are shown in [notebooks/01_data.ipynb](../notebooks/01_data.ipynb).

## Heart risk numbers

`ml/hemoscope_ml/heart_params.py` holds no patient data: it is the authors' recalibration of the WHO 2019
equations to 21 regions (GBD 2017 rates), and which region each of 195 countries is in. Rebuild it from their
table:

```bash
curl -LO https://raw.githubusercontent.com/skkceu/stata/main/whocvdrisk_t10_calparms_gbd_sens0.dta
python -m hemoscope_ml.heart_data whocvdrisk_t10_calparms_gbd_sens0.dta
```
