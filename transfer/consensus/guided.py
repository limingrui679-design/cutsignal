"""Paired comparison of two proposals with the same transition, observation law and gates."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
from statistics import mean

from cutsignal.analysis.state_space import ParticleFilterConfig, run_particle_filter_diagnostics
from cutsignal.evaluation import default_scenarios, simulate_known_truth

from ..plateau import study
from . import committee
from . import particle_counts as pc

OUTPUT = Path(__file__).with_name("guided.json")
BUDGETS = (4000, 16000)
ARMS = ("bootstrap", "guided")


def panel(histories, particles, arm):
    return [[pc.run_once(h, s, particles, proposal=arm) for s in committee.SEEDS] for h in histories]


def splits(row):
    return sum(a.action != b.action for a, b in combinations(row, 2))


def repeatability(histories, particles):
    # The two proposal arms share data and seeds, not the realised random variates.
    before, after = (panel(histories, particles, a) for a in ARMS)
    reference = json.loads(pc.OUTPUT.read_text(encoding="utf-8"))["levels"][str(particles)]
    study.require(study.rounded(pc.summarize(before)) == reference, "Published bootstrap changed")
    diff = [splits(b) - splits(a) for b, a in zip(before, after, strict=True)]
    return {
        "particles": particles,
        "bootstrap": reference,
        "guided": pc.summarize(after),
        "fewer_disagreements": sum(v > 0 for v in diff),
        "unchanged": diff.count(0),
        "more_disagreements": sum(v < 0 for v in diff),
    }


def matched(rows, target):
    by_person = defaultdict(list)
    for who, old, new, outcomes in rows:
        y = outcomes[target]
        by_person[who].append([abs(z - y) for z in (0.0, old.ols, old.particle, new.particle)])
    if not by_person:
        raise ValueError("No follow-ups")
    losses = [[mean(column) for column in zip(*items, strict=True)] for items in by_person.values()]
    delta = [row[2] - row[3] for row in losses]
    return dict(
        people=len(losses),
        windows=len(rows),
        mae=dict(zip(("flat", "prior_ols", *ARMS), map(mean, zip(*losses, strict=True)), strict=True)),
        bootstrap_minus_guided=mean(delta),
        interval=study.interval(delta),
        improved=sum(v > 1e-9 for v in delta),
        worse=sum(v < -1e-9 for v in delta),
    )


def compare(records):
    """Use the locked source calendars, never the presence of a follow-up, to issue signals."""
    people, dates = records
    stored = []
    for i, person in enumerate(people):
        for day in dates:
            rows = study.history(person, day, "as_recorded")
            base, new = (study.signal(rows, proposal=arm) for arm in ARMS)
            study.require((base is None) == (new is None), "Inconsistent support")
            if base is not None:
                study.require(base.ols == new.ols and base.intake == new.intake, "Control inputs changed")
                stored.append((i, day, base, new))
    scored = []
    for i, day, base, new in stored:
        outcomes = study.followup(people[i], day)
        if outcomes is not None:
            scored.append((i, base, new, outcomes))
    return dict(
        eligible=len(stored),
        unscored=len(stored) - len(scored),
        actions={a: dict(sorted(Counter(r[j].action for r in stored).items())) for j, a in enumerate(ARMS, 2)},
        future_ols=matched(scored, 0),
        future_theil_sen=matched(scored, 1),
    )


def known_truth():
    """Fixed benchmark with independent observation and filter RNG streams."""
    grid = default_scenarios()
    results = {}
    for arm in ARMS:
        stats = []
        for index, case in enumerate(grid):
            rows = simulate_known_truth(case)
            filt = ParticleFilterConfig(particles=BUDGETS[0], random_seed=20261200 + index, proposal=arm)
            run = run_particle_filter_diagnostics(rows, filt)
            x = run.recent_rate
            truth = case.true_rate_kg_per_week
            stats.append(
                dict(
                    case=case.id,
                    abs_error=abs(x.median_kg_per_week - truth),
                    brier=(x.plateau_probability - int(abs(truth) <= 0.1)) ** 2,
                    covered=x.lower_kg_per_week <= truth <= x.upper_kg_per_week,
                    resets=sum("particle_weight_reset" in row.quality_flags for row in run.estimates),
                )
            )
        results[arm] = dict(
            cases=stats,
            mae=mean(v["abs_error"] for v in stats),
            brier=mean(v["brier"] for v in stats),
            covered=sum(v["covered"] for v in stats),
        )
    return results


def compute(workers):
    prior = json.loads(study.OUTPUT.read_text(encoding="utf-8"))
    study.require(study.CONFIG.model_dump() == prior["design"]["cut_config"], "Forecast configuration changed")
    diary = study.diary_reader(study.pmdata.download(study.KAGGLE))
    histories = [study.history(diary[0][0], d, "as_recorded") for d in diary[1]]
    study.require(len(histories) == 9 and len(diary[0]) == 1, "Diary grid changed")
    out = dict(sources=prior["inputs"], seeds=list(committee.SEEDS), repeatability={}, observed={})
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {n: pool.submit(repeatability, histories, n) for n in BUDGETS}
        tests = {
            "diary": pool.submit(compare, diary),
            "s1": pool.submit(compare, study.s1_reader(study.pmdata.download(study.S1))),
            "pmdata": pool.submit(compare, study.pm_reader(study.pmdata.source())),
        }
        out["known_truth"] = known_truth()
        for n, job in jobs.items():
            record = job.result()
            out["repeatability"][str(n)] = record
            print(n, record["bootstrap"]["action_splits"], record["guided"]["action_splits"], flush=True)
        for name, job in tests.items():
            result = job.result()
            old = prior[name]["modes"]["as_recorded"]
            study.require(result["eligible"] == old["eligible"], "Window count changed")
            for outcome in ("future_ols", "future_theil_sen"):
                metrics = result[outcome]
                check = old[outcome]
                study.require(
                    (metrics["windows"], metrics["people"]) == (check["windows"], check["people"]), "Sources changed"
                )
                observed = study.rounded(metrics["mae"])
                for key, label in zip(study.METHODS, ("flat", "prior_ols", "bootstrap"), strict=True):
                    study.require(observed[label] == check["mae_kg_week"][key], "Historical error changed")
            out["observed"][name] = result
            print(name, result["future_ols"]["mae"], flush=True)
    return study.rounded(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 6), default=2)
    flag = parser.add_mutually_exclusive_group()
    flag.add_argument("--write", action="store_true")
    flag.add_argument("--check", action="store_true")
    args = parser.parse_args()
    evidence = compute(args.workers)
    if args.write:
        OUTPUT.write_text(json.dumps(evidence, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    else:
        study.require(evidence == json.loads(OUTPUT.read_text(encoding="utf-8")), "Proposal comparison changed")
