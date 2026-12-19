# Can other people's diaries tell us when to use a trend?

**The simple baseline is hard to beat.** Across 537 held-out reports from 15 people, a policy learned from other participants used the adaptive forecast 39 times. Its average advantage over the last available weight was just 0.00059 kg. The paired interval spans both a loss and a gain. The choice of whose errors receive more weight mattered more than this apparent improvement.

| January–February policy | Mean error per person (kg) | Mean error per report (kg) | Person-weighted gain, 95% interval (kg) |
| --- | ---: | ---: | ---: |
| Last available reading | 0.30461 | 0.29348 | Reference |
| Continuous adaptive blend | 0.30637 | 0.29302 | −0.01057 to 0.00757 |
| Restart after a week | 0.30242 | 0.29106 | −0.00744 to 0.01264 |
| Choice learned from other diaries | 0.30402 | 0.29262 | −0.00506 to 0.00573 |

**Where gaps matter.** Among 248 next-day targets from 12 people, restarting after gaps longer than a week had the lowest person-weighted error (0.22147 kg). On 289 later targets from 15 people, the last reading scored 0.31989 kg and restarting scored 0.32392 kg. Only 12 targets followed a gap longer than seven days, so results for the larger group cannot establish the best policy for long breaks.

**When only same-day submissions count**, 298 test reports from 12 people remain. The last reading scores 0.42647 kg and the continuous blend 0.45931 kg. The donor policy always selects the last reading. This stricter comparison changes both the set of people and the sequence of available dates.

## How frequently did people actually report?

We count distinct dates with a weight, including late reports for the first row. Each diary's rate is seven times its date count divided by the number of days from first through last, inclusive. The table gives the minimum, median and maximum across nonempty diaries.

| Dates counted | Diaries | Dates | Span in days | Reports per week | ≥90 days | ≥90 days and ≤2/week |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| All reported weights | 15 | 1,162 | 78 / 107 / 120 | 3.18 / 5.17 / 6.48 | 14 | 0 |
| Submitted by following day | 15 | 1,034 | 78 / 106 / 117 | 2.28 / 4.48 / 6.47 | 14 | 0 |
| Submitted same day | 13 | 586 | 48 / 103 / 114 | 0.25 / 3.23 / 6.06 | 9 | 2 |

The two sparse cases in the final row appear only after removing late submissions. A [separate clinical record comparison](SPARSE.md) checks naturally infrequent observations without thinning diaries.

## Two clocks and two holdouts

The self-reported weights in [Simula PMData](https://datasets.simula.no/pmdata/) have both a **reported date** and a **submission timestamp**. Yesterday's reading might arrive this afternoon. A forecast made at the start of today cannot use it.

1. **Establish dates.** The 15 daily-report files contain 1,569 forms. Drop 274 blank weights and 203 reports dated in the future or submitted more than a calendar day late. Keep the first timely submission per reported day, removing 58 duplicates. This yields 1,034 person-days from 2 November 2019 through 29 February 2020. The stricter repeat requires submission on the reported date.
2. **Rebuild as of midnight.** For each target date, require three earlier weights submitted before that date began. Whenever yesterday's value arrived too late, rebuild the history without it and measure the gap from the latest available date. A backfilled value can enter later histories. Use the recorded calendar dates without inferring time zones. The target is the reported scale reading on an observed date. This conditional comparison does not forecast whether someone will report.
3. **Hold out time.** Only donor errors whose target and submission both predate 1 January 2020 inform the selection rule. The test covers January and February. Each person's own forecasts keep learning as earlier reports arrive. The particle filter predicts before updating on that date's weight. The adaptive blend updates from earlier absolute errors. A second version restarts after a gap longer than seven days, using the last reading while it rebuilds its three-reading history.
4. **Hold out people.** For each target person, remove their entire diary from the donor pool. Within each gap class (one day or longer), average the gain from the continuous adaptive blend within each other diary, then across donors. Use that blend when three or more distinct donors have data and mean gain is positive. Otherwise use the last available reading. Freeze these two choices for that person before scoring the test period. Other people's body weights never initialize the person's filter.
5. **Pair predictions.** For each policy, average absolute errors in kilograms within each person and then across people. Positive gain means lower error than the last reading. Resample 15 whole diaries with replacement 5,000 times, refitting the selection rule and excluding every copy of the target from its donors. Report the 2.5th and 97.5th percentiles of paired gains, omitting draws without a scoreable target. The intervals describe this small cohort. Each gap-specific result uses the people who contributed to that gap.

The 1,034 retained dates comprise 47 warm-up dates, 7 pre-cutoff outcomes submitted too late to train the donor rule, 443 donor-training targets and 537 held-out targets. On 267 dates across training and test, the forecast had to be rebuilt because an earlier measurement had not yet been submitted. Differences across reporting schedules are descriptive. This is a retrospective validation with a fixed calendar split.

## Reproduce

Install CutSignal and curl, then run from the repository root.

```sh
python -m pytest tests/test_pmdata.py -q
python transfer/pmdata.py --check
```

The first command works offline. The second checks a [versioned mirror](https://huggingface.co/datasets/aai530-group6/pmdata/tree/2c97bcd6713edd075e1d88fa8401ca0b881c9464) against the primary source digest, then reruns the [aggregate comparison](pmdata.json). For an existing [official ZIP](https://datasets.simula.no/downloads/pmdata.zip), add `--archive /path/to/pmdata.zip`. Omit `--check` to regenerate the summary. The 15 reporting files from the two sources matched byte for byte in directory order, 107,757 bytes with concatenated SHA-256 `9ea7d79a6134333ced2de684ff7c25245222eb0e68e0d314faf740ead2132d6f`.

The replay requests only file metadata and daily forms, keeps source contents in memory and selects the date, submission time and reported weight. It never exports diary keys, individual dates, personal histories or predictions. Self-reported weights can be rounded. The comparison measures forecast error for those reports, with no independent measure of body composition.

**Attribution.** Thambawita et al., [PMData: A Sports Logging Dataset](https://doi.org/10.1145/3339825.3394926), MMSys 2020. [Simula dataset and terms](https://datasets.simula.no/pmdata/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CutSignal selected timely reports, deduplicated dates, reconstructed available histories, fitted the donor rule and calculated aggregate errors and intervals.
