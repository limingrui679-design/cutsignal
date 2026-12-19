"""Next recorded weight: interval transport with or without local error updates."""

import argparse
import json
import math
from collections import deque
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

from cutsignal.models import DailyObservation
from transfer import natural, pmdata, replay
from transfer.plateau.study import s1_reader
from validation.replay import forecast

OUTPUT = Path(__file__).with_name("intervals.json")
CENTRES = {"last": 0, "blend": 4}
PRIOR = 20
MEMORY = 60


@dataclass(frozen=True)
class Reference:
    radius: np.ndarray
    mass: np.ndarray
    unit: int

    @classmethod
    def from_people(cls, residuals):
        """Give each person equal mass regardless of their number of dates."""
        if not residuals or not all(len(row) for row in residuals):
            raise ValueError("Need calibration errors from every donor")
        # Use common integer units where representable. The CDF can hit 90% exactly.
        total = math.lcm(*(len(row) for row in residuals)) * len(residuals)
        if 10 * total * (MEMORY + PRIOR) >= 2**63:
            raise ValueError("Calibration weights exceed supported range")
        counts = {}
        for row in residuals:
            step = total // (len(residuals) * len(row))
            for r in row:
                if not math.isfinite(r) or r < 0:
                    raise ValueError("Expected finite absolute errors")
                counts[r] = counts.get(r, 0) + step
        x = sorted(counts)
        return cls(np.array(x), np.cumsum([counts[v] for v in x], dtype=np.int64), total)

    def quantile(self, past=()):
        """Smallest r with at least 90% mass in the donor/local mixture."""
        if len(past) > MEMORY or any(x < 0 or not math.isfinite(x) for x in past):
            raise ValueError("Invalid local history")
        local = np.sort(np.asarray(past, dtype=float))
        candidates = np.union1d(self.radius, local)
        donor = np.searchsorted(self.radius, candidates, side="right")
        seen = np.searchsorted(local, candidates, side="right")
        cumulative = PRIOR * np.r_[np.int64(0), self.mass][donor] + self.unit * seen
        threshold = 9 * self.unit * (PRIOR + len(local))
        return float(candidates[np.searchsorted(10 * cumulative, threshold)])


@dataclass(frozen=True)
class Target:
    day: date
    gap: int
    errors: dict[str, float]
    received: date | None = None


@dataclass(frozen=True)
class Scored:
    day: date
    gap: int
    warm: bool
    values: dict[str, tuple[float, float, float]]


def errors(readings):
    """Continuous history, including missing days. The target is a recorded return date."""
    if len(readings) < 4:
        raise ValueError("Need at least four dates per diary")
    group = [DailyObservation(date=d, weight_kg=w) for d, w in sorted(readings.items())]
    for d, gap, loss, _ in forecast(group):
        # Round residuals to a milligram before comparing a point on the boundary.
        yield Target(d, gap, {name: round(loss[i], 6) for name, i in CENTRES.items()})


def score(error, radius):
    """Coverage, full width and the 90% interval score in kg."""
    return (float(error <= radius), 2 * radius, 2 * radius + 20 * max(0, error - radius))


def evaluate(references, targets):
    history = {name: deque(maxlen=MEMORY) for name in CENTRES}
    fixed = {name: reference.quantile() for name, reference in references.items()}
    pending = deque()
    previous = None
    for i, row in enumerate(targets):
        receipt = row.received or row.day
        if previous is not None and row.day <= previous:
            raise ValueError("Target dates must increase")
        if (receipt - row.day).days not in (0, 1):
            raise ValueError("Expected same-day or next-day reports")
        previous = row.day
        while pending and pending[0][0] < row.day:
            _, observed = pending.popleft()
            for name in references:
                history[name].append(observed[name])
        outputs = {}
        for name, reference in references.items():
            local = reference.quantile(history[name])
            error = row.errors[name]
            outputs[name + "_fixed"] = score(error, fixed[name])
            outputs[name + "_local"] = score(error, local)
        pending.append((receipt, row.errors))
        yield Scored(row.day, row.gap, i < PRIOR, outputs)


def summarize(panel, keep=lambda _: True):
    groups = [[r for r in person if keep(r)] for person in panel]
    groups = [rows for rows in groups if rows]
    if not groups:
        return None
    result = {"diaries": len(groups), "targets": sum(map(len, groups)), "methods": {}}
    scores = {}
    for key in groups[0][0].values:
        rows = np.array([np.mean([r.values[key] for r in person], axis=0) for person in groups])
        covered, width, loss = rows.mean(axis=0)
        result["methods"][key] = {
            "coverage": round(float(covered), 6),
            "width_kg": round(float(width), 6),
            "interval_score_kg": round(float(loss), 6),
        }
        scores[key] = rows[:, 2]
    effects = {}
    for lhs, rhs in (("blend_local", "blend_fixed"), ("blend_local", "last_local"), ("last_local", "last_fixed")):
        delta = scores[lhs] - scores[rhs]
        effects[f"{lhs}_minus_{rhs}"] = {
            "kg": round(float(delta.mean()), 6),
            "lower": int(sum(delta < -1e-9)),
            "higher": int(sum(delta > 1e-9)),
            "leave_one_diary_out": None,
        }
        if len(delta) > 1:
            omit = (delta.sum() - delta) / (len(delta) - 1)
            effects[f"{lhs}_minus_{rhs}"]["leave_one_diary_out"] = [round(float(f(omit)), 6) for f in (min, max)]
    result["paired_score"] = effects
    return result


def report(groups, *, yearly=False):
    if not groups:
        raise ValueError("No target diaries")
    return {
        "all": summarize(groups),
        "next_day": summarize(groups, lambda r: r.gap == 1),
        "days_2_to_7": summarize(groups, lambda r: 2 <= r.gap <= 7),
        "over_a_week": summarize(groups, lambda r: r.gap > 7),
        "first_20": summarize(groups, lambda r: r.warm),
        "after_20": summarize(groups, lambda r: not r.warm),
        "yearly": {str(y): summarize(groups, lambda r, y=y: r.day.year == y) for y in range(2020, 2026)}
        if yearly
        else {},
    }


def pm_report(refs, files):
    groups = []
    totals = {}
    for data in pmdata.verified(files):
        records, _ = pmdata.read_diary(data, max_delay=1)
        early, late, stats = pmdata.replay(records)
        for key, count in stats.items():
            totals[key] = totals.get(key, 0) + count
        targets = [
            Target(r.day, r.gap, {"last": round(r.last, 6), "blend": round(r.adaptive, 6)}, records[r.day][0].date())
            for r in early + late
        ]
        groups.append(list(evaluate(refs, targets)))
    return {
        **report(groups),
        "reporting": totals,
        "jan_feb": summarize(groups, lambda r: r.day >= pmdata.SPLIT),
    }


def compute(root, pm_files):
    s1, _ = s1_reader((root / "krone-s1.csv").read_bytes())
    panel = [list(errors({d: kg for d, (_, kg) in p.weights.items()})) for p in s1]
    refs = {k: Reference.from_people([[r.errors[k] for r in rows] for rows in panel]) for k in CENTRES}
    archive = {}
    for r in replay.read(root / "weight.csv", replay.ARCHIVE):
        day = date.fromisoformat(r["date"])
        if 2020 <= day.year <= 2025:
            if day in archive:
                raise ValueError("Duplicate archive date")
            archive[day] = float(r["weight_lbs"]) * 0.45359237

    def diary(series, **options):
        return report([list(evaluate(refs, errors(series)))], **options)

    return {
        "calibration": {
            "source": "S1",
            "diaries": len(panel),
            "targets": sum(map(len, panel)),
            "radii_kg": {k: ref.quantile() for k, ref in refs.items()},
        },
        "nominal": 0.90,
        "pseudo_dates": PRIOR,
        "local_history": MEMORY,
        "sources": {
            "s1": replay.DIGEST,
            "pmdata": pmdata.SHA,
            "lucent": replay.ARCHIVE,
            "renpho": natural.RENPHO,
            "withings": natural.WITHINGS,
        },
        "tests": {
            "pmdata": pm_report(refs, pm_files),
            "lucent": diary(archive, yearly=True),
            "renpho": diary(natural.daily(natural.feelfit(root / "scale.csv"), latest=False)),
            "withings": diary(natural.daily(natural.vitalise(root / "vitalise.json"), latest=False)),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    value = compute(args.directory, pmdata.source(args.archive))
    body = json.dumps(value, allow_nan=False, indent=2) + "\n"
    if args.check:
        if json.loads(OUTPUT.read_text(encoding="utf-8")) != value:
            raise ValueError("Interval replay differs from the published results")
    else:
        OUTPUT.write_text(body, encoding="utf-8")
    print("Verified", len(value["tests"]), "external sources")
