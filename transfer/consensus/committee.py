"""Audit seed disagreement with fixed panels. Export only counts summed over the same diary windows."""

import argparse
import hashlib
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from typing import NamedTuple

from ..plateau import study

SEEDS = tuple(study.CONFIG.filter.random_seed + i for i in range(10))
MODES = ("as_recorded", "lag_one", "no_intake")
MORE = "collect_more_data"
HOLD = "abstain"
REVIEW = "consider_review"
ACTIONS = {MORE, "continue", "continue_observing", REVIEW}
OUTPUT = Path(__file__).with_name("results.json")


class Vote(NamedTuple):
    label: str
    at_threshold: bool


def committee(votes, rule):
    """Keep the original labels when supported. Disagreement is a distinct withheld output."""
    study.require(rule in {"single", "majority", "guarded"}, "Unknown rule")
    study.require(len(votes) == (1 if rule == "single" else 5), "Incomplete panel")
    study.require(all(v.label in ACTIONS for v in votes), "Invalid model output")
    study.require(all(v.at_threshold or v.label != REVIEW for v in votes), "Review below threshold")
    if rule == "single":
        return votes[0].label, "single"
    counts = Counter(v.label for v in votes)
    winner, n = counts.most_common(1)[0]
    if rule == "majority":
        return (winner, "majority") if n >= 3 else (HOLD, "no_majority")
    if counts[MORE] == 5:
        return MORE, "unanimous"
    if MORE in counts:
        return HOLD, "data_gate_split"
    if n < 5:
        return HOLD, "action_split"
    if len({v.at_threshold for v in votes}) > 1:
        return HOLD, "threshold_split"
    return winner, "unanimous"


def compare(ballots, pairs, rule):
    """Count votes and paired outcomes separately, retaining the denominators of both."""
    statuses, reasons, pairs_count = Counter(), Counter(), Counter()
    for row in ballots:
        for left, right in pairs:
            labels = []
            for panel in (left, right):
                votes = [row[i] for i in panel]
                label, reason = committee(votes, rule)
                labels.append(label)
                statuses[label] += 1
                if label == HOLD:
                    reasons[reason] += 1
                if label not in (MORE, HOLD) and any(v.label == MORE for v in votes):
                    pairs_count["overrode_data_request"] += 1
            a, b = labels
            if a != b:
                pairs_count["different_outputs"] += 1
            if a == b == HOLD:
                pairs_count["both_abstain"] += 1
            if HOLD not in labels:
                pairs_count["both_return"] += 1
                pairs_count["both_return_different"] += int(a != b)
                if MORE not in labels:
                    pairs_count["both_beyond_data_request"] += 1
                    pairs_count["both_beyond_different"] += int(a != b)
    n = len(ballots) * len(pairs)
    study.require(sum(statuses.values()) == 2 * n, "Lost a panel")
    study.require(sum(reasons.values()) == statuses[HOLD], "Lost an abstention reason")
    if rule == "guarded":
        study.require(pairs_count["overrode_data_request"] == 0, "Evidence veto failed")
    return {
        "windows": len(ballots),
        "pairs_per_window": len(pairs),
        "panel_outputs": 2 * n,
        "outputs": dict(sorted(statuses.items())),
        "beyond_data_request": 2 * n - statuses[MORE] - statuses[HOLD],
        "abstentions": statuses[HOLD],
        "abstention_reasons": dict(sorted(reasons.items())),
        "overrode_data_request": pairs_count["overrode_data_request"],
        "paired_comparisons": n,
        "different_outputs": pairs_count["different_outputs"],
        "both_abstain": pairs_count["both_abstain"],
        "both_return": pairs_count["both_return"],
        "both_return_different": pairs_count["both_return_different"],
        "both_beyond_data_request": pairs_count["both_beyond_data_request"],
        "both_beyond_different": pairs_count["both_beyond_different"],
    }


def partition_pairs():
    # Fix seed zero in the first panel so an unordered partition appears only once.
    panels = [
        ((0, *group), tuple(i for i in range(1, 10) if i not in group)) for group in combinations(range(1, 10), 4)
    ]
    singles = [((i,), (j,)) for i, j in combinations(range(10), 2)]
    return dict(single=singles, majority=panels, guarded=panels)


def summary(signals, actual, published):
    """Evaluate coverage before describing the separate numerical trend stability."""
    ballots = [[Vote(x.action, x.mass >= study.CONFIG.plateau_probability_threshold) for x in row] for row in signals]
    study.require(len(ballots) == published["eligible"] == 9 and all(len(r) == 10 for r in ballots), "Calendar changed")
    study.require(Counter(row[0].label for row in ballots) == published["gate"]["actions"], "Baseline mismatch")
    for j, saved in enumerate(published["seed_check"], 1):
        observed = {
            "seed": SEEDS[j],
            "action_changed": sum(row[0].label != row[j].label for row in ballots),
            "threshold_changed": sum(row[0].at_threshold != row[j].at_threshold for row in ballots),
            "review": sum(row[j].label == REVIEW for row in ballots),
        }
        study.require(observed == saved, "Previous seed comparison changed")
    out = {
        "ten_seed_unanimous_windows": sum(len({x.label for x in row}) == 1 for row in ballots),
        "fixed_pairs": {},
        "all_partitions": {},
    }
    for rule, pairs in partition_pairs().items():
        primary = [((0,), (5,))] if rule == "single" else [(range(5), range(5, 10))]
        out["fixed_pairs"][rule] = compare(ballots, primary, rule)
        out["all_partitions"][rule] = compare(ballots, pairs, rule)
    # All windows remain here regardless of abstention. These rates never determine a vote.
    numerical = {}
    for method, groups in (("single", ((0,), (5,))), ("median_of_five", (range(5), range(5, 10)))):
        a, b = [[median(row[i].particle for i in group) for row in signals] for group in groups]
        numerical[method] = {
            "mean_abs_panel_difference": mean(abs(x - y) for x, y in zip(a, b, strict=True)),
            "future_ols_mae": [mean(abs(v - z) for v, z in zip(panel, actual, strict=True)) for panel in (a, b)],
        }
    study.require(
        round(numerical["single"]["future_ols_mae"][0], 6) == published["future_ols"]["mae_kg_week"]["particle"],
        "Previous slope comparison changed",
    )
    out["rate_kg_week"] = numerical
    return out


def compute():
    source = study.OUTPUT.read_bytes().replace(b"\r\n", b"\n")
    prior = json.loads(source)
    study.require(prior["inputs"]["diet_csv"] == study.DIET_SHA, "Unmatched diary")
    (person,), cutoffs = study.diary_reader(study.pmdata.download(study.KAGGLE))
    results = dict(
        digest=study.DIET_SHA,
        parent_aggregate_sha256=hashlib.sha256(source).hexdigest(),
        people=1,
        windows=len(cutoffs),
        seeds=list(SEEDS),
    )
    for mode in MODES:
        histories = [study.history(person, day, mode) for day in cutoffs]
        values = [[study.signal(rows, seed) for seed in SEEDS] for rows in histories]
        study.require(all(x is not None for row in values for x in row), "History missing")
        targets = [study.followup(person, day)[0] for day in cutoffs]
        results[mode] = summary(values, targets, prior["diary"]["modes"][mode])
        print("Verified original seed results and both panels for", mode)
    return study.rounded(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--check", action="store_true", help="Compare against stored aggregates (default)")
    options.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = compute()
    if args.write:
        OUTPUT.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    else:
        study.require(data == json.loads(OUTPUT.read_text(encoding="utf-8")), "Seed comparison changed")
