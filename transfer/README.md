# Does the next reading get easier to predict?

[Two scales on the same morning](PAIRED_SCALES.md) · 401 early pairs and 233 later pairs · a separate single-device forecast and a first-switch sensitivity analysis.

**Follow-up:** [Two new scale exports with real gaps of up to 62 days](NATURAL.md) test whether restarting still helps when the comparison includes days the original model skipped.

6 calendar years · 1,175 forecasts · 4 sampling schedules

Across six years of one independent diary, the adaptive blend cuts mean absolute error from 0.401 to 0.381 kg. The gain appears in every year and narrows to 0.003 kg in 2025.

![How far off was each forecast?, Adaptive error (kg)](comparison.svg)

In a separate 12-person study, the average advantage shrinks to 0.001 kg on the seven-day schedule. Wider gaps change which observations qualify. The diary represents one person.

[Interactive comparison](https://limingrui679-design.github.io/cutsignal/transfer.html) · [Source diary](https://github.com/Lucent/health-data/tree/3b9a8955650090bee712ccabe0d0786ec134757f/weight) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. Use the earliest recorded value per day from the author’s consolidated series for six complete calendar years, 2020–25. Convert pounds to kilograms. Restart after gaps over seven days.
2. After three observations, forecast the next reading using the original filter and four alternatives. Update blend weights only after observing the target. Perturb future readings to verify identical prediction prefixes.
3. For Krone et al., thin the 12 original series at 1, 2, 3 and 7 days. Replay every offset separately and count each test date once per schedule. Average within person first. Omission ranges remove each participant once.

Install CutSignal in editable mode. Download [weight.csv](https://raw.githubusercontent.com/Lucent/health-data/3b9a8955650090bee712ccabe0d0786ec134757f/weight/weight.csv) and [S1](https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0232680.s001) as `krone-s1.csv`. The replay locks both SHA-256 digests. Days without readings have no scored outcome. Only aggregate errors are archived.

Run from the repository root.

```sh
python transfer/replay.py weight.csv krone-s1.csv --check
```

## Results by condition

### Calendar years

Errors in kilograms. The last observation is the persistence baseline.

| Comparison | Forecasts | Last (kg) | Adaptive (kg) |
|---|---:|---:|---:|
| 2020 | 69 | 0.3668 | 0.3436 |
| 2021 | 119 | 0.4483 | 0.4201 |
| 2022 | 234 | 0.5228 | 0.4916 |
| 2023 | 260 | 0.4353 | 0.4116 |
| 2024 | 243 | 0.3138 | 0.2966 |
| 2025 | 250 | 0.3248 | 0.3213 |

### All years

1175 actual target readings. Lower error is better.

| Comparison | MAE (kg) | Gain vs last (kg) |
|---|---:|---:|
| Persistence | 0.4014 | 0.0000 |
| Particle | 0.3796 | 0.0217 |
| Half mix | 0.3803 | 0.0210 |
| Past losses | 0.3796 | 0.0217 |
| Adaptive L1 | 0.3814 | 0.0200 |

### Gaps 2-7 days

202 actual target readings. Lower error is better.

| Comparison | MAE (kg) | Gain vs last (kg) |
|---|---:|---:|
| Persistence | 0.5513 | 0.0000 |
| Particle | 0.4953 | 0.0560 |
| Half mix | 0.5127 | 0.0385 |
| Past losses | 0.5077 | 0.0436 |
| Adaptive L1 | 0.5145 | 0.0367 |

### Next day

973 actual target readings. Lower error is better.

| Comparison | MAE (kg) | Gain vs last (kg) |
|---|---:|---:|
| Persistence | 0.3702 | 0.0000 |
| Particle | 0.3556 | 0.0146 |
| Half mix | 0.3528 | 0.0174 |
| Past losses | 0.3531 | 0.0172 |
| Adaptive L1 | 0.3538 | 0.0165 |

### Every 1 d · 12 people

659 eligible targets. Mean gap 1.05 days. The gain range drops one person at a time.

| Comparison | MAE (kg) | People improved | Gain range (kg) |
|---|---:|---:|---:|
| Persistence | 0.4114 | 0 | 0.0000 to 0.0000 |
| Particle | 0.4238 | 8 | -0.0234 to 0.0053 |
| Half mix | 0.4027 | 9 | 0.0031 to 0.0186 |
| Past losses | 0.3993 | 9 | 0.0045 to 0.0196 |
| Adaptive L1 | 0.3982 | 7 | 0.0073 to 0.0163 |

### Every 2 d · 12 people

617 eligible targets. Mean gap 2.04 days. The gain range drops one person at a time.

| Comparison | MAE (kg) | People improved | Gain range (kg) |
|---|---:|---:|---:|
| Persistence | 0.4952 | 0 | 0.0000 to 0.0000 |
| Particle | 0.5139 | 7 | -0.0293 to 0.0106 |
| Half mix | 0.4839 | 9 | 0.0001 to 0.0275 |
| Past losses | 0.4826 | 9 | 0.0083 to 0.0168 |
| Adaptive L1 | 0.4803 | 8 | 0.0113 to 0.0175 |

### Every 3 d · 12 people

578 eligible targets. Mean gap 3.02 days. The gain range drops one person at a time.

| Comparison | MAE (kg) | People improved | Gain range (kg) |
|---|---:|---:|---:|
| Persistence | 0.5889 | 0 | 0.0000 to 0.0000 |
| Particle | 0.5995 | 7 | -0.0335 to 0.0270 |
| Half mix | 0.5738 | 8 | -0.0027 to 0.0351 |
| Past losses | 0.5637 | 7 | 0.0118 to 0.0322 |
| Adaptive L1 | 0.5618 | 7 | 0.0132 to 0.0327 |

### Every 7 d · 12 people

440 eligible targets. Mean gap 7 days. The gain range drops one person at a time.

| Comparison | MAE (kg) | People improved | Gain range (kg) |
|---|---:|---:|---:|
| Persistence | 0.6410 | 0 | 0.0000 to 0.0000 |
| Particle | 0.7215 | 6 | -0.1034 to -0.0266 |
| Half mix | 0.6441 | 8 | -0.0214 to 0.0266 |
| Past losses | 0.6350 | 7 | -0.0053 to 0.0211 |
| Adaptive L1 | 0.6398 | 5 | -0.0099 to 0.0097 |
