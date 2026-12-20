# CutSignal

Can a trend model predict the next weigh-in more accurately than the last reading? CutSignal compares four forecasting rules using only readings available before each prediction.

[**Explore the Fitabase replay**](https://limingrui679-design.github.io/cutsignal/) · [Methods](docs/METHODS.md) · [Project guide](PROJECT_GUIDE.md)

![How the forecast comparison changes under equal observation and equal participant weights](showcase/weighting.png)

Across 50 eligible predictions from three people, the online mixture improved mean absolute error by 0.018 kg per prediction. Giving each person equal weight reversed the result to a 0.023 kg loss. The explorer lets you omit one person at a time and inspect the range of paired differences. [Source and eligibility rules](docs/DATA_SOURCES.md)

**[Test a second dataset ↗](https://limingrui679-design.github.io/cutsignal/stress.html)** · 12 people · 695 readings · 63 days

On an independent dataset, an adaptive blend lowered person-weighted absolute error from 0.411 to 0.398 kg over 659 predictions. Seven of the twelve people saw smaller errors. [Methods and results](validation/README.md)

**[Compare six years ↗](https://limingrui679-design.github.io/cutsignal/transfer.html)** · 6 calendar years · 1,175 forecasts · 4 sampling schedules

Across six years of one independent diary, the adaptive blend cuts mean absolute error from 0.401 to 0.381 kg. The gain appears in every year and narrows to 0.003 kg in 2025. [Methods and results](transfer/README.md)

## How much do earlier sets tell us about the next strength test?

In [two controlled studies](transfer/strength/README.md) we withheld later exercise sessions and compared estimates with directly measured one-repetition maxima. For 24 lifters, the first measured bench press alone predicted the next test with 2.29 kg mean absolute error, against 2.47 kg for the set-based estimate. In the longer study, 26 of 26 people qualified for a bench trend but only 18 qualified for leg press. [Results and comparisons](https://limingrui679-design.github.io/cutsignal/transfer.html#strength)

## Does the cheapest basket stay affordable?

[Compare ten Canadian provinces](https://limingrui679-design.github.io/cutsignal/basket.html) · [Exact search and source files](transfer/basket/README.md)

Across 220 later province-months, the basic selection matched the cheapest feasible basket in every case. Only **134** fit a budget set 10% above the earlier mean. The explorer lets you change the province, budget and selection rule, then remove one category to see when the newer nutrient file overturns a decision.

[Explore the cost–resilience trade-off](https://limingrui679-design.github.io/cutsignal/frontier.html) · [Exact frontier and cross-checks](transfer/basket/FRONTIER.md)

A weighted score missed **1,408 of 2,119 efficient choices** across 120 hypothetical exclusions. At a 2% spending allowance the full search increased resilience in ten cases. With 10% in reserve for later prices, those changes lost seven joint passes. The explorer shows which substitutions account for the difference.

## Can a recent trend predict the following fortnight?

Holding weight constant had lower person-weighted error than extrapolating the estimated trend in all three [recorded-data comparisons](transfer/plateau/README.md). With intake missing, all 94 eligible histories triggered a request for more data. On nine windows with intake, two five-seed panels had no jointly retained action under a [unanimity rule](transfer/consensus/README.md). The model's latent plateau probability remains uncalibrated on these diaries.

[Compare the original and guided samplers](https://limingrui679-design.github.io/cutsignal/sampling.html) on the same inputs. At 4,000 particles, decision disagreements fell from **183 to 92 of 405 pairs**, while requests for more data rose from 37 to 62 of 90 runs. The flat trend still led on all three datasets. [Derivation and numerical checks](transfer/consensus/GUIDED.md)

## When the same person uses two scales

[634 paired mornings](transfer/PAIRED_SCALES.md) show how an offset learned on the first 401 mornings moved the mean difference from −0.18 to about −0.01 kg on the next 233. The spread stayed the same. On 80 separate forecast targets from one of those scales, the adaptive model reduced MAE from 0.441 to 0.404 kg. [Inspect the switch scenarios](https://limingrui679-design.github.io/cutsignal/transfer.html#paired-scales)

[Does a correction survive the next visit?](transfer/VISIT_OFFSETS.md) Across three Fit Blue visits, the signed same-day median changed direction. Carrying the enrolment correction into month 4 raised mean absolute disagreement by at least 0.68 kg. The new comparison uses published quartiles to bound the effect under four matching rules.

## What happens after a real break in weighing?

Two more public scale diaries add **570 forecast dates**, including **45 returns after more than a week**. Continuing the adaptive model across gaps beat the last reading on the sparse Withings series (0.456 vs 0.466 kg MAE), but not on the longer RENPHO series (0.512 vs 0.503 kg). Choosing the last rather than the first daily reading preserved this split. [Compare the three policies](transfer/NATURAL.md)

[Should the interval widen after a gap?](transfer/RETURN_GAP.md) Across 34 RENPHO returns after more than a week, coverage increased from 22 to 29 readings at the cost of about 1 kg in extra width. Results across five sources show when wider intervals hurt the score.

[Do 90% intervals travel across diaries?](transfer/INTERVALS.md) Updating the radius with a person's earlier errors raised average coverage from 82.69% to 89.88% on 15 PMData diaries. On the 25-date Withings test the same rule missed four dates, up from two.

## Can another person's diary tell us when to use a trend?

[15 PMData diaries](https://limingrui679-design.github.io/cutsignal/transfer.html#diaries) contribute 537 held-out reports. For each person, a rule learned from other people's earlier reports chose between the adaptive forecast and the last available weight. Its mean absolute error was 0.30402 kg versus 0.30461 kg for the last reading. The paired interval includes zero. [How we accounted for late submissions](transfer/PMDATA.md) · [Thambawita et al., PMData](https://doi.org/10.1145/3339825.3394926) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Do sparse records change the ranking?

No original PMData diary averaged two or fewer reports a week over at least 90 days. In a separate [MIMIC-IV demo comparison](https://limingrui679-design.github.io/cutsignal/transfer.html#sparse), 29 people contributed 584 forecasts after qualifying on prior dates alone. With a median gap of 21 days, the last reading beat the four-reading adaptive rule, 2.721 versus 2.925 kg mean absolute error. [Eligibility and sensitivity checks](transfer/SPARSE.md) · [Johnson et al., MIMIC-IV Clinical Database Demo v2.2](https://doi.org/10.13026/dp1f-ex47) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

## How far does the model travel?

On **1,631 adult competition profiles**, the typical gap to the next weigh-in was 364 days. The last reading had lower error than the adaptive model (2.097 vs 2.116 kg), but the paired bootstrap interval includes zero. This tests a very different setting from home scales. [Inspect the long-gap experiment](transfer/COMPETITION.md)

## Do the results repeat in the earlier release?

The March–April Fitabase release contributes another **17** eligible predictions from **two** people. Giving each person equal weight, the online mix reduced next-weigh-in error by **0.0204 kg** in that period and raised it by **0.0232 kg** in April–May. Six contributors appear in both source files. The comparison tests calendar sensitivity within the same study, and the explorer shows the number of eligible people under each result. [Compare collection periods](https://limingrui679-design.github.io/cutsignal/#follow-up) · [Data and replay instructions](docs/DATA_SOURCES.md#replication-across-both-fitabase-releases)

## Reproduce

Extract the April–May `weightLogInfo_merged.csv` from [Fitabase on Zenodo](https://zenodo.org/records/53894).

```bash
git clone https://github.com/limingrui679-design/cutsignal.git
cd cutsignal
python -m pip install -e .
python scripts/weight_sensitivity.py /path/to/weightLogInfo_merged.csv
```

The local application also compares training trends and builds weekly food plans under budget and nutrient constraints. [Food-planning cases](docs/CASEBOOK.md) · [Run the demo](PROJECT_GUIDE.md#run-the-fixed-synthetic-demo) · [Privacy and share-safe reports](docs/PRIVACY.md) · [CI](https://github.com/limingrui679-design/cutsignal/actions/workflows/ci.yml) · [Security checks](https://github.com/limingrui679-design/cutsignal/actions/workflows/security.yml)
