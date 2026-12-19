"""Independent finite-set and supporting-line checks for the published basket frontier."""

import json
from fractions import Fraction
from hashlib import sha256
from math import lcm
from pathlib import Path
from unittest import TestCase

import numpy as np

from . import frontier as model
from .study import single_exposure

HERE = Path(__file__).parent
UNIT = 100_000
PREMIUMS = [0, 1, 2, 5, 10]


def slack(totals, scale=UNIT):
    """Signed distance to each of the five limits, in integer nutrient units."""
    energy, protein, fibre, sodium = totals.T
    return np.column_stack(
        (energy - 1750 * scale, 2150 * scale - energy, protein - 120 * scale, fibre - 24 * scale, 2500 * scale - sodium)
    )


def exact_radii(options, nutrients):
    """Intersect every category/constraint interval without aggregating worst exposures."""
    headroom = slack(options @ nutrients)
    num = np.ones(len(options), dtype=np.int64)
    den = num.copy()
    for servings, coefficients in zip(options.T, nutrients, strict=True):
        for room, nutrient in zip(headroom.T, coefficients[[0, 0, 1, 2, 3]], strict=True):
            contribution = servings * nutrient
            tighter = room * den < num * contribution
            num[tighter] = room[tighter]
            den[tighter] = contribution[tighter]
    return [Fraction(int(n), int(d)) for n, d in zip(num, den, strict=True)]


def reverse_scan(pool, costs, rank):
    """Scan from most robust to least. Break equal-radius ties by cost then count-vector order."""
    order = pool[np.lexsort((pool, costs[pool], -rank[pool]))]
    prices = costs[order]
    records = np.r_[True, prices[1:] < np.minimum.accumulate(prices[:-1])]
    return order[records][::-1].tolist()


def admissible(cost, radius, i):
    """Intersect the pairwise inequalities for maximizing radius - slope * cost."""
    slopes = [(radius[j] - radius[i]) / (cost[j] - cost[i]) for j in range(len(cost)) if j != i]
    lower = max(slopes[i:], default=Fraction(0))
    return i == 0 or lower <= min(slopes[:i])


def coefficients(panel, year):
    values = []
    for food, item in zip(panel[year], panel["items"], strict=True):
        row = [Fraction(s) * item[3] * UNIT / 100 for s in food["per_100g"]]
        if any(x.denominator != 1 for x in row):
            raise ValueError("Nonintegral nutrient coefficient")
        values.append([int(x) for x in row])
    return np.array(values, dtype=np.int64)


class FrontierTests(TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "panel.json").read_bytes()
        panel = json.loads(raw)
        cls.data = json.loads((HERE / "frontier.json").read_bytes())
        cls.digest = sha256(raw).hexdigest()
        cls.items = panel["items"]
        cls.provinces = panel["provinces"]
        size = lcm(*(item[1] for item in cls.items))
        cls.money = 100 * size
        cls.prices = np.array(panel["package_cents"], dtype=np.int64) * [size // x[1] * x[3] for x in cls.items]
        cls.old = coefficients(panel, "2015")
        cls.new = coefficients(panel, "2026")
        # Base-three digits enumerate every vector in lexicographic order.
        rows = (np.arange(3**12)[:, None] // (3 ** np.arange(11, -1, -1))) % 3
        rows = rows[np.count_nonzero(rows, axis=1) >= 8]
        cls.plans = rows[(slack(rows @ cls.old) >= 0).all(axis=1)]
        cls.radii = exact_radii(cls.plans, cls.old)
        ranks = {r: i for i, r in enumerate(sorted(set(cls.radii)))}
        cls.rank = np.array([ranks[r] for r in cls.radii])

    def test_all_plans_and_both_directions_at_five_percent(self):
        self.assertEqual(len(self.plans), 30711)
        self.assertEqual(self.radii, model.radii(self.plans, self.old))
        safe = np.ones(len(self.plans), dtype=bool)
        for category in range(12):
            for factor in (19, 21):
                moved = self.old * 20
                moved[category] = self.old[category] * factor
                safe &= (slack(self.plans @ moved, 20 * UNIT) >= 0).all(axis=1)
        np.testing.assert_array_equal(safe, [r >= Fraction(1, 20) for r in self.radii])
        np.testing.assert_array_equal(safe, single_exposure(self.plans, self.old))

    def test_every_published_tradeoff_and_selection(self):
        self.assertEqual(self.data["panel_sha256"], self.digest)
        self.assertEqual(self.data["categories"], [x[0] for x in self.items])
        self.assertEqual(self.data["premiums"], PREMIUMS)
        self.assertEqual([f["province"] for f in self.data["folds"]], self.provinces)
        problems = points = supported = 0
        for k, fold in enumerate(self.data["folds"]):
            training = self.prices[np.arange(10) != k, :24].sum(axis=(0, 1))
            unseen = self.prices[k, 24:]
            costs = self.plans @ training
            anchor = int(costs.min())
            self.assertEqual((fold["units_per_dollar"], fold["price_vectors"]), (self.money, 216))
            self.assertEqual(fold["anchor_cad"], list(divmod(anchor, self.money)))
            for excluded, scenario in zip(range(-1, 12), fold["scenarios"], strict=True):
                with self.subTest(province=fold["province"], exclusion=excluded):
                    mask = costs <= 14 * 216 * self.money
                    if excluded >= 0:
                        mask &= self.plans[:, excluded] == 0
                    pool = np.flatnonzero(mask)
                    self.assertEqual((scenario["exclusion"], scenario["eligible"]), (excluded, len(pool)))
                    chain = reverse_scan(pool, costs, self.rank)
                    cost = [int(costs[i]) for i in chain]
                    radius = [self.radii[i] for i in chain]
                    flags = [admissible(cost, radius, i) for i in range(len(chain))]
                    revised = (slack(self.plans[chain] @ self.new) >= 0).all(axis=1)
                    monthly = self.plans[chain] @ unseen.T
                    for j, (i, p) in enumerate(zip(chain, scenario["frontier"], strict=True)):
                        self.assertEqual(p["counts"], self.plans[i].tolist())
                        self.assertEqual(p["total_cad"], list(divmod(int(cost[j]), self.money)))
                        self.assertEqual(p["radius"], list(radius[j].as_integer_ratio()))
                        self.assertIs(p["supported"], flags[j])
                        self.assertIs(p["revised"], bool(revised[j]))
                        self.assertEqual(
                            p["affordable"],
                            [sum(21600 * int(v) <= anchor * (100 + h) for v in monthly[j]) for h in (0, 5, 10, 15, 20)],
                        )
                    picks = [sum(Fraction(c, cost[0]) <= Fraction(100 + p, 100) for c in cost) - 1 for p in PREMIUMS]
                    self.assertEqual(scenario["picks"], picks)
                    self.assertEqual(scenario["hull_picks"], [max(j for j in range(p + 1) if flags[j]) for p in picks])
                    self.assertEqual(scenario["first_five"], sum(r < Fraction(1, 20) for r in radius))
                    problems += 1
                    points += len(chain)
                    supported += sum(flags)
        self.assertEqual((problems, points, supported), (130, 2325, 771))

    def test_holdouts_only_change_outcomes(self):
        training = self.prices[1:, :24].reshape(216, 12)
        test = self.prices[0, 24:]

        def decisions(revised, later):
            fold = model.evaluate(self.plans, revised, training, later, self.radii, self.provinces[0])
            outcomes = [
                (point.pop("revised"), point.pop("affordable")) for s in fold["scenarios"] for point in s["frontier"]
            ]
            return fold, outcomes

        original, scores = decisions(self.new, test)
        for revised, later in ((np.zeros_like(self.new), test), (self.new, 10 * test)):
            changed, new_scores = decisions(revised, later)
            self.assertEqual(original, changed)
            self.assertNotEqual(scores, new_scores)

    def test_collinear_equal_and_sub_float_ties(self):
        # A middle point exactly on the segment is supported, one infinitesimally below is not.
        options = np.eye(12, dtype=np.int64)[:5]
        prices = np.array([[100, 101, 102, 101, 101] + [0] * 7])
        half = Fraction(1, 2)
        for delta in (0, -1, 1):
            middle = half + Fraction(delta, 2**60)
            self.assertEqual(float(middle), 0.5)
            radius = [Fraction(1, 4), middle, Fraction(3, 4), middle, Fraction(1, 8)]
            fold = model.evaluate(options, self.new, prices, prices, radius, "test")
            s = fold["scenarios"][0]
            self.assertEqual([p["counts"] for p in s["frontier"]], options[:3].tolist())
            self.assertEqual([p["supported"] for p in s["frontier"]], [True, delta >= 0, True])
            self.assertEqual(s["picks"][:3], [0, 1, 2])
            self.assertEqual(s["hull_picks"][1], 0 if delta < 0 else 1)
        base = 10**18
        threshold = base * 105 // 100
        self.assertEqual(float(threshold), float(threshold + 1))
        self.assertEqual(model.select([0, 1, 2], [base, threshold, threshold + 1], 5), 1)

    def test_five_percent_inclusive_to_one_nutrient_tick(self):
        for tick in (-1, 0, 1):
            food = np.array([[950, 100, 15, 800], [950, 25, 15, 800]], dtype=np.int64) * UNIT
            food[1, 1] += tick
            row = np.array([[1, 1]])
            self.assertEqual(model.radii(row, food), [Fraction(5 * UNIT + tick, 100 * UNIT)])
            self.assertEqual(bool(single_exposure(row, food)[0]), tick >= 0)

    def test_summary_preserves_revised_and_affordability_intersection(self):
        self.assertEqual(self.data["headroom"], [0, 5, 10, 15, 20])
        for group, section in (("intact", slice(0, 1)), ("removed", slice(1, None))):
            summary = self.data[group]
            scenarios = [s for f in self.data["folds"] for s in f["scenarios"][section]]
            misses = [sum(not p["supported"] for p in s["frontier"]) for s in scenarios]
            self.assertEqual(summary["scenarios"], len(scenarios))
            self.assertEqual(summary["points"], sum(len(s["frontier"]) for s in scenarios))
            self.assertEqual(summary["unsupported"], sum(misses))
            self.assertEqual(summary["with_unsupported"], len(misses) - misses.count(0))
            published = {p["policy"]: p for p in summary["policies"]}
            self.assertEqual(len(published), 11)
            self.assertEqual(len(summary["policies"]), 11)
            for name, policy in published.items():
                indices = []
                for s in scenarios:
                    index = {"fixed_radius_5": s["first_five"]}
                    for j, pct in enumerate(PREMIUMS):
                        index[f"premium_{pct}"] = s["picks"][j]
                        index[f"hull_{pct}"] = s["hull_picks"][j]
                    indices.append(s["frontier"][index[name]])
                valid = [p for p in indices if p["revised"]]
                self.assertEqual(policy["unsupported"], sum(not p["supported"] for p in indices))
                self.assertEqual(policy["valid"], len(valid))
                totals = [sum(p["affordable"][h] for p in valid) for h in range(5)]
                self.assertEqual(policy["both"], totals)

    def test_zero_radius_and_invalid_start(self):
        plan = np.array([[1, 0]], dtype=np.int64)
        matrix = np.array([[1750, 120, 24, 2500], [0, 0, 0, 0]], dtype=np.int64) * UNIT
        self.assertEqual(model.radii(plan, matrix), [Fraction(0)])
        with self.assertRaises(ValueError):
            model.radii(-plan, matrix)
        with self.assertRaises(ValueError):
            model.radii(plan, matrix - 1)
        with self.assertRaises(ValueError):
            model.radii(plan, np.zeros_like(matrix))
