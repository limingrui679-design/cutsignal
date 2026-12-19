"""Offline invariants. Fixtures never contribute to the two real-data comparisons."""

import json
import unittest
from unittest.mock import patch

from . import study as s


def example():
    return {(i, "bench press", 1): (50 + 2 * i, 6, 8, 10) for i in range(1, 5)}


class ControlledTests(unittest.TestCase):
    def test_untrusted_bytes_are_rejected_before_parsing(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            s.rows(b"bad file", s.MITTER[1], 1, [], [])

    def test_future_sets_cannot_change_the_estimate(self):
        prefix = example()
        poisoned = {**prefix, (5, "bench press", 1): (999, 1, 2, 3), (6, "leg press", 1): (999, 11, 12, 13)}
        for cue in (0, 2, 4):
            self.assertEqual(s.prefix_model(prefix, cue), s.prefix_model(poisoned, cue))

    def test_missing_visit_does_not_become_a_zero_slope(self):
        batch = example()
        batch[4, "bench press", 1] = (50, 10, 13, 16)
        self.assertIsNone(s.slopes(s.prefix_model(batch), "bench press"))
        self.assertIsNotNone(s.slopes(s.prefix_model(batch, 2), "bench press"))
        # Repetitions actually performed, not the adjusted total, drive the original gate.
        batch[4, "bench press", 1] = (50, 12, 15, 17)
        self.assertIsNotNone(s.slopes(s.prefix_model(batch, 2), "bench press"))
        batch[4, "bench press", 1] = (50, 12, 16, 18)
        self.assertIsNone(s.slopes(s.prefix_model(batch, 2), "bench press"))

    def test_relative_scale_and_direct_comparator(self):
        # 4 kg per visit at 80 kg starting strength is +5 pp. The future change is +2.5 pp.
        ref = [80, 84, 88, 92, 100, 102]
        self.assertEqual(
            s.trend_errors((3, 4), ref), {"hierarchical": 0.5, "raw": 1.5, "unchanged": -2.5, "past_direct_ols": 2.5}
        )
        alt = [80, 84, 88, 92, 130, 129]

        def predictions(values):
            return {k: v + s.future_change(values) for k, v in s.trend_errors((3, 4), values).items()}

        self.assertEqual(predictions(ref), predictions(alt))

    def test_cue_translation_matches_observed_repetitions(self):
        full = s.prefix_model(example()).session_metrics
        for cue in (2, 4):
            estimated = s.prefix_model(example(), cue).session_metrics
            self.assertEqual([m.e1rm_kg for m in full], [m.e1rm_kg for m in estimated])
            plain = s.prefix_model(example(), cue, False).session_metrics
            self.assertTrue(all(x.e1rm_kg > y.e1rm_kg for x, y in zip(estimated, plain, strict=True)))

    def test_retest_baselines_share_the_repetition_limit(self):
        batch = [s.record(1, "bench press", 75, 10), s.record(1, "bench press", 200, 16)]
        results = s.first_visit_forecasts(batch)
        self.assertEqual(results["cutsignal"], 100)
        self.assertEqual(results["epley"], 100)
        self.assertEqual(results["brzycki"], 100)
        self.assertEqual(results["lombardi"], 75 * 10**0.10)

    def test_pair_orientation_and_ties(self):
        data = [{"signal": 0, "other": 2}, {"signal": 1, "other": -1}, {"signal": 1, "other": 0}]
        result = s.comparison(data, "signal")["methods"]["other"]
        self.assertAlmostEqual(result["mae_minus_primary"], 1 / 3)
        self.assertEqual(result["primary_better_tied_worse"], [1, 1, 1])
        self.assertEqual(result, s.comparison(data, "signal")["methods"]["other"])
        with self.assertRaisesRegex(ValueError, "support"):
            s.comparison([*data, {"signal": 0}], "signal")

    def test_artifact_accounting(self):
        result = json.loads(s.OUT.read_text(encoding="utf-8"))
        main = result["wiedenmann"]
        self.assertEqual(
            main["flow"],
            {
                "reference_participants": 30,
                "exact_duplicate_test_rows": 1,
                "completed": 26,
                "source_set_rows": 966,
                "exact_duplicates": 6,
                "missing_end": 1,
                "training_rows": 624,
            },
        )
        for ex, n in zip(s.EXERCISES, (26, 18), strict=True):
            item = main["change_pp_of_initial_per_visit"][ex]
            self.assertEqual(item["failure"]["people"], n)
            self.assertEqual(item["insufficient_sessions"], 26 - n)
            self.assertEqual(sum(item["observed_final_decrease_equal_increase"]), 26)
            for bucket in item["cue_sensitivity"].values():
                self.assertLessEqual(bucket["matched_to_failure"]["people"], n)
                self.assertGreaterEqual(bucket["all_call_eligible"]["people"], n)
                self.assertLessEqual(bucket["all_call_eligible"]["people"], 26)
        self.assertEqual(result["mitter"]["visit_3_maximum_kg"]["people"], 24)
        self.assertEqual(result["mitter"]["declined_to_infer_trend"], 24)

    def test_late_reset_load_does_not_affect_retest_prediction(self):
        def fixture(v4):
            return [(i, 90, 80, 70, 60, 3, 6, 9, 95, v4, 70, 60, 4, 7, 10) for i in range(24)]

        with patch.object(s, "rows", return_value=fixture(80)):
            a = s.bench_retest(b"fixture")
        with patch.object(s, "rows", return_value=fixture(140)):
            b = s.bench_retest(b"fixture")
        self.assertEqual(a["visit_3_maximum_kg"], b["visit_3_maximum_kg"])
        key = "same_protocol_change_pp_descriptive_only"
        self.assertNotEqual(a[key], b[key])

    def test_disagreeing_duplicate_tests_abort_before_analysis(self):
        tests = [("example", "1", "60", "75"), ("example", "1", "60", "76")]
        with patch.object(s, "rows", side_effect=[[], tests]), self.assertRaisesRegex(ValueError, "invalid 1RM key"):
            s.load_trajectories(b"fixture")

    def test_disagreeing_duplicate_sets_abort_before_analysis(self):
        tests = [("example", "1", "60", "75")]
        sets = [("example", "1", "bench press", "1", "45", "5", "7", k) for k in ("9", "10")]
        with (
            patch.object(s, "rows", side_effect=[sets, tests]),
            self.assertRaisesRegex(ValueError, "conflicting duplicate"),
        ):
            s.load_trajectories(b"fixture")
