"""Seed pairs stay within a cutoff. The posterior and width thresholds have distinct roles."""

import json
import unittest

from . import particle_counts as p


class ParticleCountTests(unittest.TestCase):
    def test_within_cutoff_only(self):
        a = p.Draw("continue_observing", 1.0, 0.5, 620, 100)
        b = p.Draw("collect_more_data", 0.5, 0.8, 670, 50)
        same = p.summarize([[a] * 10, [b] * 10])
        self.assertEqual(same["seed_pairs"], 90)
        self.assertEqual(same["action_splits"], 0)
        self.assertEqual(same["rate_mean_pair_gap_kg_week"], 0.0)
        split = p.summarize([[a] * 5 + [b] * 5])
        for key in ("action_splits", "width_threshold_splits", "posterior_threshold_splits"):
            self.assertEqual(split[key], 25)
        self.assertAlmostEqual(split["rate_mean_pair_gap_kg_week"], 0.5 * 25 / 45)

    def test_published_totals(self):
        obj = json.loads(p.OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(obj["seeds"], list(p.committee.SEEDS))
        self.assertEqual(set(obj["levels"]), {"4000", "8000", "16000"})
        for row in obj["levels"].values():
            self.assertEqual(sum(row["labels"].values()), 90)
            self.assertEqual(row["seed_pairs"], 405)
            self.assertLessEqual(row["width_threshold_splits"], row["action_splits"])
            self.assertEqual(row["guarded_all_partitions"]["overrode_data_request"], 0)


if __name__ == "__main__":
    unittest.main()
