# Does a larger particle population improve repeatability?

[Output](particle_counts.json) · [Replay](particle_counts.py) · [Ten-seed comparison](README.md)

**Increasing particles reduced seed dependence but left 130 of 405 pairs with different actions.** At 16,000 particles, 116 of these disagreements crossed the interval-width gate. Only two of nine cutoffs returned the same action for all ten seeds.

The same nine historical cutoffs from one recorded-intake diary enter all three
runs. All use the same ten integer seeds and all five sensitivity scenarios.
The only configuration change at each level is the number of particles. These
experiments leave the original 4,000-particle default in place.

For each cutoff, compare all 45 unordered pairs of seed runs. Average the absolute
differences in posterior mass, median weekly rate and interval width within
the cutoff, giving every cutoff equal weight. Count disagreements across all 405
within-cutoff comparisons at each particle count. A seed does not force two
particle counts to use the same sequence of latent states.

| Particles | Mean rate gap (kg/week) | Mean posterior mass gap | Mean width gap (kcal/day) | Width splits / 405 | Action splits / 405 | Unanimous cutoffs / 9 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4,000 | 0.15027 | 0.14628 | 166.10 | 159 | 183 | 0 |
| 8,000 | 0.13084 | 0.12012 | 149.56 | 128 | 138 | 1 |
| 16,000 | 0.09604 | 0.09931 | 133.35 | 116 | 130 | 2 |

The code calls the unchanged analysis on 21 days ending at each cutoff. It never
uses the following fortnight or selects a particle count based on measured
outcomes. All nine windows pass the intake and weight coverage gates. A width
above 650 kcal/day causes a request for more data. The width column counts pairs
straddling that boundary. Full results include the guarded rule across every
equal partition of the seeds. None of the repeated draws adds a participant.

These comparisons assess numerical variability. They cannot establish convergence
to a true latent trajectory, plateau calibration or the value of any action.

From the repository root after installing the project and curl, run the following.
The optional worker count controls how many levels can run concurrently.

```sh
python -B -m unittest transfer.consensus.test_particle_counts
python -B -m transfer.consensus.particle_counts --check --workers 2
```
