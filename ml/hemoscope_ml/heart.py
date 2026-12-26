"""Ten-year risk of a heart attack or stroke: the WHO 2019 equations, set to the rates of the person's region.

Kaptoge et al., Lancet Global Health 2019;7:e1332, doi 10.1016/S2214-109X(19)30318-3. Coefficients and
formula as in the authors' Stata program ``whocvdrisk``. The tests compare the results with WHO's charts.

The equations are for people aged 40 to 80 who have not had a heart attack or stroke.
"""

from dataclasses import dataclass
from math import exp, log

from .heart_params import COUNTRIES, RECALIBRATION

# Per sex: age, the third measure, blood pressure, smoking; the last three times age; diabetes, diabetes times
# age; and the survival they act on. The model with body mass index has no diabetes term.
# fmt: off
_EQUATIONS = {
    "cholesterol": (  # heart attack, then stroke
        {
            True: (0.0719227, 0.2284944, 0.0132183, 0.5638109,
                   -0.0045806, -0.0001576, -0.0182545, 0.6410114, -0.0124966, 0.9540108),
            False: (0.1020713, 0.2050377, 0.015823, 1.053223,
                    -0.0051932, -0.0001378, -0.0332666, 1.070358, -0.0234174, 0.9894159),
        },
        {
            True: (0.0986578, 0.029526, 0.0222629, 0.4981217,
                   0.00142, -0.0004147, -0.0150561, 0.6268712, -0.026302, 0.9849257),
            False: (0.1056632, 0.0257782, 0.0206278, 0.7443627,
                    -0.0021387, -0.0004897, -0.0200822, 0.8581998, -0.0209826, 0.9890569),
        },
    ),
    "bmi": (
        {
            True: (0.073593, 0.0337219, 0.0133937, 0.5954767,
                   -0.0010432, -0.0001837, -0.0200831, 0.0, 0.0, 0.9544258),
            False: (0.1049418, 0.0257616, 0.016726, 1.093132,
                    -0.0006537, -0.0001966, -0.0343739, 0.0, 0.0, 0.9887124),
        },
        {
            True: (0.097674, 0.0159518, 0.0227294, 0.4999862,
                   -0.0003516, -0.0004374, -0.0153895, 0.0, 0.0, 0.984826),
            False: (0.1046105, 0.0036406, 0.0216741, 0.7399405,
                    -0.0000129, -0.0005311, -0.0203997, 0.0, 0.0, 0.9885706),
        },
    ),
}
# fmt: on
_CENTRE = {"cholesterol": 6.0, "bmi": 25.0}  # mmol/L, kg/m²


@dataclass(frozen=True)
class Heart:
    age: int
    male: bool
    pressure: float  # systolic, mmHg
    smoker: bool
    diabetes: bool = False
    cholesterol: float | None = None  # total, mmol/L
    bmi: float | None = None  # used when the cholesterol is not known


def risk(person: Heart, recalibration: tuple[float, ...]) -> float:
    """The chance, 0 to 1, with one region's eight numbers for this sex."""
    model = "bmi" if person.cholesterol is None else "cholesterol"
    value = person.bmi if person.cholesterol is None else person.cholesterol
    if value is None:
        raise ValueError("the cholesterol or the body mass index is needed")
    a, x, p = person.age - 60, value - _CENTRE[model], person.pressure - 120
    numbers = recalibration if model == "cholesterol" else recalibration[4:]
    free = 1.0
    for equation, constant, slope in zip(_EQUATIONS[model], numbers[0:4:2], numbers[1:4:2], strict=True):
        (
            age,
            third,
            pressure,
            smoking,
            third_age,
            pressure_age,
            smoking_age,
            diabetes,
            diabetes_age,
            survival,
        ) = equation[person.male]
        score = (
            age * a
            + third * x
            + pressure * p
            + smoking * person.smoker
            + diabetes * person.diabetes
            + a
            * (
                third_age * x
                + pressure_age * p
                + smoking_age * person.smoker
                + diabetes_age * person.diabetes
            )
        )
        first = min(max(1 - survival ** exp(score), 1e-12), 1 - 1e-12)  # the logarithms need it inside 0 to 1
        free *= exp(-exp(constant + slope * log(-log(1 - first))))
    return 1 - free


def region_risk(country: str, person: Heart) -> float:
    """As WHO's charts do it: with the rates of the region the country belongs to."""
    return risk(person, RECALIBRATION[COUNTRIES[country]][person.male])
