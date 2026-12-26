"""Every value the app knows: its unit, usual adult range, LOINC code and where NHANES keeps it.

This is the one list. Training, serving, the FHIR endpoint and the web app all read it.
Ranges are typical adult ones; the range printed on a lab report takes precedence.
"""

from dataclasses import dataclass, field

Range = tuple[float | None, float | None]


@dataclass(frozen=True)
class Analyte:
    key: str
    name: str  # English; the web app translates it
    unit: str  # the unit the models and ranges use
    group: str  # count (blood count), chemistry, confirm (settles a question) or body
    plausible: tuple[float, float]  # outside this it is a typing mistake
    male: Range = (None, None)
    female: Range = (None, None)
    units: dict[str, tuple[float, float]] = field(default_factory=dict)  # other unit -> (factor, offset)
    loinc: str = ""
    columns: tuple[tuple[str, float], ...] = ()  # NHANES (name, factor to `unit`), first found wins


def _make(
    key, name, unit, group, plausible, usual=(None, None), female=None, units=None, loinc="", nhanes=()
):
    columns = tuple(
        (c, 1.0) if isinstance(c, str) else c for c in ([nhanes] if isinstance(nhanes, str) else nhanes)
    )
    other = {u: f if isinstance(f, tuple) else (f, 0.0) for u, f in (units or {}).items()}
    return Analyte(key, name, unit, group, plausible, usual, female or usual, other, loinc, columns)


_LIST = [
    # Complete blood count
    _make(
        "hgb",
        "Haemoglobin",
        "g/dL",
        "count",
        (2, 25),
        (13.0, 17.5),
        (12.0, 15.5),
        {"g/L": 0.1, "mmol/L": 1.611},
        "718-7",
        "LBXHGB",
    ),
    _make("hct", "Haematocrit", "%", "count", (8, 75), (41, 50), (36, 44), {"L/L": 100}, "4544-3", "LBXHCT"),
    _make(
        "rbc",
        "Red blood cells",
        "million/µL",
        "count",
        (0.5, 9),
        (4.5, 5.9),
        (4.1, 5.1),
        {"10^12/L": 1},
        "789-8",
        "LBXRBCSI",
    ),
    _make(
        "mcv", "Mean cell volume (MCV)", "fL", "count", (40, 160), (80, 100), loinc="787-2", nhanes="LBXMCVSI"
    ),
    _make(
        "mch",
        "Mean cell haemoglobin (MCH)",
        "pg",
        "count",
        (10, 50),
        (27, 33),
        loinc="785-6",
        nhanes="LBXMCHSI",
    ),
    _make(
        "mchc",
        "MCH concentration (MCHC)",
        "g/dL",
        "count",
        (20, 45),
        (32, 36),
        units={"g/L": 0.1},
        loinc="786-4",
        nhanes="LBXMC",
    ),
    _make("rdw", "Red cell width (RDW)", "%", "count", (8, 40), (11.5, 14.5), loinc="788-0", nhanes="LBXRDW"),
    _make(
        "platelets",
        "Platelets",
        "1000/µL",
        "count",
        (1, 2000),
        (150, 450),
        units={"10^9/L": 1},
        loinc="777-3",
        nhanes="LBXPLTSI",
    ),
    _make(
        "mpv", "Mean platelet volume", "fL", "count", (4, 20), (7.5, 11.5), loinc="32623-1", nhanes="LBXMPSI"
    ),
    _make(
        "wbc",
        "White blood cells",
        "1000/µL",
        "count",
        (0.1, 500),
        (4.0, 11.0),
        units={"10^9/L": 1},
        loinc="6690-2",
        nhanes="LBXWBCSI",
    ),
    _make("neutrophils", "Neutrophils", "%", "count", (0, 100), (40, 70), loinc="770-8", nhanes="LBXNEPCT"),
    _make("lymphocytes", "Lymphocytes", "%", "count", (0, 100), (20, 45), loinc="736-9", nhanes="LBXLYPCT"),
    _make("monocytes", "Monocytes", "%", "count", (0, 100), (2, 10), loinc="5905-5", nhanes="LBXMOPCT"),
    _make("eosinophils", "Eosinophils", "%", "count", (0, 100), (0, 6), loinc="713-8", nhanes="LBXEOPCT"),
    _make("basophils", "Basophils", "%", "count", (0, 100), (0, 2), loinc="706-2", nhanes="LBXBAPCT"),
    # Chemistry panel
    _make(
        "glucose",
        "Glucose (not fasting)",
        "mg/dL",
        "chemistry",
        (10, 1500),
        (70, 140),
        units={"mmol/L": 18.016},
        loinc="2345-7",
        nhanes="LBXSGL",
    ),
    _make(
        "creatinine",
        "Creatinine",
        "mg/dL",
        "chemistry",
        (0.05, 30),
        (0.74, 1.35),
        (0.59, 1.04),
        {"µmol/L": 1 / 88.42},
        "2160-0",
        ("LBXSCR", "LBDSCR"),
    ),
    _make(
        "urea",
        "Urea nitrogen (BUN)",
        "mg/dL",
        "chemistry",
        (1, 300),
        (6, 24),
        units={"urea mmol/L": 2.801},
        loinc="3094-0",
        nhanes=("LBXSBU", "LBDSBU"),
    ),
    _make(
        "uric_acid",
        "Uric acid",
        "mg/dL",
        "chemistry",
        (0.5, 30),
        (3.4, 7.0),
        (2.4, 6.0),
        {"µmol/L": 1 / 59.48},
        "3084-1",
        ("LBXSUA", "LBDSUA"),
    ),
    _make(
        "alt",
        "ALT",
        "U/L",
        "chemistry",
        (1, 10000),
        (7, 55),
        (7, 45),
        loinc="1742-6",
        nhanes=("LBXSATSI", "LBDSATSI"),
    ),
    _make(
        "ast",
        "AST",
        "U/L",
        "chemistry",
        (1, 10000),
        (8, 48),
        (8, 43),
        loinc="1920-8",
        nhanes=("LBXSASSI", "LBDSASSI"),
    ),
    _make(
        "alp",
        "Alkaline phosphatase",
        "U/L",
        "chemistry",
        (5, 3000),
        (40, 129),
        (35, 105),
        loinc="6768-6",
        nhanes=("LBXSAPSI", "LBDSAPSI"),
    ),
    _make(
        "ggt",
        "GGT",
        "U/L",
        "chemistry",
        (1, 5000),
        (8, 61),
        (5, 36),
        loinc="2324-2",
        nhanes=("LBXSGTSI", "LBDSGTSI"),
    ),
    _make(
        "bilirubin",
        "Bilirubin, total",
        "mg/dL",
        "chemistry",
        (0.05, 60),
        (0.1, 1.2),
        units={"µmol/L": 1 / 17.104},
        loinc="1975-2",
        nhanes=("LBXSTB", "LBDSTB"),
    ),
    _make(
        "albumin",
        "Albumin",
        "g/dL",
        "chemistry",
        (0.5, 7),
        (3.5, 5.0),
        units={"g/L": 0.1},
        loinc="1751-7",
        nhanes=("LBXSAL", "LBDSAL"),
    ),
    _make(
        "protein",
        "Total protein",
        "g/dL",
        "chemistry",
        (2, 15),
        (6.0, 8.3),
        units={"g/L": 0.1},
        loinc="2885-2",
        nhanes=("LBXSTP", "LBDSTP"),
    ),
    _make(
        "sodium",
        "Sodium",
        "mmol/L",
        "chemistry",
        (90, 200),
        (135, 145),
        loinc="2951-2",
        nhanes=("LBXSNASI", "LBDSNASI"),
    ),
    _make(
        "potassium",
        "Potassium",
        "mmol/L",
        "chemistry",
        (1, 12),
        (3.5, 5.1),
        loinc="2823-3",
        nhanes=("LBXSKSI", "LBDSKSI"),
    ),
    _make(
        "chloride",
        "Chloride",
        "mmol/L",
        "chemistry",
        (60, 160),
        (96, 106),
        loinc="2075-0",
        nhanes=("LBXSCLSI", "LBDSCLSI"),
    ),
    _make(
        "bicarbonate",
        "Bicarbonate",
        "mmol/L",
        "chemistry",
        (3, 60),
        (22, 29),
        loinc="1963-8",
        nhanes=("LBXSC3SI", "LBDSC3SI"),
    ),
    _make(
        "calcium",
        "Calcium",
        "mg/dL",
        "chemistry",
        (3, 22),
        (8.6, 10.3),
        units={"mmol/L": 4.008},
        loinc="17861-6",
        nhanes=("LBXSCA", "LBDSCA"),
    ),
    _make(
        "phosphorus",
        "Phosphate",
        "mg/dL",
        "chemistry",
        (0.3, 20),
        (2.5, 4.5),
        units={"mmol/L": 3.097},
        loinc="2777-1",
        nhanes=("LBXSPH", "LBDSPH"),
    ),
    _make(
        "cholesterol",
        "Cholesterol, total",
        "mg/dL",
        "chemistry",
        (30, 1500),
        (None, 200),
        units={"mmol/L": 38.67},
        loinc="2093-3",
        nhanes=("LBXSCH", "LBDSCH"),
    ),
    _make(
        "triglycerides",
        "Triglycerides",
        "mg/dL",
        "chemistry",
        (10, 10000),
        (None, 150),
        units={"mmol/L": 88.57},
        loinc="2571-8",
        nhanes=("LBXSTR", "LBDSTR"),
    ),
    _make(
        "iron",
        "Iron (serum)",
        "µg/dL",
        "chemistry",
        (2, 1000),
        (65, 175),
        (50, 170),
        {"µmol/L": 5.585},
        "2498-4",
        ("LBXSIR", "LBDSIR"),
    ),
    _make(
        "ldh",
        "LDH",
        "U/L",
        "chemistry",
        (30, 10000),
        (140, 280),
        loinc="2532-0",
        nhanes=("LBXSLDSI", "LBDSLDSI"),
    ),
    # Tests that settle a question
    _make(
        "ferritin",
        "Ferritin",
        "ng/mL",
        "confirm",
        (0.5, 100000),
        (15, 300),
        (15, 150),
        {"µg/L": 1},
        "2276-4",
        ("LBXFER", "LBDFERSI", "LBXFERSI"),
    ),
    _make(
        "b12",
        "Vitamin B12",
        "pg/mL",
        "confirm",
        (20, 10000),
        (200, 900),
        units={"pmol/L": 1.355},
        loinc="2132-9",
        nhanes=("LBXB12", "LBDB12", ("LBDB12SI", 1.355)),
    ),
    _make(
        "vitamin_d",
        "Vitamin D (25-OH)",
        "ng/mL",
        "confirm",
        (2, 300),
        (20, 100),
        units={"nmol/L": 0.4006},
        loinc="62292-8",
        nhanes=(("LBXVIDMS", 0.4006),),
    ),
    _make(
        "hba1c",
        "HbA1c",
        "%",
        "confirm",
        (3, 20),
        (None, 5.6),
        units={"mmol/mol": (1 / 10.929, 2.15)},
        loinc="4548-4",
        nhanes="LBXGH",
    ),
    _make(
        "stiffness",
        "Liver stiffness (elastography)",
        "kPa",
        "confirm",
        (1, 80),
        (None, 8.0),
        loinc="77615-3",
        nhanes="LUXSMED",
    ),
    _make(
        "tsh",
        "TSH",
        "mIU/L",
        "confirm",
        (0.001, 500),
        (0.4, 4.5),
        loinc="3016-3",
        nhanes=("LBXTSH1", "LBXTSH"),
    ),
    _make(
        "folate",
        "Folate (serum)",
        "ng/mL",
        "confirm",
        (0.2, 100),
        (3, None),
        units={"nmol/L": 0.4414},
        loinc="2284-8",
        nhanes=(),
    ),
    # About the person
    _make("bmi", "Body mass index", "kg/m²", "body", (10, 100), loinc="39156-5", nhanes="BMXBMI"),
]

# How much a result moves in one healthy person from day to day (coefficient of variation, %), from the
# biological variation database of Ricos and others (2014) as tabulated by Westgard QC. Tests not listed
# have no figure there.
WITHIN_PERSON = {
    "hgb": 2.85,
    "hct": 2.7,
    "rbc": 3.2,
    "mcv": 1.4,
    "mch": 1.4,
    "mchc": 1.06,
    "rdw": 3.5,
    "platelets": 9.1,
    "wbc": 11.4,
    "ferritin": 14.2,
    "iron": 26.5,
    "folate": 24.0,
    "hba1c": 1.9,
    "glucose": 5.6,
    "creatinine": 5.95,
    "urea": 12.1,
    "alt": 19.4,
    "ast": 12.3,
    "alp": 6.45,
    "ggt": 13.4,
    "bilirubin": 21.8,
    "albumin": 3.2,
    "protein": 2.75,
    "cholesterol": 5.95,
    "triglycerides": 19.9,
    "sodium": 0.6,
    "potassium": 4.6,
    "calcium": 2.1,
    "tsh": 19.3,
}

ANALYTES: dict[str, Analyte] = {a.key: a for a in _LIST}


def keys(group: str) -> list[str]:
    return [a.key for a in _LIST if a.group == group]


def convert(key: str, value: float, unit: str) -> float:
    """A value in the unit the models use."""
    analyte = ANALYTES[key]
    if unit == analyte.unit:
        return value
    factor, offset = analyte.units[unit]
    return value * factor + offset
