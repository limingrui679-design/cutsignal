"""Forecast naturally spaced readings in two independent, pinned scale exports."""

import argparse
import csv
import hashlib
import io
import itertools
import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean, median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutsignal.models import DailyObservation
from validation.replay import forecast, segments

RENPHO = "06eb61d89b76f99121766cfdaa99f1b867812c50d2f56353ab8549030ab3fe0b"
WITHINGS = "80c4eac7368aad68a6ee600248d8dec24dc1506c5e267f4bf121b28ce48aacc2"


def verified(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Scale export digest mismatch")
    return data.decode("utf-8-sig")


def feelfit(path):
    for r in csv.DictReader(io.StringIO(verified(path, RENPHO))):
        yield datetime.strptime(r["Time of Measurement"], "%B %d, %Y %I:%M:%S %p"), float(r["Weight(kg)"])


def vitalise(path):
    for record in json.loads(verified(path, WITHINGS)):
        reading = record["physiological_monitoring"]["body_weight"]
        if reading["body_weight"]["unit"] != "kg":
            raise ValueError("Expected kilograms")
        yield datetime.fromisoformat(reading["effective_time_frame"]["date_time"]), reading["body_weight"]["value"]


def daily(rows, *, latest):
    result = {}
    for stamp, kg in sorted(rows, key=lambda r: r[0], reverse=latest):
        result.setdefault(stamp.date(), kg)
    return dict(sorted(result.items()))


def compare(readings):
    group = [DailyObservation(date=d, weight_kg=w) for d, w in sorted(readings.items())]
    # Keep the original seven-day restart policy; fall back during its warm-up.
    restart = {d: errors[-1] for segment in segments(readings) for d, _, errors, _ in forecast(segment)}
    # Run a second instance without restarts. Score both on identical observed dates.
    for day, gap, errors, _ in forecast(group):
        yield gap, day in restart, errors[0], restart.get(day, errors[0]), errors[-1]


def metrics(cases):
    return {
        "targets": len(cases),
        "restart_active": sum(row[1] for row in cases),
        "mae_kg": [round(mean(r[k] for r in cases), 5) for k in (2, 3, 4)],
        "continuous_wins_vs_last": sum(r[4] < r[2] for r in cases),
    }


def replay(rows, latest):
    observations = daily(rows, latest=latest)
    dates = list(observations)
    scored = list(compare(observations))
    assert len(scored) == len(dates) - 3
    intervals = [(b - a).days for a, b in itertools.pairwise(dates)]
    assert [r[0] for r in scored] == intervals[2:]
    parts = {}
    for label, lo, hi in [("1", 1, 1), ("2-7", 2, 7), ("8+", 8, max(intervals))]:
        group = [r for r in scored if lo <= r[0] <= hi]
        if group:
            parts[label] = metrics(group)
    assert sum(x["targets"] for x in parts.values()) == len(scored)
    return {
        "rows": len(rows),
        "days": len(dates),
        "span_days": sum(intervals) + 1,
        "median_gap_days": median(intervals),
        "max_gap_days": max(intervals),
        "all": metrics(scored),
        "by_gap_days": parts,
    }


def compute(renpho, withings):
    result = {
        "methods": ["Persistence", "Restart with fallback", "Continuous adaptive L1"],
        "sha256": {"RENPHO": RENPHO, "Withings": WITHINGS},
    }
    for device, rows in [("RENPHO", list(feelfit(renpho))), ("Withings", list(vitalise(withings)))]:
        result[device] = {key: replay(rows, key == "last") for key in ("first", "last")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renpho", type=Path)
    parser.add_argument("withings", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compute(args.renpho, args.withings)
    out = Path(__file__).with_name("natural.json")
    if args.check:
        if result != json.loads(out.read_text()):
            raise SystemExit("Natural-gap replay differs")
        print("Verified both exports and both daily selection rules")
    else:
        out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
