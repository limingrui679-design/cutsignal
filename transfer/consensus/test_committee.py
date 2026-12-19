"""Enumerate panel outputs and verify that abstention never counts as an agreement."""

import json
import unittest
from itertools import product

from . import committee as c


class StabilityTests(unittest.TestCase):
    def test_all_valid_five_member_panels(self):
        choices = [c.Vote(x, b) for x in c.ACTIONS for b in (True, False) if b or x != c.REVIEW]
        self.assertEqual(len(choices) ** 5, 16807)
        for votes in product(choices, repeat=5):
            value, reason = c.committee(votes, "guarded")
            labels = {v.label for v in votes}
            if labels == {c.MORE}:
                self.assertEqual(value, c.MORE)
            elif len(labels) > 1 or len({v.at_threshold for v in votes}) > 1:
                self.assertEqual(value, c.HOLD)
                self.assertNotEqual(reason, "unanimous")
            else:
                self.assertEqual(value, votes[0].label)
            if value == c.REVIEW:
                self.assertTrue(all(v == c.Vote(c.REVIEW, True) for v in votes))

    def test_no_vote_can_override_failed_data_requirement(self):
        votes = [c.Vote(c.REVIEW, True)] * 4 + [c.Vote(c.MORE, True)]
        self.assertEqual(c.committee(votes, "majority")[0], c.REVIEW)
        self.assertEqual(c.committee(votes, "guarded"), (c.HOLD, "data_gate_split"))

    def test_reject_incomplete_or_contradictory_votes(self):
        for invalid in ([c.Vote(c.MORE, False)] * 4, [c.Vote(c.REVIEW, False)] * 5, [c.Vote("unknown", True)] * 5):
            with self.assertRaises(ValueError):
                c.committee(invalid, "guarded")

    def test_symmetric_partition_enumeration(self):
        sets = c.partition_pairs()
        self.assertEqual(len(sets["single"]), 45)
        panels = sets["guarded"]
        self.assertEqual(len(panels), 126)
        self.assertEqual(len({tuple(p) for pair in panels for p in pair}), 252)
        for first, second in panels:
            self.assertEqual(len(first), 5)
            self.assertEqual(len(second), 5)
            self.assertEqual(set(first + second), set(range(10)))

    def test_deferred_pairs_excluded_from_retained_denominator(self):
        a, b = c.Vote(c.MORE, False), c.Vote("continue", False)
        rows = [[a, b] * 5, [a] * 5 + [b] * 5, [a] * 10, [b] * 10]
        results = c.compare(rows, [(range(5), range(5, 10))], "guarded")
        self.assertEqual(results["both_abstain"], 1)
        self.assertEqual(results["both_return"], 3)
        self.assertEqual(results["both_return_different"], 1)
        self.assertEqual(results["both_beyond_data_request"], 1)
        self.assertEqual(results["abstentions"], 2)

    def test_published_denominators(self):
        results = json.loads(c.OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(results["seeds"], list(range(20260820, 20260830)))
        for mode in c.MODES:
            row = results[mode]
            for key in ("fixed_pairs", "all_partitions"):
                guarded = row[key]["guarded"]
                self.assertEqual(guarded["overrode_data_request"], 0)
                self.assertEqual(guarded["windows"], 9)
                self.assertEqual(sum(guarded["outputs"].values()), 2 * guarded["paired_comparisons"])
                if mode == "no_intake":
                    self.assertEqual(guarded["outputs"], {c.MORE: guarded["panel_outputs"]})


if __name__ == "__main__":
    unittest.main()
