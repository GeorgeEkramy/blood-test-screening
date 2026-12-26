"""Train the screens and measure each one once on a newer survey round.

python -m hemoscope_ml.train --data data/raw/nhanes
"""

import argparse
import gzip
import itertools
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from . import data, features, files, rules

ROOT = Path(__file__).resolve().parents[2]
ETHNICITY = {1: "Mexican American", 2: "other Hispanic", 3: "White", 4: "Black", 5: "other, including Asian"}


def population(root: Path, rounds: list[str], spec: dict) -> tuple[pd.DataFrame, np.ndarray]:
    """The people who had the settling test, and who of them had the problem."""
    frame = data.load(root, rounds)
    frame = frame[frame[spec["test"]].notna()]
    if only := spec.get("only"):
        frame = frame[
            [features.applies(only, age, male) for age, male in zip(frame.age, frame.male, strict=True)]
        ]
    if spec.get("undiagnosed_only"):
        frame = frame[frame.told_diabetes != 1]
    value = frame[spec["test"]]
    y = (value < spec["below"]) if "below" in spec else (value >= spec["from"])
    return frame.reset_index(drop=True), y.to_numpy(int)


def cross_validate(x, y, params: dict, settings: dict):
    """Out-of-fold raw scores and the number of rounds that suited the folds."""
    oof, rounds = np.zeros(len(y)), []
    folds = StratifiedKFold(settings["folds"], shuffle=True, random_state=settings["seed"])
    for train, valid in folds.split(x, y):
        booster = lgb.train(
            params,
            lgb.Dataset(x[train], y[train]),
            settings["max_rounds"],
            valid_sets=[lgb.Dataset(x[valid], y[valid])],
            callbacks=[lgb.early_stopping(settings["patience"], verbose=False)],
        )
        oof[valid] = booster.predict(x[valid], num_iteration=booster.best_iteration, raw_score=True)
        rounds.append(booster.best_iteration)
    return oof, int(np.median(rounds))


def tune(x, y, settings: dict):
    best = None
    for combo in itertools.product(*settings["grid"].values()):
        params = (
            settings["lightgbm"]
            | dict(zip(settings["grid"], combo, strict=True))
            | {"seed": settings["seed"]}
        )
        oof, rounds = cross_validate(x, y, params, settings)
        score = roc_auc_score(y, oof)
        if best is None or score > best[0]:
            best = (score, params, rounds, oof)
    return best


def marks(p: np.ndarray, y: np.ndarray, settings: dict) -> tuple[float, float]:
    low = float(np.quantile(p[y == 1], 1 - settings["sensitivity"]))
    high = float(np.quantile(p[y == 0], settings["specificity"]))
    return low, max(low, high)


def at(flagged: np.ndarray, y: np.ndarray) -> dict:
    """What flagging these people would have found."""
    true = int((flagged & (y == 1)).sum())
    return {
        "flagged": round(float(flagged.mean()), 4),
        "sensitivity": round(true / max(int(y.sum()), 1), 4),
        "specificity": round(float((~flagged[y == 0]).mean()), 4),
        "ppv": round(true / max(int(flagged.sum()), 1), 4),
    }


def interval(y, p, seed: int, draws: int = 500) -> list[float]:
    """95% bootstrap interval of the AUC."""
    random = np.random.default_rng(seed)
    scores = []
    while len(scores) < draws:
        pick = random.integers(0, len(y), len(y))
        if 0 < y[pick].sum() < len(y):
            scores.append(roc_auc_score(y[pick], p[pick]))
    return [round(float(v), 3) for v in np.quantile(scores, [0.025, 0.975])]


def calibration(p: np.ndarray, y: np.ndarray, bins: int = 8) -> list[dict]:
    order = np.argsort(p)
    groups = [g for g in np.array_split(order, bins) if len(g)]
    return [
        {"said": round(float(p[g].mean()), 4), "happened": round(float(y[g].mean()), 4), "people": len(g)}
        for g in groups
    ]


def decision_curve(p: np.ndarray, y: np.ndarray) -> list[dict]:
    """Net benefit of testing those above each level, against testing everyone."""
    out = []
    for level in (0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5):
        weight = level / (1 - level)
        flagged = p >= level
        model = ((flagged & (y == 1)).sum() - weight * (flagged & (y == 0)).sum()) / len(y)
        everyone = y.mean() - weight * (1 - y.mean())
        out.append(
            {"level": level, "model": round(float(model), 4), "test_everyone": round(float(everyone), 4)}
        )
    return out


def groups(frame: pd.DataFrame, y: np.ndarray, p: np.ndarray, low: float) -> list[dict]:
    """The same measures inside each group: a screen that works only for some is not one that works."""
    cuts = {
        "women": frame.male == 0,
        "men": frame.male == 1,
        "age 18-39": frame.age < 40,
        "age 40-59": (frame.age >= 40) & (frame.age < 60),
        "age 60+": frame.age >= 60,
    } | {name: frame.ethnicity == code for code, name in ETHNICITY.items()}
    out = []
    for name, mask in cuts.items():
        mask = mask.to_numpy()
        cases = int(y[mask].sum())
        if cases < 15 or cases == mask.sum():
            continue  # too few to say anything
        out.append(
            {
                "group": name,
                "people": int(mask.sum()),
                "cases": cases,
                "auc": round(float(roc_auc_score(y[mask], p[mask])), 3),
                "sensitivity_at_low": round(float((p[mask][y[mask] == 1] >= low).mean()), 3),
            }
        )
    return out


def baseline(name: str, frame: pd.DataFrame, y: np.ndarray) -> dict:
    """The simple rule a screen has to beat to be worth having."""
    if name == "iron":
        limit = np.where(frame.male == 1, rules.limits("hgb", True)[0], rules.limits("hgb", False)[0])
        return {"rule": "test only when anaemic", **at((frame.hgb < limit).to_numpy(), y)}
    if name == "b12":
        return {"rule": "test only when red cells are large", **at((frame.mcv > 100).to_numpy(), y)}
    if name == "liver":
        score = features.fib4(frame.age, frame.ast, frame.alt, frame.platelets)
        known = score.notna().to_numpy()
        return {
            "rule": "FIB-4 of 1.3 or more",
            "auc": round(float(roc_auc_score(y[known], score[known])), 3),
            **at((score >= 1.3).to_numpy()[known], y[known]),
        }
    column = {"diabetes": "glucose", "vitamin_d": "bmi"}[name]
    known = frame[column].notna().to_numpy()
    return {"rule": f"{column} alone", "auc": round(float(roc_auc_score(y[known], frame[column][known])), 3)}


def train_one(root: Path, name: str, spec: dict, settings: dict, out: Path) -> dict:
    old, y = population(root, spec["train"], spec)
    new, test_y = population(root, spec["test_rounds"], spec)
    result = {
        "test": spec["test"],
        "definition": {k: spec[k] for k in ("below", "from") if k in spec},
        "only": spec.get("only", {}),
        "trained_on": {"people": len(y), "cases": int(y.sum()), "rounds": spec["train"]},
        "tested_on": {"people": len(test_y), "cases": int(test_y.sum()), "rounds": spec["test_rounds"]},
        "usual": round(float(test_y.mean()), 4),
        "baseline": baseline(name, new, test_y),
        "variants": {},
        "rejected": {},
    }
    for variant in features.VARIANTS:
        x, test_x = features.table(old, variant), features.table(new, variant)
        cv_auc, params, rounds, oof = tune(x, y, settings)
        platt = LogisticRegression(C=1e6).fit(oof.reshape(-1, 1), y)
        slope, shift = float(platt.coef_[0, 0]), float(platt.intercept_[0])
        squash = lambda raw, a=slope, b=shift: 1 / (1 + np.exp(-(a * raw + b)))  # noqa: E731
        low, high = marks(squash(oof), y, settings)
        booster = lgb.train(params, lgb.Dataset(x, y), rounds)
        p = squash(booster.predict(test_x, raw_score=True))
        measured = {
            "cv_auc": round(float(cv_auc), 3),
            "auc": round(float(roc_auc_score(test_y, p)), 3),
            "auc_interval": interval(test_y, p, settings["seed"]),
            "average_precision": round(float(average_precision_score(test_y, p)), 3),
            "at_low": at(p >= low, test_y),
            "at_high": at(p >= high, test_y),
            "calibration": calibration(p, test_y),
            "decision_curve": decision_curve(p, test_y),
            "groups": groups(new, test_y, p, low),
        }
        if share := result["baseline"].get("flagged"):
            # Testing as many people as the simple rule does, how much more is found?
            measured["at_rule_workload"] = at(p >= np.quantile(p, 1 - share), test_y)
        entry = {
            "needs": spec["needs"][variant],
            "calibration": [slope, shift],
            "low": round(low, 5),
            "high": round(high, 5),
            "rounds": rounds,
            "params": {k: params[k] for k in settings["grid"]},
            "metrics": measured,
        }
        shipped = cv_auc >= settings["ship_if_cv_auc_at_least"]
        result["variants" if shipped else "rejected"][variant] = entry
        if shipped:
            path = out / f"{name}-{variant}.txt.gz"
            path.write_bytes(gzip.compress(booster.model_to_string().encode(), mtime=0))
        print(
            f"{name:10} {variant:5} cv {cv_auc:.3f}  test {measured['auc']:.3f} {measured['auc_interval']}  "
            f"{'shipped' if shipped else 'rejected'}",
            flush=True,
        )
    return result


def main(root: Path, out: Path, settings: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    trained = {name: train_one(root, name, spec, settings, out) for name, spec in settings["targets"].items()}
    shipped = {name: r for name, r in trained.items() if r["variants"]}
    meta = {
        "min_chemistry": settings["min_chemistry"],
        "targets": shipped,
        "not_offered": {name: r for name, r in trained.items() if name not in shipped},
    }
    files.seal(
        out, meta, [f"{name}-{variant}.txt.gz" for name, r in shipped.items() for variant in r["variants"]]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "screens")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "screens.yaml")
    a = parser.parse_args()
    main(a.data, a.out, yaml.safe_load(a.config.read_text(encoding="utf-8")))
