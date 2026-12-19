"""Sparse, within-person replay of the public MIMIC-IV Clinical Database Demo v2.2."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from math import isfinite
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from transfer.competition import CONFIG, predict
from transfer.pmdata import bootstrap_counts, cadence, download

SOURCE = "https://physionet.org/files/mimic-iv-demo/2.2/hosp/omr.csv.gz"
SHA = "6d7c69dbb2c79b9d1de7d1e68f3424ad248821d7c074dc6537d7290774af39b9"
SEEDS = [CONFIG.random_seed + i for i in range(3)]


def extract(raw):
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Unexpected MIMIC-IV demo checksum")
    groups = defaultdict(lambda: defaultdict(list))
    for row in csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8"))):
        if row["result_name"] != "Weight (Lbs)":
            continue
        kg = float(row["result_value"]) * 0.45359237
        if not isfinite(kg) or kg <= 0:
            raise ValueError("Unexpected weight format")
        groups[row["subject_id"]][date.fromisoformat(row["chartdate"])].append(kg)
    # Discard join keys. Keep only day offsets relative to each person's own first entry.
    people = []
    for entries in groups.values():
        first = min(entries)
        people.append({(d - first).days: values for d, values in entries.items()})
    return people


def eligible_prior(days):
    """Exclude the target itself from both duration and frequency calculations."""
    if len(days) < 4:
        return False
    span = days[-1] - days[0] + 1
    return span >= 90 and len(days) * 7 <= 2 * span


def forecasts(series):
    """Keep every actual date. Use the same four-observation model as the competition replay."""
    days = sorted(series)
    for t in range(4, len(days)):
        if not eligible_prior(days[:t]):
            continue
        context = days[t - 4 : t + 1]
        history = [series[d] for d in context[:-1]]
        offsets = [timedelta(days=d) for d in context]
        predictions = [history[-1], median(history[-3:]), *(predict(offsets, history, seed) for seed in SEEDS)]
        yield days[t], days[t] - days[t - 1], predictions


def score(series):
    return [(gap, [abs(y - series[day]) for y in estimates]) for day, gap, estimates in forecasts(series)]


def summary(groups):
    groups = [g for g in groups if g]
    if len(groups) < 5:
        raise ValueError("Too few independent histories to publish a comparison")
    losses = np.array([np.mean([errors for _, errors in group], axis=0) for group in groups])
    means = losses.mean(axis=0)
    deltas = losses[:, 0] - losses[:, 2]
    # A bootstrap draw keeps each person's overlapping windows and all methods together.
    counts = bootstrap_counts(len(groups))[1:]
    distribution = (counts @ deltas) / len(groups)
    return {
        "people": len(groups),
        "targets": sum(map(len, groups)),
        "gap_median_days": median(gap for group in groups for gap, _ in group),
        "last_median_adaptive_mae_kg": means[:3].round(5).tolist(),
        "adaptive_gain_kg": round(float(deltas.mean()), 5),
        "gain_95_kg": np.quantile(distribution, [0.025, 0.975]).round(5).tolist(),
        "gain_by_seed_kg": (means[0] - means[2:]).round(5).tolist(),
        "wins_ties_losses": [int((deltas > 0).sum()), int((deltas == 0).sum()), int((deltas < 0).sum())],
    }


def compute(raw):
    people = extract(raw)
    series = [{day: median(values) for day, values in profile.items()} for profile in people]
    primary = [score(x) for x in series]
    unique = [score({d: v[0] for d, v in x.items() if len(v) == 1}) for x in people]
    qualifying = [s for s, g in zip(series, primary, strict=True) if g]
    return {
        "source": SOURCE,
        "sha256": SHA,
        "seeds": SEEDS,
        "weight_rows": sum(len(v) for p in people for v in p.values()),
        "people_with_weight": len(people),
        "recorded_days": sum(map(len, people)),
        "repeated_days": sum(len(v) > 1 for p in people for v in p.values()),
        "eligible_full_series": cadence([[timedelta(days=d) for d in s] for s in qualifying]),
        "all": summary(primary),
        "first_per_person": summary([group[:1] for group in primary]),
        "within_week": summary([[r for r in group if r[0] <= 7] for group in primary]),
        "after_week": summary([[r for r in group if r[0] > 7] for group in primary]),
        "after_month": summary([[r for r in group if r[0] > 30] for group in primary]),
        "single_record_days_only": summary(unique),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compute(download(SOURCE))
    output = Path(__file__).with_suffix(".json")
    if args.check:
        if result != json.loads(output.read_text()):
            raise SystemExit("Sparse replay differs")
    else:
        output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("Sparse replay:", result["all"])
