# CutSignal

Can a trend model predict the next weigh-in more accurately than the last reading? CutSignal compares four forecasting rules using only readings available before each prediction.

[**Explore the Fitabase replay**](https://limingrui679-design.github.io/cutsignal/) · [Methods](docs/METHODS.md) · [Project guide](PROJECT_GUIDE.md)

![How the forecast comparison changes under equal observation and equal participant weights](showcase/weighting.png)

Across 50 eligible predictions from three people, the online mixture improved mean absolute error by 0.018 kg per prediction. Giving each person equal weight reversed the result to a 0.023 kg loss. The explorer lets you omit one person at a time and inspect the range of paired differences. [Source and eligibility rules](docs/DATA_SOURCES.md)

## Reproduce

Extract the April–May `weightLogInfo_merged.csv` from [Fitabase on Zenodo](https://zenodo.org/records/53894).

```bash
git clone https://github.com/limingrui679-design/cutsignal.git
cd cutsignal
python -m pip install -e .
python scripts/weight_sensitivity.py /path/to/weightLogInfo_merged.csv
```

The local application also compares training trends and builds weekly food plans under budget and nutrient constraints. [Food-planning cases](docs/CASEBOOK.md) · [Run the demo](PROJECT_GUIDE.md#run-the-fixed-synthetic-demo) · [Privacy and share-safe reports](docs/PRIVACY.md) · [CI](https://github.com/limingrui679-design/cutsignal/actions/workflows/ci.yml) · [Security checks](https://github.com/limingrui679-design/cutsignal/actions/workflows/security.yml)
