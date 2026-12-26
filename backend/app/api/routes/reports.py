"""Saved blood tests of the signed-in account."""

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from hemoscope_ml.analytes import ANALYTES
from hemoscope_ml.rules import Circumstances

from ...domain.entities import Report, Severity
from ...services.reading import canonical
from ..deps import OwnAccount, Reports, user_limit
from ..schemas import PersonName, ReportDetail, ReportPage, ReportRequest, ReportSummary
from ..spreadsheet import csv_download
from .assess import reading

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[user_limit("limit_default")])
EXPORT_ROWS = 1000


def _detail(request: Request, report: Report) -> ReportDetail:
    person = Circumstances(report.pregnant, report.trimester, report.cigarettes, report.elevation)
    assessment = reading(request, report.values, report.age, report.male, person)
    return ReportDetail(**ReportSummary.model_validate(report).model_dump(), assessment=assessment)


@router.post("", status_code=201, dependencies=[OwnAccount, user_limit("limit_predict")])
def save(body: ReportRequest, reports: Reports, request: Request) -> ReportDetail:
    values = canonical({key: (m.value, m.unit) for key, m in body.values.items()})
    male = body.sex == "male"
    circumstances = body.circumstances()
    found = reading(request, values, body.age, male, circumstances)
    report = Report(
        person=body.person,
        taken_on=body.taken_on,
        urgency=Severity(found.urgency),
        values=values,
        age=body.age,
        male=male,
        pregnant=circumstances.pregnant,
        trimester=circumstances.trimester,
        cigarettes=circumstances.cigarettes,
        elevation=circumstances.elevation,
        created_by="",  # the repository knows whose it is
    )
    saved = reports.save(report)
    return ReportDetail(**ReportSummary.model_validate(saved).model_dump(), assessment=found)


@router.get("")
def history(
    reports: Reports,
    person: PersonName | None = None,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ReportPage:
    page = reports.search(person, offset, limit)
    return ReportPage(items=[ReportSummary.model_validate(r) for r in page.items], total=page.total)


@router.get("/people")
def people(reports: Reports) -> list[str]:
    return reports.people()


@router.get("/export.csv")
def export(reports: Reports) -> Response:
    rows = reports.search(None, 0, EXPORT_ROWS).items
    used = [key for key in ANALYTES if any(key in r.values for r in rows)]
    columns = ("taken_on", "person", "urgency", *(f"{key} ({ANALYTES[key].unit})" for key in used))
    return csv_download(
        "blood-tests.csv",
        columns,
        ([r.taken_on, r.person, r.urgency.value, *(r.values.get(key) for key in used)] for r in rows),
    )


@router.get("/{report_id}")
def one(report_id: int, reports: Reports, request: Request) -> ReportDetail:
    return _detail(request, reports.get(report_id))


@router.delete("/{report_id}", status_code=204, dependencies=[OwnAccount])
def remove(report_id: int, reports: Reports) -> None:
    reports.remove(report_id)
