# Should a change of scale trigger a correction?

**Keep the offset specific to the person and the two devices.** One author reported 634 mornings with a Withings and a Garmin Index used back to back. Adding 0.17 kg to the Garmin reading, using only the earlier period, moved later mean disagreement from −0.18 to approximately −0.01 kg. The spread stayed the same. This tests agreement between devices. Neither serves as a gold standard.

## Same person, different periods

[Patrick Lehmann's published comparison](https://www.obseed.me/en/blog/2026-10-two-scales-body-fat) reports Garmin minus Withings in kilograms. The chart separates observations at a **body-fat** setting change on 20 February 2026. We use that date as a temporal split for weight, without attributing a weight change to the setting. This is a retrospective analysis of public summaries.

| Period | Paired mornings | Mean difference | SD | Reported agreement limits |
|---|---:|---:|---:|---:|
| Earlier | 401 | −0.17 | 0.23 | −0.63 to 0.28 |
| Later, through 19 October 2026 | 233 | −0.18 | 0.24 | −0.65 to 0.30 |
| Later, adding the earlier offset | Same 233 | ≈−0.01 | 0.24 | −0.48 to 0.47 |

Let d denote the signed difference and c = 0.17 kg. The drop in mean squared disagreement is the mean of d² − (d+c)², or −2c × mean(d) − c². This gives **0.0323 kg²**, with a range of 0.0306–0.0340 if the later mean was rounded to the nearest hundredth. The choice of SD denominator cancels from this calculation. The offset is fixed at the printed value.

The change in **mean absolute disagreement** cannot be recovered this way. As a mathematical check, two artificial sets of 233 differences share the printed later mean, SD and both limits after rounding. Using sample SD 0.2432 and mean −0.178, put 85 or 160 entries below the mean and solve for the two support points. Adding the same offset worsens MAE by 0.046 kg in one construction and improves it by 0.063 kg in the other. Neither set represents measured data.

## Can the existing forecast predict the next reading?

The author's [single-scale chart](https://www.obseed.me/en/blog/2026-10-scale-daily-noise) separately supplies 83 observed Withings daily readings in an 84-day stretch of the later period. Ignore the smoothed series, leave the missing date empty and use the [existing forecasting rules](../validation/replay.py) without retuning. After three warm-up readings, 79 forecasts span one day and one spans two. Changing a target in three truncated histories leaves its prior prediction unchanged.

| Comparison on the same 80 targets | MAE |
|---|---:|
| Last reading | 0.44138 kg |
| Adaptive blend | 0.40352 kg |

The gain was 0.00952, 0.07526, 0.03860 and 0.02805 kg over successive groups of 20 targets. These blocks describe one short series and overlap the paired study period. They cannot be counted as new participants.

## What if the next reading came from another scale?

Treat each forecast as a possible first switch, keeping its original history. The public charts do not provide the matching daily Garmin weights. We therefore **stress-test** target offsets using the reported later limits as scenario endpoints. Agreement limits are not hard bounds. Positive numbers favour the adaptive forecast.

| Scenario | Tested offsets, kg | One common offset, MAE gain in kg | Offset can vary daily, MAE gain in kg |
|---|---:|---:|---:|
| Uncorrected | −0.65 to +0.30 | −0.00526 to +0.05699 | −0.05060 to +0.10233 |
| Add 0.17 kg | −0.48 to +0.47 | +0.00579 to +0.06292 | −0.04421 to +0.11292 |

For a common offset x, each gain is |last − observed − x| − |adaptive − observed − x|. Its mean is piecewise linear, so checking all breakpoints and both endpoints gives exact extrema up to floating-point precision. The uncorrected decision changes near −0.527 kg. When each day's offset can vary independently, each term is monotone and its extrema occur at the endpoints. This wider scenario ignores joint moments. It shows why correcting an average gap alone cannot guarantee better predictions on another device.

## Replay

Run from the repository root after installation. The first command reads only the public chart payloads into memory and checks their canonical SHA-256 digests. The second runs offline. The program stores no daily measurements or participant identities.

```sh
python -m transfer.paired_scales --check
python -m pytest -q tests/test_paired_scales.py
```

[Aggregate outputs](paired_scales.json) · [Source](paired_scales.py) · [Other independent scale diaries](NATURAL.md)
