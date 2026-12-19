# Can a different sampler improve the same model?

[Interactive comparison](https://limingrui679-design.github.io/cutsignal/sampling.html) · [Results](guided.json) · [Paired replay](guided.py) · [Quadrature tests](../../tests/test_guided.py)

The original sampler predicts first, then assigns weight according to how well each draw explains the scale reading. The alternative uses that reading to draw plausible updates and corrects their weights. This changes sampling efficiency while keeping the latent process, likelihood, decision thresholds and sensitivity checks fixed. The default remains the original filter.

## Same nine dates with intake, ten seeds per date

| Particles | Sampler | Action splits / 405 | Unanimous dates / 9 | Data requests / 90 | Within-date rate SD¹ | Start ancestors¹ |
|---:|---|---:|---:|---:|---:|---:|
| 4,000 | Original | 183 | 0 | 37 | 0.1321 | 30.8 |
| 4,000 | Guided | 92 | 3 | 62 | 0.0605 | 224.3 |
| 16,000 | Original | 130 | 2 | 58 | 0.0823 | 132.0 |
| 16,000 | Guided | 62 | 6 | 76 | 0.0435 | 898.9 |

¹ Average sample standard deviation across seeds in kg/week and average distinct ancestors at the beginning of the rate window. Under guidance, fewer pairs disagreed at seven dates at 4,000 particles and five dates at 16,000. Two dates got worse at the larger budget. There are only nine overlapping decision histories from one person. The 45 pairs on each date share runs. More requests for information also increase agreement. The study does not assign a correct action to a given date.

## Do the forecasts improve?

Freeze the [same 21-day histories](../plateau/README.md) before computing outcomes. Compare four forecasts of the slope over the *next* 14 days, with both filters using the original 4,000 particles and seed. Each person's mean absolute error carries the same weight within a source. Lower is better, in kg/week.

| Source | People scored | Scored / issued | Flat | Fitted line | Original | Guided | Gain vs original, paired 95% interval |
|---|---:|---:|---:|---:|---:|---:|---|
| PMData | 11 | 27 / 58 | 0.3184 | 0.5500 | 0.3588 | 0.3552 | +0.0036 [−0.0031, +0.0108] |
| Krone S1 | 11 | 32 / 36 | 0.4624 | 0.5863 | 0.4695 | 0.4709 | −0.0014 [−0.0071, +0.0050] |
| Intake diary | 1 | 9 / 9 | 0.5147 | 0.5835 | 0.6469 | 0.5988 | +0.0481, one person |

All eligible histories produce numerical rates, including those where the decision asked for more data. Follow-up requires nine timely readings with at least four per week. The interval resamples complete people 10,000 times. Both multi-person intervals cross zero. Replacing the future least-squares slope by a Theil–Sen slope preserves the flat line's lead in every dataset. Follow-up readings cannot establish a hidden plateau or whether a suggested action helps.

The separate 12-case simulation has known trend rates. The original and guided mean absolute errors were 0.0543 and 0.0458 kg/week. Their plateau Brier scores were 0.0404 and 0.0306. Both intervals included the truth in 11 cases. One simulation per scenario and a fixed seed schedule describe this grid only.

## Importance correction

Let the innovation variances of trend and fluid be $v_t$ and $v_f$, the squared measurement scale $v_m$, and the residual from the pre-innovation mean $d$. Set $a=\nu/2$. A Student-t observation is Gaussian given a precision $u$ with Gamma prior $p=\mathrm{Gamma}(a,a)$ in shape–rate notation. Use an equal mixture of $p$ and two Gamma proposals of shape $a+1/2$ with rates

$$
b_1=a+\frac{d^2}{2(v_t+v_f+v_m)}, \qquad
b_2=a+\frac{d^2}{2v_m}.
$$

The first rate includes process noise. The second gives the conditional precision law when process noise vanishes. An initial two-component implementation missed the covariance tolerance for a 5 kg outlier. The third component improves tail sampling. We selected this correction using the numerical integration check, then repeated the comparison on the same diaries. These comparisons are exploratory.

For proposal density $q$, the incremental weight is

$$
w=\mathcal N(d;0,S)\frac{p(u)}{q(u)}, \qquad S=v_t+v_f+v_m/u .
$$

The complete mixture denominator bounds the correction $p/q$ by three. Given $u$, draw independent innovation and observation errors. Subtract their sum from $d$ and add the resulting residual times $v_t/S$ and $v_f/S$ to the two state innovations respectively. The shared shift preserves the conditional covariance. The one-step forecast is frozen before the current reading enters this calculation. The first observed weight initializes both filters. Any earlier rows carry a retrospective flag.

Tests compare the marginal likelihood, conditional means, variance of the sum and cross-covariance against direct integration of a Gaussian times the original Student-t likelihood. Changing only the last observation leaves the prior forecast and all earlier estimates unchanged. The replay also checks original scores against the published snapshots before accepting a comparison.

### Reproduce

```sh
python -m pytest -q tests/test_guided.py
python -B -m transfer.consensus.guided --check --workers 2
cmp transfer/consensus/guided.json showcase/guided.json
```

Use `ParticleFilterConfig(proposal="guided")` to opt in. The replay downloads the same pinned sources as the [original study](../plateau/README.md). It shares the seeds across samplers but the algorithms draw different random variates. Particle count controls simulation size, not elapsed time.

**Technical references.** [Doucet, Godsill and Andrieu on proposal choice](https://www.cs.ubc.ca/~arnaud/doucet_godsill_andrieu_sequentialmontecarloforbayesfiltering.pdf), [the Stan guide to the Student-t mixture](https://mc-stan.org/docs/2_27/stan-users-guide/reparameterization-section.html) and [Wilson et al. on pathwise conditioning](https://www.jmlr.org/papers/v22/20-1260.html). The three-component choice and replay are specific to this implementation.
