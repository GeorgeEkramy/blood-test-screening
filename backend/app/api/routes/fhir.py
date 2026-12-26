"""A mock of how a hospital system would call this: FHIR R4 Observations in, FHIR resources back.

It shows the shape of an integration. It is not certified, and it stores nothing.
"""

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from hemoscope_ml.analytes import ANALYTES
from hemoscope_ml.rules import Circumstances

from ...core.errors import InvalidInputError
from ...services.reading import canonical
from ..deps import MACHINE, user_limit
from .assess import reading

router = APIRouter(prefix="/fhir", tags=["fhir"], dependencies=[user_limit("limit_predict")])

LOINC = "http://loinc.org"
BY_LOINC = {a.loinc: a.key for a in ANALYTES.values() if a.loinc}
# UCUM codes, as laboratory systems write them, to the catalogue's unit names.
UCUM = {
    "10*3/uL": "1000/µL",
    "10*9/L": "10^9/L",
    "10*6/uL": "million/µL",
    "10*12/L": "10^12/L",
    "umol/L": "µmol/L",
    "ug/dL": "µg/dL",
    "umol/l": "µmol/L",
    "ug/L": "µg/L",
    "m[IU]/L": "mIU/L",
    "kg/m2": "kg/m²",
}


class Bundle(BaseModel):
    """Only what is read is declared; the many other FHIR fields pass through unread."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    resourceType: Literal["Bundle"]
    entry: list[dict[str, Any]] = Field(min_length=1, max_length=200)


def _patient(resources: list[dict]) -> tuple[int, bool]:
    needed = InvalidInputError(
        "The bundle needs one Patient with a gender of male or female and a birth date."
    )
    patient = next((r for r in resources if r.get("resourceType") == "Patient"), None)
    if not patient or patient.get("gender") not in ("male", "female"):
        raise needed
    try:
        born = date.fromisoformat(str(patient.get("birthDate"))[:10])
    except ValueError:
        raise needed from None
    today = date.today()
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    if not 18 <= age <= 120:
        raise InvalidInputError("These rules and models are for adults only.")
    return age, patient["gender"] == "male"


def _measurements(resources: list[dict]) -> dict[str, tuple[float, str | None]]:
    found = {}
    for resource in resources:
        if resource.get("resourceType") != "Observation":
            continue
        try:
            codes = [c["code"] for c in resource["code"]["coding"] if c.get("system") == LOINC]
            key = next((BY_LOINC[code] for code in codes if code in BY_LOINC), None)
            if key is None:
                continue  # a test this app does not read
            quantity = resource["valueQuantity"]
            unit = str(quantity.get("code") or quantity.get("unit") or "")
            unit = UCUM.get(unit, unit)
            found[key] = (float(quantity["value"]), None if unit in ("", ANALYTES[key].unit) else unit)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise InvalidInputError(
                "An Observation could not be read. It needs a LOINC code and a number with its unit."
            ) from None
    if not found:
        raise InvalidInputError("The bundle holds no result with a LOINC code this app reads.")
    return found


@router.post("/assess", openapi_extra=MACHINE)
def assess_bundle(body: Bundle, request: Request) -> dict:
    resources = [e["resource"] for e in body.entry if isinstance(e.get("resource"), dict)]
    age, male = _patient(resources)
    found = reading(request, canonical(_measurements(resources)), age, male, Circumstances())
    entries = [
        {
            "resourceType": "RiskAssessment",
            "status": "final",
            "code": {"text": screen.target},
            "prediction": [
                {
                    "outcome": {"text": screen.target},
                    "probabilityDecimal": round(screen.probability, 4),
                    "qualitativeRisk": {"text": screen.band},
                }
            ],
            "note": [{"text": f"Screening estimate, not a diagnosis. Confirm with: {screen.test}."}],
        }
        for screen in found.screens
    ] + [
        {
            "resourceType": "DetectedIssue",
            "status": "preliminary",
            "severity": {"high": "high", "watch": "moderate", "info": "low"}[finding.urgency],
            "code": {"text": finding.code},
            "detail": f"Possible causes: {', '.join(finding.causes) or 'see report'}. "
            f"Tests that would settle it: {', '.join(finding.tests) or 'none listed'}.",
        }
        for finding in found.findings
    ]
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": r} for r in entries]}
