"""Calibrate next-return intervals on available history and compare gap multipliers."""

import argparse
import json
import math
from collections import deque
from datetime import date
from pathlib import Path
from statistics import mean

from transfer import intervals as iv
from transfer import natural, paired_scales, pmdata, replay

OUT = Path(__file__).with_name("return_gap.json")
NAMES = ("local", "quarter", "half")
POWERS = (0.0, 0.25, 0.5)


def factors(gap):
    if gap < 1:
        raise ValueError("A return must be at least one day later")
    return tuple(min(gap, 7) ** b for b in POWERS)


def normalised(row):
    return tuple(round(row.errors["blend"] / f, 6) for f in factors(row.gap))


def donors(panel):
    traces = [[normalised(r) for r in diary] for diary in panel]
    return [iv.Reference.from_people([[v[j] for v in diary] for diary in traces]) for j in range(3)]


def predict(refs, targets):
    # The three specialists receive labels on the same clock. Nothing from the
    # current row enters the radius, including when reports arrive a day late.
    history = deque(maxlen=iv.MEMORY)
    pending = deque()
    prev = None
    for row in targets:
        arrival = row.received or row.day
        if (prev is not None and row.day <= prev) or (arrival - row.day).days not in (0, 1):
            raise ValueError("Date order or receipt day")
        prev = row.day
        while pending and pending[0][0] < row.day:
            _, record = pending.popleft()
            history.append(record)
        losses = [sum(item[1][j] for item in history) for j in range(3)]
        weights = [math.exp(min(losses) - v) for v in losses]
        radii = [
            scale * ref.quantile([item[0][j] for item in history])
            for j, (scale, ref) in enumerate(zip(factors(row.gap), refs, strict=True))
        ]
        mixed = sum(a * b for a, b in zip(weights, radii, strict=True)) / sum(weights)
        error = row.errors["blend"]
        scores = {k: iv.score(error, r) for k, r in zip(NAMES, radii, strict=True)}
        scores["mix"] = iv.score(error, mixed)
        pending.append((arrival, (normalised(row), [scores[k][2] for k in NAMES])))
        yield row.gap, scores


def summarize(groups, low, high):
    subset = [[s for gap, s in person if low <= gap <= high] for person in groups]
    subset = [rows for rows in subset if rows]
    if not subset:
        return None

    def metric(key, idx):
        return [mean(x[key][idx] for x in person) for person in subset]

    scores = {name: [round(mean(metric(name, j)), 6) for j in range(3)] for name in (*NAMES, "mix")}
    diff = [a - b for a, b in zip(metric("mix", 2), metric("local", 2), strict=True)]
    omit = [mean(diff[:i] + diff[i + 1 :]) for i in range(len(diff))] if len(diff) > 1 else []
    return {
        "diaries": len(subset),
        "n": sum(map(len, subset)),
        "methods": scores,
        "mix_minus_local_kg": round(mean(diff), 6),
        "improved": sum(d < -1e-9 for d in diff),
        "worse": sum(d > 1e-9 for d in diff),
        "leave_one_out_kg": [round(min(omit), 6), round(max(omit), 6)] if omit else None,
    }


def get_targets(root, files):
    people = []
    for data in pmdata.verified(files):
        reports, _ = pmdata.read_diary(data, max_delay=1)
        early, late, _ = pmdata.replay(reports)
        people.append(
            [iv.Target(r.day, r.gap, {"blend": round(r.adaptive, 6)}, reports[r.day][0].date()) for r in early + late]
        )
    yield "pmdata", people
    archive = {}
    for row in replay.read(root / "weight.csv", replay.ARCHIVE):
        day = date.fromisoformat(row["date"])
        if 2020 <= day.year <= 2025:
            if day in archive:
                raise ValueError("Duplicate date")
            archive[day] = float(row["weight_lbs"]) * 0.45359237
    yield "lucent", [list(iv.errors(archive))]
    yield "renpho", [list(iv.errors(natural.daily(natural.feelfit(root / "scale.csv"), latest=False)))]
    yield "withings", [list(iv.errors(natural.daily(natural.vitalise(root / "vitalise.json"), latest=False)))]
    published = paired_scales.read("scale-daily-noise")
    daily = {date.fromisoformat(d): v for d, v in published if v is not None and v > 0}
    if len(daily) != 83:
        raise ValueError("Chart size changed")
    yield "published_chart", [list(iv.errors(daily))]


def compute(root, files):
    reference = json.loads(iv.OUTPUT.read_text())
    s1, _ = iv.s1_reader((root / "krone-s1.csv").read_bytes())
    refs = donors([list(iv.errors({d: kg for d, (_, kg) in p.weights.items()})) for p in s1])
    result = {}
    for name, people in get_targets(root, files):
        groups = [list(predict(refs, t)) for t in people]
        result[name] = {
            label: summarize(groups, low, high)
            for label, low, high in [
                ("all", 1, 10**9),
                ("next_day", 1, 1),
                ("days_2_to_7", 2, 7),
                ("over_a_week", 8, 10**9),
            ]
        }
        if name in reference["tests"]:
            for label, new in result[name].items():
                orig = reference["tests"][name][label]
                base = orig["methods"]["blend_local"]
                if new["n"] != orig["targets"] or new["methods"]["local"] != [
                    base["coverage"],
                    base["width_kg"],
                    base["interval_score_kg"],
                ]:
                    raise ValueError(f"Baseline mismatch {name} {label}")
    return {
        "metrics": ["coverage", "mean_width_kg", "interval_score_kg"],
        "sources": result,
        "digests": {**reference["sources"], "chart": paired_scales.DIGESTS["scale-daily-noise"]},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compute(args.directory, pmdata.source(args.archive))
    if args.check:
        if json.loads(OUT.read_text()) != result:
            raise ValueError("Replay mismatch")
    else:
        OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for name, group in result["sources"].items():
        print(name, group["all"]["n"], group["all"]["methods"]["local"], group["all"]["methods"]["mix"])
