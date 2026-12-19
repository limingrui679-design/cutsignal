# Do strength estimates carry over to a later maximal lift?

Each benchmark keeps the published CutSignal model and its default eligibility rules.
The reference is an observed one-repetition maximum (1RM), measured under supervision.
An estimated maximum (e1RM) combines lifted mass and repetitions completed.
No model fitting or threshold selection uses the held-out tests.

## Do early trends carry into the last two tests?

[Wiedenmann and colleagues (2026)](https://doi.org/10.1186/s13102-026-01997-y)
tested a maximal bench press and leg press before each of six training sessions.
Participants called out when they believed they had four and then two repetitions
left. They continued the set until failure. Both exercises were recorded in the
same participants, so they are reported separately.

| MAE, percentage points of initial strength per visit | Bench press (26 people) | Leg press (18 people) |
|---|---:|---:|
| CutSignal, hierarchical slope | 3.34 | 4.83 |
| CutSignal, unpooled slope | 3.11 | 5.46 |
| Prior direct-test slope | 4.14 | 4.94 |
| No change | **1.92** | **4.80** |

For bench press, a flat projection beat the hierarchical trend for 18 of 26 people.
The paired difference in MAE (no change minus hierarchical) was −1.42 percentage
points with a 95% interval of −2.85 to −0.21. For leg press the difference was −0.03
points (−1.48 to 1.51). A trend in the first four visits offered little evidence
about change between the last two. The strongest result here is the benchmark's
advantage for bench press.

The [released workbook](https://doi.org/10.5281/zenodo.18506148) uses
training labels 1–6 and direct-test labels 1, 3, 4, 5, 6, 7. An equality join would
silently misalign observations. We make no same-day join. For each of the 26 completers
we feed only training sessions 1–4 to the unchanged analysis, jointly across exercises.
The reference is the last two direct tests, labels 6 and 7. Both follow every input.
We compare the model's historical slope with the subsequent observed change over
one interval, using the historical slope unchanged as an extrapolation rule.
The model itself reports retrospective trends.

The dates in the model are a relative ordered index with seven days per visit.
The paper reports 5–10 days between visits and the workbook has no actual dates.
The units here are **percentage points of initial strength per visit**.
The reference equals 100 × (last measured 1RM − penultimate measured 1RM) /
first measured 1RM. The model uses its first estimated maximum for the corresponding
scale. The direct-test comparator uses an ordinary least squares slope through the
first four ordered direct tests, expressed relative to the first measured maximum.
That comparator needs additional supervised results. The zero-slope comparator
assumes no change.

The direct-test sheet contains 162 rows for 30 people. Removing a single exact
duplicate leaves 161 test rows, with 26 complete histories.
Among 966 training rows we remove six exact duplicates and one late row with no
repetition outcome. Conflicting duplicates fail validation. Of the 624 prefix sets,
we keep all for the original analysis to filter. When all three sets in a session
exceed 15 repetitions, that session drops out. Fewer than four usable sessions
means abstention. Those people are excluded from both sides of a paired comparison.
The limit excluded 7 of 312 bench sets and 99 of 312 leg sets, leaving 26 and 18
eligible participants respectively. For context the leg no-change MAE on all 26 was
4.30 points. The paired table uses the same 18 people throughout that column.

The two secondary cue analyses replay the repetitions completed when a participant
first called two or four in reserve. We map these reported reserves to model RPE inputs
of 8 and 6, respectively, and compare the same calls without an RPE input. This
converts a verbal cue into a model input. The study did not collect these RPE values
as separate measurements. The original limit applies to completed repetitions and
has different coverage at each cue. The artifact shows comparisons on all eligible
calls and separately on participants with both the call and failure estimates.
Actual failure counts never enter the call-only estimates.

At two and four reported repetitions in reserve the leg-press sample grew from 18
to 25 and 26, respectively. On the common 18 people, the corresponding MAEs were
5.14 and 5.53 points, against 4.83 for complete failure sets. The intervals for both
paired differences included zero. The earlier cues expanded eligibility without
demonstrating better predictions.

The reference is a short controlled test. Researchers assigned the loads
and standardised the movements. Work-set load was related to the maximum measured
before the same session. We use recorded kilograms as given and do not infer missing
loads from a maximum. Training load from either later test is excluded.
With only one observed bench decrease and two leg-press decreases among 26 completers,
these comparisons cannot estimate a reliable probability of decline.

Source data by Tim Wiedenmann, Daniel Kunellis, Ludwig Rappelt, Steffen Held, Pamela
Wicker and Lars Donath under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Changes include the data checks, chronological split, cue conversion, projections and
participant-level error aggregation described here.

## Bench press retest in 24 participants

| Estimate for the third visit | Mean signed error, kg | Mean absolute error, kg |
|---|---:|---:|
| CutSignal, best eligible set | +1.12 | 2.47 |
| Epley | +1.22 | 2.48 |
| Brzycki | +1.84 | 5.21 |
| Lombardi | +1.64 | 2.53 |
| CutSignal, median across eligible sets | −1.73 | 3.37 |
| Carry forward visit 1's direct test | −1.88 | **2.29** |

The preceding direct test gave the lowest observed error. The paired MAE difference
(previous test minus CutSignal) was −0.18 kg, with a 95% bootstrap interval of −1.58 to
1.09 kg. Epley tied CutSignal on 19 of 24 estimates. The two methods differed by
0.006 kg in MAE, with an interval of −0.126 to 0.100 kg.

[Mitter, Csapo, Bauer and Tschan, 2022](https://doi.org/10.1371/journal.pone.0268074)
tested maximal bench press at visits 1 and 3, a week apart. At visits 2 and 4, 48–72 hours
after the respective maximum tests, each participant lifted 90%, 80% and 70% of their
preceding maximum to failure. The replay uses actual recorded loads and repetitions from
visit 2 alone to estimate the next direct maximum (visit 3). This evaluates a retest under
controlled, previously anchored loads. The direct carry-forward method requires a prior
test result, while the formulas use set records only.

For all formulas the eligible sets are identical. CutSignal takes the median of three
estimates per set and then the best set. Each single-formula comparator takes its own best.
The median-set alternative changes only the final aggregation. Four of 144 total sets
over the two training visits exceed 15 reps. All 24 histories contain two training sessions,
so the four-session trend gate returns `collect_more_data` throughout.

A separate output compares change in e1RM (visits 2 to 4) with change in tested maxima
(visits 1 to 3). Descriptive MAE was 2.11 percentage points, compared with 2.55 for
no change. Visit 4 load was assigned using visit 3's direct result, so this comparison
cannot validate a prediction made before visit 3.

[Original supplement](https://doi.org/10.1371/journal.pone.0268074.s002) © 2022 Mitter
and colleagues, [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/).
This reanalysis selects only the test and set fields and publishes derived aggregate errors.
The original authors did not evaluate CutSignal.

## Reading the evidence

Signed error is estimate minus reference. Each endpoint gives each person one vote.
Paired percentile intervals use the same 10,000 participant resamples for the two
methods in each contrast, with seed 20261219. Positive MAE differences favour the
primary method. Absolute error differences within 1e−9 count as ties. All comparisons
are exploratory, with no adjustment across endpoints or alternative estimators.
Small samples and shared study protocols limit generalisation. No participant records
are redistributed. The experiments do not establish strength retention during a caloric
deficit, injury risk or the clinical validity of an action threshold.

## Reproduce

From the repository root, install the project and make curl available.

```sh
python -B -m unittest transfer.strength.test_study
python -B -m transfer.strength.study --check
```

Tests use small fixtures and the frozen aggregates. The second command downloads source
workbooks into memory, checks their full SHA-256 hashes before parsing, and verifies
[results.json](results.json) to five decimal places. No subject or session identifiers
appear in the output. Use `--write` only to regenerate the complete aggregate artifact.

Choose one source with `--check --only mitter` or `--check --only wiedenmann`.
For a local replay, pass `--zenodo /path/to/zenodo.xlsx --plos /path/to/plos.xlsx`
with the unmodified publisher files. Local files undergo the same byte checks.
