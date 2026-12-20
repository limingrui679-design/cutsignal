"""Independent extrema, optimization and rejection checks for public paired summaries."""

import json
from itertools import combinations_with_replacement

import numpy as np
import pytest

from transfer.visit_offsets import OUT, Sample, evaluate, quartiles, read_article, robust_offset, totals


def test_integer_extrema_by_enumeration():
    sample = Sample(8, (-10, 0, 10))
    # Enforce the rank counts separately, without using the implementation's slots.
    valid = [
        x
        for x in combinations_with_replacement(range(-15, 16, 5), 8)
        if all(
            sum(v <= q + 5 for v in x) >= 2 * j - 1 and sum(v >= q - 5 for v in x) >= 7 - 2 * j
            for j, q in enumerate(sample.q, 1)
        )
    ]
    for c in (-15, -10, -5, 0, 5, 10, 15):
        gains = [sum(abs(d) - abs(d + c) for d in xs) for xs in valid]
        assert totals(sample, c) == (min(gains), max(gains))


@pytest.mark.parametrize("n", [8, 9, 42, 62, 114, 140, 179, 237])
def test_hide_and_reveal_nine_quantile_conventions(n):
    # Deliberately skewed fixtures with ties. Never used to estimate a patient effect.
    rng = np.random.default_rng(n)
    methods = (
        "inverted_cdf",
        "averaged_inverted_cdf",
        "closest_observation",
        "interpolated_inverted_cdf",
        "hazen",
        "weibull",
        "linear",
        "median_unbiased",
        "normal_unbiased",
    )
    for shift in (-110, 0, 80):
        raw = rng.integers(-30, 100, n) + shift
        raw[::7] = shift
        for method in methods:
            q = np.quantile(raw, [0.25, 0.5, 0.75], method=method)
            sample = Sample(n, tuple(round(float(x) / 10) * 10 for x in q))
            for c in (-160, -15, 0, 25, 150, robust_offset(sample)):
                exact = sum(abs(int(v)) - abs(int(v) + c) for v in raw)
                lo, hi = totals(sample, c)
                assert lo <= exact <= hi


@pytest.mark.parametrize("q", [(-160, -100, -40), (10, 140, 200), (-20, 40, 190), (-120, -60, 0)])
def test_breakpoint_selector_vs_every_cent(q):
    sample = Sample(140, q)
    grid = range(-350, 351)
    best = max(grid, key=lambda c: (totals(sample, c)[0], -abs(c), -c))
    assert robust_offset(sample) == best
    assert totals(sample, best)[0] >= 0


def test_results_match_independent_hand_calculation():
    result = json.loads(OUT.read_text(encoding="utf-8"))
    rows = result["comparisons"]
    assert len(rows) == 20
    assert len([x for x in rows if x["count_basis"] == "matching_table"]) == 12
    early = rows[0]
    assert early["median"]["mae_reduction_kg"] == [-1.4, -0.68]
    # 45 guaranteed negative, 17 unrestricted under n=62, rank slack 1.
    test = Sample(62, (-140, -100, -40))
    assert totals(test, 35) == ((45 - 17) * 35, 62 * 35)
    assert evaluate(test, 35)["extra_adverse_pairs_to_lose_guarantee"] == 28
    late = [r for r in rows if r["months"] == [4, 12]]
    assert {r["test_n"] for r in late} == {62, 114, 140, 179}
    assert all(r["maximin"]["mae_reduction_kg"][0] > 0 for r in late)
    assert all(r["median"]["mae_reduction_kg"][0] < 0 for r in late if r["matching"] == "week_average")


def test_failure_modes():
    with pytest.raises(ValueError, match="versioned"):
        read_article(b"wrong paper")
    with pytest.raises(ValueError, match="ordered"):
        Sample(62, (10, -20, 30))
    with pytest.raises(ValueError, match="format"):
        quartiles("0.0 (missing)")
    assert quartiles("-1.0 (-1.4, -0.4)*") == (-140, -100, -40)
    assert evaluate(Sample(62, (-140, -100, -40)), 0)["mae_reduction_kg"] == [0, 0]
