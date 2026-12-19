"""Time-ordered, leave-one-diary-out replay of Simula PMData. Export aggregates only."""

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from statistics import mean, median

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutsignal.models import DailyObservation
from validation.replay import forecast, segments

REV = "2c97bcd6713edd075e1d88fa8401ca0b881c9464"
SHA = "9ea7d79a6134333ced2de684ff7c25245222eb0e68e0d314faf740ead2132d6f"
REPO = "aai530-group6/pmdata"
SPLIT = date(2020, 1, 1)
REPEATS = 5000
SEED = 20261219


def download(url):
    binary = shutil.which("curl")
    if not binary:
        raise RuntimeError("Install curl or pass --archive")
    for _ in range(5):
        # Drop partial responses on retry. Keep filenames, contents and errors out of logs.
        reply = subprocess.run(  # noqa: S603
            [binary, "-fsSL", "--max-time", "35", "--max-filesize", "2000000", url],
            capture_output=True,
            check=False,
        )
        if reply.returncode == 0:
            return reply.stdout
    raise RuntimeError("PMData source unavailable. Retry or use the official archive.")


def verified(files):
    if len(files) != 15 or hashlib.sha256(b"".join(files)).hexdigest() != SHA:
        raise ValueError("PMData diary count or checksum mismatch")
    return files


def source(archive=None):
    if archive:
        with zipfile.ZipFile(archive) as z:
            names = sorted(n for n in z.namelist() if n.endswith("/googledocs/reporting.csv"))
            if len(names) != 15 or any(z.getinfo(n).file_size > 100_000 for n in names):
                raise ValueError("Unexpected archive layout")
            return verified([z.read(n) for n in names])
    tree = json.loads(download(f"https://huggingface.co/api/datasets/{REPO}/revision/{REV}"))
    paths = sorted(row["rfilename"] for row in tree["siblings"] if row["rfilename"].endswith("/reporting.csv"))
    valid_paths = all(re.fullmatch(r"p\d+/googledocs/reporting\.csv", p) for p in paths)
    if tree["sha"] != REV or len(paths) != 15 or not valid_paths:
        raise ValueError("Unexpected PMData mirror revision or layout")
    with ThreadPoolExecutor(max_workers=3) as pool:
        urls = [f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/{p}" for p in paths]
        return verified(list(pool.map(download, urls)))


@dataclass(frozen=True)
class Loss:
    day: date
    gap: int
    last: float
    restart: float
    adaptive: float


def read_diary(content, max_delay):
    """Keep the earliest timely submission per reported date. Use no other survey fields."""
    if max_delay not in (0, 1):
        raise ValueError("Only same-day and next-day reporting windows are supported")
    totals = {"forms": 0, "missing": 0, "outside_window": 0, "duplicates": 0}
    reports = {}
    for row in csv.DictReader(io.StringIO(content.decode("utf-8-sig"))):
        totals["forms"] += 1
        if not row["weight"]:
            totals["missing"] += 1
            continue
        day = datetime.strptime(row["date"], "%d/%m/%Y").date()
        stamp = datetime.strptime(row["timestamp"], "%d/%m/%Y %H:%M:%S")
        if not 0 <= (stamp.date() - day).days <= max_delay:
            totals["outside_window"] += 1
            continue
        if day in reports:
            totals["duplicates"] += 1
            if reports[day][0] <= stamp:
                continue
        reports[day] = stamp, float(row["weight"])
    return dict(sorted(reports.items())), totals


def cadence(diaries):
    """Count distinct dates before any selection on frequency. Return only cohort-level bounds."""
    dates = [sorted(set(days)) for days in diaries if days]
    spans = [(days[-1] - days[0]).days + 1 for days in dates]
    rates = [len(days) * 7 / span for days, span in zip(dates, spans, strict=True)]
    return {
        "people": len(dates),
        "days": sum(map(len, dates)),
        "span_days_min_median_max": [min(spans), median(spans), max(spans)],
        "weekly_min_median_max": [round(x, 4) for x in (min(rates), median(rates), max(rates))],
        "at_least_90_days": sum(span >= 90 for span in spans),
        "at_least_90_days_and_at_most_twice_weekly": sum(
            span >= 90 and rate <= 2 for span, rate in zip(spans, rates, strict=True)
        ),
    }


def natural_dates(content):
    # This audit includes delayed reports, independent of the timing rules for the forecast.
    return {
        datetime.strptime(row["date"], "%d/%m/%Y").date()
        for row in csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        if row["weight"]
    }


def losses(values):
    """Reconstruct the two fixed policies from the supplied history only."""
    observations = [DailyObservation(date=d, weight_kg=values[d]) for d in values]
    restarted = {d: err[-1] for group in segments(values) for d, _, err, _ in forecast(group)}
    return {
        day: Loss(day, gap, errors[0], restarted.get(day, errors[0]), errors[-1])
        for day, gap, errors, _ in forecast(observations)
    }


def replay(reports):
    """Forecast using only prior measurements submitted before midnight on the target day."""
    train, test = [], []
    days = sorted(reports)
    stats = {"dates": len(days), "warmup": min(3, len(days)), "asof_replayed": 0, "late_label": 0}
    if len(days) < 4:
        return train, test, stats
    values = {d: reports[d][1] for d in days}
    complete = losses(values)
    for i, day in enumerate(days[3:], start=3):
        if day < SPLIT <= reports[day][0].date():
            stats["late_label"] += 1
            continue
        available = {d: values[d] for d in days[:i] if reports[d][0].date() < day}
        if len(available) < 3:
            stats["warmup"] += 1
            continue
        if len(available) == i:
            scores = complete[day]
        else:
            # Never use a late submission for the forecast, even when the row is dated yesterday.
            stats["asof_replayed"] += 1
            scores = losses(available | {day: values[day]})[day]
        (train if day < SPLIT else test).append(scores)
    return train, test, stats


def donor_choices(training, counts):
    """Choose adaptive on a strictly positive donor gain with >=3 distinct other diaries."""
    donors = np.isfinite(training)
    weights = counts[:, None, :] * (1 - np.eye(len(training), dtype=int))[None, :, :]
    support = (weights > 0).astype(int) @ donors.astype(int)
    return (support >= 3) & (weights @ np.nan_to_num(training) > 0)


def bootstrap_counts(n):
    draws = np.random.default_rng(SEED).integers(n, size=(REPEATS, n))
    return np.vstack([np.ones(n, dtype=int), *(np.bincount(row, minlength=n) for row in draws)])


def paired_summary(early, late, gap_band=None):
    # Each row is one person. Each column is one gap stratum, next day vs later.
    groups = [[r for r in rows if gap_band is None or int(r.gap > 1) == gap_band] for rows in late]
    sizes = np.asarray([len(g) for g in groups])
    n = len(groups)
    early_gain = np.full((n, 2), np.nan)
    advantage = np.zeros((n, 2))
    frequencies = np.zeros((n, 2), dtype=int)
    for i in range(n):
        for band in (0, 1):
            available = [r.last - r.adaptive for r in early[i] if int(r.gap > 1) == band]
            if available:
                early_gain[i, band] = mean(available)
            gains = [r.last - r.adaptive for r in groups[i] if int(r.gap > 1) == band]
            advantage[i, band] = sum(gains) / max(1, sizes[i])
            frequencies[i, band] = len(gains)

    # Resample entire diaries and refit the donor policy with all copies of the target omitted.
    counts = bootstrap_counts(n)
    choices = donor_choices(early_gain, counts)
    counts = counts * (sizes > 0)
    keep = counts.sum(axis=1) > 0
    person_weights = counts[keep] / counts[keep].sum(axis=1, keepdims=True)
    last = np.array([mean(r.last for r in g) if g else 0 for g in groups])
    restart = np.array([mean(r.last - r.restart for r in g) if g else 0 for g in groups])
    base = float(person_weights[0] @ last)
    report = {
        "people": int(np.count_nonzero(sizes)),
        "targets": int(sizes.sum()),
        "resamples": int(keep.sum()) - 1,
        "donor_selected_adaptive": int((frequencies * choices[0]).sum()),
        "last_mae_kg": round(base, 5),
    }
    for label, gains in (
        ("adaptive", advantage.sum(axis=1)),
        ("restart", restart),
        ("donor_choice", (choices[keep] * advantage).sum(axis=2)),
    ):
        differences = np.broadcast_to(gains, person_weights.shape)
        point, *draws = (person_weights * differences).sum(axis=1).tolist()
        report[label] = {
            "mae_kg": round(base - point, 5),
            "gain_kg": round(point, 5),
            "gain_95_kg": np.quantile(draws, [0.025, 0.975]).round(5).tolist(),
            "people_improved": int((differences[0] > 0).sum()),
            "pooled_mae_kg": round(float(np.average(last - differences[0], weights=sizes)), 5),
        }
    report["pooled_last_mae_kg"] = round(float(np.average(last, weights=sizes)), 5)
    return report


def study(files, max_delay):
    early, late, totals, dates = [], [], {}, []
    for data in files:
        reports, parsing = read_diary(data, max_delay)
        dates.append(list(reports))
        train, test, scores = replay(reports)
        for key, count in (parsing | scores).items():
            totals[key] = totals.get(key, 0) + count
        early.append(train)
        late.append(test)
    return {
        "audit": totals,
        "cadence": cadence(dates),
        "training_targets": sum(map(len, early)),
        "training_people": sum(bool(g) for g in early),
        "after_week": sum(r.gap > 7 for g in late for r in g),
        "all": paired_summary(early, late),
        "next_day": paired_summary(early, late, 0),
        "later": paired_summary(early, late, 1),
    }


def compute(files):
    return {
        "sha256": SHA,
        "mirror_revision": REV,
        "split": SPLIT.isoformat(),
        "seed": SEED,
        "all_reported_dates": cadence([natural_dates(content) for content in files]),
        "by_following_day": study(files, 1),
        "same_day_only": study(files, 0),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compute(source(args.archive))
    out = Path(__file__).with_name("pmdata.json")
    if args.check:
        if result != json.loads(out.read_text()):
            raise SystemExit("PMData aggregate replay mismatch")
    else:
        out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("PMData holdout:", result["by_following_day"]["all"])
