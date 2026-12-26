"""The served models: offered only where they were checked, and answering the way the blood count points."""

from pathlib import Path

import pytest

from hemoscope_ml.predict import Screens

SMALL_PALE = {"hgb": 10.0, "mcv": 72, "rbc": 4.2, "mch": 22, "mchc": 30.5, "rdw": 17.5, "platelets": 390}
ORDINARY = {"hgb": 13.8, "mcv": 90, "rbc": 4.6, "mch": 30, "mchc": 33.5, "rdw": 12.8, "platelets": 250}


@pytest.fixture(scope="module")
def screens():
    return Screens(Path(__file__).parents[2] / "artifacts" / "screens")


def found(screens, values, age=30, male=False):
    return {s.target: s for s in screens.assess(values, age, male)}


def test_iron_deficiency_stands_out_from_the_blood_count(screens):
    low, fine = found(screens, SMALL_PALE)["iron"], found(screens, ORDINARY)["iron"]

    assert low.band == "likely" and low.probability > 5 * fine.probability
    assert fine.band != "likely"


@pytest.mark.parametrize("person", [{"male": True}, {"age": 60}])
def test_iron_is_not_offered_to_people_it_was_never_checked_on(screens, person):
    assert "iron" not in found(screens, SMALL_PALE, **person)


def test_a_test_already_given_is_not_estimated(screens):
    assert "iron" not in found(screens, SMALL_PALE | {"ferritin": 40})


def test_b12_is_not_offered_because_it_measured_too_weak(screens):
    assert "b12" not in found(screens, ORDINARY)
