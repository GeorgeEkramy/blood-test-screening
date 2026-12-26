"""Keep an account's saved blood tests."""

from ..core.errors import NotFoundError
from ..domain.entities import AuditEvent, Page, Report
from ..domain.ports import AuditLog, ReportRepository

GONE = "That blood test could not be found. It may have been removed."


class ReportService:
    def __init__(self, reports: ReportRepository, audit: AuditLog, actor: str):
        self._reports, self._audit, self._actor = reports, audit, actor

    def save(self, report: Report) -> Report:
        saved = self._reports.add(report)
        self._audit.record(AuditEvent(self._actor, "report_saved", f"#{saved.id}"))  # never the values
        return saved

    def search(self, person: str | None, offset: int, limit: int) -> Page[Report]:
        return self._reports.search(person, offset, limit)

    def get(self, report_id: int) -> Report:
        if not (report := self._reports.get(report_id)):
            raise NotFoundError(GONE)
        return report

    def remove(self, report_id: int) -> None:
        if not self._reports.remove(report_id):
            raise NotFoundError(GONE)
        self._audit.record(AuditEvent(self._actor, "report_removed", f"#{report_id}"))

    def people(self) -> list[str]:
        return self._reports.people()
