"""The heart risk route."""

import pytest

PERSON = {"country": "EG", "age": 60, "sex": "male", "pressure": 150, "smoker": True, "diabetes": False}


def ask(client, **changes):
    return client.post(
        "/api/v1/heart", json={**PERSON, "cholesterol": {"value": 213, "unit": "mg/dL"}, **changes}
    )


def test_risk_and_what_would_change_it(client):
    body = ask(client).json()
    assert body["measure"] == "cholesterol" and 0.1 < body["risk"] < 0.4
    assert body["without_smoking"] < body["risk"] and body["at_pressure_120"] < body["risk"]


def test_both_units_say_the_same(client):
    in_mmol = ask(client, cholesterol={"value": 5.508, "unit": "mmol/L"}).json()["risk"]
    assert ask(client).json()["risk"] == pytest.approx(in_mmol, abs=1e-4)


def test_height_and_weight_stand_in_for_cholesterol(client):
    body = ask(client, cholesterol=None, bmi=27, smoker=False, pressure=115).json()
    assert body["measure"] == "bmi" and body["without_smoking"] is None and body["at_pressure_120"] is None


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"country": "ZZ"}, "Choose a country"),
        ({"cholesterol": None}, "height and weight"),
        ({"cholesterol": None, "bmi": 27, "diabetes": True}, "With diabetes"),
    ],
)
def test_what_cannot_be_answered_says_why(client, changes, words):
    response = ask(client, **changes)
    assert response.status_code == 422 and words in response.json()["message"]


def test_ages_outside_the_equations_are_refused(client):
    assert ask(client, age=39).status_code == 422
    assert ask(client, cholesterol={"value": 5, "unit": "mg/dL"}).status_code == 422  # a typing mistake
    assert "EG" in client.get("/api/v1/heart/countries").json()
