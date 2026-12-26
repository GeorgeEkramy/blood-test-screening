"""Read a blood test without an account. Nothing about it is stored."""

from fastapi import APIRouter, Request

from hemoscope_ml.assess import assess

from ...services.reading import canonical
from ..deps import ip_limit
from ..schemas import AssessmentView, AssessRequest

router = APIRouter(tags=["assess"])


def reading(
    request: Request, values: dict[str, float], age: int, male: bool, pregnant: bool
) -> AssessmentView:
    result = assess(values, age, male, pregnant and not male, request.app.state.models.get("screens"))
    return AssessmentView.model_validate(result)


@router.post("/assess", dependencies=[ip_limit("limit_predict")])
def read(body: AssessRequest, request: Request) -> AssessmentView:
    values = canonical({key: (m.value, m.unit) for key, m in body.values.items()})
    return reading(request, values, body.age, body.sex == "male", body.pregnant)
