"""Compare the registered Fitabase forecast methods across both released collection periods."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from weight_sensitivity import estimate, grouped_errors, sensitivity

FILES = [
    ("March-April", "1110804fd9d08e2ed3677eddcb96d60d54927ea3ec113992e0ab754147dd8559"),
    ("April-May", "50b40176f926562e1a522dcb4e75f30c4f04441a7d5b8e570f704b1fbab2b738"),
]
ROOT = Path(__file__).resolve().parents[1]


def check_sensitivity(source):
    # Use the same eight decimal places as the period comparison above.
    def canonical(raw):
        return json.loads(raw, parse_float=lambda value: round(float(value), 8))

    saved = (ROOT / "showcase/weight.json").read_bytes()
    if canonical(json.dumps(sensitivity(source))) != canonical(saved):
        raise ValueError("April-May participant and leave-one-out summaries differ")


def evaluate(archives, *, check_weights=False):
    results = []
    population = []
    for (period, digest), archive in zip(FILES, archives, strict=True):
        with ZipFile(archive) as z:
            [member] = [n for n in z.namelist() if n.endswith("/weightLogInfo_merged.csv")]
            content = z.read(member)
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"Unexpected input for {period}")
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        population.append({r["Id"] for r in rows})
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "weighins.csv"
            source.write_bytes(content)
            groups = grouped_errors(source)
            if check_weights and period == "April-May":
                check_sensitivity(source)
        results.append(
            dict(
                period=period,
                raw_records=len(rows),
                contributors=len(population[-1]),
                eligible_people=len(groups),
                predictions=sum(r["evaluated_weigh_ins"] for r in groups),
                scores={
                    unit: {k: round(v, 8) for k, v in estimate(groups, unit).items()} for unit in ("window", "person")
                },
            )
        )
    return dict(shared_contributors=len(population[0] & population[1]), periods=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs=2, type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check-weights", action="store_true", help="Also check the April-May leave-one-out display")
    args = parser.parse_args()
    dest = ROOT / "showcase/periods.json"
    rendered = json.dumps(evaluate(args.archives, check_weights=args.check_weights), indent=2) + "\n"
    if args.write:
        dest.write_text(rendered)
    elif dest.read_text() != rendered:
        raise SystemExit("Period comparison differs")
