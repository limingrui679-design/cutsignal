# Would a recent trend carry into the next fortnight?

**A flat line had the lowest average error in all three recorded-input replays.**
On PMData, carrying forward CutSignal's recent trend beat a straight line fitted to
the preceding measurements. Holding weight constant did better still. Removing the
dietary input from a separate diary changed four of nine action labels. Changing
only the random seed also moved several labels.

| Recorded inputs | Scheduled / evaluated histories | People / scored follow-ups | Flat | Earlier fitted slope | Particle trend |
| --- | ---: | ---: | ---: | ---: | ---: |
| Krone S1 | 36 / 36 | 11 / 32 | 0.4624 | 0.5863 | 0.4695 |
| PMData | 60 / 58 | 11 / 27 | 0.3184 | 0.5500 | 0.3588 |
| 2018 diary with intake | 9 / 9 | 1 / 9 | 0.5147 | 0.5835 | 0.6469 |

The last three columns give mean absolute error in **kg per week**, weighted
equally across people within a source. The outcome is the slope fitted to scale
measurements over the **following** 14 days. Carrying the estimates forward is an
experimental comparison. The [original model](../../docs/METHODS.md) assigns
posterior mass to the **preceding** 14-day latent trend falling within ±0.10 kg per
week. None of these sources measures that hidden trend independently. Calibration
of the plateau probability and the correctness of review decisions remain open.

[Aggregate results](results.json) · [Replay](study.py) · [Tests](test_study.py)

## Did the evidence gate hold?

The model prompted more data in all 94 eligible histories without intake across
S1 and PMData. All 94 also exceeded the allowed width for the energy expenditure
interval. A separate synthetic unit test isolates the intake requirement, holding
the remaining gate inputs fixed.

In the intake diary, all nine histories passed both coverage requirements. Only
four passed the energy expenditure precision check. The default run returned
five requests for more data, three observation labels and one continuation label.
Removing intake changed four labels. Shifting each day's intake to the following
day changed one. Under that shift one posterior reached the 0.75 threshold but
the model returned `continue_observing`. None of the recorded, shifted or masked
runs returned `consider_review`.

The default filter uses 4,000 particles and seed 20260820. Repeating all nine
recorded histories with seeds 20260821 and 20260822 changed four and five final
actions respectively. Neither seed produced a review label. This sensitivity
makes a single action a poor summary of this diary. Every scenario uses the
original model and thresholds. The replay makes no recommendations.

## Timing and comparisons

1. Fix a cutoff every 14 days. At the end of that day retain 21 calendar days of
   history. Include explicit missing dates, require at least three weights in the
   final 15 dates, and call the original `analyze_cut` with all five scenarios.
   Two PMData histories fell below the three-reading minimum. Gate counts include
   histories with no subsequent follow-up.
2. At the same cutoff, use the original observed-weight OLS comparator over those
   final 15 dates, a constant-weight forecast with slope zero, and the median rate
   from linked particle trajectories. Measure the future trend only on days +1
   through +14, requiring nine readings with at least four in each week. Leave
   missing days empty. This excluded four S1 and 31 PMData follow-ups. A change
   in level at the cutoff can occur without changing the follow-up slope.
3. Compare errors on identical windows. A positive gain means lower error for the
   particle trend. Average within each person first. Resample whole people, with
   paired errors, 10,000 times using seed 20261219. The 2.5th and 97.5th
   percentiles describe these small cohorts. Histories overlap and repeated
   windows within a person stay together. A single diary gets no interval.
4. Check the outcome using the median slope over all pairs of future dates
   (Theil–Sen). Separately, for each person, compare every pair of eligible
   windows with different absolute future slopes. Count how often the higher
   historical plateau mass accompanies the smaller absolute future slope. Equal
   masses get half credit, with ties assessed to 1e−9. Average fractions across
   people who have an informative pair.

On PMData, gains against prior OLS averaged **+0.1912** [0.0878, 0.3013] kg/week
and gains against zero averaged **−0.0404** [−0.0909, 0.0036]. Under Theil–Sen,
all 11 scored participants had lower error with zero than with the particle trend.
For the future OLS outcome, the within-person ordering fraction was 0.50 across
six PMData participants and 0.45 across 11 S1 participants. These small comparisons
give little evidence that a larger posterior consistently anticipates a flatter
subsequent trend. Coverage requirements select people who continued reporting.

## Public inputs

- [Krone et al., S1](https://doi.org/10.1371/journal.pone.0232680.s001), CC BY.
  Reuse 695 observed weights on a 63-day study calendar for 12 people. Freeze after
  days 21, 35 and 49, counting the first study day as day one. Treat the recorded
  study day as the availability date.
- [Simula PMData](https://datasets.simula.no/pmdata/), Thambawita et al., CC BY 4.0.
  Reuse the [pinned reader](../PMDATA.md) for 1,034 timely records from 15 people.
  Use the earliest submission on the recorded day or the following day and exclude
  submissions after the cutoff. Freeze on 31 December 2019 and every 14 days through
  11 February 2020. Restricting histories to same-day submissions left 22 comparable
  follow-ups from nine people. The scoring data remain identical within each pair.
- [ChrisBow, 2018 calorie, exercise and weight changes, v1](https://www.kaggle.com/datasets/chrisbow/2018-calorie-exercise-and-weight-changes),
  CC0. Keep 150 consecutive dated rows and 140 approximate intake entries. Convert
  142 complete stone/pound/ounce weights to kg after checking the reported total.
  Exclude the undated row, six zeros without components and two missing weights.
  Freeze every fortnight starting after 21 days, reserving all 14 follow-up dates.
  The diary lacks submission times. Use calendar-date availability with a separate
  one-day intake-shift analysis to examine alignment.

All sources are read in memory, checked against pinned digests, and reduced to
aggregates. This is a retrospective replay. Overlap with earlier next-weigh-in
studies precludes counting these people as new cohorts.

## Reproduce

Install CutSignal in editable mode with its development dependencies. From the
repository root, run the offline tests, then the full comparison with curl available.

```sh
python -B -m unittest transfer.plateau.test_study
python -B -m transfer.plateau.study --check
```

The second command fetches the published inputs and compares every aggregate to
six decimal places. Only `--write` replaces the saved JSON.
