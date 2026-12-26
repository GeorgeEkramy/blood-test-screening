"""Reading a blood test: no account needed, any unit, plain refusals, nothing kept."""

import pytest
from conftest import CSRF
from sqlalchemy import select

from app.infrastructure.db import ReportRow

ASSESS = "/api/v1/assess"
# low haemoglobin, small cells, many of them: the pattern of thalassaemia trait
PERSON = {"age": 30, "sex": "female"}


def body(**values):
    return PERSON | {"values": {k: v if isinstance(v, dict) else {"value": v} for k, v in values.items()}}


def codes(response):
    return [f["code"] for f in response.json()["findings"]]


def test_anyone_can_have_a_blood_test_read_and_nothing_is_stored(client):
    answer = client.post(ASSESS, json=body(hgb=10.2, mcv=68, rbc=5.6))

    assert answer.status_code == 200, answer.text
    assert codes(answer) == ["anaemia_small"]
    assert answer.json()["next_tests"] == ["ferritin", "electrophoresis"]
    with client.app.state.sessions() as session:
        assert session.scalars(select(ReportRow)).all() == []


def test_the_settling_test_replaces_the_question_with_an_answer(client):
    answer = client.post(ASSESS, json=body(hgb=10.2, mcv=68, rbc=4.2, ferritin=6))

    assert codes(answer) == ["anaemia_small", "iron_empty"]
    assert "ferritin" not in answer.json()["next_tests"]


def test_values_may_be_given_in_the_units_the_laboratory_uses(client):
    one = client.post(ASSESS, json=body(hgb=10.2, glucose=90)).json()
    other = client.post(
        ASSESS,
        json=body(hgb={"value": 102, "unit": "g/L"}, glucose={"value": 4.996, "unit": "mmol/L"}),
    ).json()

    assert one["flags"] == other["flags"] and one["findings"] == other["findings"]


@pytest.mark.parametrize(
    "values, words",
    [
        ({"hgb": 102}, "Haemoglobin does not look right. In g/dL it is between 2 and 25"),
        ({"hgb": {"value": 10, "unit": "stone"}}, "cannot be given in that unit"),
        ({"shoe_size": 43}, "not a test this app knows"),
    ],
)
def test_a_likely_typing_mistake_is_explained(client, values, words):
    answer = client.post(ASSESS, json=body(**values))

    assert answer.status_code == 422 and words in answer.json()["detail"]


def test_adults_only_and_nothing_empty(client):
    assert client.post(ASSESS, json=body(hgb=12) | {"age": 12}).status_code == 422
    assert client.post(ASSESS, json=PERSON | {"values": {}}).status_code == 422


def test_a_dangerous_result_is_urgent(client):
    answer = client.post(ASSESS, json=body(potassium=7.1)).json()

    assert answer["urgency"] == "high" and answer["findings"][0]["code"] == "critical"
    assert answer["flags"][0]["status"] == "critical_high"


def test_reference_and_model_are_public(client):
    tests = {a["key"]: a for a in client.get("/api/v1/reference").json()}

    assert tests["hgb"]["units"] == ["g/dL", "g/L", "mmol/L"] and tests["hgb"]["loinc"] == "718-7"
    assert client.get("/api/v1/model").status_code == 503  # no models in this test's folder


def test_saving_keeps_the_values_and_gives_the_reading_back(client, admin):
    save = body(hgb=10.2, mcv=68, rbc=5.6) | {"person": "Mona", "taken_on": "2026-05-01"}

    made = client.post("/api/v1/reports", json=save, headers=admin)

    assert made.status_code == 201, made.text
    again = client.get(f"/api/v1/reports/{made.json()['id']}", headers=admin).json()
    assert again["values"] == {"hgb": 10.2, "mcv": 68.0, "rbc": 5.6}
    assert again["assessment"] == made.json()["assessment"] and again["urgency"] == "watch"
    assert (
        client.post("/api/v1/reports", json=save | {"taken_on": "2999-01-01"}, headers=admin).status_code
        == 422
    )
    assert client.post("/api/v1/reports", json=save, headers=CSRF).status_code == 401


def observation(code, value, unit):
    return {
        "resource": {
            "resourceType": "Observation",
            "code": {"coding": [{"system": "http://loinc.org", "code": code}]},
            "valueQuantity": {"value": value, "code": unit},
        }
    }


def test_a_hospital_system_can_send_fhir_observations(client, admin):
    bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {"resource": {"resourceType": "Patient", "gender": "female", "birthDate": "1990-04-02"}},
            observation("718-7", 102, "g/L"),
            observation("787-2", 68, "fL"),
            observation("789-8", 5.6, "10*6/uL"),
            observation("99999-9", 1, "x"),  # a test this app does not read is passed over
        ],
    }

    answer = client.post("/api/v1/fhir/assess", json=bundle, headers=admin)

    assert answer.status_code == 200, answer.text
    issues = [e["resource"] for e in answer.json()["entry"]]
    assert [i["code"]["text"] for i in issues] == ["anaemia_small"]
    assert client.post("/api/v1/fhir/assess", json=bundle).status_code == 401
    nobody = bundle | {"entry": bundle["entry"][1:]}
    refused = client.post("/api/v1/fhir/assess", json=nobody, headers=admin)
    assert refused.status_code == 422 and "Patient" in refused.json()["detail"]
