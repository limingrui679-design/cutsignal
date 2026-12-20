# Should intervals widen after a gap?

For the 34 RENPHO returns after more than a week, the original interval included 22 readings and the new mixture included 29. **Seven additional readings cost about one kilogram of extra average width.** In PMData, a similar expansion for longer gaps brought no improvement in average coverage.

[Original calibration](INTERVALS.md) · [All strata](return_gap.json) · [Source replay](return_gap.py) · [Independent prefix tests](../tests/test_return_gap.py)

## Check both coverage and width

A smaller interval score rewards narrow intervals while penalizing missed readings. The table shows the original local radius and then the mixture. Scores are in kg. PMData gives each of 15 diaries equal weight. Every other row describes a single series.

| Series | Returns | Coverage | Width (kg) | Mean interval score |
|---|---:|---:|---:|---:|
| PMData | 980 | 89.88% → 89.77% | 1.77 → 1.85 | 2.405 → 2.416 |
| Lucent | 1,249 | 90.31% → 89.99% | 1.65 → 1.66 | 2.178 → 2.141 |
| RENPHO | 545 | 88.44% → 88.99% | 2.01 → 2.02 | 3.108 → 3.058 |
| Withings export | 25 | 84.00% → 84.00% | 1.53 → 1.64 | 2.247 → 2.349 |
| [Withings chart](PAIRED_SCALES.md) | 80 | 90.00% → 88.75% | 1.67 → 1.54 | 2.261 → 2.166 |

Over the 26 long gaps in Lucent, coverage rose from 76.92% to 84.62%, yet the score rose from 6.230 to 6.283 kg. On PMData, removing one diary at a time moves the change in overall score from −0.003 to +0.026 kg. There is no uniform case for replacing the local interval. Check returns after gaps separately. All five series or collections have appeared in earlier studies. The extra chart is a separate test of this interval rule and shares dates with the paired scale comparison.

## What the rule knows

The point prediction is fixed. Each specialist divides previous absolute errors by the gap in days raised to a power of 0, ¼ or ½, capping the gap at seven days. We calibrate a 90th percentile of normalized errors, then multiply by today's gap factor. The original rule is the zero power. The same donor weight (20 dates distributed equally across S1 diaries) and at most 60 available local errors apply to all three.

For each specialist, sum its interval scores over those past local observations. Give it weight proportional to the exponential of minus this sum divided by 1 kg. Average the three radii using these weights. The first forecast weights them equally. A report received today can influence only later forecasts. The gap is the elapsed time since the last available reading. This evaluates recorded returns, without assuming any unrecorded value or predicting when someone will return.

The replay checks all earlier source and gap baselines and reads a [separately hashed 83-day series](paired_scales.py). The input directory and optional PMData archive follow the [original reproduction instructions](INTERVALS.md). Only aggregates are stored.

```sh
python -m pytest -q tests/test_return_gap.py tests/test_interval_transfer.py
python -B -m transfer.return_gap /path/to/inputs --check
```
