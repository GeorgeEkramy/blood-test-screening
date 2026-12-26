"""Ten-year risk of a heart attack or stroke (WHO 2019). Public, and nothing about it is stored."""

from dataclasses import replace

from fastapi import APIRouter

from hemoscope_ml.analytes import ANALYTES
from hemoscope_ml.heart import Heart, region_risk
from hemoscope_ml.heart_params import COUNTRIES

from ...core.errors import InvalidInputError
from ...services.reading import canonical
from ..deps import ip_limit
from ..schemas import HeartRequest, HeartView

router = APIRouter(tags=["heart"])
MG_PER_MMOL = ANALYTES["cholesterol"].units["mmol/L"][0]


@router.get("/heart/countries", dependencies=[ip_limit("limit_default")])
def countries() -> list[str]:
    return sorted(COUNTRIES)


@router.post("/heart", dependencies=[ip_limit("limit_predict")])
def estimate(body: HeartRequest) -> HeartView:
    if body.country not in COUNTRIES:
        raise InvalidInputError("Choose a country from the list.")
    cholesterol = None
    if body.cholesterol:
        typed = {"cholesterol": (body.cholesterol.value, body.cholesterol.unit)}
        cholesterol = canonical(typed)["cholesterol"] / MG_PER_MMOL
    elif body.diabetes:  # the chart without cholesterol leaves diabetes out: the answer would be too low
        raise InvalidInputError("With diabetes the estimate needs your total cholesterol.")
    elif body.bmi is None:
        raise InvalidInputError("Give your total cholesterol, or your height and weight.")
    person = Heart(
        body.age, body.sex == "male", body.pressure, body.smoker, body.diabetes, cholesterol, body.bmi
    )

    def of(someone: Heart) -> float:
        return region_risk(body.country, someone)

    return HeartView(
        risk=of(person),
        measure="bmi" if cholesterol is None else "cholesterol",
        without_smoking=of(replace(person, smoker=False)) if person.smoker else None,
        at_pressure_120=of(replace(person, pressure=120)) if person.pressure > 120 else None,
    )
