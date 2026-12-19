"""Natural long-gap transfer test. No participant-level output is persisted."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import date
from math import sqrt
from pathlib import Path
from statistics import median

import numpy as np

from cutsignal.analysis.state_space import (
    ParticleFilterConfig,
    _student_t_logpdf,
    _systematic_resample,
    _weighted_quantile,
)

DIGEST = "4dbfcdc6dd88729903695b6be942dbf63bb20500ae00f6e9b080e58a6ca8ed5c"
CONFIG = ParticleFilterConfig()


def profiles(rows):
    """Select one fifth adult meet per profile. Ambiguities never use weight differences as a screen."""
    by_key = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["name"] in {"", "NA"} or r["sex"] not in {"M", "F"} or r["age"] == "NA" or r["bodyweight_kg"] == "NA":
            continue
        day = date.fromisoformat(r["date"])
        age, weight = float(r["age"]), float(r["bodyweight_kg"])
        if age >= 18 and 20 < weight < 400:
            by_key[r["name"], r["sex"]][day].append((day.year - age, weight))
    for series in by_key.values():
        days = sorted(series)[:5]
        if len(days) < 5 or any(len(series[d]) != 1 for d in days):
            continue
        birth, kg = zip(*(series[d][0] for d in days), strict=True)
        if max(birth) - min(birth) > 1:
            continue
        yield days, kg


def transition(n):
    """Marginalize n daily steps with no intake data: random walk and independent AR(1)."""
    if n < 1:
        raise ValueError("Dates must increase")
    rho = CONFIG.fluid_ar
    persistence = rho**n
    return (
        sqrt(n) * CONFIG.missing_intake_process_sd_kg,
        persistence,
        CONFIG.fluid_process_sd_kg * sqrt((1 - persistence**2) / (1 - rho**2)),
    )


def predict(days, history, seed):
    """Forecast a fifth reading using only its date and four earlier weights."""
    if len(days) != 5 or len(history) != 4:
        raise ValueError("Expected five dates and four past weights")
    rng = np.random.default_rng(seed)
    n = CONFIG.particles
    fluid = rng.normal(0, CONFIG.fluid_process_sd_kg, n)
    trend = history[0] - fluid
    weights = np.full(n, 1.0 / n)
    blend = 0.5
    for t in range(1, 5):
        sd, decay, innovation = transition((days[t] - days[t - 1]).days)
        trend += rng.normal(0, sd, n)
        fluid = decay * fluid + rng.normal(0, innovation, n)
        predicted = trend + fluid
        if t == 4:
            particle = _weighted_quantile(predicted, weights)[1]
            return history[-1] + blend * (particle - history[-1])
        if t == 3:
            # One observed gradient update after the three-reading warm-up in validation/replay.py.
            delta = _weighted_quantile(predicted, weights)[1] - history[2]
            direction = np.sign(delta) * np.sign(history[2] + blend * delta - history[3])
            blend = np.clip(blend - direction, 0, 1)
        logp = _student_t_logpdf(history[t] - predicted, CONFIG.measurement_sd_kg, CONFIG.measurement_student_df)
        weights *= np.exp(logp - np.max(logp))
        weights /= weights.sum()
        if 1.0 / np.dot(weights, weights) < CONFIG.resample_ess_fraction * n:
            take = _systematic_resample(weights, rng)
            trend, fluid = trend[take], fluid[take]
            weights.fill(1.0 / n)
    raise AssertionError("Missing target")


def summary(cases):
    values = np.asarray(cases, dtype=float)
    gap = values[:, 0]
    last, robust, model = values[:, 1:4].T
    differences = last - model
    rng = np.random.default_rng(812)
    draws = rng.choice(differences, size=(4000, len(cases))).mean(axis=1)
    return {
        "profiles": len(cases),
        "gap_days": [int(gap.min()), float(np.median(gap)), int(gap.max())],
        "mae_kg": [round(float(v.mean()), 5) for v in (last, robust, model)],
        "wins_ties_losses": [int(f(differences, 0).sum()) for f in (np.greater, np.equal, np.less)],
        "paired_gain_kg": round(float(differences.mean()), 5),
        "bootstrap_95": np.quantile(draws, [0.025, 0.975]).round(5).tolist(),
        "seed_gains_kg": [round(float((last - col).mean()), 5) for col in values[:, 3:].T],
    }


def compute(source):
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Wrong IPF archive")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    seeds = [CONFIG.random_seed + i for i in range(3)]
    cases = []
    for days, kg in profiles(rows):
        estimates = [kg[-2], median(kg[1:4]), *(predict(days, kg[:4], seed) for seed in seeds)]
        cases.append([(days[-1] - days[-2]).days, *(abs(x - kg[-1]) for x in estimates)])
    return {
        "sha256": DIGEST,
        "rows": len(rows),
        "seeds": seeds,
        "methods": ["Persistence", "Last-three median", "Continuous adaptive L1"],
        "all": summary(cases),
        "up_to_180_days": summary([r for r in cases if r[0] <= 180]),
        "over_180_days": summary([r for r in cases if r[0] > 180]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = Path(__file__).with_suffix(".json")
    result = compute(args.source)
    if args.check:
        if result != json.loads(output.read_text()):
            raise SystemExit("Competition replay differs")
        print("Verified all sparse forecast summaries")
    else:
        output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
