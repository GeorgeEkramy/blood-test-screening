"""From what was typed, in whatever unit, to the units the rules and models use."""

from hemoscope_ml.analytes import ANALYTES, convert

from ..core.errors import InvalidInputError

UNKNOWN = "One of the results is not a test this app knows. Reload the page and try again."
WRONG_UNIT = "{field} cannot be given in that unit."
IMPLAUSIBLE = (
    "{field} does not look right. In {unit} it is between {low} and {high}: check the number and its unit."
)


def canonical(measurements: dict[str, tuple[float, str | None]]) -> dict[str, float]:
    """``{test: (number, unit)}`` to ``{test: number}``, refusing anything that must be a typing mistake."""
    out = {}
    for key, (value, unit) in measurements.items():
        if key not in ANALYTES:
            raise InvalidInputError(UNKNOWN)
        analyte = ANALYTES[key]
        if unit and unit != analyte.unit and unit not in analyte.units:
            raise InvalidInputError(WRONG_UNIT, field=analyte.name)
        number = convert(key, value, unit or analyte.unit)
        low, high = analyte.plausible
        if not low <= number <= high:
            raise InvalidInputError(IMPLAUSIBLE, field=analyte.name, unit=analyte.unit, low=low, high=high)
        out[key] = round(number, 4)
    return out
