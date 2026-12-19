"""All price / one-category robustness trade-offs in the finite Canadian day problem."""

import argparse
import json
from fractions import Fraction

import numpy as np

from .sources import ITEMS, PROVINCES, ROOT
from .study import CAP, DAY, HEADROOM, MONEY, PANEL_HASH, UNITS, candidates, hits, load_panel, nutrition, split

RESULT = ROOT / "frontier.json"
RESERVES = (0, 1, 2, 5, 10)
BOUNDS = (
    (0, 1, DAY.calories_min),
    (0, -1, DAY.calories_max),
    (1, 1, DAY.protein_min_g),
    (2, 1, DAY.fiber_min_g),
    (3, -1, DAY.sodium_max_mg),
)


def radii(options, old):
    """Largest fraction in [0,1] robust to changing *one* category at a time."""
    nutrients = options @ old
    if (options < 0).any() or (old < 0).any() or not nutrition(nutrients, 0).all():
        raise ValueError("Nonnegative contributions and feasible starting plans required")
    maximum = np.zeros_like(nutrients)
    for i, row in enumerate(old):
        np.maximum(maximum, options[:, i, None] * row, out=maximum)
    answer = [Fraction(1)] * len(options)
    for dim, sign, limit in BOUNDS:
        slack = sign * (nutrients[:, dim] - int(limit * UNITS))
        for i, (s, d) in enumerate(zip(slack, maximum[:, dim], strict=True)):
            if d and s < d:
                answer[i] = min(answer[i], Fraction(int(s), int(d)))
    return answer


def frontier(pool, cost, radius):
    """Indices on the discrete frontier. Keep the earliest row for objective ties."""
    chain = []
    for i in sorted(pool, key=cost.__getitem__):
        if chain and radius[i] <= radius[chain[-1]]:
            continue
        if chain and cost[i] == cost[chain[-1]]:
            chain.pop()
        chain.append(int(i))
    return chain


def supported(chain, cost, radius):
    """Upper concave envelope. Points on straight segments also admit a supporting weight."""
    hull = []
    for i in chain:
        while len(hull) >= 2:
            a, b = hull[-2:]
            left = (radius[b] - radius[a]) * (int(cost[i]) - int(cost[b]))
            right = (radius[i] - radius[b]) * (int(cost[b]) - int(cost[a]))
            if left >= right:
                break
            hull.pop()
        hull.append(i)
    return set(hull)


def select(chain, cost, premium):
    """Maximise robustness at the given premium over the scenario's own cheapest plan."""
    cap = int(cost[chain[0]]) * (100 + premium)
    return max((i for i in chain if int(cost[i]) * 100 <= cap), key=cost.__getitem__)


def evaluate(options, new, training, test, radius, province):
    cost = options @ training.sum(axis=0)
    eligible = cost <= CAP * len(training)
    base = int(cost[eligible].min())
    scenarios = []
    for excluded in range(-1, len(ITEMS)):
        pool = np.flatnonzero(eligible if excluded < 0 else eligible & (options[:, excluded] == 0))
        if not len(pool):
            raise ValueError("No solution in training")
        chain = frontier(pool, cost, radius)
        hull = supported(chain, cost, radius)
        picks = [chain.index(select(chain, cost, p)) for p in RESERVES]
        hull_picks = [max(j for j in range(m + 1) if chain[j] in hull) for m in picks]
        five = next((j for j, i in enumerate(chain) if radius[i] >= Fraction(1, 20)), None)
        if five is None:
            raise ValueError("No 5% reference plan")
        # Only this evaluation block receives the later prices and revised coefficients.
        points = []
        for i in chain:
            x = options[i]
            r = radius[i]
            valid = bool(nutrition(x @ new, 0))
            monthly = test @ x
            points.append(
                dict(
                    counts=x.tolist(),
                    total_cad=list(divmod(int(cost[i]), MONEY)),
                    radius=[r.numerator, r.denominator],
                    supported=i in hull,
                    revised=valid,
                    affordable=hits(monthly, base, len(training)),
                )
            )
        scenarios.append(
            dict(
                exclusion=excluded,
                eligible=len(pool),
                frontier=points,
                picks=picks,
                hull_picks=hull_picks,
                first_five=five,
            )
        )
    return dict(
        province=province,
        anchor_cad=list(divmod(base, MONEY)),
        units_per_dollar=MONEY,
        price_vectors=len(training),
        scenarios=scenarios,
    )


def summarize(folds, removed=True):
    scenarios = [s for f in folds for s in f["scenarios"] if (s["exclusion"] >= 0) == removed]
    points = [p for s in scenarios for p in s["frontier"]]
    rows = []

    def policy(name, chosen):
        rows.append(
            dict(
                policy=name,
                unsupported=sum(not p["supported"] for p in chosen),
                valid=sum(p["revised"] for p in chosen),
                both=[
                    sum(p["affordable"][k] for p in chosen if p["revised"]) for k in range(len(chosen[0]["affordable"]))
                ],
            )
        )

    for j, pct in enumerate(RESERVES):
        for label, key in [("premium", "picks"), ("hull", "hull_picks")]:
            policy(f"{label}_{pct}", [s["frontier"][s[key][j]] for s in scenarios])
    policy("fixed_radius_5", [s["frontier"][s["first_five"]] for s in scenarios])
    return dict(
        scenarios=len(scenarios),
        points=len(points),
        unsupported=sum(not p["supported"] for p in points),
        with_unsupported=sum(any(not p["supported"] for p in s["frontier"]) for s in scenarios),
        policies=rows,
    )


def run():
    costs, old, new = load_panel()
    options = candidates()
    options = options[nutrition(options @ old, 0)]
    radius = radii(options, old)
    folds = [evaluate(options, new, *split(costs, i), radius, name) for i, name in enumerate(PROVINCES)]
    return dict(
        panel_sha256=PANEL_HASH,
        headroom=list(HEADROOM),
        categories=[x[0] for x in ITEMS],
        premiums=list(RESERVES),
        intact=summarize(folds, False),
        removed=summarize(folds),
        folds=folds,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run()
    raw = json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if RESULT.read_text(encoding="utf-8") != raw:
            raise SystemExit("Canadian frontier differs")
    else:
        RESULT.write_text(raw, encoding="utf-8")
    print(result["intact"])
    print(result["removed"])
