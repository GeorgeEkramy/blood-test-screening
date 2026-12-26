from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.entities import Report, Severity
from app.infrastructure.repositories import SqlReportRepository
from app.main import create_app

ADMIN_PASSWORD = "correct-horse-battery-staple"
ANALYST_PASSWORD = "another-long-passphrase"
CSRF = {"X-Requested-With": "hemoscope"}
TEST_KEY = "k" * 48  # signs the tokens of the tests only


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        artifacts_dir=str(tmp_path),
        jwt_secret=TEST_KEY,
        admin_password=ADMIN_PASSWORD,
        limit_login="50/minute",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def add_report(client, owner: str, person: str = "me", day: date = date(2026, 5, 1), **values) -> int:
    """A saved blood test, as the save route would store it."""
    state = client.app.state
    with state.sessions() as session:
        report = Report(person, day, Severity.WATCH, values or {"hgb": 10.5}, 30, False, False, owner)
        return SqlReportRepository(session, state.secrets, owner).add(report).id


def login(client, username="admin", password=ADMIN_PASSWORD) -> dict:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return login(client)


@pytest.fixture
def analyst(client, admin):
    body = {"username": "analyst", "password": ANALYST_PASSWORD, "role": "analyst"}
    assert client.post("/api/v1/users", json=body, headers=admin).status_code == 201
    return login(client, "analyst", ANALYST_PASSWORD)
