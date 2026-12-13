"""External replication on Krone et al. (2020), supplementary data S1."""

import csv
import hashlib
import io
from collections import defaultdict
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from statistics import mean

from cutsignal.analysis.state_space import run_particle_filter
from cutsignal.models import DailyObservation
from cutsignal.weight_benchmark import _online_particle_weight

HERE = Path(__file__).resolve().parent
DIGEST = "bab8ba05988432190a1a04fddf8d040f0cfaa962c2ef5f996561416cf1ab6b7e"


def segments(observations):
    groups = []
    for day, weight in sorted(observations.items()):
        if not groups or (day - groups[-1][-1].date).days > 7:
            groups.append([])
        groups[-1].append(DailyObservation(date=day, weight_kg=weight))
    return [g for g in groups if len(g) >= 4]


def forecast(group):
    states = {s.date: s for s in run_particle_filter(group)}
    # Interpolate in prediction space, then descend on absolute loss after revelation.
    losses = [0.0, 0.0]
    square_sum = 0.0
    w = 0.5
    for t in range(3, len(group)):
        prev, item = group[t - 1 : t + 1]
        p = states[item.date].prior_scale_weight_median_kg
        a = prev.weight_kg
        d = p - a
        estimates = [a, p, a + 0.5 * d, a + _online_particle_weight(*losses) * d, a + w * d]
        y = item.weight_kg
        errors = [abs(x - y) for x in estimates]
        yield item.date, (item.date - prev.date).days, errors, estimates
        losses = [total + e for total, e in zip(losses, errors[:2], strict=True)]
        gradient = d * ((estimates[-1] > y) - (estimates[-1] < y))
        square_sum += gradient**2
        if square_sum:
            w = max(0.0, min(1.0, w - gradient / sqrt(square_sum)))


def summarise(cases):
    grouped = defaultdict(list)
    for who, err in cases:
        grouped[who].append(err)
    per = [[mean(x) for x in zip(*g, strict=True)] for g in grouped.values()]
    omissions = [
        [mean(x) for x in zip(*(row for j, row in enumerate(per) if i != j), strict=True)] for i in range(len(per))
    ]
    return {
        "n": len(cases),
        "people": len(grouped),
        "macro": [round(mean(x), 5) for x in zip(*per, strict=True)],
        "pooled": [round(mean(x), 5) for x in zip(*(e for _, e in cases), strict=True)],
        "improved": [sum(row[k] < row[0] for row in per) for k in range(5)],
        "drop_one": [[round(f(row[0] - row[k] for row in omissions), 5) for f in (min, max)] for k in range(5)],
    }


def compute(source: Path):
    content = source.read_bytes()
    if hashlib.sha256(content).hexdigest() != DIGEST:
        raise ValueError("Download the original S1 file without editing")
    rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
    start = date(2000, 1, 1)  # only the offsets matter
    people = defaultdict(dict)
    for r in rows:
        if r["body_weight"] == "NA":
            continue
        day = start + timedelta(days=int(r["day"]))
        values = people[r["subject"]]
        assert day not in values
        values[day] = float(r["body_weight"])
    assert len(rows) == 756 and len(people) == 12 and sum(map(len, people.values())) == 695
    groups = defaultdict(list)
    for who, x in people.items():
        for g in segments(x):
            records = list(forecast(g))
            # Perturb a future observation and require an identical prefix of forecasts.
            t = min(len(g) - 1, max(3, len(g) // 2))
            altered = [*g[:t], g[t].model_copy(update={"weight_kg": g[t].weight_kg + 1.0})]
            assert [r[-1] for r in forecast(altered)] == [r[-1] for r in records[: t - 2]]
            for day, gap, err, _ in records:
                wk = (day - start).days // 21
                for key in ["All days", "Next day" if gap == 1 else "After gaps", f"Days {21 * wk}-{21 * wk + 20}"]:
                    groups[key].append((who, err))
    return {
        "rows": [{"name": key, **summarise(cases)} for key, cases in sorted(groups.items())],
        "methods": ["Last reading", "Particle", "Half mix", "Past losses", "Adaptive L1"],
        "sha256": DIGEST,
    }


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare with the committed result")
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    out = HERE / "results.json"
    result = json.dumps(compute(args.file), indent=2, allow_nan=False, sort_keys=True) + "\n"
    if args.check:
        if out.read_text() != result:
            raise SystemExit("Results differ from the committed replay")
        print("Reproduced", out.name)
    else:
        out.write_text(result)
