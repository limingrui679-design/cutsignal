"""Clock and cluster checks with artificial diaries. Nothing here accesses participant records."""

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pytest

from transfer.pmdata import SPLIT, Loss, donor_choices, paired_summary, read_diary, replay, verified


def test_select_first_timely_report_and_reject_edited_sources():
    reports = (
        b"date,timestamp,weight\n"
        b"01/12/2019,02/12/2019 18:00:00,80\n"
        b"01/12/2019,02/12/2019 10:00:00,79\n"
        b"02/12/2019,01/12/2019 14:00:00,78\n"
        b"03/12/2019,03/12/2019 10:00:00,\n"
        b"04/12/2019,06/12/2019 10:00:00,81\n"
    )
    dates, stats = read_diary(reports, 1)
    assert dates == {date(2019, 12, 1): (datetime(2019, 12, 2, 10), 79)}
    assert stats == {"forms": 5, "missing": 1, "outside_window": 2, "duplicates": 1}
    assert not read_diary(reports, 0)[0]
    with pytest.raises(ValueError, match="checksum"):
        verified([reports] * 15)


def test_midnight_cutoff_rebuilds_history_instead_of_discarding_the_target():
    days = [SPLIT + timedelta(days=i) for i in range(-5, 3)]
    diary = {d: (datetime.combine(d, time(12)), 70 + i / 10) for i, d in enumerate(days)}
    yesterday = days[4]
    diary[yesterday] = datetime.combine(SPLIT, time.min), 86
    train, test, stats = replay(diary)
    assert len(train) == 1 and stats["late_label"] == 1
    assert stats["asof_replayed"] == 1 and test[0].day == SPLIT and test[0].gap == 2
    assert test[0].last == pytest.approx(0.2)
    clean = {k: v for k, v in diary.items() if k != yesterday}
    assert test[0] == replay(clean)[1][0]
    assert test[1].gap == 1 and test[1] != replay(clean)[1][1]
    changed = diary | {days[-1]: (diary[days[-1]][0], 68)}
    assert replay(changed)[1][:-1] == test[:-1]


def test_bootstrap_never_uses_copies_of_the_test_person_to_train_its_selector():
    gains = np.array([[999, -999], [-1, 1], [-1, 1], [-1, 1]])
    counts = np.array([[2, 1, 1, 1], [2, 3, 1, 0]])
    decisions = donor_choices(gains, counts)
    assert decisions[0, 0].tolist() == [False, True]
    assert decisions[0, 1].tolist() == [True, False]
    assert decisions[1, 0].tolist() == [False, False]
    gains[0] *= -1
    assert np.array_equal(decisions[:, 0], donor_choices(gains, counts)[:, 0])


def test_equal_diary_weighting_and_fixed_pre_split_donors():
    before = Loss(SPLIT - timedelta(days=1), 1, 2, 2, 1)
    win, lose = Loss(SPLIT, 1, 2, 2, 1), Loss(SPLIT, 1, 1, 1, 2)
    a = paired_summary([[before]] * 4, [[win] * 10, [lose], [lose], [lose]])
    assert a["donor_selected_adaptive"] == 13
    assert a["adaptive"]["gain_kg"] == -0.5
    assert a["adaptive"]["pooled_mae_kg"] < a["pooled_last_mae_kg"]
    assert a["donor_choice"]["gain_kg"] == -0.5


def test_public_counts_reconcile_and_all_outputs_are_aggregated():
    root = Path(__file__).parents[1]
    published = json.loads((root / "transfer/pmdata.json").read_text())
    for key in ("by_following_day", "same_day_only"):
        panel = published[key]
        audit = panel["audit"]
        assert audit["forms"] == audit["missing"] + audit["outside_window"] + audit["duplicates"] + audit["dates"]
        assert (
            audit["dates"]
            == audit["warmup"] + audit["late_label"] + panel["training_targets"] + panel["all"]["targets"]
        )
        assert panel["all"]["targets"] == panel["next_day"]["targets"] + panel["later"]["targets"]
        assert panel["all"]["people"] >= 10
        for group in ("all", "next_day", "later"):
            results = panel[group]
            for method in ("adaptive", "restart", "donor_choice"):
                assert results[method]["gain_kg"] == pytest.approx(
                    results["last_mae_kg"] - results[method]["mae_kg"], abs=1.1e-5
                )
        assert audit["asof_replayed"] > 0 if key == "by_following_day" else audit["asof_replayed"] == 0


def test_published_table_uses_the_same_holdout_and_both_weightings():
    root = Path(__file__).parents[1]
    holdout = json.loads((root / "transfer/pmdata.json").read_text())["by_following_day"]["all"]
    page = (root / "showcase/transfer.html").read_text(encoding="utf-8").split('id="diaries"')[1].split("</section>")[0]
    pairs = [(holdout["last_mae_kg"], holdout["pooled_last_mae_kg"])]
    pairs.extend((holdout[m]["mae_kg"], holdout[m]["pooled_mae_kg"]) for m in ("adaptive", "restart", "donor_choice"))
    for person, report in pairs:
        assert f'Per person">{person:.5f}</td><td data-name="Per report">{report:.5f}</td>' in page
    assert f"on {holdout['donor_selected_adaptive']} dates" in page
