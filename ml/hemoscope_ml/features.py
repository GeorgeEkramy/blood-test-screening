"""What the models see. Built the same way in training and serving."""

import numpy as np
import pandas as pd

from .analytes import keys

COUNT = keys("count")
CHEMISTRY = keys("chemistry")
PERSON = ["age", "male", "bmi"]


def _ratio(top, bottom):
    return top / bottom.where(bottom > 0)


def egfr(creatinine, age, male):
    """Kidney filtering from creatinine, CKD-EPI 2021 (no race term), mL/min/1.73 m²."""
    k = np.where(male == 1, 0.9, 0.7)
    a = np.where(male == 1, -0.302, -0.241)
    scaled = creatinine / k
    return (
        142
        * np.minimum(scaled, 1) ** a
        * np.maximum(scaled, 1) ** -1.2
        * 0.9938**age
        * np.where(male == 1, 1, 1.012)
    )


def fib4(age, ast, alt, platelets):
    """The scarring score in common use; what the liver model has to beat."""
    return _ratio(age * ast, platelets * np.sqrt(alt))


# name -> (how to compute it, what it needs beyond the person)
DERIVED = {
    "mentzer": (lambda f: _ratio(f.mcv, f.rbc), ["mcv", "rbc"]),
    "neutrophil_lymphocyte": (lambda f: _ratio(f.neutrophils, f.lymphocytes), ["neutrophils", "lymphocytes"]),
    "ast_alt": (lambda f: _ratio(f.ast, f.alt), ["ast", "alt"]),
    "fib4": (lambda f: fib4(f.age, f.ast, f.alt, f.platelets), ["ast", "alt", "platelets"]),
    "egfr": (lambda f: pd.Series(egfr(f.creatinine, f.age, f.male), index=f.index), ["creatinine"]),
}
VARIANTS = {
    "count": COUNT + PERSON + [n for n, (_, needs) in DERIVED.items() if set(needs) <= set(COUNT)],
    "full": COUNT + CHEMISTRY + PERSON + list(DERIVED),
}


def applies(only: dict, age: float, male: float) -> bool:
    """Whether a screen limited to ``only`` (sex, max_age) may be used for this person."""
    sex = only.get("sex")
    return (sex is None or (sex == "male") == bool(male)) and age <= only.get("max_age", 200)


def table(frame: pd.DataFrame, variant: str) -> np.ndarray:
    frame = frame.reindex(columns=COUNT + CHEMISTRY + PERSON).astype("float64")
    for name, (compute, _) in DERIVED.items():
        frame[name] = compute(frame)
    return frame[VARIANTS[variant]].to_numpy("float64")
