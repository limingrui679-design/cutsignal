# A fifth weigh-in, a year later

How much does it help to remember earlier observations when readings are months apart? Competition weigh-ins offer a separate test of sparse forecasting. The international meet schedule, selection of returning competitors and weight classes make this a different target from [home scale readings](NATURAL.md).

| Gap to fifth eligible meet | Profiles | Last | Median of last three | Adaptive | Paired gain (95% bootstrap) |
|---|---:|---:|---:|---:|---:|
| 8–180 days | 246 | 1.182 | 1.768 | 1.185 | −0.004 [−0.042, +0.025] |
| Over 180 days | 1,385 | 2.260 | 2.829 | 2.281 | −0.022 [−0.074, +0.026] |
| All | 1,631 | 2.097 | 2.669 | 2.116 | −0.019 [−0.066, +0.020] |

Errors are mean absolute errors in kg. Gain is last minus adaptive before rounding. The model wins 383 times and loses 336, yet the losses carry more weight in the mean. There are 912 ties: after the first update the adaptive rule can itself select persistence. With no target within seven days, restarting would always fall back to persistence.

## Selection and uncertainty

From 41,152 rows in the [TidyTuesday IPF snapshot of OpenPowerlifting](https://github.com/rfordatascience/tidytuesday/tree/main/data/2019/2019-10-08), retain recorded ages ≥18 and observed weights inside the model domain (20, 400) kg. Use exact recorded name and sex to group in memory, then the first five distinct eligible dates. Reject ambiguous repeats on those dates and profiles whose calendar year minus recorded age spans over one year. These proxies may split or merge identities. Only aggregates are exported.

Predict the fifth weigh-in conditional on its date, without giving the model its weight or weight class. Each profile contributes exactly one paired difference. Gaps range from 8 to 9,923 days (median 364). Resample profiles with replacement 4,000 times; the 2.5th and 97.5th percentiles describe uncertainty under independent profiles, without accounting for shared meet conditions. Two alternate particle seeds give overall gains of −0.025 and −0.049 kg. No consistent advantage over persistence is established.

## Fast propagation across gaps

With no intake observations, trend follows a Gaussian random walk and fluid follows an independent AR(1). Over d days, the trend innovation variance is d times the daily variance; fluid retains ρᵈ of its state and accumulates innovation variance multiplied by (1 − ρ²ᵈ)/(1 − ρ²). The implementation draws these transitions directly. It retains the daily filter's observation likelihood and systematic resampling. The transition law matches daily stepping; finite particle draws differ. The fourth reading updates the initial half blend by one normalized absolute-loss gradient before predicting the fifth.

## Reproduce

Credit: OpenPowerlifting, IPF subset via R for Data Science / TidyTuesday, October 2019. Download outside the repository. Run from the root after installing CutSignal (reference: NumPy 2.1.3, SciPy 1.15.3).

```sh
curl -fsSL 'https://raw.githubusercontent.com/rfordatascience/tidytuesday/1c95f5460b12a76d775c1f37e9aaaed87c9f7d62/data/2019/2019-10-08/ipf_lifts.csv' -o ../ipf_lifts.csv
python transfer/competition.py ../ipf_lifts.csv --check
python -m pytest tests/test_competition.py
```

[Aggregate data and SHA-256](competition.json) · [Replay](competition.py) · [Transition and input tests](../tests/test_competition.py)
