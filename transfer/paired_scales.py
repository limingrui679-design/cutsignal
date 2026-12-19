"""Temporal transport of an offset between two scales using a public n-of-one comparison."""

import argparse
import json
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from math import isfinite, sqrt
from pathlib import Path
from statistics import mean, stdev

import httpx

from validation.replay import forecast, segments

BASE = "https://www.obseed.me/en/blog/2026-10-"
DIGESTS = {
    "two-scales-body-fat": "4404077b12c1882d60ef032d2a37f083733cc4d2dc9a320f9e5eaaf3f482b95e",
    "scale-daily-noise": "b4ee52c1e6c5d93f28f30510b8c21ec7ae0fb619aed01ffbae419550f6479983",
}


class Charts(HTMLParser):
    """Read only public chart values. No scripts, cookies, names or user text retained."""

    def __init__(self):
        super().__init__()
        self.matches = []

    def handle_starttag(self, tag, attrs):
        if tag != "astro-island" or "props" not in dict(attrs):
            return
        data = json.loads(dict(attrs)["props"]).get("data", [0, {}])[1]
        if not isinstance(data, dict):
            return
        for _, metric in data.get("metrics", [1, []])[1]:
            if metric["metric"][1] == "weight_kg":
                self.matches.append(metric)
        if data.get("provider") == [0, "withings"] and "days" in data:
            self.matches.append([(d["date"][1], d["weightKg"][1]) for _, d in data["days"][1]])


def read(page):
    with httpx.Client(transport=httpx.HTTPTransport(retries=3), timeout=45) as client:
        response = client.get(BASE + page)
        response.raise_for_status()
        parser = Charts()
        parser.feed(response.text)
        parser.close()
    (obj,) = parser.matches
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != DIGESTS[page]:
        raise ValueError("Chart data changed. Review the source before updating.")
    return obj


def alignment(a, b):
    """Add -a kg to Garmin. The change in squared disagreement cancels its variance."""
    c = -a
    if not isfinite(c) or not isfinite(b):
        raise ValueError("Expected two finite signed differences")

    def gain(mu):
        return -2 * c * mu - c * c

    return {
        "add_to_garmin_kg": c,
        "held_out_mean_difference_kg": round(b + c, 5),
        "mse_reduction_kg2": round(gain(b), 7),
        "mse_reduction_rounding_range_kg2": sorted(round(gain(b + h), 7) for h in [-0.005, 0.005]),
    }


def counterexample(n, correction):
    """Two algebraic constructions illustrate what the later rounded summaries cannot identify."""
    mu, sd = -0.178, 0.2432
    gains = []
    for k in [85, 160]:
        a = sd * sqrt((n - 1) * (n - k) / (n * k))
        b = sd * sqrt((n - 1) * k / (n * (n - k)))
        points = [mu - a] * k + [mu + b] * (n - k)
        m, s = mean(points), stdev(points)
        stats = [round(x, 2) for x in (m, s, m - 1.96 * s, m + 1.96 * s)]
        if stats != [-0.18, 0.24, -0.65, 0.30]:
            raise ValueError("Constructed moments no longer match the printed summaries")
        gains.append(round(mean(abs(x) - abs(x + correction) for x in points), 6))
    if not gains[0] < 0 < gains[1]:
        raise ValueError("Expected opposite possible MAE decisions")
    return gains


def sensitivity(pairs, low, high):
    """Signed prediction errors p-y, shifted by one common candidate target offset."""
    if (
        not pairs
        or not low < high
        or not all(isfinite(x) for x in (low, high))
        or not all(isfinite(x) for pair in pairs for x in pair)
    ):
        raise ValueError("Invalid paired errors or limits")

    def advantage(offset):
        return mean(abs(a - offset) - abs(b - offset) for a, b in pairs)

    knots = sorted({low, high} | {e for pair in pairs for e in pair if low < e < high})
    values = [advantage(k) for k in knots]
    # For one pair this difference is monotone, with plateaus outside its two knots.
    varying = [(abs(a - low) - abs(b - low), abs(a - high) - abs(b - high)) for a, b in pairs]
    roots = []
    for i in range(1, len(knots)):
        x, y = knots[i - 1 : i + 1]
        f, g = values[i - 1 : i + 1]
        if f * g < 0:
            roots.append(round(x - f * (y - x) / (g - f), 6))
    return {
        "min_max_gain_kg": [round(min(values), 6), round(max(values), 6)],
        "day_specific_min_max_gain_kg": [round(mean(map(op, varying)), 6) for op in (min, max)],
        "crossings_inside_segments_kg": roots,
        "zero_knots_kg": [round(x, 6) for x, y in zip(knots, values, strict=True) if abs(y) < 1e-12],
    }


def compute():
    metric = read("two-scales-body-fat")
    a, b = [
        {k: v[1] for k, v in metric[period][1].items() if k in ("n", "meanDiff", "sdDiff", "loaLow", "loaHigh")}
        for period in ("before", "after")
    ]
    estimate = alignment(a["meanDiff"], b["meanDiff"])
    c = estimate["add_to_garmin_kg"]
    daily = read("scale-daily-noise")
    series = {date.fromisoformat(d): v for d, v in daily if v is not None and v > 0}
    if len(series) != 83 or min(series) < date(2026, 2, 20):
        raise ValueError("Expected 83 post-split observed days")
    (g,) = segments(series)
    scores = list(forecast(g))
    pairs = [(p[0] - series[d], p[-1] - series[d]) for d, _, _, p in scores]
    # Perturb the held-out target and discard all future observations.
    for t in [3, len(g) // 2, len(g) - 1]:
        changed = [*g[:t], g[t].model_copy(update={"weight_kg": g[t].weight_kg + 1.0})]
        if [s[-1] for s in forecast(changed)] != [s[-1] for s in scores[: t - 2]]:
            raise ValueError("Changed forecast prefix")
    return {
        "sources": {BASE + k: v for k, v in DIGESTS.items()},
        "people": 1,
        "units": "Garmin Index minus Withings in kg",
        "before": a,
        "after": b,
        "alignment": estimate,
        "illustrative_mae_gains_kg_not_observations": counterexample(b["n"], c),
        "withings_only": {
            "recorded_days": len(g),
            "eligible": len(scores),
            "next_day": sum(s[1] == 1 for s in scores),
            "mae_last_adaptive_kg": [round(mean(map(abs, col)), 6) for col in zip(*pairs, strict=True)],
            "gain_by_20_target_block_kg": [
                round(mean(abs(x) - abs(y) for x, y in pairs[i : i + 20]), 6) for i in range(0, len(pairs), 20)
            ],
        },
        "hypothetical_first_switch": {
            key: {
                "offset_range_kg": [round(b["loaLow"] + shift, 3), round(b["loaHigh"] + shift, 3)],
                **sensitivity(pairs, b["loaLow"] + shift, b["loaHigh"] + shift),
            }
            for key, shift in (("raw", 0), ("aligned", c))
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = compute()
    path = Path(__file__).with_suffix(".json")
    if args.check:
        if json.loads(path.read_text()) != result:
            raise SystemExit("Scale comparison changed")
    else:
        path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
