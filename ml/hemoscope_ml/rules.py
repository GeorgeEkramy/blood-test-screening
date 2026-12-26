"""The written reading of a blood test: what is out of range, what a pattern can mean and what settles it.

Everything here is a rule, not a model: the World Health Organization's anaemia and ferritin limits,
CKD-EPI 2021 for kidney filtering, the American Diabetes Association's HbA1c limits, FIB-4 for liver scarring
and typical laboratory limits for results that cannot wait. It returns codes; the web app says them.
"""

from dataclasses import dataclass

from .analytes import ANALYTES
from .features import egfr

# Results a laboratory would telephone a doctor about: (below, above).
CRITICAL = {
    "hgb": (7.0, 20.0),
    "platelets": (20, 1000),
    "wbc": (1.0, 50),
    "potassium": (2.8, 6.2),
    "sodium": (120, 160),
    "glucose": (54, 400),
    "calcium": (6.5, 13.0),
    "creatinine": (None, 4.0),
    "triglycerides": (None, 1000),
}


@dataclass(frozen=True)
class Flag:
    analyte: str
    status: str  # low, high, critical_low or critical_high
    low: float | None  # the usual range for this person
    high: float | None


@dataclass(frozen=True)
class Finding:
    code: str
    urgency: str  # high (see a doctor soon), watch or info
    analytes: tuple[str, ...]
    causes: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()  # what would settle it


# World Health Organization, "Guideline on haemoglobin cutoffs to define anaemia", 2024.
PREGNANCY = {1: 11.0, 2: 10.5, 3: 11.0}  # g/dL; table 2
ELEVATION = (0, 0.4, 0.8, 1.1, 1.4, 1.8, 2.1, 2.5, 2.9, 3.3)  # g/dL per 500 m from sea level; table 4


@dataclass(frozen=True)
class Circumstances:
    """What moves the haemoglobin limits."""

    pregnant: bool = False
    trimester: int | None = None  # 1 to 3; unknown is read as 1 and 3, the higher limit
    cigarettes: int = 0  # a day
    elevation: int = 0  # metres above sea level where the person lives

    def shift(self) -> float:
        """g/dL to add to the limits: smokers (table 5) and people living high up carry more haemoglobin."""
        smoking = (
            0.6 if self.cigarettes >= 20 else 0.5 if self.cigarettes >= 10 else 0.3 if self.cigarettes else 0
        )
        return round(smoking + ELEVATION[min(self.elevation // 500, len(ELEVATION) - 1)], 1)


USUAL = Circumstances()


def limits(key: str, male: bool, person: Circumstances = USUAL) -> tuple[float | None, float | None]:
    low, high = ANALYTES[key].male if male else ANALYTES[key].female
    if key != "hgb":
        return low, high
    if person.pregnant:
        low = PREGNANCY[person.trimester or 1]
    return round(low + person.shift(), 1), round(high + person.shift(), 1)


def flags(values: dict[str, float], male: bool, person: Circumstances = USUAL) -> list[Flag]:
    out = []
    for key, value in values.items():
        if ANALYTES[key].group == "body":
            continue
        low, high = limits(key, male, person)
        under, over = CRITICAL.get(key, (None, None))
        if under is not None and value < under:
            out.append(Flag(key, "critical_low", low, high))
        elif over is not None and value > over:
            out.append(Flag(key, "critical_high", low, high))
        elif low is not None and value < low:
            out.append(Flag(key, "low", low, high))
        elif high is not None and value > high:
            out.append(Flag(key, "high", low, high))
    return out


def computed(values: dict[str, float], age: float, male: bool) -> dict[str, float]:
    """Figures worked out from the values by published formulas."""
    out = {}
    if "creatinine" in values:
        out["egfr"] = float(egfr(values["creatinine"], age, int(male)))
    if {"ast", "alt", "platelets"} <= values.keys():
        out["fib4"] = float(age * values["ast"] / (values["platelets"] * values["alt"] ** 0.5))
    if {"mcv", "rbc"} <= values.keys():
        out["mentzer"] = values["mcv"] / values["rbc"]
    if {"wbc", "neutrophils"} <= values.keys():
        out["neutrophil_count"] = values["wbc"] * values["neutrophils"] / 100
    return out


def findings(
    values: dict[str, float], age: float, male: bool, person: Circumstances = USUAL
) -> list[Finding]:
    out: list[Finding] = []
    worked = computed(values, age, male)
    status = {f.analyte: f.status for f in flags(values, male, person)}

    def add(code, urgency, analytes, causes=(), tests=()):
        # A test already given cannot be the next one to order.
        out.append(
            Finding(code, urgency, tuple(analytes), tuple(causes), tuple(t for t in tests if t not in values))
        )

    critical = [key for key, s in status.items() if s.startswith("critical")]
    if critical:
        add("critical", "high", critical)

    _anaemia(values, status, worked, add)
    _iron(values, status, male, add)
    _other_counts(values, status, worked, add)
    _confirming(values, add)
    _organs(values, status, worked, age, add)
    return out


def _anaemia(v, status, worked, add) -> None:
    small = v.get("mcv", 90) < 80
    large = v.get("mcv", 90) > 100
    thalassaemia_pattern = small and worked.get("mentzer", 99) < 13
    if status.get("hgb") in ("low", "critical_low"):
        urgency = "high" if v["hgb"] < 9 else "watch"
        if "mcv" not in v:
            add(
                "anaemia",
                urgency,
                ["hgb"],
                ["iron_deficiency", "chronic_disease", "blood_loss", "b12_deficiency"],
                ["mcv", "ferritin"],
            )
        elif small:
            causes = (
                ["thalassaemia_trait", "iron_deficiency"]
                if thalassaemia_pattern
                else ["iron_deficiency", "thalassaemia_trait"]
            )
            add(
                "anaemia_small",
                urgency,
                ["hgb", "mcv"],
                [*causes, "chronic_disease"],
                ["ferritin", "electrophoresis"] if thalassaemia_pattern else ["ferritin"],
            )
        elif large:
            add(
                "anaemia_large",
                urgency,
                ["hgb", "mcv"],
                [
                    "b12_deficiency",
                    "folate_deficiency",
                    "liver_disease",
                    "alcohol",
                    "hypothyroidism",
                    "medicines",
                ],
                ["b12", "folate", "tsh"],
            )
        else:
            add(
                "anaemia_normal",
                urgency,
                ["hgb", "mcv"],
                ["chronic_disease", "kidney_disease", "blood_loss", "early_iron_deficiency", "haemolysis"],
                ["ferritin", "reticulocytes", "creatinine"],
            )
    elif large:
        add(
            "large_cells",
            "info",
            ["mcv"],
            [
                "alcohol",
                "b12_deficiency",
                "folate_deficiency",
                "liver_disease",
                "hypothyroidism",
                "medicines",
            ],
            ["b12", "folate", "tsh"],
        )
    elif thalassaemia_pattern:
        add(
            "small_cells",
            "info",
            ["mcv", "rbc"],
            ["thalassaemia_trait", "iron_deficiency"],
            ["ferritin", "electrophoresis"],
        )
    if status.get("hgb") in ("high", "critical_high"):
        add("haemoglobin_high", "watch", ["hgb"], ["dehydration", "smoking", "altitude", "bone_marrow"])


def _iron(v, status, male, add) -> None:
    if "ferritin" not in v:
        return
    if v["ferritin"] < 15:
        add("iron_empty", "watch", ["ferritin"], ["blood_loss", "diet", "absorption", "pregnancy_demand"])
    elif v["ferritin"] < 30:
        add("iron_low", "info", ["ferritin"], ["blood_loss", "diet"])
    elif v.get("mcv", 90) < 80:
        add(
            "small_cells_not_iron",
            "watch",
            ["ferritin", "mcv"],
            ["thalassaemia_trait", "chronic_disease"],
            ["electrophoresis"],
        )
    if status.get("ferritin") == "high":
        add(
            "ferritin_high",
            "watch",
            ["ferritin"],
            ["inflammation", "liver_disease", "iron_overload"],
            ["transferrin_saturation", "crp"],
        )


def _other_counts(v, status, worked, add) -> None:
    if status.get("platelets") == "low":
        add(
            "platelets_low",
            "watch",
            ["platelets"],
            ["viral_infection", "medicines", "liver_disease", "immune"],
            ["repeat_count"],
        )
    elif status.get("platelets") == "high":
        add(
            "platelets_high",
            "info",
            ["platelets"],
            ["inflammation", "iron_deficiency", "infection"],
            ["ferritin", "crp"],
        )
    neutrophils = worked.get("neutrophil_count")
    if neutrophils is not None and neutrophils < 1.5:
        add(
            "neutrophils_low",
            "high" if neutrophils < 0.5 else "watch",
            ["wbc", "neutrophils"],
            ["viral_infection", "medicines", "bone_marrow", "benign_ethnic"],
            ["repeat_count"],
        )
    elif status.get("wbc") == "low":
        add("white_cells_low", "watch", ["wbc"], ["viral_infection", "medicines"], ["repeat_count"])
    if status.get("wbc") in ("high", "critical_high"):
        causes = ["infection", "inflammation", "stress", "smoking", "medicines"]
        if status.get("lymphocytes") == "high":
            causes = ["viral_infection", "infection", "bone_marrow"]
        add("white_cells_high", "watch", ["wbc"], causes, ["crp", "repeat_count"])
    if status.get("eosinophils") == "high":
        add(
            "eosinophils_high", "info", ["eosinophils"], ["allergy", "parasites", "medicines"], ["stool_test"]
        )


def _confirming(v, add) -> None:
    if v.get("b12", 999) < 200:
        add("b12_low", "watch", ["b12"], ["diet", "absorption", "medicines"])
    elif v.get("b12", 999) < 300:
        add("b12_borderline", "info", ["b12"], ["early_deficiency"], ["mma"])
    if v.get("folate", 99) < 3:
        add("folate_low", "watch", ["folate"], ["diet", "absorption", "alcohol"])
    if v.get("vitamin_d", 99) < 12:
        add("vitamin_d_deficient", "watch", ["vitamin_d"], ["little_sun", "diet", "absorption"])
    elif v.get("vitamin_d", 99) < 20:
        add("vitamin_d_low", "info", ["vitamin_d"], ["little_sun", "diet"])
    if v.get("hba1c", 0) >= 6.5:
        add("diabetes_range", "watch", ["hba1c"], ["diabetes"], ["repeat_hba1c"])
    elif v.get("hba1c", 0) >= 5.7:
        add("prediabetes_range", "info", ["hba1c"], ["prediabetes"])
    if v.get("stiffness", 0) >= 8:
        add(
            "liver_stiff",
            "high" if v["stiffness"] >= 12 else "watch",
            ["stiffness"],
            ["fatty_liver", "viral_hepatitis", "alcohol"],
            ["liver_specialist"],
        )
    if v.get("tsh", 1) > 4.5:
        add("tsh_high", "watch", ["tsh"], ["hypothyroidism"], ["free_t4"])
    elif v.get("tsh", 1) < 0.4:
        add("tsh_low", "watch", ["tsh"], ["hyperthyroidism", "medicines"], ["free_t4"])


def _organs(v, status, worked, age, add) -> None:
    filtering = worked.get("egfr")
    if filtering is not None and filtering < 60:
        add(
            "kidney_reduced",
            "high" if filtering < 30 else "watch",
            ["creatinine"],
            ["kidney_disease", "dehydration", "medicines"],
            ["repeat_creatinine", "urine_albumin"],
        )
    raised = [k for k in ("alt", "ast") if status.get(k) == "high"]
    if raised:
        severe = any(v[k] > 10 * (ANALYTES[k].male[1] or 1) for k in raised)
        add(
            "liver_enzymes_high",
            "high" if severe else "watch",
            raised,
            ["fatty_liver", "viral_hepatitis", "alcohol", "medicines", "muscle"],
            ["hepatitis_tests", "stiffness"],
        )
    if worked.get("fib4", 0) >= 2.67 and age >= 35:  # not validated in the young
        add(
            "fib4_high",
            "watch",
            ["ast", "alt", "platelets"],
            ["fatty_liver", "viral_hepatitis", "alcohol"],
            ["stiffness"],
        )
    if "hba1c" not in v and v.get("glucose", 0) >= 200:
        add("glucose_very_high", "high", ["glucose"], ["diabetes"], ["hba1c"])
    elif "hba1c" not in v and v.get("glucose", 0) > 140:
        add(
            "glucose_raised",
            "watch",
            ["glucose"],
            ["diabetes", "recent_meal", "medicines", "stress"],
            ["hba1c"],
        )
    if v.get("cholesterol", 0) >= 240:
        add(
            "cholesterol_high",
            "info",
            ["cholesterol"],
            ["diet", "inherited", "hypothyroidism"],
            ["lipid_profile"],
        )
    if v.get("triglycerides", 0) >= 200:
        add(
            "triglycerides_high",
            "info",
            ["triglycerides"],
            ["recent_meal", "diet", "diabetes", "alcohol"],
            ["lipid_profile"],
        )
    if status.get("potassium") in ("low", "high"):
        add(
            "potassium_off",
            "watch",
            ["potassium"],
            ["medicines", "kidney_disease", "sample"],
            ["repeat_potassium"],
        )
    if status.get("sodium") in ("low", "high"):
        add("sodium_off", "watch", ["sodium"], ["medicines", "fluid_balance"], ["repeat_sodium"])
    if status.get("calcium") in ("low", "high"):
        add(
            "calcium_off",
            "watch",
            ["calcium"],
            ["parathyroid", "vitamin_d", "kidney_disease"],
            ["albumin", "pth"],
        )
