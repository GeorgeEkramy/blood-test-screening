"""The risk calculation against cells of WHO's printed charts for North Africa and the Middle East.

From the World Health Organization's HEARTS package, "Risk-based CVD management" (2020), figures 1 and 2.
Each cell stands for the middle of its group: age 40-44 as 42.5, pressure under 120 as 110, and so on.
"""

import pytest

from hemoscope_ml.heart import Heart, region_risk, risk
from hemoscope_ml.heart_params import COUNTRIES, RECALIBRATION

# age, male, pressure, smoker, diabetes, cholesterol, printed percentage
WITH_CHOLESTEROL = [
    (72.5, True, 190, False, False, 3.5, 37),
    (42.5, True, 110, False, False, 3.5, 2),
    (72.5, False, 190, True, False, 7.5, 45),
    (72.5, True, 190, True, True, 7.5, 73),
    (42.5, False, 110, False, True, 3.5, 5),
    (57.5, True, 150, False, False, 5.5, 14),
]
# age, male, pressure, smoker, body mass index, printed percentage
WITHOUT = [
    (72.5, True, 190, False, 17.5, 40),
    (42.5, True, 110, False, 17.5, 2),
    (72.5, True, 190, True, 37.5, 60),
    (72.5, False, 190, False, 17.5, 33),
    (57.5, False, 150, True, 27.5, 22),
    (42.5, False, 110, True, 37.5, 9),
]


@pytest.mark.parametrize(
    ("age", "male", "pressure", "smoker", "diabetes", "cholesterol", "printed"), WITH_CHOLESTEROL
)
def test_the_chart_with_cholesterol(age, male, pressure, smoker, diabetes, cholesterol, printed):
    person = Heart(age, male, pressure, smoker, diabetes, cholesterol)
    assert round(region_risk("EG", person) * 100) == printed


@pytest.mark.parametrize(("age", "male", "pressure", "smoker", "bmi", "printed"), WITHOUT)
def test_the_chart_without_cholesterol(age, male, pressure, smoker, bmi, printed):
    assert round(region_risk("EG", Heart(age, male, pressure, smoker, bmi=bmi)) * 100) == printed


def test_every_country_has_a_region_with_numbers_for_both_sexes():
    assert len(COUNTRIES) == 195 and set(COUNTRIES.values()) == set(RECALIBRATION) == set(range(1, 22))
    assert all(len(region[male]) == 8 for region in RECALIBRATION.values() for male in (True, False))
    person = Heart(60, True, 140, False, cholesterol=5.5)
    assert region_risk("EG", person) != region_risk("FR", person)  # the same person, other rates


def test_extreme_numbers_stay_a_probability():
    for person in (Heart(80, True, 250, True, True, 30.0), Heart(40, False, 70, False, cholesterol=1.0)):
        assert 0 <= region_risk("EG", person) <= 1


def test_one_of_cholesterol_and_body_mass_index_is_needed():
    with pytest.raises(ValueError, match="needed"):
        risk(Heart(60, True, 140, False), RECALIBRATION[1][True])
