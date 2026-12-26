"""One row per person from the downloaded survey rounds, in the names and units of `analytes`."""

from pathlib import Path

import numpy as np
import pandas as pd

from .analytes import ANALYTES

# 2017-2020 contains the 2017-2018 participants under new numbers: using both would count them twice,
# and put the same person in training and test.
OVERLAPPING = {"2017-2018", "2017-2020"}
ABOUT = {
    "age": "RIDAGEYR",
    "sex": "RIAGENDR",  # 1 male, 2 female
    "pregnant": "RIDEXPRG",  # 1 yes
    "ethnicity": "RIDRETH1",  # only to report results by group, never a model input
    "told_diabetes": "DIQ010",  # 1 yes
    "scan_status": "LUAXSTAT",  # 1 complete liver scan
}
NEEDED = set(ABOUT.values()) | {name for a in ANALYTES.values() for name, _ in a.columns}


def one_round(folder: Path) -> pd.DataFrame:
    raw = pd.DataFrame(index=pd.Index([], name="SEQN"))
    for path in sorted(folder.glob("*.parquet")):
        table = pd.read_parquet(path)
        columns = [c for c in table.columns if c in NEEDED and c not in raw.columns]
        if "SEQN" in table.columns and columns:
            raw = raw.join(table.drop_duplicates("SEQN").set_index("SEQN")[columns], how="outer")
    out = pd.DataFrame(index=raw.index)
    for name, column in ABOUT.items():
        out[name] = raw.get(column, np.nan)
    for key, analyte in ANALYTES.items():
        values = pd.Series(np.nan, index=raw.index)
        for column, factor in analyte.columns:
            if column in raw.columns:
                values = values.fillna(pd.to_numeric(raw[column], errors="coerce") * factor)
        out[key] = values
    out.loc[out.scan_status != 1, "stiffness"] = np.nan
    out["male"] = (out.sex == 1).astype(float)
    out["round"] = folder.name
    return out


def load(root: Path, rounds: list[str]) -> pd.DataFrame:
    """Adults who were not pregnant, from the rounds named."""
    if set(rounds) >= OVERLAPPING:
        raise ValueError("2017-2018 and 2017-2020 share people: use one of them")
    frame = pd.concat([one_round(root / name) for name in rounds], ignore_index=True)
    return frame[(frame.age >= 18) & (frame.pregnant != 1) & frame.hgb.notna()].reset_index(drop=True)
