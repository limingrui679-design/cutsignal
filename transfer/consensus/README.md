# Would a second set of seeds give the same result?

**The trend estimate varied less when taking a median of five runs. Action labels
still depended on the seed.** In [nine windows from one diary](../plateau/README.md)
the two single runs disagreed five times. Requiring full agreement inside each
panel of five withheld 16 of 18 labels. There were **no windows** in which both
panels returned a label under this rule. Agreement on retained windows is undefined.

[Aggregates](results.json) · [Decision rules](committee.py) · [Tests](test_committee.py)

[Particle-count comparison](PARTICLE_COUNTS.md) · With the inputs fixed, raising the particle count from 4,000 to 16,000 reduced pairwise action disagreements from 183 to 130 of 405. Only two of nine dates gave the same action with every seed at the largest count.

[Guided sampler](GUIDED.md) · At 16,000 particles, conditioning the simulated update on the observation reduced disagreements from 130 to 62 across the same 405 pairs. Data requests rose from 58 to 76 of 90 runs.

## Same data, ten seeds

Keep the original CutSignal settings, thresholds, five sensitivity scenarios,
21-day histories and nine dates. Run seeds 20260820–20260829. Compare the first
five with the last five. The single-run comparison uses the first seed of each
panel, including the model default. Both panels see exactly the same inputs.
The [parent analysis](../plateau/results.json) already reported the first three
seeds. This diagnostic follows that finding and does not constitute an independent
replication.

| Recorded intake | Labels returned / 18 | Overrode a request for more data | Both panels returned labels / 9 | Differences among these pairs |
| --- | ---: | ---: | ---: | ---: |
| One run per panel | 18 | 0 | 9 | 5 of 9 |
| Simple majority | 17 | 8 | 8 | 3 of 8 |
| Guarded consensus | 2 | 0 | 0 | Undefined |

Simple majority returns a label with at least three votes. It can override an
individual run that requests more data. The guarded rule preserves a unanimous
request for data. If only some runs request data, it abstains. Otherwise it
requires the same action and agreement on which side of the original 0.75
posterior threshold the five results fall. The abstention label is a separate
research output. CutSignal's [existing decision code](../../src/cutsignal/analysis/cut.py)
is unchanged.

Of the 16 recorded-input abstentions, 15 involved a split over whether enough
evidence was available. One reflected a split between the remaining labels. The
same observation and intake coverage passed in all nine windows, leaving the
energy expenditure interval-width check as the source of the data-request splits.
When intake was shifted one day, the guarded rule abstained 15 times. With
intake removed, every run requested more data.

## Check every equal partition

Enumerate all 126 unordered ways of splitting ten seeds into two groups of five.
Each of the 252 possible five-seed panels appears once per window. Compare single
runs across their 45 unordered pairs. These **reuse the same nine windows**.
Counts summarize sensitivity to the grouping, with no extra participants or
independent sampling claims.

Under recorded intake, guarded consensus withheld 1,907 of 2,268 outputs.
Only two of 1,134 paired panel comparisons retained both labels, and both
disagreed. Majority voting overrode at least one request for more data in 983
outputs. None of the nine windows had one action shared by all ten runs.

## Rates and labels answer different questions

For the fixed panels, the mean absolute difference in the numerical trend rate
fell from **0.12965 to 0.03127 kg/week** when comparing panel medians instead of
single runs. In the same nine windows, the two single runs had mean absolute
errors of 0.64689 and 0.58669 kg/week against the following fortnight's observed
OLS slope. Panel medians scored 0.63912 and 0.66068. All nine windows contribute
to these errors, including those with abstentions. Less variation across seeds
did not reliably improve agreement with future measurements.

This check provides evidence for withholding unstable labels. It leaves action
validity, plateau calibration and generalization beyond this diary unresolved.

## Reproduce

Run after installing CutSignal with development dependencies. The replay checks
the same CC0 [public diary](https://www.kaggle.com/datasets/chrisbow/2018-calorie-exercise-and-weight-changes)
and the parent study's aggregate results before comparing panels. It releases no
personal rows. Only `--write` replaces the stored results.

```sh
python -B -m unittest transfer.consensus.test_committee
python -B -m transfer.consensus.committee --check
```
