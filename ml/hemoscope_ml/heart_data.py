"""Writes ``heart_params.py`` from the authors' table of recalibration numbers.

    python -m hemoscope_ml.heart_data whocvdrisk_t10_calparms_gbd_sens0.dta

The table is from https://github.com/skkceu/stata (GBD 2017 rates, the latest it holds).
"""

import sys
from pathlib import Path

import pandas as pd

YEAR = 2017
# laboratory model, then the model without; heart attack, then stroke
COLUMNS = [
    f"cal2_m{model}_{part}_{event}"
    for model in (1, 2)
    for event in ("ep_chdmi", "ep_crbv")
    for part in ("cons", "slope")
]


def build(table: pd.DataFrame, two_letter: dict[str, list[str]]) -> str:
    table = table[(table.year == YEAR) & table.gbdregid.between(1, 21)]
    rows = table[table.ccode.str.contains("GBDR")]
    lines = [
        '''"""Written by heart_data.py, not by hand: the authors' recalibration of WHO 2019, GBD 2017."""''',
        "",
        "# fmt: off",
        "# region -> male? -> constant, slope: heart attack, stroke (cholesterol model), then (BMI model)",
        "RECALIBRATION = {",
    ]
    for region, group in rows.groupby("gbdregid"):
        lines.append(f"    {int(region)}: {{")
        for male, sex in ((True, 1), (False, 2)):
            numbers = [repr(float(group[group.sex == sex].iloc[0][column])) for column in COLUMNS]
            lines.append(f"        {male}: ({', '.join(numbers[:4])},")
            lines.append(f"            {', '.join(numbers[4:])}),")
        lines.append("    },")
    lines += ["}", "", "# ISO 3166 two-letter code -> region", "COUNTRIES = {"]
    countries = table[~table.ccode.str.contains("GBDR")][["ccode", "gbdregid"]].drop_duplicates()
    found = sorted((two_letter[code][0], int(region)) for code, region in countries.itertuples(index=False))
    for first in range(0, len(found), 8):
        lines.append("    " + " ".join(f'"{code}": {region},' for code, region in found[first : first + 8]))
    return "\n".join([*lines, "}", "# fmt: on", ""])


def main() -> None:
    from babel.core import get_global  # only needed to build the file

    table = pd.read_stata(sys.argv[1], convert_categoricals=False)
    target = Path(__file__).with_name("heart_params.py")
    target.write_text(build(table, get_global("territory_aliases")), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
