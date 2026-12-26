"""One reading of one blood test: the written rules, then the models for what nobody has measured."""

from dataclasses import dataclass

from . import rules
from .predict import Screen, Screens

RANK = {"high": 2, "watch": 1, "info": 0, "ok": 0}


@dataclass(frozen=True)
class Assessment:
    urgency: str  # high, watch or ok
    flags: list[rules.Flag]
    findings: list[rules.Finding]
    screens: list[Screen]
    computed: dict[str, float]
    next_tests: list[str]  # most useful first


def assess(
    values: dict[str, float], age: float, male: bool, pregnant: bool, screens: Screens | None
) -> Assessment:
    findings = sorted(rules.findings(values, age, male, pregnant), key=lambda f: -RANK[f.urgency])
    # The models learnt from adults who were not pregnant: for anyone else they say nothing.
    screened = screens.assess(values, age, male) if screens and not pregnant else []

    wanted = [test for finding in findings for test in finding.tests]
    for band in ("likely", "uncertain"):
        wanted += [s.test for s in screened if s.band == band and s.probability > s.usual]
    urgency = max((f.urgency for f in findings), key=RANK.get, default="ok")
    if urgency in ("info", "ok"):
        urgency = "watch" if any(s.band == "likely" for s in screened) else "ok"
    return Assessment(
        urgency,
        rules.flags(values, male, pregnant),
        findings,
        screened,
        {k: round(v, 2) for k, v in rules.computed(values, age, male).items()},
        list(dict.fromkeys(wanted)),
    )
