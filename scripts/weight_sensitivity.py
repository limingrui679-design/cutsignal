"""Estimate how participant weighting changes comparisons on the Fitabase weight file."""

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from cutsignal.weight_benchmark import compare_weigh_ins

MODELS = ["persistence_mae_kg", "particle_mae_kg", "equal_mix_mae_kg", "online_mix_mae_kg"]
FITABASE_SHA = "50b40176f926562e1a522dcb4e75f30c4f04441a7d5b8e570f704b1fbab2b738"


def grouped_errors(path: Path) -> list[dict[str, float | int]]:
    groups = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            groups[row["Id"]].append(row)
    results = []
    with TemporaryDirectory() as folder:
        single = Path(folder) / "weigh-ins.csv"
        for rows in groups.values():
            with single.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            try:
                results.append(compare_weigh_ins(single))
            except ValueError as exc:
                if str(exc) != "No eligible participant has four qualifying weigh-in days":
                    raise
    return results


def estimate(groups: list[dict[str, float | int]], unit: str) -> dict[str, float]:
    weights = [row["evaluated_weigh_ins"] if unit == "window" else 1 for row in groups]
    return {key: sum(row[key] * w for row, w in zip(groups, weights, strict=True)) / sum(weights) for key in MODELS}


def sensitivity(path: Path) -> dict[str, Any]:
    aggregate = compare_weigh_ins(path)
    groups = grouped_errors(path)
    if len(groups) < 2:
        raise ValueError("Sensitivity analysis needs two eligible participants")
    result: dict[str, Any] = {}
    for unit in ("window", "person"):
        full = estimate(groups, unit)
        if unit == "window" and any(not math.isclose(full[k], aggregate[k], abs_tol=1e-10) for k in MODELS):
            raise ValueError("Weighted participant estimates disagree with the full replay")
        omissions = [estimate(groups[:i] + groups[i + 1 :], unit) for i in range(len(groups))]
        result[unit] = {"full": full, "leave_one_out": {}}
        for key in MODELS:
            gains = [row["persistence_mae_kg"] - row[key] for row in omissions]
            result[unit]["leave_one_out"][key] = [min(gains), max(gains)]
    result["participants"] = len(groups)
    result["predictions"] = aggregate["evaluated_weigh_ins"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.csv.read_bytes()).hexdigest() != FITABASE_SHA:
        raise SystemExit("The public figure requires the documented April-May Fitabase CSV")
    out = Path(__file__).resolve().parents[1] / "showcase" / "weight.json"
    out.write_text(json.dumps(sensitivity(args.csv), indent=2) + "\n")
