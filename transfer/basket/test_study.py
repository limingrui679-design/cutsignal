"""Deterministic tests independent of the downloaded archives."""

import json
from decimal import Decimal
from unittest import TestCase

import numpy as np

from .sources import ITEMS, MONTHS, PROVINCES, prices
from .study import DAY, MONEY, RESULT, TRAIN, UNITS, choose, hits, load_panel, nutrition, single_exposure, split


class Checks(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.costs, cls.old, cls.new = load_panel()
        cls.data = json.loads(RESULT.read_bytes())

    def test_provincial_and_temporal_split(self):
        for k in range(10):
            fit, test = split(self.costs, k)
            self.assertEqual(fit.shape, (216, 12))
            self.assertEqual(test.shape, (22, 12))
            changed = self.costs.copy()
            changed[k, :, :] = 0
            changed[:, TRAIN:, :] = 0
            np.testing.assert_array_equal(split(changed, k)[0], fit)
            np.testing.assert_array_equal(test, self.costs[k, TRAIN:])
        self.assertEqual(MONTHS[TRAIN], "2025-01")
        self.assertEqual(MONTHS[-1], "2026-10")

    def test_units_and_completeness(self):
        self.assertEqual(Decimal(int(self.costs[4, 0, 9])) / MONEY, Decimal("9.99") * 125 / 1000)
        row = {
            "GEO": PROVINCES[0],
            "REF_DATE": MONTHS[0],
            "Products": ITEMS[0][0] + " ",
            "STATUS": "",
            "SYMBOL": "",
            "TERMINATED": "",
            "SCALAR_FACTOR": "units",
            "UOM": "Dollars",
            "VALUE": "2.03",
        }
        for changes, problem in [({"STATUS": "E"}, "flag"), ({"UOM": "kg"}, "Unit"), ({"VALUE": "0"}, "price")]:
            with self.assertRaisesRegex(ValueError, problem):
                prices([row | changes])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prices([row, row])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            prices([row])

    def test_fixed_boundary_and_budget(self):
        exact = np.array([1750, 120, 24, 2500], dtype=np.int64) * UNITS
        self.assertTrue(nutrition(exact, 0))
        for j, d in enumerate([-1, -1, -1, 1]):
            moved = exact.copy()
            moved[j] += d
            self.assertFalse(nutrition(moved, 0))
        self.assertEqual(hits(np.array([110, 111]), 200, 2)[2], 1)

    def test_joint_keeps_actual_price_pairs(self):
        # Both cost 10 in the observations for (1,1). A box can combine two nines.
        choices = np.array([[0, 3], [1, 1], [3, 0]])
        train = np.array([[1, 9], [9, 1]])
        plans = choose(choices, train)
        self.assertEqual(plans["joint"][1], 10)
        self.assertEqual(plans["box"][1], 18)
        for rule in ("mean", "box", "joint"):
            np.testing.assert_array_equal(plans[rule][0], [1, 1])
        # One extreme high price changes which plan is selected.
        changed = choose(np.array([[0, 2], [1, 1]]), np.array([[14, 5], [1, 10]]))
        self.assertEqual(changed["box"][0].tolist(), [0, 2])
        self.assertEqual(changed["joint"][0].tolist(), [1, 1])

    def test_single_exposure_matches_every_extreme(self):
        rows = np.array([p["servings"] for f in self.data["folds"] for p in f["policies"]])
        robust = np.ones(len(rows), dtype=bool)
        for j in range(len(ITEMS)):
            for sign in (-1, 1):
                modified = self.old * 20
                modified[j] += self.old[j] * sign
                kcal, protein, fibre, sodium = (rows @ modified).T
                k = 20 * UNITS
                robust &= (
                    (kcal >= 1750 * k)
                    & (kcal <= 2150 * k)
                    & (protein >= 120 * k)
                    & (fibre >= 24 * k)
                    & (sodium <= 2500 * k)
                )
        np.testing.assert_array_equal(single_exposure(rows, self.old), robust)

    def test_recompute_each_published_plan(self):
        for i, fold in enumerate(self.data["folds"]):
            fit, test = split(self.costs, i)
            anchor = np.array(fold["policies"][0]["servings"]) @ fit.sum(axis=0)
            for p in fold["policies"]:
                counts = np.array(p["servings"])
                self.assertGreaterEqual(np.count_nonzero(counts), DAY.min_unique_foods)
                self.assertTrue(nutrition(counts @ self.old, int(p["margin"] * 10)))
                np.testing.assert_allclose(test @ counts / MONEY, p["costs"], atol=5.01e-7, rtol=0)
                self.assertEqual(hits(test @ counts, anchor, len(fit)), p["hits"])
            for group in fold["exclusions"].values():
                for j, scenario in enumerate(group):
                    counts = np.array(scenario["servings"])
                    self.assertEqual(counts[j], 0)
                    self.assertEqual(scenario["served"], bool(nutrition(counts @ self.new, 0)))
                    expected = hits(test @ counts, anchor, len(fit))
                    self.assertEqual(scenario["price_hits"], expected)
                    self.assertEqual(scenario["hits"], expected if scenario["served"] else [0] * 5)

    def test_allocations_and_exclusions_are_distinct(self):
        self.assertEqual(sum(f["equal_to_oracle"] for f in self.data["folds"]), 220)
        self.assertEqual(sum(f["train_region_hits"][2] for f in self.data["folds"]), 240)
        self.assertEqual(self.data["totals"][0]["both"][2], 134)
        for key, n, count in [("0.0", 100, 584), ("single", 120, 587), ("2.5", 120, 89), ("5.0", 120, 0)]:
            s = self.data["exclusion_summary"][key]
            self.assertEqual(s["valid"], n)
            self.assertEqual(s["hits"][2], count)
