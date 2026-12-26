"""Fetch the NHANES tables the models learn from, and record where each came from.

python -m hemoscope_ml.download --out data/raw/nhanes

The source is a parquet copy of the public CDC files (CC0): huggingface.co/datasets/jamesjiadazhan/NHANES.
Its index names the CDC file behind every table. Downloads are anonymous.
"""

import argparse
import hashlib
import io
import json
import re
import urllib.request
from pathlib import Path

import pandas as pd

BASE = "https://huggingface.co/datasets/jamesjiadazhan/NHANES/resolve/{revision}/"
WANTED = (
    r"complete blood count|ferritin|transferrin|iron|folate|b12|methylmalonic|vitamin d|glycohemoglobin"
    r"|biochemistry profile|c-reactive|thyroid|fasting glucose|^demographic|body measures"
    r"|elastography|^diabetes$"
)
NOT_WANTED = r"second exam|urine|surplus|pregnant women|dietary|supplement|questionnaire"


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as answer:  # noqa: S310  # nosec B310 (a fixed https host)
        return answer.read()


def wanted(index: pd.DataFrame) -> pd.DataFrame:
    # Questionnaire holds one table we need: who was already told they have diabetes.
    tables = index[index.component.isin(["Laboratory", "Demographics", "Examination", "Questionnaire"])]
    label = tables.label.fillna("").str.strip()
    keep = label.str.contains(WANTED, flags=re.I) & ~label.str.contains(NOT_WANTED, flags=re.I)
    return tables[keep]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--revision", default="main", help="commit of the data set, to repeat a download")
    args = parser.parse_args()
    base = BASE.format(revision=args.revision)

    index = pd.read_parquet(io.BytesIO(fetch(base + "metadata/FILES.parquet")))
    manifest = []
    for row in wanted(index).itertuples():
        # Names come from a downloaded index: keep them inside the output folder.
        if not re.fullmatch(r"[0-9]{4}-[0-9]{4}", row.cycle) or not re.fullmatch(r"\w+", row.file):
            raise ValueError(f"unexpected name in the index: {row.cycle}/{row.file}")
        target = args.out / row.cycle / f"{row.file}.parquet"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fetch(base + row.path))
        manifest.append(
            {
                "cycle": row.cycle,
                "file": row.file,
                "label": " ".join(row.label.split()),
                "source": row.source_url,
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            }
        )
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    size = sum(f.stat().st_size for f in args.out.rglob("*.parquet")) / 1e6
    print(f"{len(manifest)} tables, {size:.1f} MB in {args.out}")


if __name__ == "__main__":
    main()
