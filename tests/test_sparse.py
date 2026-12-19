"""Synthetic gap histories and aggregate reconciliation only."""

import json
from datetime import timedelta
from pathlib import Path

import pytest

from transfer.pmdata import cadence
from transfer.sparse import eligible_prior, extract, forecasts, summary


def test_frequency_boundary_counts_days_not_duplicate_entries():
    assert not eligible_prior([0, 12, 34, 88])
    assert eligible_prior([0, 12, 34, 89])
    assert eligible_prior([*range(25), 90])  # 26 observations over 13 weeks
    assert not eligible_prior([*range(26), 90])
    days = [[timedelta(days=i) for i in values] for values in [[0, 12, 34, 89], [*range(25), 90, 90]]]
    result = cadence(days)
    assert result["days"] == 30
    assert result["at_least_90_days_and_at_most_twice_weekly"] == 2


def test_target_date_cannot_qualify_its_own_history():
    short = {0: 70, 12: 71, 34: 72, 88: 73, 130: 74}
    assert list(forecasts(short)) == []
    assert [r[0] for r in forecasts(short | {140: 75})] == [140]


def test_time_shifts_and_held_out_values_preserve_the_issued_forecast():
    prior = {0: 70, 12: 71, 34: 72, 89: 73}
    future = prior | {130: 74, 140: 73}
    issued = list(forecasts(future))
    assert list(forecasts(prior | {130: 88})) == issued[:1]
    shifted = list(forecasts({k + 733: v for k, v in future.items()}))
    assert [r[1:] for r in shifted] == [r[1:] for r in issued]


def test_compare_people_on_their_own_windows_and_reject_bad_inputs():
    win = (20, [1, 0.5, 0, 0, 0])
    loss = (1, [0, 0.5, 1, 1, 1])
    result = summary([[win] * 30, [loss], [loss], [loss], [loss]])
    assert result["adaptive_gain_kg"] == pytest.approx(-0.6)
    assert result["wins_ties_losses"] == [1, 0, 4]
    with pytest.raises(ValueError, match="checksum"):
        extract(b"wrong file")
    with pytest.raises(ValueError, match="Too few"):
        summary([[win]])


def test_published_eligibility_and_direction():
    root = Path(__file__).parents[1]
    counts = json.loads((root / "transfer/pmdata.json").read_text())
    assert counts["all_reported_dates"]["at_least_90_days_and_at_most_twice_weekly"] == 0
    report = json.loads((root / "transfer/sparse.json").read_text())
    overall = report["all"]
    assert overall["targets"] == report["within_week"]["targets"] + report["after_week"]["targets"]
    assert overall["people"] == report["first_per_person"]["targets"] == sum(overall["wins_ties_losses"])
    assert report["eligible_full_series"]["people"] == overall["people"]
    page = (root / "showcase/transfer.html").read_text(encoding="utf-8").split('id="sparse"')[1].split("</section>")[0]
    for name in ("all", "after_week", "after_month"):
        row = report[name]
        assert f">{row['targets']}</td>" in page
        assert all(f">{value:.3f}</td>" in page for value in row["last_median_adaptive_mae_kg"])
