"""Ten geographic holdouts, two nutrient editions, three cost rules and an exhaustive oracle."""

import argparse
import hashlib
import json
from decimal import Decimal
from math import lcm

import numpy as np

from cutsignal.models import DietObjectiveWeights, FoodItem, SourceRef
from cutsignal.optimization.diet import optimize_weekly_plan, validate_weekly_plan
from cutsignal.synthetic import demo_constraints

from .sources import CREDITS, ITEMS, MONTHS, PANEL, PROVINCES, ROOT

PANEL_HASH = "eee395f15b73ce84315c141c8be9dc02d1b90e4c5c7f1ce0c489fd5ae25d8abc"
RESULT = ROOT / "results.json"
DAY = demo_constraints().model_copy(update={"days": 1, "max_days_per_food": 1})
# Costs in 1 / MONEY CAD. Nutrients in 1 / UNITS of the original unit.
DEN = lcm(*(x[1] for x in ITEMS))
MONEY = DEN * 100
UNITS = 100_000
TRAIN = 24
CAP = int(DAY.budget_max_per_day * MONEY)
MARGINS = (0, 25, 50)
HEADROOM = (0, 5, 10, 15, 20)
RULES = ("mean", "box", "joint")


def load_panel():
    raw = PANEL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PANEL_HASH:
        raise ValueError("Unexpected price or nutrient snapshot")
    panel = json.loads(raw)
    grams = np.array([x[3] * (DEN // x[1]) for x in ITEMS], dtype=np.int64)
    costs = np.array(panel["package_cents"], dtype=np.int64) * grams

    def values(year):
        rows = []
        for food, item in zip(panel[year], ITEMS, strict=True):
            row = [Decimal(x) * item[3] * UNITS / 100 for x in food["per_100g"]]
            if any(int(x) != x for x in row):
                raise ValueError("Increase nutrient precision")
            rows.append([int(x) for x in row])
        return np.array(rows, dtype=np.int64)

    return costs, values("2015"), values("2026")


def nutrition(total, margin):
    low, high = 1000 - margin, 1000 + margin
    energy, protein, fibre, sodium = total.T
    scale = 1000 * UNITS
    return (
        (low * energy >= DAY.calories_min * scale)
        & (high * energy <= DAY.calories_max * scale)
        & (low * protein >= DAY.protein_min_g * scale)
        & (low * fibre >= DAY.fiber_min_g * scale)
        & (high * sodium <= DAY.sodium_max_mg * scale)
    )


def single_exposure(counts, coefficients):
    """Any one category's coefficients may deviate by 5% in either direction."""
    total = counts @ coefficients
    largest = np.zeros_like(total)
    for j, row in enumerate(coefficients):
        np.maximum(largest, counts[:, j, None] * row, out=largest)
    low = 20 * total - largest
    high = 20 * total + largest
    scale = 20 * UNITS
    return (
        (low[:, 0] >= DAY.calories_min * scale)
        & (high[:, 0] <= DAY.calories_max * scale)
        & (low[:, 1] >= DAY.protein_min_g * scale)
        & (low[:, 2] >= DAY.fiber_min_g * scale)
        & (high[:, 3] <= DAY.sodium_max_mg * scale)
    )


def candidates():
    all_counts = np.indices((3,) * len(ITEMS), dtype=np.int8).reshape(len(ITEMS), -1).T
    return all_counts[np.count_nonzero(all_counts, axis=1) >= DAY.min_unique_foods].astype(np.int64)


def split(costs, index):
    return np.delete(costs[:, :TRAIN, :], index, axis=0).reshape(-1, len(ITEMS)), costs[index, TRAIN:, :]


def choose(options, train):
    """Only the training block is visible here. Exact ties prefer the first count vector."""
    mean = options @ train.sum(axis=0)
    box = options @ train.max(axis=0)
    joint = (options @ train.T).max(axis=1)
    selections = {}
    for name, score, denominator in zip(RULES, (mean, box, joint), (len(train), 1, 1), strict=True):
        i = int(score.argmin())
        if score[i] > CAP * denominator:
            raise ValueError(f"No solution within demo cap for {name}")
        selections[name] = (options[i], int(score[i]), denominator, int(np.sum(score == score[i])))
    return selections


def verify_native(prices, old, margin, expected):
    """Cross-check both separable objectives against the actual one-day CutSignal solver."""
    foods = []
    for item, price, nutrients in zip(ITEMS, prices, old, strict=True):
        kcal, protein, fibre, sodium = nutrients / UNITS
        foods.append(
            FoodItem(
                food_id=str(item[2]),
                name=item[0],
                serving_g=item[3],
                price=price / MONEY,
                calories_kcal=kcal,
                protein_g=protein,
                fiber_g=fibre,
                sodium_mg=sodium,
                price_uncertainty=0,
                nutrient_uncertainty=margin / 1000,
                max_servings_per_day=2,
                source=SourceRef(provider="Statistics Canada / Health Canada", record_type="category proxy"),
            )
        )
    result = optimize_weekly_plan(
        foods, DAY, DietObjectiveWeights(prep_time=0, calorie_deviation=0, preference=0, food_count=0)
    )
    check = validate_weekly_plan(result.entries, foods, DAY)
    if not check.feasible or not expected - 1e-7 <= result.total_cost <= expected * 1.001 + 1e-7:
        raise ValueError(f"Native solver disagreement {result.total_cost} vs {expected}, {check.violations}")
    return result.total_cost / expected - 1


def hits(actual, base, denominator):
    # Compare before rounding. No price from the destination enters the budget.
    return [int(np.sum(actual * denominator * 100 <= base * (100 + pct))) for pct in HEADROOM]


def dollars(amount):
    return round(float(amount) / MONEY, 6)


def removal(options, revised, train, test, old, new, base, den):
    """Counterfactual exclusions, one known before optimisation. Same nominal budget for all."""
    mean = options @ train.sum(axis=0)
    reference = revised @ test.T
    scenarios = []
    for i, item in enumerate(ITEMS):
        pool = np.flatnonzero((options[:, i] == 0) & (mean <= CAP * den))
        backstop = reference[revised[:, i] == 0]
        row = {"exclude": item[0], "choices": len(pool), "served": False, "hits": [0] * len(HEADROOM)}
        if len(pool):
            chosen = options[pool[mean[pool].argmin()]]
            applied = test @ chosen
            ok = bool(nutrition(chosen @ new, 0))
            row.update(
                servings=chosen.tolist(),
                served=ok,
                price_hits=hits(applied, base, den),
                before=(chosen @ old / UNITS).tolist(),
                after=(chosen @ new / UNITS).tolist(),
                mean=dollars(applied.mean()),
                costs=[dollars(x) for x in applied],
                over_cap=int(np.sum(applied > CAP)),
            )
            if ok:
                oracle = backstop.min(axis=0)
                if np.any(applied < oracle):
                    raise ValueError("Removal outperformed its hindsight oracle")
                row.update(hits=hits(applied, base, den), premium=dollars((applied - oracle).mean()))
        scenarios.append(row)
    return scenarios


def run(*, native=True):
    costs, old, new = load_panel()
    baskets = candidates()
    history = baskets @ old
    revised = baskets @ new
    valid = nutrition(revised, 0)
    feasible = baskets[valid]
    design = {m: baskets[nutrition(history, m)] for m in MARGINS}
    masks = {str(m / 10): opts for m, opts in design.items()}
    masks["single"] = design[0][single_exposure(design[0], old)]
    folds = []
    gaps = []
    for index, province in enumerate(PROVINCES):
        train, test = split(costs, index)
        oracle = (feasible @ test.T).min(axis=0)
        if oracle.max() > CAP:
            raise ValueError("No feasible hindsight reference in at least one month")
        policies = []
        for m, options in design.items():
            selected = choose(options, train)
            if m == 0:
                _, base, den, _ = selected["mean"]
            for name, (counts, score, scale, ties) in selected.items():
                if native and name != "joint":
                    prices = train.mean(axis=0) if name == "mean" else train.max(axis=0)
                    gaps.append(verify_native(prices, old, m, score / (MONEY * scale)))
                actual = test @ counts
                recheck = counts @ new
                passed = bool(nutrition(recheck, 0))
                if passed and (actual < oracle).any():
                    raise ValueError("Feasible plan undercut the exhaustive lower bound")
                policies.append(
                    dict(
                        rule=name,
                        margin=m / 10,
                        servings=counts.tolist(),
                        ties=ties,
                        objective=dollars(score / scale),
                        old=(counts @ old / UNITS).tolist(),
                        new=(recheck / UNITS).tolist(),
                        nutrition=passed,
                        over_cap=int(np.sum(actual > CAP)),
                        hits=hits(actual, base, den),
                        costs=[dollars(x) for x in actual],
                        mean=dollars(actual.mean()),
                        worst=dollars(actual.max()),
                        premium=dollars((actual - oracle).mean()) if passed else None,
                    )
                )
        folds.append(
            {
                "province": province,
                "anchor": dollars(base / den),
                "oracle": [dollars(x) for x in oracle],
                "policies": policies,
                "exclusions": {
                    key: removal(opts, feasible, train, test, old, new, base, den) for key, opts in masks.items()
                },
                "train_region_hits": hits(costs[index, :TRAIN, :] @ policies[0]["servings"], base, den),
                "oracle_hits": hits(oracle, base, den),
                "equal_to_oracle": int(np.sum((test @ policies[0]["servings"]) == oracle)),
            }
        )
    if native:
        print(f"{len(gaps)} checked native solves. Largest relative cost gap: {max(gaps):.8%}")
    totals = []
    for group in zip(*(f["policies"] for f in folds), strict=True):
        ref = group[0]
        ok = [p for p in group if p["nutrition"]]
        totals.append(
            dict(
                rule=ref["rule"],
                margin=ref["margin"],
                distinct=len({tuple(p["servings"]) for p in group}),
                nutrition_folds=len(ok),
                over_cap=sum(p["over_cap"] for p in group),
                price_hits=[sum(p["hits"][j] for p in group) for j in range(len(HEADROOM))],
                both=[sum(p["hits"][j] for p in ok) for j in range(len(HEADROOM))],
                mean=round(float(np.mean([p["mean"] for p in group])), 5),
                worst=max(p["worst"] for p in group),
            )
        )
    return dict(
        attribution=CREDITS,
        digest=PANEL_HASH,
        items=[i[0] for i in ITEMS],
        grams=[i[3] for i in ITEMS],
        months=MONTHS[TRAIN:],
        train_months=MONTHS[:TRAIN],
        headroom=HEADROOM,
        grid=3 ** len(ITEMS),
        variety=len(baskets),
        design={key: len(v) for key, v in masks.items()},
        exclusion_summary={key: summarise([row for f in folds for row in f["exclusions"][key]]) for key in masks},
        revised=len(feasible),
        lost=int(np.sum(nutrition(history, 0) & ~valid)),
        gained=int(np.sum(~nutrition(history, 0) & valid)),
        totals=totals,
        folds=folds,
    )


def summarise(rows):
    return dict(
        designed=sum(bool(r["choices"]) for r in rows),
        valid=sum(r["served"] for r in rows),
        hits=[sum(r["hits"][j] for r in rows) for j in range(len(HEADROOM))],
        price_hits=[sum(r["price_hits"][j] for r in rows if r["choices"]) for j in range(len(HEADROOM))],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = run()
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if raw != RESULT.read_text(encoding="utf-8"):
            raise SystemExit("Canadian holdout results changed")
    else:
        RESULT.write_text(raw, encoding="utf-8")
    print(data["design"], data["revised"], data["lost"], data["gained"])
    for p in data["totals"]:
        print(*p.values())


if __name__ == "__main__":
    main()
