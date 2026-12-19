# Evidence added since the August review

The [August assessment](DEEP_AUDIT_2026-08-24.md) recorded a local score of 87/100.
Its [frozen rubric](../data/registry/deep_audit.yml) ties one further point to the
secure-bootstrap commit reaching the public main branch and passing the required jobs.

| Commit | Published checks | What they establish |
| --- | --- | --- |
| [7d2a1e8](https://github.com/limingrui679-design/cutsignal/commit/7d2a1e8175b312e3ea437c90aa649c294bb6c7bb) | [CI](https://github.com/limingrui679-design/cutsignal/actions/runs/32671836327) · [Security](https://github.com/limingrui679-design/cutsignal/actions/runs/32671836298) | Both push workflows on main succeeded. The CI matrix ran the engineering gate on Python 3.11, 3.12 and 3.13. This satisfies the release condition for that historical revision. |
| [1de56ed](https://github.com/limingrui679-design/cutsignal/commit/1de56ed4915a7a96386b8528ad58559ea1a491a6) | [CI](https://github.com/limingrui679-design/cutsignal/actions/runs/50473866776) · [Evidence explorer](https://github.com/limingrui679-design/cutsignal/actions/runs/50473866804) | The December run reproduced the two Fitabase periods, S1, long diary, natural gaps, PMData and MIMIC-IV demo comparisons. The explorer published the aggregate results. |

The [new experiments](DATA_SOURCES.md#public-forecast-evidence) evaluate the next
observed weight. For example, the prior reading outperformed the adaptive forecast
across 584 eligible targets from 29 people in the [sparse series](../transfer/SPARSE.md).
They leave the calibration of plateau probabilities, controlled strength measurements
and regional food availability open. Independent reproduction by another reviewer
and evidence of real use also remain outstanding. The [engineering score](SCORING.md)
continues to measure the checks that run on a particular checkout.
