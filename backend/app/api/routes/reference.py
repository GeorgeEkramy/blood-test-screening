"""What the app knows about each test, and how good each screen measured. Public: nothing personal."""

from fastapi import APIRouter, Request

from hemoscope_ml.analytes import ANALYTES, WITHIN_PERSON

from ...core.errors import UnavailableError
from ..deps import ip_limit

router = APIRouter(tags=["reference"], dependencies=[ip_limit("limit_default")])


@router.get("/reference")
def reference() -> list[dict]:
    return [
        {
            "key": a.key,
            "name": a.name,
            "group": a.group,
            "unit": a.unit,
            "units": [a.unit, *a.units],
            "male": a.male,
            "female": a.female,
            "loinc": a.loinc,
            "variation": WITHIN_PERSON.get(a.key),
        }
        for a in ANALYTES.values()
    ]


@router.get("/model")
def model(request: Request) -> dict:
    if not (screens := request.app.state.models.get("screens")):
        raise UnavailableError("The screening models are not installed on this server.")
    return {"targets": screens.meta["targets"], "not_offered": screens.meta.get("not_offered", {})}
