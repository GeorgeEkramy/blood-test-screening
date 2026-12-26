"""Draw the figures in docs/figures from the measured results in artifacts/ and, for two of them, the data.

python -m hemoscope_ml.figures --data data/raw/nhanes
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from . import data, files
from .analytes import ANALYTES

ROOT = Path(__file__).resolve().parents[2]
# Blue and red pass the colour-blindness checks together; grey carries everything that is context.
BLUE, LIGHT, RED, GREY, INK, MUTED, GRID = (
    "#1f6fd0",
    "#8fbcf0",
    "#d93a3f",
    "#b9c0cc",
    "#161b26",
    "#545e70",
    "#e4e7ee",
)
DIVERGING = LinearSegmentedColormap.from_list("blue_grey_red", [BLUE, "#f1f1ef", RED])
NAMES = {
    "iron": "Iron deficiency",
    "vitamin_d": "Vitamin D deficiency",
    "diabetes": "Undiagnosed diabetes",
    "liver": "Liver scarring",
    "b12": "B12 deficiency",
}
VARIANTS = {"count": ("blood count only", LIGHT), "full": ("with chemistry", BLUE)}


def style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "figure.facecolor": "white",
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": GRID,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "legend.frameon": False,
            "lines.linewidth": 2,
        }
    )


def save(figure, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / f"{name}.png", metadata={"Software": None})
    plt.close(figure)


def best(target: dict) -> dict:
    return (target["variants"].get("full") or target["variants"]["count"])["metrics"]


def accuracy(meta: dict, folder: Path) -> None:
    """Every screen, offered or not, against the line it had to clear."""
    everything = meta["targets"] | meta["not_offered"]
    figure, axes = plt.subplots(figsize=(8, 4.2), layout="constrained")
    for row, (name, target) in enumerate(everything.items()):
        entries = target["variants"] | target["rejected"]
        for offset, variant in ((-0.2, "count"), (0.2, "full")):
            if variant not in entries:
                continue
            measured = entries[variant]["metrics"]
            label, colour = VARIANTS[variant]
            offered = variant in target["variants"]
            axes.barh(
                row + offset,
                measured["auc"],
                0.38,
                color=colour if offered else GREY,
                label=label if row == 0 else None,
            )
            axes.text(
                measured["auc"] + 0.008,
                row + offset,
                f"{measured['auc']:.2f}{'' if offered else ' not offered'}",
                va="center",
                fontsize=8,
            )
        if rule := target["baseline"].get("auc"):
            axes.plot(
                [rule, rule],
                [row - 0.42, row + 0.42],
                color=RED,
                linewidth=2.5,
                label="simple rule" if name == "vitamin_d" else None,
            )
    axes.set_yticks(range(len(everything)), [NAMES[name] for name in everything])
    axes.invert_yaxis()
    axes.set_xlim(0.5, 1.04)
    axes.set_xlabel("ROC AUC on a later survey round (0.5 is guessing)")
    axes.set_title("How well each screen ranks people")
    axes.legend(loc="lower center", bbox_to_anchor=(0.4, -0.3), ncols=3)
    save(figure, folder, "accuracy")


def workload(meta: dict, folder: Path) -> None:
    """Testing the same number of people as the rule doctors could use: who finds more?"""
    chosen = [(n, t) for n, t in meta["targets"].items() if "at_rule_workload" in best(t)]
    figure, axes = plt.subplots(figsize=(8, 1.3 + 0.9 * len(chosen)), layout="constrained")
    for row, (_, target) in enumerate(chosen):
        rule, screen = target["baseline"], best(target)["at_rule_workload"]
        for offset, value, colour, label in (
            (-0.2, rule["sensitivity"], GREY, "simple rule"),
            (0.2, screen["sensitivity"], BLUE, "screen"),
        ):
            axes.barh(row + offset, value * 100, 0.38, color=colour, label=label if row == 0 else None)
            axes.text(value * 100 + 1, row + offset, f"{value:.0%}", va="center", fontsize=9)
    axes.set_yticks(
        range(len(chosen)),
        [
            f"{NAMES[n]}\nrule: {t['baseline']['rule']}\n{t['baseline']['flagged']:.0%} tested"
            for n, t in chosen
        ],
        fontsize=8,
    )
    axes.invert_yaxis()
    axes.set_xlim(0, 100)
    axes.set_xlabel("of 100 people who have the problem, how many are found")
    axes.set_title("The same number of tests, more cases found")
    axes.legend(loc="lower right")
    save(figure, folder, "workload")


def small_multiples(meta: dict):
    figure, grid = plt.subplots(2, 2, figsize=(8, 6.4), layout="constrained")
    pairs = list(zip(grid.flat, meta["targets"].items(), strict=False))
    for axes in grid.flat[len(pairs) :]:
        axes.set_visible(False)
    return figure, pairs


def calibration(meta: dict, folder: Path) -> None:
    figure, pairs = small_multiples(meta)
    for axes, (name, target) in pairs:
        points = best(target)["calibration"]
        said, happened = [p["said"] * 100 for p in points], [p["happened"] * 100 for p in points]
        top = max(*said, *happened) * 1.1
        axes.plot([0, top], [0, top], color=GREY, linestyle="--", linewidth=1, label="exactly right")
        axes.plot(said, happened, color=BLUE, marker="o", label="the screen")
        axes.set_title(NAMES[name])
        axes.set_xlabel("chance it gave, %")
        axes.set_ylabel("had it, %")
    pairs[0][0].legend()
    save(figure, folder, "calibration")


def decisions(meta: dict, folder: Path) -> None:
    """Net benefit: whether acting on the screen beats testing everyone, or nobody."""
    figure, pairs = small_multiples(meta)
    for axes, (name, target) in pairs:
        curve = best(target)["decision_curve"]
        level = [p["level"] * 100 for p in curve]
        model = [p["model"] for p in curve]
        axes.plot(level, model, color=BLUE, marker="o", markersize=4, label="test those the screen picks")
        axes.plot(level, [p["test_everyone"] for p in curve], color=RED, linestyle=":", label="test everyone")
        axes.axhline(0, color=GREY, linewidth=1, label="test nobody")
        top = max(model)
        axes.set_ylim(-0.25 * top, top * 1.3)
        axes.set_title(NAMES[name])
        axes.set_xlabel("test when the chance is at least, %")
        axes.set_ylabel("net benefit")
    pairs[0][0].legend(fontsize=8)
    save(figure, folder, "decisions")


def groups(meta: dict, folder: Path) -> None:
    targets = meta["targets"]
    names = list(dict.fromkeys(g["group"] for t in targets.values() for g in best(t)["groups"]))
    table = np.full((len(names), len(targets)), np.nan)
    for column, target in enumerate(targets.values()):
        for entry in best(target)["groups"]:
            table[names.index(entry["group"]), column] = entry["auc"]
    figure, axes = plt.subplots(figsize=(7.5, 5), layout="constrained")
    axes.imshow(
        np.ma.masked_invalid(table),
        cmap=LinearSegmentedColormap.from_list("blues", ["#f1f1ef", BLUE]),
        vmin=0.5,
        vmax=1,
        aspect="auto",
    )
    axes.set_xticks(range(len(targets)), [NAMES[n].replace(" ", "\n", 1) for n in targets])
    axes.set_yticks(range(len(names)), names)
    for (row, column), value in np.ndenumerate(table):
        text = "too few" if np.isnan(value) else f"{value:.2f}"
        axes.text(
            column,
            row,
            text,
            ha="center",
            va="center",
            fontsize=8,
            color=MUTED if np.isnan(value) else "white" if value > 0.85 else INK,
        )
    axes.set_title("ROC AUC inside each group")
    save(figure, folder, "groups")


def correlation(frame, folder: Path) -> None:
    keys = [
        "hgb",
        "mcv",
        "mch",
        "rdw",
        "platelets",
        "wbc",
        "glucose",
        "alt",
        "ast",
        "albumin",
        "bmi",
        "ferritin",
        "vitamin_d",
        "hba1c",
        "stiffness",
        "b12",
    ]
    table = frame[["age", *keys]].corr(method="spearman")
    labels = ["Age", *(ANALYTES[k].name.split(" (")[0] for k in keys)]
    figure, axes = plt.subplots(figsize=(8.6, 7.6), layout="constrained")
    axes.imshow(table, cmap=DIVERGING, vmin=-1, vmax=1)
    axes.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    axes.set_yticks(range(len(labels)), labels)
    for (row, column), value in np.ndenumerate(table.to_numpy()):
        if abs(value) >= 0.15:
            axes.text(
                column,
                row,
                f"{value:.1f}",
                ha="center",
                va="center",
                fontsize=7,
                color="white" if abs(value) > 0.6 else INK,
            )
    axes.set_title("How the results move together (rank correlation, US adults)")
    save(figure, folder, "correlation")


def signal(frame, folder: Path) -> None:
    """Why a blood count can point at empty iron stores."""
    women = frame[(frame.male == 0) & (frame.age < 50) & frame.ferritin.notna()]
    empty = women.ferritin < 15
    figure, panels = plt.subplots(1, 3, figsize=(10, 3.2), layout="constrained")
    for axes, key in zip(panels, ("mcv", "rdw", "hgb"), strict=True):
        values = women[key]
        edges = np.linspace(values.quantile(0.005), values.quantile(0.995), 36)
        for mask, colour, label in ((~empty, GREY, "iron stores present"), (empty, RED, "iron stores empty")):
            axes.hist(values[mask].dropna(), edges, density=True, color=colour, alpha=0.7, label=label)
        axes.set_title(ANALYTES[key].name.split(" (")[0])
        axes.set_xlabel(ANALYTES[key].unit)
        axes.set_yticks([])
    panels[0].legend(fontsize=8)
    save(figure, folder, "signal")


def main(folder: Path, root: Path | None) -> None:
    style()
    meta = files.opened(ROOT / "artifacts" / "screens")
    for draw in (accuracy, workload, calibration, decisions, groups):
        draw(meta, folder)
    if root:
        # One of each cycle: 2017-2018 is left out because 2017-2020 already holds its people.
        rounds = sorted(p.name for p in root.iterdir() if p.is_dir() and p.name != "2017-2018")
        frame = data.load(root, rounds)
        correlation(frame, folder)
        signal(frame, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="the downloaded survey, for the two figures drawn from it")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures")
    a = parser.parse_args()
    main(a.out, a.data)
