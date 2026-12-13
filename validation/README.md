# Does a smoother forecast travel?

12 people · 695 readings · 63 days

On an independent dataset, an adaptive blend lowered person-weighted absolute error from 0.411 to 0.398 kg over 659 predictions. Seven of the twelve people saw smaller errors.

![Error per person, Mean absolute error (kg) · lower is better](comparison.svg)

The gain over the previous loss-weighted blend is about one gram. On the 20 observations after gaps, the last reading beats the adaptive blend.

[Interactive comparison](https://limingrui679-design.github.io/cutsignal/stress.html) · [Krone et al. · S1 data](https://doi.org/10.1371/journal.pone.0232680.s001) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. Apply the existing particle filter to a separate published study. Use only subject, day and observed weight. Drop 61 missing outcomes, restart after gaps over seven days and require three past readings. The date origin simply converts study days to elapsed time.
2. Compare the last reading, prior particle median, a 50/50 blend and the existing cumulative-loss mix. The adaptive rule starts halfway between the two predictions. After each observation, subtract the absolute-error subgradient divided by its running root sum of squares and clip the weight to [0, 1].
3. Average absolute errors within people first, then across people. Check pooled readings, deletion of each person, gaps and 21-day slices. An altered future reading must preserve its own prior estimate and every earlier forecast. Only aggregate diagnostics leave the replay.

Install CutSignal in editable mode first. The study uses the published S1 CSV and checks its SHA-256. The original Fitabase comparison is [here](../docs/DATA_SOURCES.md).

Run from the repository root.

```sh
curl -fLsS 'https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0232680.s001' -o /tmp/krone-s1.csv
python validation/replay.py --check /tmp/krone-s1.csv
```

## Results by condition

### All days

12 people contributed 659 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 0.4114 | 0.4018 | +0.0000 to +0.0000 |
| Particle | 0.4238 | 0.4179 | -0.0234 to +0.0053 |
| Half mix | 0.4027 | 0.3946 | +0.0031 to +0.0186 |
| Past losses | 0.3993 | 0.3921 | +0.0045 to +0.0196 |
| Adaptive L1 | 0.3982 | 0.3906 | +0.0073 to +0.0163 |

### Next day

12 people contributed 639 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 0.3909 | 0.3897 | +0.0000 to +0.0000 |
| Particle | 0.4020 | 0.4080 | -0.0221 to +0.0061 |
| Half mix | 0.3824 | 0.3835 | +0.0029 to +0.0181 |
| Past losses | 0.3789 | 0.3808 | +0.0044 to +0.0201 |
| Adaptive L1 | 0.3795 | 0.3794 | +0.0053 to +0.0144 |

### After gaps

6 people contributed 20 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 1.0818 | 0.7890 | +0.0000 to +0.0000 |
| Particle | 1.0966 | 0.7361 | -0.1951 to +0.1218 |
| Half mix | 1.0785 | 0.7500 | -0.0847 to +0.0738 |
| Past losses | 1.0929 | 0.7514 | -0.0706 to +0.0896 |
| Adaptive L1 | 1.0989 | 0.7510 | -0.0355 to +0.0311 |

### Days 0-20

12 people contributed 193 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 0.4213 | 0.4355 | +0.0000 to +0.0000 |
| Particle | 0.3830 | 0.3953 | +0.0297 to +0.0458 |
| Half mix | 0.3921 | 0.4048 | +0.0195 to +0.0334 |
| Past losses | 0.4004 | 0.4134 | +0.0178 to +0.0243 |
| Adaptive L1 | 0.3974 | 0.4104 | +0.0165 to +0.0279 |

### Days 21-41

12 people contributed 238 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 0.4522 | 0.4258 | +0.0000 to +0.0000 |
| Particle | 0.5117 | 0.4973 | -0.0808 to -0.0144 |
| Half mix | 0.4590 | 0.4373 | -0.0185 to +0.0043 |
| Past losses | 0.4531 | 0.4324 | -0.0145 to +0.0191 |
| Adaptive L1 | 0.4479 | 0.4266 | -0.0100 to +0.0181 |

### Days 42-62

12 people contributed 228 predictions. Positive drop-one gains mean lower error than the last reading after excluding a participant.

| Comparison | Per person | Pooled | Drop-one gain |
|---|---:|---:|---:|
| Last reading | 0.3490 | 0.3483 | +0.0000 to +0.0000 |
| Particle | 0.3613 | 0.3542 | -0.0213 to +0.0172 |
| Half mix | 0.3444 | 0.3414 | +0.0011 to +0.0197 |
| Past losses | 0.3327 | 0.3318 | +0.0100 to +0.0187 |
| Adaptive L1 | 0.3371 | 0.3364 | +0.0098 to +0.0136 |
