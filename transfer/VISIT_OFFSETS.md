# Can a scale correction survive a change in routine?

**The same-day median correction learned at enrolment makes the next visit worse.** Subtracting 1.40 kg from the electronic scale increases mean absolute disagreement with the clinic measurement by **0.68 to 1.40 kg** at month 4. Fitting a smaller shift at month 4 and carrying it to month 12 gives a different result. The conservative rule adds 0.35 kg and reduces disagreement by **0.158 to 0.350 kg** among that visit's same-day time matches, under the rank assumptions below.

[Peer-reviewed source](https://doi.org/10.1002/oby.22512) · [Tables 1–4](https://pmc.ncbi.nlm.nih.gov/articles/PMC7575123/) · [Computation](visit_offsets.py) · [All bounds](visit_offsets.json) · [Independent checks](../tests/test_visit_offsets.py)

## Why test the visit as well as the scale?

In Fit Blue, participants received a BodyTrace BT003. Clinic staff used a Tanita BWB-800S. The authors describe a plausible change in routine. Participants could first try the electronic scale after returning from the enrolment visit. At follow-up they might weigh themselves before leaving home. Timing, clothing and the mix of returning participants can all change the gap. The reported same-day median of electronic minus clinic readings moved from +1.4 kg to −1.0 kg at month 4 and stayed at −1.0 kg at month 12.

The [two-scale diary](PAIRED_SCALES.md) addresses one person's repeated morning measurements. Here the unit is a matched visit in a separate multi-person study. The analysis tests transport of a correction **rule** across visits. It cannot recover an individual's daily trajectory, isolate instrument error or establish a calibration for other users.

## Freeze a rule at month 4, then evaluate the next visit

Positive values below are reductions in mean absolute error (MAE) relative to leaving the electronic reading unchanged, in kg. Each policy sees only its own earlier matching protocol. The median rule cancels the printed median difference. The maximin rule selects the offset with the largest lower bound on improvement at the training visit. Ranges in the table are rounded outwards.

| Month 12 matching | Pairs | Median shift | MAE reduction | Maximin shift | MAE reduction |
|---|---:|---:|---:|---:|---:|
| Same day, time match | 62 | +1.00 | 0.111 to 0.752 | +0.35 | 0.158 to 0.350 |
| Same day, average | 62 | +1.00 | 0.062 to 0.707 | +0.35 | 0.109 to 0.350 |
| Within seven days, time match | 114 | +1.00 | 0.028 to 0.667 | +0.25 | 0.118 to 0.250 |
| Within seven days, average | 114 | +1.00 | −0.072 to 0.569 | +0.25 | 0.069 to 0.250 |

The smaller corrections protect a positive lower bound across all four matching rules. The larger corrections have greater potential upside. Their intervals overlap, so these summaries do not determine which policy attained lower error. The four matching protocols reuse data.

**A counterexample at enrolment.** The conservative same-day rule would subtract 0.05 kg. Even this small shift harms the month 4 time matches by at least 0.024 kg. On the seven-day averages the conservative rule stays at zero, missing a gain available to the enrolment median rule. A guarantee within one visit need not transfer.

## Evidence checks

* **Two denominators.** The Results text and Table 1 give 164/237, 140/179 and 62/114 matches at enrolment, month 4 and month 12 respectively (same day / within seven days). The Table 4 header repeats 140/179. We run both counts for month 12. The signs of the bounds are unchanged. The source gives visit summaries, with no linkage here between the people contributing at successive visits.
* **Unseen returns.** At month 12 the same-day time-match guarantee for +0.35 kg covers 62 observed pairs. Each extra pair could cost at most 0.35 kg. Just 28 additional worst-case pairs would erase the lower bound. This is a sensitivity calculation. It estimates neither dropout nor the missing outcomes.
* **No participant rows.** Only counts and quartiles of paired differences from the published overall rows enter the computation. These are deterministic feasible ranges conditional on the summaries. No sampling probabilities or confidence levels are inferred.

## How quartiles bound a change in error

Let d be electronic minus clinic weight. For an additive offset c, the gain is
`g(d) = |d| − |d + c|`. This is monotone in d for either sign of c, and it stays within ±|c| even for extreme readings.

For each printed quartile q at fraction p, allow 0.05 kg rounding either way. Require at least `floor(p n) − 1` observations at or below q + 0.05 and `floor((1−p) n) − 1` at or above q − 0.05. The one-rank allowance accommodates interpolation. Intersect these requirements for each sorted position. The lower and upper endpoint sequences are both ordered. Evaluating g along each sequence gives exact extrema for this relaxed set. Unbounded tails can stop beyond the two kinks. Additional information about the empirical quantile algorithm could narrow the ranges.

For example, at month 12 the upper quartile is −0.4 kg for same-day time matching. At least 45 of the 62 differences are at most −0.35 kg. Adding 0.35 kg improves each of those by 0.35 kg. Even if it hurts all other 17 by as much, the average gain is at least `(45 − 17) × 0.35 / 62`. For each sign of c the worst endpoint sequence is fixed. Its total gain is piecewise linear in c, so checking zero and all negated finite endpoints suffices. Ties prefer the smaller absolute offset.

## Reproduce

After installing the project, run from the repository root. The [versioned manuscript](https://pmc-oa-opendata.s3.amazonaws.com/PMC7575123.1/PMC7575123.1.xml) is read locally and checked by SHA-256. The repository stores derived results and does not redistribute the manuscript.

```sh
curl -fsSL https://pmc-oa-opendata.s3.amazonaws.com/PMC7575123.1/PMC7575123.1.xml -o /tmp/fit-blue.xml
python -m transfer.visit_offsets /tmp/fit-blue.xml --check
python -m pytest -q tests/test_visit_offsets.py
```

The tests enumerate small ordered fixtures, compare the optimizer with every hundredth of a kilogram in a wider grid and reveal withheld fixture errors under nine empirical quantile conventions. Fixtures check the mathematics only.
