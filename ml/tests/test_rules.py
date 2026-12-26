"""The written rules, on textbook patterns."""

import pytest

from hemoscope_ml import rules
from hemoscope_ml.analytes import ANALYTES, convert


def codes(values, age=40, male=False, **circumstances):
    return {f.code: f for f in rules.findings(values, age, male, rules.Circumstances(**circumstances))}


@pytest.mark.parametrize(
    "values, code, first_cause",
    [
        ({"hgb": 10, "mcv": 68, "rbc": 5.8}, "anaemia_small", "thalassaemia_trait"),
        ({"hgb": 10, "mcv": 72, "rbc": 3.9}, "anaemia_small", "iron_deficiency"),
        ({"hgb": 10, "mcv": 108}, "anaemia_large", "b12_deficiency"),
        ({"hgb": 10, "mcv": 90}, "anaemia_normal", "chronic_disease"),
    ],
)
def test_the_size_of_the_red_cells_sorts_the_causes_of_anaemia(values, code, first_cause):
    found = codes(values)

    assert found[code].causes[0] == first_cause


def test_the_limit_for_anaemia_follows_sex_and_pregnancy():
    assert "anaemia" in codes({"hgb": 12.5}, male=True)
    assert "anaemia" not in codes({"hgb": 12.5})
    assert "anaemia" not in codes({"hgb": 11.2}, pregnant=True)


@pytest.mark.parametrize(
    "circumstances, limit",
    [
        ({}, 12.0),
        ({"pregnant": True}, 11.0),
        ({"pregnant": True, "trimester": 2}, 10.5),
        ({"cigarettes": 5}, 12.3),
        ({"cigarettes": 15}, 12.5),
        ({"cigarettes": 20}, 12.6),
        ({"elevation": 499}, 12.0),
        ({"elevation": 2000}, 13.4),
        ({"elevation": 6000, "cigarettes": 10}, 15.8),
    ],
)
def test_the_anaemia_limit_of_a_woman_follows_the_who_tables(circumstances, limit):
    assert rules.limits("hgb", False, rules.Circumstances(**circumstances))[0] == limit


def test_a_smoker_high_up_can_be_anaemic_at_a_usual_value():
    assert "anaemia" in codes({"hgb": 12.8}, cigarettes=20, elevation=1500)
    assert "haemoglobin_high" not in codes({"hgb": 16}, elevation=2000)


def test_iron_stores_settle_small_cells():
    assert "iron_empty" in codes({"hgb": 10, "mcv": 70, "ferritin": 8})
    assert codes({"hgb": 10, "mcv": 70, "ferritin": 80})["small_cells_not_iron"].tests == ("electrophoresis",)


def test_a_test_already_given_is_not_asked_for_again():
    assert "b12" not in codes({"hgb": 10, "mcv": 108, "b12": 150})["anaemia_large"].tests


def test_published_formulas():
    worked = rules.computed({"creatinine": 1.0, "ast": 40, "alt": 25, "platelets": 200}, 50, True)

    assert worked["egfr"] == pytest.approx(91.7, abs=0.5)  # CKD-EPI 2021, man of 50
    assert worked["fib4"] == pytest.approx(2.0)  # 50 * 40 / (200 * 5)


def test_units_convert_both_ways_of_writing():
    assert convert("hba1c", 48, "mmol/mol") == pytest.approx(6.54, abs=0.01)
    assert convert("creatinine", 88.42, "µmol/L") == pytest.approx(1.0)
    assert all(a.plausible[0] < a.plausible[1] for a in ANALYTES.values())
