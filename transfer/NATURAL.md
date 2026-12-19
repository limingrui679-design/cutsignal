# Should the filter start over after a long break?

The original [sampling study](README.md) removed scheduled observations and restarted after gaps longer than seven days. That design leaves out the very first reading after a long absence. Here two additional public exports supply **45 actual returns after 8–62 days**, with no artificial thinning.

## Paired comparison

Mean absolute error in kilograms; smaller is better. The primary analysis uses the first recorded weight on each observed date. “Active” counts dates when the restarted model has enough history to replace persistence.

| Scale | Gap (days) | Targets | Active | Last reading | Restart + fallback | Continuous |
|---|---|---:|---:|---:|---:|---:|
| RENPHO | All | 545 | 472 | **0.50257** | 0.50763 | 0.51150 |
| | 1 | 367 | 348 | 0.43706 | 0.43983 | 0.44242 |
| | 2–7 | 144 | 124 | 0.54792 | 0.56000 | 0.56576 |
| | 8+ | 34 | 0 | 1.01765 | 1.01765 | 1.02725 |
| Withings | All | 25 | 10 | 0.46568 | 0.48101 | **0.45597** |
| | 1 | 2 | 1 | 0.33600 | 0.37604 | 0.41306 |
| | 2–7 | 12 | 9 | 0.45808 | 0.48336 | 0.43319 |
| | 8+ | 11 | 0 | 0.49755 | 0.49755 | 0.48863 |

**Coverage changes the decision.** On the sparse Withings series the restart strategy falls back on 15 of 25 dates. Continuing across gaps wins on average, but beats persistence on only 10 dates. On RENPHO, persistence wins on average. Each series comes from one individual, so differences in device, person and recording habits cannot be separated. Repeated observations are not independent participants.

**Sensitivity to time of day.** Taking the last reading per date preserves the overall ranking in each diary (RENPHO: 0.50028 / 0.50144 / 0.50646; Withings: 0.53444 / 0.56419 / 0.52908). On RENPHO returns after more than a week the ordering flips: the continuous model now scores 1.07988 versus 1.09853 for persistence. This subset does not support a fixed reset rule.

## Method and audit trail

1. Sort the supplied timestamps, collapse same-day repeats and keep recorded days only. After the first three observed dates, score every subsequent observation. The target is conditional on the return date; the model does not forecast attendance.
2. Compare the last reading with two versions of the same adaptive absolute-loss blend. The first restarts after gaps exceeding seven days and uses persistence until three readings are available in the new segment. The second retains model state and advances calendar time across missing days. Neither invents outcomes for unobserved dates.
3. Hold particle settings, initial blend and learning rule fixed. Update weights only after the target is revealed. Tests perturb current and future weights and verify identical prior predictions. First and last daily readings are paired sensitivity analyses, not extra observations.

## Public inputs

- [S. K. Larroque, non24-body-weight, Figshare v7](https://doi.org/10.6084/m9.figshare.14650542.v7). English FeelFit export, 2018–22: 710 records, 548 days across 1,320 calendar days. Median gap 1 day, maximum 62.
- [Hernandez et al., Fitbit and Withings Data Collected from Living Labs, Zenodo](https://doi.org/10.5281/zenodo.10777370). VITALISE 2023 weight export: 69 records, 28 days across 173 calendar days. Median gap 5 days, maximum 18.

The sources are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only aggregate errors and file digests are committed. Download the original files outside the repository. From the root, after installing CutSignal:

```sh
curl -fsSL 'https://ndownloader.figshare.com/files/34438829' -o ../scale.csv
curl -fsSL 'https://zenodo.org/api/records/10777370/files/weight-2023-04-21-2023-10-20-37e23d5a-1901-4ce3-bcac-f4ea36bc0b1d.json/content' -o ../vitalise.json
python transfer/natural.py ../scale.csv ../vitalise.json --check
python -m pytest tests/test_natural_gaps.py
```

[Replay code](natural.py) · [Machine-readable results](natural.json) · [Boundary tests](../tests/test_natural_gaps.py)
