from datetime import date, timedelta

import pytest

from transfer.competition import CONFIG, compute, predict, profiles, summary, transition


def test_calendar_transition_matches_composed_daily_variances():
    for n in (1, 8, 364, 9923):
        trend, decay, fluid = transition(n)
        variance = 0.0
        for _ in range(n):
            variance = CONFIG.fluid_ar**2 * variance + CONFIG.fluid_process_sd_kg**2
        assert trend**2 == pytest.approx(n * CONFIG.missing_intake_process_sd_kg**2)
        assert decay == pytest.approx(CONFIG.fluid_ar**n)
        assert fluid**2 == pytest.approx(variance)
    with pytest.raises(ValueError):
        transition(0)


def test_profile_selection_and_forecast_boundary():
    days = [date(2000, 1, 1) + timedelta(days=90 * i) for i in range(6)]
    rows = [dict(name="Fixture", sex="F", age="30", date=d.isoformat(), bodyweight_kg="65") for d in days]
    assert len(list(profiles(rows[::-1]))) == 1
    assert not list(profiles([*rows, rows[0]]))
    assert not list(profiles([{**rows[0], "age": "42"}, *rows[1:]]))
    orig = predict(days[:5], [65] * 4, 17)
    assert predict(days[:5], [75] * 4, 17) == pytest.approx(orig + 10)
    with pytest.raises(ValueError):
        predict(days[:5], [65] * 5, 17)


def test_pairing_and_digest(tmp_path):
    result = summary([[60, 1, 2, 0.75], [270, 2, 3, 1.75]])
    assert result["bootstrap_95"] == [0.25, 0.25]
    assert result["wins_ties_losses"] == [2, 0, 0]
    path = tmp_path / "empty.csv"
    path.touch()
    with pytest.raises(ValueError, match="archive"):
        compute(path)
