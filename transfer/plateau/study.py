"""Replay the original 14-day posterior, audit the intake gate and test slope carry-forward."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from itertools import combinations, pairwise
from pathlib import Path
from statistics import mean, median
from typing import NamedTuple

import numpy as np

from cutsignal.analysis.cut import CutAnalysisConfig, analyze_cut
from cutsignal.evaluation import _ols_rate
from cutsignal.models import DailyObservation
from transfer import pmdata
from validation import replay

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "results.json"
S1 = "https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0232680.s001"
KAGGLE = (
    "https://www.kaggle.com/api/v1/datasets/download/chrisbow/"
    "2018-calorie-exercise-and-weight-changes?datasetVersionNumber=1"
)
DIET_SHA = "5487b8e84b0ebdbf477f65d5b025cab0e0e60c8a2cbc05389d48c2697427594c"
CONFIG = CutAnalysisConfig()
DAY = timedelta(days=1)
SEED = 20261219
REPEATS = 10000
METHODS = ("zero", "prior_ols", "particle")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def csv_rows(content, sha):
    require(hashlib.sha256(content).hexdigest() == sha, "Source bytes changed")
    return csv.DictReader(io.StringIO(content.decode("utf-8-sig")))


class Series(NamedTuple):
    # Value date -> (availability date, kg). No patient, device or survey identifiers.
    weights: dict
    intake: dict


def s1_reader(content):
    origin = date(2000, 1, 1)
    panel = defaultdict(dict)
    for r in csv_rows(content, replay.DIGEST):
        day = origin + int(r["day"]) * DAY
        person = panel[r["subject"]]
        require(day not in person, "Duplicate study day")
        person[day] = r["body_weight"]
    calendar = {origin + i * DAY for i in range(63)}
    require(len(panel) == 12 and all(p.keys() == calendar for p in panel.values()), "Study calendar changed")
    series = [Series({d: (d, float(w)) for d, w in sorted(p.items()) if w != "NA"}, {}) for p in panel.values()]
    require(sum(len(p.weights) for p in series) == 695, "Unexpected S1 coverage")
    return series, [origin + i * DAY for i in (20, 34, 48)]


def diary_reader(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        require(archive.namelist() == ["diet_data.csv"], "Unexpected diary archive")
        require(archive.infolist()[0].file_size == 7307, "Diary size changed")
        rows = csv_rows(archive.read("diet_data.csv"), DIET_SHA)
    days, weight, intake = [], {}, {}
    for row in rows:
        if not row["Date"]:
            continue
        day = datetime.strptime(row["Date"], "%m/%d/%Y").date()
        days.append(day)
        if row["calories"]:
            intake[day] = float(row["calories"])
        if row["Stone"]:
            oz = (14 * int(row["Stone"]) + int(row["Pounds"])) * 16 + int(row["Ounces"])
            require(oz == int(row["weight_oz"]) and oz > 0, "Weight conversion changed")
            weight[day] = day, oz * 0.028349523125
        else:
            require(row["weight_oz"] in ("", "0"), "Unverified ounce value")
    require(len(days) == 150 and len(weight) == 142 and len(intake) == 140, "Diary coverage changed")
    require(days == [days[0] + i * DAY for i in range(len(days))], "Unexpected diary calendar")
    return [Series(weight, intake)], days[20:-14:14]


def pm_reader(files):
    people = []
    for content in pmdata.verified(files):
        rows, _ = pmdata.read_diary(content, max_delay=1)
        people.append(Series({d: (stamp.date(), kg) for d, (stamp, kg) in rows.items()}, {}))
    require(sum(len(p.weights) for p in people) == 1034, "Unexpected timely reports")
    return people, [date(2019, 12, 31) + 14 * i * DAY for i in range(4)]


def history(series, end, mode):
    """Freeze at the end of this date. Never borrow a later weight or backfilled report."""
    require(mode in ("as_recorded", "lag_one", "no_intake", "same_day_reports"), "Unknown input mode")
    rows = []
    for i in range(20, -1, -1):
        day = end - i * DAY
        stamp, kg = series.weights.get(day, (day, None))
        if stamp > end or stamp < day or (mode == "same_day_reports" and stamp != day):
            kg = None
        intake = None if mode == "no_intake" else series.intake.get(day - DAY if mode == "lag_one" else day)
        flags = {"missing_day"} if kg is None and intake is None else set()
        rows.append(DailyObservation(date=day, weight_kg=kg, energy_intake_kcal=intake, quality_flags=flags))
    return rows


class Signal(NamedTuple):
    particle: float
    ols: float
    mass: float
    intake: float
    action: str
    covered: bool
    precise: bool
    stable: bool


def signal(rows, seed=None, *, proposal="bootstrap"):
    # A common support rule for estimating both rates. The decision gate runs separately.
    if sum(r.weight_kg is not None for r in rows[-15:]) < 3:
        return None
    if seed is None and proposal == "bootstrap":
        result = analyze_cut(rows)
    else:
        actual_seed = CONFIG.filter.random_seed if seed is None else seed
        variant = CONFIG.filter.model_copy(update={"random_seed": actual_seed, "proposal": proposal})
        result = analyze_cut(rows, CONFIG.model_copy(update={"filter": variant}))
    require(result.days == 21 and result.end_date == rows[-1].date, "Analysis window mismatch")
    if not result.intake_completeness:
        require(result.decision.action == "collect_more_data", "Missing intake bypassed the gate")
        require(any("intake completeness" in r for r in result.decision.reasons), "Missing intake not flagged")
    ols = _ols_rate(rows, window_days=CONFIG.trend_window_days, plateau_band=CONFIG.plateau_band_kg_per_week)[0]
    lo, hi = result.latest_tdee_interval_kcal
    return Signal(
        result.latest_trend_kg_per_week,
        ols,
        result.plateau_probability,
        result.intake_completeness,
        result.decision.action,
        result.weight_completeness >= CONFIG.minimum_weight_completeness,
        hi - lo <= CONFIG.maximum_tdee_interval_width,
        result.sensitivity_decision_stability >= 0.8,
    )


def followup(series, end):
    """A separate observed outcome, computed only after freezing the signal."""
    pts = []
    for i in range(1, 15):
        day = end + i * DAY
        if day in series.weights:
            stamp, kg = series.weights[day]
            if day <= stamp <= day + DAY:
                pts.append((i, kg))
    first = sum(i <= 7 for i, _ in pts)
    if len(pts) < 9 or min(first, len(pts) - first) < 4:
        return None
    center = mean(i for i, _ in pts)
    slope = 7 * sum((i - center) * kg for i, kg in pts) / sum((i - center) ** 2 for i, _ in pts)
    robust = median(7 * (b - a) / (j - i) for (i, a), (j, b) in combinations(pts, 2))
    return slope, robust


def interval(values):
    if len(values) < 2:
        return None
    rng = np.random.default_rng(SEED)
    draws = rng.choice(np.asarray(values, dtype=float), size=(REPEATS, len(values))).mean(axis=1)
    return np.quantile(draws, [0.025, 0.975]).tolist()


def metrics(rows, target=0):
    # A participant is the resampling unit, even where successive histories overlap.
    groups = defaultdict(list)
    for who, signal_value, outcomes in rows:
        actual = outcomes[target]
        errors = [abs(estimate - actual) for estimate in (0.0, signal_value.ols, signal_value.particle)]
        groups[who].append((errors, signal_value.mass, abs(actual)))
    if not groups:
        return None
    losses, concordance = [], []
    for series in groups.values():
        losses.append(np.mean([t[0] for t in series], axis=0))
        pairs = []
        for (_, x, a), (_, y, b) in combinations(series, 2):
            if abs(a - b) <= 1e-9:
                continue
            pairs.append(0.5 if abs(x - y) <= 1e-9 else float((x - y) * (a - b) < 0))
        if pairs:
            concordance.append(mean(pairs))
    losses = np.array(losses)
    paired = {}
    for i, method in enumerate(METHODS[:2]):
        gain = losses[:, i] - losses[:, 2]
        paired[method] = dict(
            gain=float(gain.mean()),
            interval=interval(gain),
            people_improved=int(np.sum(gain > 1e-9)),
            people_worse=int(np.sum(gain < -1e-9)),
        )
    return dict(
        people=len(groups),
        windows=len(rows),
        mae_kg_week=dict(zip(METHODS, losses.mean(axis=0).tolist(), strict=True)),
        comparator_minus_particle=paired,
        within_person_order=dict(
            people=len(concordance),
            fraction=mean(concordance) if concordance else None,
            interval=interval(concordance),
        ),
    )


def seed_check(people, data, mode):
    # Keep every case and threshold fixed and change only the particle generator seed.
    summaries = []
    for offset in (1, 2):
        seed = CONFIG.filter.random_seed + offset
        pairs = [(value, signal(history(people[i], end, mode), seed)) for (i, end), value in data.items()]
        summaries.append(
            dict(
                seed=seed,
                action_changed=sum(a.action != b.action for a, b in pairs),
                threshold_changed=sum(
                    (a.mass >= CONFIG.plateau_probability_threshold) != (b.mass >= CONFIG.plateau_probability_threshold)
                    for a, b in pairs
                ),
                review=sum(b.action == "consider_review" for _, b in pairs),
            )
        )
    return summaries


def audit(people, origins, modes, repeat_seeds=False):
    require(modes[0] == "as_recorded", "First input mode must be as recorded")
    require(all((b - a).days >= 14 for a, b in pairwise(origins)), "Overlapping follow-up")
    signals = {m: {} for m in modes}
    # Finish the complete signal pass first. Never select anchors on future coverage.
    for mode in modes:
        for who, series in enumerate(people):
            for day in origins:
                value = signal(history(series, day, mode))
                if value:
                    signals[mode][who, day] = value
    outcomes = {(i, d): followup(s, d) for i, s in enumerate(people) for d in origins}
    panel = {}
    for mode, data in signals.items():
        values = list(data.values())
        scored = [(key[0], s, outcomes[key]) for key, s in data.items() if outcomes[key] is not None]
        panel[mode] = dict(
            eligible=len(data),
            below_three_recent_weights=len(outcomes) - len(data),
            missing_followup=len(data) - len(scored),
            gate={
                "zero_intake_coverage": sum(s.intake == 0 for s in values),
                "intake_pass": sum(s.intake >= CONFIG.minimum_intake_completeness for s in values),
                "weight_pass": sum(s.covered for s in values),
                "tdee_width_pass": sum(s.precise for s in values),
                "scenario_stable": sum(s.stable for s in values),
                "above_or_at_posterior_threshold": sum(s.mass >= CONFIG.plateau_probability_threshold for s in values),
                "above_threshold_by_action": dict(
                    sorted(Counter(s.action for s in values if s.mass >= CONFIG.plateau_probability_threshold).items())
                ),
                "actions": dict(sorted(Counter(s.action for s in values).items())),
            },
            future_ols=metrics(scored),
            future_theil_sen=metrics(scored, target=1),
        )
        if repeat_seeds:
            panel[mode]["seed_check"] = seed_check(people, data, mode)
        if mode == modes[0]:
            continue
        base = signals[modes[0]]
        overlap = [k for k in base if k in data]
        paired = defaultdict(list)
        for key in overlap:
            if outcomes[key] is not None:
                actual = outcomes[key][0]
                paired[key[0]].append(abs(data[key].particle - actual) - abs(base[key].particle - actual))
        differences = [mean(v) for v in paired.values()]
        panel[mode]["paired_vs_recorded"] = dict(
            common=len(overlap),
            action_changed=sum(data[k].action != base[k].action for k in overlap),
            people_scored=len(differences),
            windows_scored=sum(map(len, paired.values())),
            alternative_minus_recorded_mae=mean(differences) if differences else None,
            interval=interval(differences),
        )
    return {"people": len(people), "scheduled": len(outcomes), "modes": panel}


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return round(value, 6) if isinstance(value, float) else value


def compute():
    require(
        (CONFIG.trend_window_days, CONFIG.plateau_band_kg_per_week, CONFIG.plateau_probability_threshold)
        == (14, 0.10, 0.75),
        "Original plateau definition changed",
    )
    out = {
        "target": "Future observed scale slope, kg/week. No latent plateau outcomes.",
        "inputs": {"s1": replay.DIGEST, "pmdata": pmdata.SHA, "diet_csv": DIET_SHA},
        "design": {
            "cut_config": CONFIG.model_dump(),
            "history_days": 21,
            "future_days": 14,
            "bootstrap_people": REPEATS,
            "seed": SEED,
        },
    }
    for name, reader, modes in (
        ("s1", lambda: s1_reader(pmdata.download(S1)), ("as_recorded",)),
        ("diary", lambda: diary_reader(pmdata.download(KAGGLE)), ("as_recorded", "lag_one", "no_intake")),
        ("pmdata", lambda: pm_reader(pmdata.source()), ("as_recorded", "same_day_reports")),
    ):
        out[name] = audit(*reader(), modes, repeat_seeds=name == "diary")
        print("Replayed", name, out[name]["scheduled"], "scheduled dates across participants")
    return rounded(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--write", action="store_true")
    choice.add_argument("--check", action="store_true", help="Compare to the published aggregates (default)")
    flags = parser.parse_args()
    result = compute()
    if flags.write:
        OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    else:
        require(result == json.loads(OUTPUT.read_text(encoding="utf-8")), "Replay differs from published outputs")
