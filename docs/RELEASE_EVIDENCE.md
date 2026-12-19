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
The [later CI run](https://github.com/limingrui679-design/cutsignal/actions/runs/50492585214)
on `3e77efd` also checks [two controlled strength studies](../transfer/strength/README.md)
and [observed prices in ten Canadian provinces](../transfer/basket/README.md).
On 24 lifters the set-based bench estimate missed by 2.47 kg on average,
compared with 2.29 kg for carrying forward the first direct measurement.
The [new frontier study](../transfer/basket/FRONTIER.md) evaluates hypothetical
exclusions against later prices. Store-level stock and calibration against
independently observed plateau labels remain open. Independent reproduction by another reviewer
and evidence of real use also remain outstanding. The [engineering score](SCORING.md)
continues to measure the checks that run on a particular checkout.
