"""Synthetic unit fixtures only. Published outputs come from the three pinned public sources."""

import json
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from cutsignal.analysis.cut import _decision

from . import study as s

END = date(2019, 12, 31)
DAY = timedelta(days=1)


def panel(offsets, *, slope=0.0):
    weights = {END + i * DAY: (END + i * DAY, 75.0 + slope * i / 7) for i in offsets}
    return s.Series(weights, {})


def signal(particle, mass=0.25):
    return s.Signal(particle, 0.0, mass, 0, "collect_more_data", True, False, True)


class ReplayTests(unittest.TestCase):
    def test_changed_future_cannot_move_posterior(self):
        first = panel(range(-20, 15))
        second = panel(range(-20, 15))
        for i in range(1, 15):
            day = END + i * DAY
            second.weights[day] = day, 75 + i / 7
            second.intake[day] = 2200
        a = s.signal(s.history(first, END, "as_recorded"))
        b = s.signal(s.history(second, END, "as_recorded"))
        self.assertEqual(a, b)
        self.assertEqual(a.action, "collect_more_data")
        self.assertEqual(a.intake, 0)
        self.assertAlmostEqual(s.followup(first, END)[0], 0)
        self.assertAlmostEqual(s.followup(second, END)[0], 1)
        self.assertAlmostEqual(s.followup(second, END)[1], 1)

    def test_backfill_available_only_later(self):
        diary = panel(range(-20, 1))
        diary.weights[END] = END + DAY, 76.0
        self.assertIsNone(s.history(diary, END, "as_recorded")[-1].weight_kg)
        self.assertEqual(s.history(diary, END + DAY, "as_recorded")[-2].weight_kg, 76.0)
        self.assertIsNone(s.history(diary, END + DAY, "same_day_reports")[-2].weight_kg)
        self.assertIsNone(s.history(diary, END + DAY, "same_day_reports")[-1].weight_kg)

    def test_covering_both_weeks(self):
        self.assertIsNone(s.followup(panel(range(1, 11)), END))
        self.assertIsNone(s.followup(panel([1, 2, 3, 4, 8, 9, 10, 11]), END))
        x = panel([1, 2, 3, 4, 8, 9, 10, 11, 14], slope=-0.25)
        for value in s.followup(x, END):
            self.assertAlmostEqual(value, -0.25)
        x.weights[END + 14 * DAY] = END + 16 * DAY, 71.0
        self.assertIsNone(s.followup(x, END))

    def test_level_shift_does_not_change_followup(self):
        data = panel(range(-20, 15))
        for i in range(1, 15):
            day = END + i * DAY
            data.weights[day] = day, 77
        self.assertAlmostEqual(s.followup(data, END)[0], 0)
        self.assertAlmostEqual(s.followup(data, END)[1], 0)

    def test_energy_alignment(self):
        diary = panel(range(-20, 1))
        diary.intake.update({END - DAY: 2150.0, END: 2050.0})
        expected = {"as_recorded": 2050, "lag_one": 2150, "no_intake": None}
        for name, value in expected.items():
            self.assertEqual(s.history(diary, END, name)[-1].energy_intake_kcal, value)

    def test_intake_is_an_independent_gate(self):
        def decision(coverage):
            return _decision(
                days=21,
                weight_completeness=1,
                intake_completeness=coverage,
                tdee_width=600,
                rate=0,
                plateau_probability=0.9,
                config=s.CONFIG,
            ).action

        self.assertEqual(decision(0), "collect_more_data")
        self.assertEqual(decision(0.749), "collect_more_data")
        self.assertEqual(decision(0.75), "consider_review")

    def test_paired_error_uses_whole_people(self):
        case = (0, signal(1), (1, 1))
        results = s.metrics([case, case, case, (1, signal(1), (0, 0))])
        self.assertAlmostEqual(results["mae_kg_week"]["zero"], 0.5)
        self.assertAlmostEqual(results["comparator_minus_particle"]["zero"]["gain"], 0.0)
        self.assertEqual(results["within_person_order"]["people"], 0)
        self.assertIsNone(s.metrics([case])["comparator_minus_particle"]["zero"]["interval"])

    def test_only_within_person_orderings(self):
        cases = [(0, signal(0, 0.2), (1, 1)), (0, signal(0, 0.7), (0, 0)), (1, signal(0, 0.1), (0, 0))]
        result = s.metrics(cases)["within_person_order"]
        self.assertEqual(result["people"], 1)
        self.assertEqual(result["fraction"], 1.0)
        self.assertIsNone(result["interval"])

    def test_missing_future_cannot_remove_gate_audit(self):
        with patch.object(s, "signal", return_value=signal(1)):
            result = s.audit([panel(range(-20, 1))], [END], ["as_recorded"])
        delivery = result["modes"]["as_recorded"]
        self.assertEqual(delivery["eligible"], 1)
        self.assertEqual(delivery["missing_followup"], 1)
        self.assertIsNone(delivery["future_ols"])

    def test_reject_changed_bytes_or_overlapping_followup(self):
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            s.csv_rows(b"bad", s.DIET_SHA)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            s.audit([], [END, END + DAY], ["as_recorded"])

    def test_public_summary(self):
        report = json.loads(s.OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(report["inputs"], {"diet_csv": s.DIET_SHA, "pmdata": s.pmdata.SHA, "s1": s.replay.DIGEST})
        for source, planned in (("s1", 36), ("diary", 9), ("pmdata", 60)):
            self.assertEqual(report[source]["scheduled"], planned)
            for name, stats in report[source]["modes"].items():
                self.assertEqual(planned, stats["eligible"] + stats["below_three_recent_weights"])
                self.assertEqual(stats["eligible"], stats["missing_followup"] + stats["future_ols"]["windows"])
                if source != "diary" or name == "no_intake":
                    self.assertEqual(stats["gate"]["actions"], {"collect_more_data": stats["eligible"]})


if __name__ == "__main__":
    unittest.main()
