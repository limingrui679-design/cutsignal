"""Test Monte Carlo sensitivity at fixed information sets. Never load future outcomes for scoring."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
from statistics import mean, stdev
from typing import NamedTuple

from ..plateau import study
from . import committee

LEVELS = (4000, 8000, 16000)
OUTPUT = Path(__file__).with_name("particle_counts.json")


class Draw(NamedTuple):
    action: str
    rate: float
    mass: float
    width: float
    ancestors: int


def run_once(history, seed, particles, *, proposal="bootstrap"):
    base = study.CONFIG
    cfg = base.filter.model_copy(update={"particles": particles, "random_seed": seed, "proposal": proposal})
    result = study.analyze_cut(history, base.model_copy(update={"filter": cfg}))
    lo, hi = result.latest_tdee_interval_kcal
    study.require(result.days == 21 and result.end_date == history[-1].date, "Cutoff moved")
    study.require(result.weight_completeness >= base.minimum_weight_completeness, "Weight coverage changed")
    study.require(result.intake_completeness >= base.minimum_intake_completeness, "Intake coverage changed")
    study.require(
        (result.decision.action == committee.MORE) == (hi - lo > base.maximum_tdee_interval_width),
        "Unexpected gate",
    )
    return Draw(
        result.decision.action,
        result.latest_trend_kg_per_week,
        result.plateau_probability,
        hi - lo,
        result.rate_posterior_distinct_ancestors,
    )


def summarize(grid):
    rows = [item for row in grid for item in row]
    pairs = [(a, b) for row in grid for a, b in combinations(row, 2)]
    cutoff = study.CONFIG.plateau_probability_threshold
    precision = study.CONFIG.maximum_tdee_interval_width
    ballots = [[committee.Vote(x.action, x.mass >= cutoff) for x in row] for row in grid]
    guarded = committee.compare(ballots, committee.partition_pairs()["guarded"], "guarded")
    return dict(
        runs=len(rows),
        seed_pairs=len(pairs),
        rate_mean_pair_gap_kg_week=mean(abs(a.rate - b.rate) for a, b in pairs),
        rate_mean_within_cutoff_sd_kg_week=mean(stdev(v.rate for v in row) for row in grid),
        posterior_mean_pair_gap=mean(abs(a.mass - b.mass) for a, b in pairs),
        width_mean_pair_gap_kcal_day=mean(abs(a.width - b.width) for a, b in pairs),
        mean_distinct_start_ancestors=mean(v.ancestors for v in rows),
        posterior_threshold_splits=sum((a.mass >= cutoff) != (b.mass >= cutoff) for a, b in pairs),
        width_threshold_splits=sum((a.width > precision) != (b.width > precision) for a, b in pairs),
        action_splits=sum(a.action != b.action for a, b in pairs),
        unanimous_windows=sum(len({v.action for v in row}) == 1 for row in grid),
        labels=dict(sorted(Counter(v.action for v in rows).items())),
        guarded_all_partitions=guarded,
    )


def replay_level(histories, count):
    return summarize([[run_once(h, seed, count) for seed in committee.SEEDS] for h in histories])


def compute(workers):
    study.require(study.CONFIG.filter.particles == LEVELS[0], "Default particle count changed")
    (person,), days = study.diary_reader(study.pmdata.download(study.KAGGLE))
    histories = [study.history(person, cutoff, "as_recorded") for cutoff in days]
    study.require(len(histories) == 9, "Calendar changed")
    prior = json.loads(committee.OUTPUT.read_text(encoding="utf-8"))
    study.require(prior["seeds"] == list(committee.SEEDS), "Seed schedule changed")
    results = {
        "diary_sha256": study.DIET_SHA,
        "people": 1,
        "windows": len(days),
        "seeds": list(committee.SEEDS),
        "levels": {},
    }
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [(n, pool.submit(replay_level, histories, n)) for n in LEVELS]
        for count, job in jobs:
            summary = job.result()
            if count == LEVELS[0]:
                reference = prior["as_recorded"]["all_partitions"]
                study.require(summary["action_splits"] == reference["single"]["different_outputs"], "Labels shifted")
                study.require(summary["guarded_all_partitions"] == reference["guarded"], "Panel results shifted")
            results["levels"][str(count)] = summary
            print("Verified particle count", count, summary["action_splits"], "action differences")
    return study.rounded(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2, choices=[1, 2, 3])
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--check", action="store_true", help="Compare with published aggregates (default)")
    options.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = compute(args.workers)
    if args.write:
        OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    else:
        study.require(result == json.loads(OUTPUT.read_text(encoding="utf-8")), "Particle sensitivity changed")
