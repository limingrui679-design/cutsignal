"""Independent checks for prospective scoring on irregular reports."""

from datetime import date, timedelta
from fractions import Fraction

import pytest

from transfer import intervals as iv

DAY = timedelta(days=1)
START = date(2000, 1, 1)


def brute(donors, history):
    for x in sorted({z for row in [*donors, history] for z in row}):
        mass = sum(Fraction(sum(z <= x for z in row), len(row)) for row in donors) / len(donors)
        target = Fraction(9, 10) * (20 + len(history))
        if 20 * mass + sum(z <= x for z in history) >= target:
            return x
    raise AssertionError("No empirical quantile")


def test_weighting_ties_and_exact_quantiles():
    donors = [[0.1] * 15, [0.9, 0.9, 0.9, 1.0, 4.0]]
    ref = iv.Reference.from_people(donors)
    assert ref.quantile() == 1.0  # exactly 90%, no floating point tie break
    for n in range(61):
        previous = [0.0, 0.2, 0.95, 1.0, 5.0] * 12
        assert ref.quantile(previous[:n]) == brute(donors, previous[:n])
    with pytest.raises(ValueError):
        ref.quantile([1] * 61)
    for rows in [[], [[]], [[float("nan")]], [[-1]]]:
        with pytest.raises(ValueError):
            iv.Reference.from_people(rows)


def test_boundary_and_miss_cost():
    assert iv.score(0.9, 0.9) == (1, 1.8, 1.8)
    assert iv.score(1.4, 0.9) == pytest.approx((0, 1.8, 11.8))


def rows(delay):
    ref = iv.Reference.from_people([[1]])
    # Two errors > 1 leave the quantile at 1. The third moves the radius only on receipt.
    targets = [
        iv.Target(START + i * DAY, 1, {k: e for k in iv.CENTRES}, START + (i + (delay if i == 2 else 0)) * DAY)
        for i, e in enumerate([3, 3, 3, 0, 0])
    ]
    return list(iv.evaluate({k: ref for k in iv.CENTRES}, targets))


def test_late_measurements_cannot_widen_yesterdays_band():
    assert [r.values["last_local"][1] for r in rows(0)] == [2, 2, 2, 6, 6]
    assert [r.values["last_local"][1] for r in rows(1)] == [2, 2, 2, 2, 6]
    with pytest.raises(ValueError):
        rows(2)


def test_equal_person_weighting_and_empty_strata():
    a, b = rows(0), rows(1)
    out = iv.summarize([a[:1], b[3:]])
    assert out["targets"] == 3
    assert out["methods"]["last_fixed"]["coverage"] == 0.5
    assert iv.summarize([a, b], lambda _: False) is None


def test_changing_target_and_future_reading_leaves_forecasts_and_radii_intact():
    values = {START + i * DAY: v for i, v in enumerate([78, 77.4, 78.1, 78.0, 78.2, 78.3, 78.1])}
    revised = values | {START + 5 * DAY: 80.5, START + 6 * DAY: 77.1}
    refs = {k: iv.Reference.from_people([[0.25, 0.5]]) for k in iv.CENTRES}
    before, after = [list(iv.evaluate(refs, iv.errors(series))) for series in (values, revised)]
    assert before[:2] == after[:2]
    for key in before[2].values:
        assert before[2].values[key][1] == after[2].values[key][1]
    # Check each point forecast directly, independent of rounding and folded errors.
    groups = [[iv.DailyObservation(date=d, weight_kg=w) for d, w in series.items()] for series in (values, revised)]
    p, q = [[r[-1] for r in iv.forecast(g)] for g in groups]
    assert p[:3] == q[:3]
