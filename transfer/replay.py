"""Temporal replication for irregularly observed readings. No imputation of targets."""

import csv
import hashlib
import io
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validation.replay import DIGEST, forecast, segments, summarise

ARCHIVE = "0a6cd5875b4276519fea9617b51f8de6108f4bf25898c9994c31d7ac898a16d6"


def read(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Input digest mismatch")
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def losses(records):
    for g in segments(records):
        batch = list(forecast(g))
        # Perturb the final target without changing any prediction through that date.
        if len(g) >= 20:
            changed = [*g[:-1], g[-1].model_copy(update={"weight_kg": g[-1].weight_kg + 0.75})]
            assert [r[-1] for r in forecast(changed)] == [r[-1] for r in batch]
        yield from batch


def compute(args):
    # The author selects the earliest actual reading per day. Do not use the interpolated diary.
    obs = {}
    for row in read(args.archive, ARCHIVE):
        day = date.fromisoformat(row["date"])
        if 2020 <= day.year <= 2025:
            assert day not in obs
            obs[day] = float(row["weight_lbs"]) * 0.45359237
    errors = defaultdict(list)
    for day, gap, err, _ in losses(obs):
        for label in [str(day.year), "All years", "Next day" if gap == 1 else "Gaps 2-7 days"]:
            errors[label].append(err)
    rows = []
    for label, values in sorted(errors.items()):
        rows.append({"name": label, "n": len(values), "mae": [round(mean(v), 5) for v in zip(*values, strict=True)]})
    years = [r for r in rows if r["name"].isdigit()]
    assert len(years) == 6
    # Exhaust all phase offsets for each calendar spacing. A given target occurs once per spacing.
    people = defaultdict(dict)
    origin = date(2000, 1, 1)
    for x in read(args.s1, DIGEST):
        if x["body_weight"] != "NA":
            people[x["subject"]][origin + timedelta(days=int(x["day"]))] = float(x["body_weight"])
    sensitivity = []
    for stride in (1, 2, 3, 7):
        scores = []
        gaps = []
        for person, readings in people.items():
            used = set()
            for phase in range(stride):
                subset = {d: v for d, v in readings.items() if (d - origin).days % stride == phase}
                for day, gap, err, _ in losses(subset):
                    assert day not in used and stride <= gap <= 7
                    used.add(day)
                    scores.append((person, err))
                    gaps.append(gap)
        sensitivity.append({"stride": stride, "mean_gap": round(mean(gaps), 2), **summarise(scores)})
    assert sensitivity[0]["n"] == 659
    return {
        "archive_sha256": ARCHIVE,
        "s1_sha256": DIGEST,
        "readings": len(obs),
        "rows": rows,
        "spacing": sensitivity,
        "methods": ["Persistence", "Particle", "Half mix", "Past losses", "Adaptive L1"],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("s1", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    value = compute(args)
    path = Path(__file__).resolve().parent / "results.json"
    body = json.dumps(value, indent=2, allow_nan=False) + "\n"
    if args.check:
        if json.loads(path.read_text()) != value:
            raise ValueError("Computed results differ from the archive")
    else:
        path.write_text(body)
    print("Verified", len(value["rows"]), "comparisons")
