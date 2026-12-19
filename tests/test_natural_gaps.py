"""Small artificial fixtures: exercise policy boundaries without personal data."""

from datetime import datetime, timedelta

import pytest

from transfer.natural import compare, daily, replay, verified


def test_day_selection_and_restart_coverage():
    a = datetime(2020, 1, 1, 8)
    stamps = [(a + timedelta(days=n), 70.0 + n / 10) for n in [0, 1, 2, 9, 17, 18, 19, 20]]
    stamps.append((a + timedelta(hours=2), 72.0))
    assert daily(stamps[::-1], latest=False)[a.date()] == 70.0
    assert daily(stamps, latest=True)[a.date()] == 72.0
    rows = list(compare(daily(stamps, latest=False)))
    assert [r[1] for r in rows] == [True, False, False, False, True]
    assert all(r[2] == r[3] for r in rows if not r[1])
    assert replay(stamps, False)["all"]["targets"] == 5


def test_future_and_current_weights_cannot_change_an_issued_forecast():
    a = datetime(2020, 1, 1).date()
    obs = {a + timedelta(days=i): 70.0 for i in (0, 1, 2, 10, 11, 12, 13, 21, 22)}
    changed = dict(obs)
    for i in [21, 22]:
        changed[a + timedelta(days=i)] = 72
    first, second = list(compare(obs)), list(compare(changed))
    assert first[:-2] == second[:-2]
    # Repeat at 21 days with the outcome shifted up and down; reconstruct
    # each point prediction from the difference of squared distances.
    down = dict(changed)
    down[a + timedelta(days=21)] = 68
    third = list(compare(down))
    for k in (2, 3, 4):
        assert abs((second[-2][k] ** 2 - third[-2][k] ** 2) / 8) == pytest.approx(first[-2][k], abs=1e-10)


def test_corrupt_archive_fails_closed(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("truncated")
    with pytest.raises(ValueError, match="digest mismatch"):
        verified(path, "0" * 64)
