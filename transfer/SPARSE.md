# How well does a forecast travel across long gaps?

**The last reading is the strongest baseline here.** On 584 forecasts from 29 people, it beat the four-reading adaptive rule by 0.203 kg in person-weighted mean absolute error. The same ranking held after gaps longer than a month. These clinical records follow a different observation process from the [PMData diaries](PMDATA.md#how-frequently-did-people-actually-report). They cannot establish performance for a home scale used once a week.

| Comparison | People | Forecasts | Median gap (days) | Last | Median of three | Adaptive | 95% interval for last reading's advantage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| All eligible | 29 | 584 | 21 | 2.721 | 2.793 | 2.925 | 0.016 to 0.450 |
| Up to 7 days | 14 | 169 | 3 | 2.167 | 2.882 | 2.507 | −0.691 to 1.457 |
| Over 7 days | 29 | 415 | 34 | 2.818 | 2.863 | 2.996 | 0.010 to 0.414 |
| Over 30 days | 28 | 228 | 58 | 3.295 | 3.319 | 3.493 | 0.048 to 0.423 |
| First eligible forecast per person | 29 | 29 | 42 | 2.980 | 3.368 | 3.418 | −0.010 to 1.134 |
| Exclude dates with multiple entries | 29 | 563 | 22 | 2.778 | 2.851 | 2.885 | −0.010 to 0.237 |

All errors and intervals are in kg. The last two comparisons retain the ordering of the three policies, but their paired intervals include zero. The over-30-day row is part of the over-seven-day row.

## Who qualifies, and when?

1. **Start with recorded weights.** The open demo's outpatient measurement table has 941 weight entries on 805 distinct person-days for 69 people. Convert pounds to kg with a factor of 0.45359237. Use the median on the 29 person-days with multiple entries. For the final sensitivity row, exclude these days entirely and rebuild eligibility and predictions.
2. **Keep separate clocks.** PhysioNet consistently shifted the dates for each person. Subtract that person's first recorded date to recover elapsed days. We use no calendar comparisons across people. Input records give measurement dates without a reliable time of entry, so this is a retrospective assessment in chart-date order.
3. **Apply the screen before every forecast.** There must already be at least four earlier dates, an inclusive span of 90 or more days from the first through the most recent prior date, and at most two prior dates per week on average. The rate is seven times the prior date count divided by that span. The new gap cannot qualify its own target. We retain every observed date in the primary history, with no synthetic thinning. Across the 29 qualifying histories, the full series cover 716 person-days. The median per-person span was 1,225 days (range 267–3,207), with 0.109 dates per week at the median (range 0.027–0.526).
4. **Freeze predictions before revealing the weight.** The [existing sparse model](COMPETITION.md) uses the four prior values and their dates plus the target date. It propagates particle states across missing days and uses one absolute-loss update on the fourth reading. The other policies use the last value and the median of the previous three. All three face identical targets. The estimand is the next observed weight conditional on its chart date.
5. **Keep repeated observations together.** Average absolute errors within a person first, then across people. Bootstrap entire participant histories 5,000 times with replacement (seed 20261219). Percentile intervals in the table use adaptive error minus last-reading error. The [machine-readable report](sparse.json) records the opposite sign as the adaptive gain to match other CutSignal studies. Under the first model seed, 18 people had lower error with their last reading, seven with the adaptive rule and four tied. The last reading's overall advantages under three consecutive model seeds were 0.203, 0.199 and 0.151 kg.

## Reproduce and credit

After installing CutSignal and curl, run from the repository root.

```sh
python -m pytest tests/test_sparse.py -q
python transfer/sparse.py --check
```

The [replay](sparse.py) retrieves only the 17,339-byte public `hosp/omr.csv.gz` file and verifies its SHA-256 before decompression. It uses the de-identified key only to group records in memory. No individual histories, dates, keys or predictions are saved. Omitting `--check` regenerates the aggregate report. No clinical outcomes are evaluated.

This work uses [MIMIC-IV Clinical Database Demo v2.2](https://doi.org/10.13026/dp1f-ex47), Johnson, Bulgarelli, Pollard, Horng, Celi and Mark (2023), made available under the [Open Data Commons Open Database License v1.0](https://opendatacommons.org/licenses/odbl/1-0/). CutSignal selected and combined weight entries, converted units, rebased dates and calculated aggregate forecasts and errors. [Dataset article](https://doi.org/10.1038/s41597-022-01899-x) · [PhysioNet platform](https://doi.org/10.1038/s44360-026-00096-z) · [Archive, de-identification and license](https://physionet.org/content/mimic-iv-demo/2.2/).
