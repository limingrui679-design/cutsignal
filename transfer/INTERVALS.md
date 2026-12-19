# How often does the next reading fall in a 90% prediction interval?

On 15 PMData diaries, adapting the interval to each person's past errors raised
coverage from **82.69% to 89.88%**. Mean width grew by 0.043 kg. The same rule
missed four of 25 dates on the shorter Withings diary, twice as many as the
fixed interval. Check the time since the last report before relying on an
overall coverage figure.

[Aggregate results](intervals.json) · [Replay](intervals.py) · [Independent quantile and timing checks](../tests/test_interval_transfer.py)

## Keep the point forecast fixed

For each row below, the two intervals share the adaptive point forecast.
Only the radius changes. Each diary carries equal weight within a source.
Width and interval score are in kg. A lower score rewards narrower intervals
and penalizes missed readings according to how far they fall outside the interval.

| Test source | Dates | Coverage, fixed → local | Width, fixed → local | Score, fixed → local |
|---|---:|---:|---:|---:|
| PMData, 15 diaries | 980 | 82.69% → 89.88% | 1.724 → 1.767 | 2.607 → 2.405 |
| Lucent, six years | 1,249 | 91.51% → 90.31% | 1.724 → 1.653 | 2.270 → 2.178 |
| RENPHO | 545 | 84.59% → 88.44% | 1.724 → 2.013 | 3.172 → 3.108 |
| Withings | 25 | 92.00% → 84.00% | 1.724 → 1.532 | 2.187 → 2.247 |

In PMData, the local score improved in 11 diaries and worsened in four.
Leaving out each person in turn gave gains of 0.170–0.226 kg. This range
measures sensitivity to membership. On just the 537 January–February dates,
coverage moved from 80.95% to 90.93% and the score from 2.648 to 2.364.

**What if we simply centre the interval on the last reading?** With its own
locally updated radius, that baseline reached 92.06% coverage in PMData at
a width of 1.843 kg and a score of 2.518. The adaptive centre had lower scores
in 11 of the 15 diaries. On Withings the simplest option, a fixed interval
around the last reading, scored best at 2.154. The [full comparison](intervals.json)
also separates the first 20 targets from later dates and reports each Lucent year.

## Where coverage breaks down

After more than a week away, the locally updated interval around the adaptive
forecast covered **22 of 34** RENPHO returns and **20 of 26** Lucent returns.
It covered 10 of 11 Withings returns. In PMData only five people supplied 16
such returns. The three individual exports each combine a person's measurement
routine with a particular data source. Differences between them cannot isolate
device effects. Dates repeat within diaries. No independent measurement of a
latent plateau is available here.

## Protocol

1. Use the [Krone S1 series](../validation/README.md) alone to set radii. After
   the first three measurements in each of 12 diaries, obtain 659 absolute
   errors per method. Use the continuous [point forecast](../validation/replay.py)
   and last reading on identical dates. Predict before observing the weight,
   conditional on a measurement taking place that day. Keep state over gaps.
2. Within each diary assign equal mass to its errors. Average the 12 empirical
   distributions and take the smallest radius covering at least 90% of that mass.
   This gives 0.900 kg for the last reading and 0.862008 kg for the adaptive blend.
   Round errors to six decimal places in kg, include boundary ties and compare
   masses in integer units.
3. For local updating, give the reference distribution the weight of 20 dates.
   Add one unit for each of the same person's last 60 available forecast errors
   for that method. Take the 90th percentile of this mixture. The reference
   supplies all the information at the first forecast and at least a quarter
   thereafter. Both settings are fixed across sources. Serial dependence and
   dataset shifts preclude a guarantee of 90% coverage.
4. In [PMData](PMDATA.md), a prior report can affect the centre and the radius
   only from the day after its submission. Of 1,034 dates, 47 were warm-up dates
   and seven crossed the original training cutoff before submission. The point
   replay rebuilt 267 forecasts for delayed records. On [Lucent](README.md)
   retain all returns in 2020–25 after three initial observations, including
   the first returns after breaks. This explains the additional 74 targets
   relative to the restart benchmark. Use the first reading each day in the
   [two device exports](NATURAL.md).
5. For absolute error e and radius r, the 90% [interval score](https://doi.org/10.1371/journal.pcbi.1008618)
   is 2r + 20 max(0, e − r). Average each metric within a diary first.
   All 2,799 test dates come from previously studied sources. This retrospective
   comparison tests transfer of the interval rule to other records.

## Reproduce

Install the development environment and place `krone-s1.csv`, `weight.csv`,
`scale.csv` and `vitalise.json` in one directory using the pinned downloads in
[CI](../.github/workflows/ci.yml). The replay verifies all five source digests.
Use `--archive /path/to/pmdata.zip` for the official archive instead of the
versioned mirror. The published files contain aggregates only.

```sh
python -m pytest -q tests/test_interval_transfer.py
python -m transfer.intervals /path/to/inputs --check
```
