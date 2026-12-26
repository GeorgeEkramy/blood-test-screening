"""Serving the screens: how likely a problem is that nobody has tested for, and why."""

import gzip
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import features, files


@dataclass(frozen=True)
class Screen:
    target: str  # what is being looked for
    test: str  # the test that would settle it
    probability: float
    band: str  # unlikely, uncertain or likely
    usual: float  # how common it was in the people the model was tested on
    variant: str  # count (blood count only) or full
    reasons: list[tuple[str, float]]  # input and how far it moved the answer (log-odds), largest first


class Screens:
    """One booster per target and variant, with its calibration and two marks from `meta.json`."""

    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.boosters = {
            (target, variant): lgb.Booster(
                model_str=gzip.decompress((folder / f"{target}-{variant}.txt.gz").read_bytes()).decode()
            )
            for target, spec in self.meta["targets"].items()
            for variant in spec["variants"]
        }

    def _variant(self, spec: dict, values: dict) -> str | None:
        """The richest model this person has enough values for."""
        chemistry = sum(key in values for key in features.CHEMISTRY)
        for variant in ("full", "count"):
            enough = variant == "count" or chemistry >= self.meta["min_chemistry"]
            offered = spec["variants"].get(variant)
            if offered and enough and set(offered["needs"]) <= values.keys():
                return variant
        return None

    def assess(self, values: dict[str, float], age: float, male: bool) -> list[Screen]:
        row = pd.DataFrame([values | {"age": age, "male": float(male)}])
        out = []
        for target, spec in self.meta["targets"].items():
            if spec["test"] in values:
                continue  # it has been measured: the rules read the result itself
            if not features.applies(spec.get("only", {}), age, male):
                continue  # never checked on people like this one
            variant = self._variant(spec, values)
            if variant is None:
                continue
            settings, booster = spec["variants"][variant], self.boosters[target, variant]
            x = features.table(row, variant)
            raw = float(booster.predict(x, raw_score=True, num_threads=1)[0])
            slope, shift = settings["calibration"]
            probability = float(1 / (1 + np.exp(-(slope * raw + shift))))
            low, high = settings["low"], settings["high"]
            band = "likely" if probability >= high else "unlikely" if probability < low else "uncertain"
            moved = booster.predict(x, pred_contrib=True, num_threads=1)[0][:-1] * slope
            reasons = [
                (name, round(float(moved[i]), 3))
                for i, name in enumerate(features.VARIANTS[variant])
                if not np.isnan(x[0, i])
            ]
            reasons.sort(key=lambda r: -abs(r[1]))
            out.append(Screen(target, spec["test"], probability, band, spec["usual"], variant, reasons[:4]))
        return sorted(out, key=lambda s: -s.probability / max(s.usual, 1e-6))
