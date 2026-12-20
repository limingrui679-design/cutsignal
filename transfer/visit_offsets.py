"""Transfer a paired-scale offset to a later visit using only printed quartiles.

All arithmetic up to the report uses hundredths of a kilogram. No patient rows
are read or reconstructed. A positive gain means lower mean absolute error.
"""

import argparse
import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from defusedxml import ElementTree

SOURCE = "9feff77e760d5db5e87c9e0d6c8895ea3274973775322caedca2ab086d30a274"
DOI = "10.1002/oby.22512"
METHODS = ("same_time", "same_average", "week_time", "week_average")
OUT = Path(__file__).with_suffix(".json")


@dataclass(frozen=True)
class Sample:
    n: int
    q: tuple[int, int, int]  # signed Q1, Q2, Q3 in hundredths of a kg

    def __post_init__(self):
        if type(self.n) is not int or self.n < 8:
            raise ValueError("Need at least eight paired readings")
        if len(self.q) != 3 or tuple(sorted(self.q)) != self.q or any(type(x) is not int for x in self.q):
            raise ValueError("Expected three ordered integer quartiles")


def ordered_limits(sample):
    """Monotone bounds for each order statistic with a one-rank allowance."""
    left, right = [None] * sample.n, [None] * sample.n
    for j, q in enumerate(sample.q, 1):
        below = j * sample.n // 4 - 1
        above = (4 - j) * sample.n // 4 - 1
        for i in range(sample.n - above, sample.n):
            left[i] = q - 5  # round-to-nearest tenth, closed at either tie
        for i in range(below):
            if right[i] is None:
                right[i] = q + 5
    return left, right


def totals(sample, offset):
    """Extreme sums of |d| - |d+offset| in the relaxed rank envelope."""
    left, right = ordered_limits(sample)
    # Beyond both kinks the loss contrast is constant. Keep finite rank
    # limits intact even when one is further away than either kink.
    tail = max(abs(offset), *(abs(v) + 5 for v in sample.q))

    def gain(x):
        return abs(x) - abs(x + offset)

    a = sum(gain(-tail if d is None else d) for d in left)
    b = sum(gain(tail if d is None else d) for d in right)
    return min(a, b), max(a, b)


def robust_offset(sample):
    """Maximize the lower gain on the training summary alone, preferring zero on ties."""
    # On each side of zero, the worst endpoint is fixed. Its slopes change
    # only when an adjusted endpoint hits zero. Outward tails cannot improve.
    candidates = {0} | {-x for side in ordered_limits(sample) for x in side if x is not None}
    return max(candidates, key=lambda c: (totals(sample, c)[0], -abs(c), -c))


def text(node):
    return " ".join("".join(node.itertext()).split())


def quartiles(cell):
    # The article prints median (Q1, Q3) to one decimal place.
    match = re.fullmatch(r"(-?\d+\.\d) \((-?\d+\.\d), (-?\d+\.\d)\)\*?", cell.replace("\N{MINUS SIGN}", "-"))
    if not match:
        raise ValueError("Unexpected quartile format")
    median, lower, upper = (int(v.replace(".", "")) * 10 for v in match.groups())
    return lower, median, upper


def read_article(raw):
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Verify the versioned PMC manuscript before updating")
    article = ElementTree.fromstring(raw)
    if article.findtext('.//article-id[@pub-id-type="doi"]') != DOI:
        raise ValueError("Unexpected study")

    def rows(k):
        table = article.find(f'.//table-wrap[@id="T{k}"]')
        return [[text(c) for c in r if text(c)] for r in table.findall(".//tr")]

    counts = rows(1)[2:]
    visits = {}
    for step, month in enumerate((0, 4, 12)):
        days = counts[9 * step + 1 : 9 * step + 9]
        if [r[0] for r in days] != ["Exact day", "1 day", *(f"{i} days" for i in range(2, 8))]:
            raise ValueError("Check match windows")
        same = int(days[0][1])
        week = sum(int(r[1]) for r in days)
        table = rows(step + 2)
        if table[0] != ["Exact Day Match", "Seven Day Match"] or table[1] != ["Time Match", "Averaging"] * 2:
            raise ValueError("Check column order")
        if table[3][0] != "Overall" or table[5][0] != "Difference":
            raise ValueError("Read paired differences, never marginal weights")
        header = list(map(int, re.findall(r"n\s*=\s*(\d+)", " ".join(table[2]))))
        visits[month] = {}
        for method, n, alt, cell in zip(METHODS, (same, same, week, week), header, table[5][1:], strict=True):
            visits[month][method] = (Sample(n, quartiles(cell)), alt)
    return visits


def evaluate(test, c):
    low, high = totals(test, c)
    # Round outward to retain coverage in the machine-readable report.
    lower = (low * 10000 // test.n) / 1_000_000
    upper = -(-high * 10000 // test.n) / 1_000_000
    out = {"offset_kg": c / 100, "mae_reduction_kg": [lower, upper]}
    if low > 0:
        # Each unobserved pair could erase at most |c| from the total gain.
        out["extra_adverse_pairs_to_lose_guarantee"] = (low + abs(c) - 1) // abs(c)
    return out


def study(visits):
    comparisons = []
    for start, end in [(0, 4), (0, 12), (4, 12)]:
        for key in METHODS:
            train, alt = visits[start][key]
            if train.n != alt:
                raise ValueError("Unresolved training count")
            policy = {"median": -train.q[1], "maximin": robust_offset(train)}
            test, header_n = visits[end][key]
            for count in dict.fromkeys([test.n, header_n]):
                target = Sample(count, test.q)
                comparisons.append(
                    {
                        "months": [start, end],
                        "matching": key,
                        "train_n": train.n,
                        "test_n": count,
                        "count_basis": "matching_table" if count == test.n else "header_sensitivity",
                        **{k: evaluate(target, c) for k, c in policy.items()},
                    }
                )
    return {
        "doi": DOI,
        "source_sha256": SOURCE,
        "baseline_same_day": visits[0]["same_time"][0].n,
        "month_4_same_day": visits[4]["same_time"][0].n,
        "month_12_same_day": visits[12]["same_time"][0].n,
        "comparisons": comparisons,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("article", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = study(read_article(args.article.read_bytes()))
    payload = json.dumps(result, indent=2) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != payload:
            raise SystemExit("Visit transfer report changed")
    else:
        OUT.write_text(payload, encoding="utf-8")
    print("Verified", len(result["comparisons"]), "visit and denominator comparisons")


if __name__ == "__main__":
    main()
