"""Compare receipt-aware mixtures with a fresh, prefix-only implementation."""

import math
from datetime import date, timedelta
from fractions import Fraction

import pytest

from transfer import return_gap as rg

START = date(2020, 1, 1)


def target(i, err, gap=1, late=False):
    day = START + timedelta(days=i)
    return rg.iv.Target(day, gap, {"blend": err}, day + timedelta(days=int(late)))


def direct(ref, observed, k):
    def normal(t):
        return round(t.errors["blend"] / min(7, t.gap) ** (k / 4), 6)

    old = [normal(r) for r in observed]
    samples = [[normal(r) for r in diary] for diary in ref]
    for v in sorted({*old, *[x for s in samples for x in s]}):
        prior = sum(Fraction(sum(z <= v for z in a), len(a)) for a in samples) / len(samples)
        if 20 * prior + sum(x <= v for x in old) >= Fraction(9, 10) * (20 + len(old)):
            return v
    raise AssertionError("Missing quantile")


def test_prefix_receipt_and_weighting():
    ref = [[target(0, 0.6, 3), target(3, 1.2)], [target(0, 0.5)]]
    rows = [target(i, (i % 5) / 2, [1, 2, 4, 12][i % 4], late=i % 3 == 0) for i in range(65)]
    got = list(rg.predict(rg.donors(ref), rows))
    for i, t in enumerate(rows):
        known = [j for j in range(i) if rows[j].received < t.day][-60:]
        w = []
        radii = []
        for k, name in enumerate(rg.NAMES):
            radius = direct(ref, [rows[j] for j in known], k) * min(7, t.gap) ** (k / 4)
            assert got[i][1][name][1] == pytest.approx(2 * radius)
            radii.append(radius)
            w.append(math.exp(-sum(got[j][1][name][2] for j in known)))
        assert got[i][1]["mix"][1] == pytest.approx(2 * sum(a * b for a, b in zip(radii, w, strict=True)) / sum(w))


def test_no_peeking_or_backdating():
    ref = rg.donors([[target(0, 0.1)]])
    original = [target(0, 10, late=True), target(1, 0.1), target(2, 4)]
    changed = [target(0, 0, late=True), target(1, 200)]
    a, b = (list(rg.predict(ref, x)) for x in [original, changed])
    assert a[1][1]["mix"][1] == b[1][1]["mix"][1]
    for invalid in [original[::-1], [target(0, 1, gap=0)], original[:1] * 2]:
        with pytest.raises(ValueError):
            list(rg.predict(ref, invalid))


def test_unequal_diary_lengths():
    a = (1, dict.fromkeys([*rg.NAMES, "mix"], (1.0, 1.0, 1.0)))
    b = (2, dict.fromkeys([*rg.NAMES, "mix"], (0.0, 2.0, 2.0)))
    out = rg.summarize([[a] * 99, [b]], 1, 2)
    assert out["methods"]["mix"] == [0.5, 1.5, 1.5]
    assert rg.summarize([[a], [b]], 3, 7) is None
