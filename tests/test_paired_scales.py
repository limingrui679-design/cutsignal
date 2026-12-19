import json
from itertools import product
from pathlib import Path
from statistics import mean

import pytest

from transfer.paired_scales import Charts, alignment, counterexample, sensitivity


def test_public_aggregates_reproduce_alignment_and_two_counterexamples():
    data = json.loads((Path(__file__).parents[1] / "transfer" / "paired_scales.json").read_text())
    a, b = data["before"], data["after"]
    assert a["n"] + b["n"] == 634
    assert alignment(a["meanDiff"], b["meanDiff"]) == data["alignment"]
    assert counterexample(b["n"], -a["meanDiff"]) == data["illustrative_mae_gains_kg_not_observations"]
    raw, adaptive = data["withings_only"]["mae_last_adaptive_kg"]
    assert mean(data["withings_only"]["gain_by_20_target_block_kg"]) == pytest.approx(raw - adaptive, abs=2e-6)
    for row in data["hypothetical_first_switch"].values():
        low, high = row["day_specific_min_max_gain_kg"]
        a0, a1 = row["min_max_gain_kg"]
        assert low <= a0 <= raw - adaptive <= a1 <= high


def test_signed_gain_is_independent_of_unknown_variance():
    for series in [[-0.18] * 4, [-1, 0.5, 0.2, -0.42]]:
        bias = alignment(-0.17, mean(series))
        assert bias["add_to_garmin_kg"] == 0.17
        assert bias["mse_reduction_kg2"] == pytest.approx(mean(x * x - (x + 0.17) ** 2 for x in series))
        assert bias["mse_reduction_rounding_range_kg2"] == [0.0306, 0.034]
        assert bias["held_out_mean_difference_kg"] == -0.01


def test_same_printed_moments_allow_opposite_absolute_error_decisions():
    first, second = counterexample(233, 0.17)
    assert first < 0 < second


def test_constant_offset_extrema_and_variable_offset_extrema():
    pairs = [(-0.3, 0.1), (0.5, -0.3), (0.2, 0.4)]
    grid = [i / 10 for i in range(-6, 6)]
    result = sensitivity(pairs, min(grid), max(grid))

    def f(x):
        return mean(abs(a - d) - abs(b - d) for (a, b), d in zip(pairs, x, strict=True))

    fixed = [f([d] * 3) for d in grid]
    varying = [f(x) for x in product(grid, repeat=3)]
    assert result["min_max_gain_kg"] == pytest.approx([min(fixed), max(fixed)], abs=1e-6)
    assert result["day_specific_min_max_gain_kg"] == pytest.approx([min(varying), max(varying)], abs=1e-6)
    assert sensitivity([(-0.3, 0.1)], -1, 1)["crossings_inside_segments_kg"] == [-0.1]


def test_other_metrics_are_never_accepted_as_weight():
    parser = Charts()
    parser.feed("""<astro-island props='{"data":[0,{"metrics":[1,[[0,{"metric":[0,"fat_pct"]}]]]}]}'></astro-island>""")
    assert not parser.matches


@pytest.mark.parametrize(("pairs", "low", "high"), [([], 0, 1), ([(2, 3)], 0, 0), ([(2, 3)], 0, float("inf"))])
def test_invalid_scenarios(pairs, low, high):
    with pytest.raises(ValueError):
        sensitivity(pairs, low, high)
