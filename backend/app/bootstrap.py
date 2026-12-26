"""Create tables and the first administrator. Safe to run repeatedly and concurrently.

``python -m app.bootstrap`` runs it once before the web workers start.
"""

import logging
import secrets
from datetime import date, timedelta

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from hemoscope_ml.assess import assess
from hemoscope_ml.rules import Circumstances

from .core.config import Settings, get_settings
from .core.security import Argon2Hasher, SecretBox
from .domain.entities import DEMO_USERNAME, Report, Role, Severity
from .domain.ports import PasswordHasher
from .infrastructure.db import build_sessions, create_schema
from .infrastructure.repositories import SqlReportRepository, SqlUserRepository

logger = logging.getLogger(__name__)

# Made-up visits, so that a demo visitor sees a history: days ago, haemoglobin, cell volume, red cells.
EXAMPLES = ((250, 9.6, 68, 5.4), (190, 10.4, 71, 5.3), (100, 11.5, 77, 5.0), (7, 12.6, 82, 4.7))


def add_examples(session: Session, box: SecretBox) -> None:
    reports = SqlReportRepository(session, box, DEMO_USERNAME)
    if reports.search(None, 0, 1).total:
        return
    for days, hgb, mcv, rbc in EXAMPLES:
        values = {"hgb": hgb, "mcv": mcv, "rbc": rbc, "rdw": 15.5, "platelets": 290, "wbc": 6.4}
        urgency = Severity(assess(values, 34, False, Circumstances(), None).urgency)
        day = date.today() - timedelta(days=days)
        reports.add(Report("Example", day, urgency, values, 34, False, False, DEMO_USERNAME))


def run(settings: Settings, sessions: sessionmaker, hasher: PasswordHasher) -> None:
    try:
        create_schema(sessions)
    except DBAPIError:  # which subclass depends on how far the other worker had got
        create_schema(sessions)  # another worker created a table first
    password = settings.admin_password.get_secret_value()
    with sessions() as session:
        users = SqlUserRepository(session)

        def ensure(username: str, secret: str, role: Role) -> bool:
            """True only for the one caller that created the account."""
            if users.get_by_username(username):
                return False
            try:
                users.add(username, hasher.hash(secret), role)
            except IntegrityError:
                session.rollback()
                return False
            return True

        # Nobody is told the demo password: visitors enter without one. Several instances can start at once on
        # an empty database; the unique username lets exactly one create the account, and only it fills it.
        # ponytail: a start that dies half-way leaves a short history; delete the demo account to refill it.
        if settings.demo and ensure(DEMO_USERNAME, secrets.token_urlsafe(32), Role.ANALYST):
            add_examples(session, SecretBox(settings.jwt_secret.get_secret_value()))
        if len(password) >= 12:
            ensure(settings.admin_username, password, Role.ADMIN)
        elif not users.get_by_username(settings.admin_username):
            logger.warning("no administrator created: set HEMOSCOPE_ADMIN_PASSWORD (12+ characters)")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = get_settings()
    run(config, build_sessions(config.database_url), Argon2Hasher())
