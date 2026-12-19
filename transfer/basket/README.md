# Does a low-cost basket travel?

A price rule can find the cheapest feasible basket and still miss a budget.
Across ten held-out provinces, the nominal mean-cost selection matched the
least expensive feasible basket in **220 of 220** later province-months. With
10% headroom over its training estimate, **134 of 220** were affordable.
The same test on the destination provinces in the earlier months passed
**240 of 240** times. These two windows separate a geographic check from a
geographic and temporal check. They do not identify the cause of price changes.

[Explore provinces and exclusions](https://limingrui679-design.github.io/cutsignal/basket.html) ·
[Fixed input](panel.json) · [Computed results](results.json) · [Replay](study.py)

[Full cost and tolerance frontier](FRONTIER.md) · [Interactive budget comparison](https://limingrui679-design.github.io/cutsignal/frontier.html)

## What was held out

Each fold uses 216 observed price vectors from the other nine provinces in
January 2023 to December 2024. The destination contributes no prices to selection,
coefficients or budgets. A fixed count vector then faces all 22 destination
months from January 2025 through October 2026. The same bidirectional province
rotations share training data and nearby months share conditions. Counts are
descriptive. There are ten geographic units, not 220 independent replications.

Statistics Canada table [18-10-0245-01](https://doi.org/10.25318/1810024501-eng)
provides 5,520 category prices in Canadian dollars. We selected twelve common
categories with a complete rectangular panel and matching food codes in both
editions of the Canadian Nutrient File. This retrospective selection limits the
scope to continuously reported categories. The [crosswalk](sources.py) fixes
package masses and illustrative portion masses. The two names for each food
code are in the extract. For example, block cheese maps to cheddar and ground
beef to lean raw ground beef. Prices are prorated to the mass used, excluding
whole-package purchases, preparation, losses, availability and taxes at checkout.
Category averages cannot identify the exact products purchased by a household.

## Exact design and checks

* Use a one-day restriction of the repository's demo problem. Choose zero,
  one or two portions per category with at least eight categories. Fixed test
  bounds are 1,750–2,150 kcal, at least 120 g protein, 24 g fibre and no more
  than 2,500 mg sodium. The original CAD 14 cap never binds. Prep time is
  inactive. These are optimization fixtures, not dietary recommendations.
* Enumerate all 531,441 count vectors. Of 335,616 passing variety, 30,711
  satisfy the 2015 coefficients without a margin. The 2026 edition admits
  34,418, dropping 850 and admitting 4,557. This is a database revision
  sensitivity analysis. It does not measure changes to individual products.
* Minimize mean cost, the sum of componentwise worst prices (box), or the
  highest total cost of any **observed** training vector (joint). The latter
  keeps price co-movement intact. Break ties in ascending count-vector order.
  Package prices are integer cents, scaled to the least common denominator
  of package masses before prorating. Nutrients use 100,000 units per original
  unit. Budget checks precede rounding. For mean and box, replay the same
  constraints through CutSignal's one-day MILP and independently validate
  its entries. The check rejects a cost gap over 0.1% plus a numerical tolerance.
  All 60 comparisons matched to eight percentage decimals on the reference run.
* Re-evaluate each fixed selection with the 2026 coefficients and actual later
  category prices. A separate exhaustive hindsight minimum uses each later
  month's prices and the 2026 coefficients. It never selects the tested plan.
  The reported premium is undefined if the revised constraints fail.
* Every budget is the same fold's minimum **unbuffered mean** training cost
  multiplied by 1, 1.05, 1.10, 1.15 or 1.20. Keeping the anchor fixed reveals
  how much of a common budget is consumed by protection. The 10% example is
  a scenario, not an estimated household budget.

| Nutrient margin | Price rule | Mean CAD | Within +10% and valid / 220 |
|---|---|---:|---:|
| 0% | All three select the same basket | 6.605 | 134 |
| 2.5% | Mean | 7.186 | 19 |
| 2.5% | Box | 7.210 | 10 |
| 2.5% | Joint | 7.208 | 10 |
| 5% | All three select the same basket | 7.464 | 0 |

## One category removed at a time

Under mean pricing, remove each category **before** solving. Hold the original
budget anchor fixed. This is a counterfactual availability stress test with
recorded prices. It contains no observations of missing inventory. Each of the
120 plans is checked once against the revised file and priced in 22 months.

| Protection | Plans valid / 120 | Price alone at +10% / 2,640 | Both at +10% | Both at +15% |
|---|---:|---:|---:|---:|
| None | 100 | 642 | 584 | 1,044 |
| All categories ±2.5% | 120 | 89 | 89 | 293 |
| All categories ±5% | 120 | 0 | 0 | 52 |
| Any single category ±5%, exploratory | 120 | 587 | 587 | 1,067 |

When rice or tofu is excluded, the selected unbuffered replacements miss
the reference protein floor by less than 0.5 g after the edition change. The
single-category sensitivity was added **after** seeing those failures. For
each nutrient, subtract or add 5% of the largest contribution in the chosen
basket, which protects against any single category shifting within that band.
An independent test checks each individual extreme. Its three additional joint
passes over the unbuffered rule at +10% are too few to establish a general
advantage. The 2,640 cells reuse prices, constraints and selections.

## Reproduce

From the repository root after installation, run the first three checks offline.
The fourth downloads the five upstream files into a new directory and compares
the entire selected slice with the committed snapshot. It fails on missing
cells, duplicates, unit or flag changes, and revised data. Later releases can
change the archive digest even if the slice is unchanged.

```bash
python -B -m unittest transfer.basket.test_study
python -B -m transfer.basket.study --check
cmp transfer/basket/results.json showcase/basket.json
python -B -m transfer.basket.sources --input "$(mktemp -d)" --fetch --check
```

[2015 nutrient file](https://open.canada.ca/data/en/dataset/089885f9-ed53-44e6-854a-14d21a1ec2e0) ·
[2026 nutrient file](https://open.canada.ca/data/en/dataset/1b6139bd-ed7e-4043-bc28-ff00e10f3109) ·
[Statistics Canada licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) ·
[Government of Canada licence](https://open.canada.ca/en/open-government-licence-canada)

Adapted from Statistics Canada, Monthly average retail prices for selected products,
January 2023 to October 2026. This does not constitute an endorsement by Statistics
Canada of this product. Health Canada, Canadian Nutrient File (2015 and 2026).
Contains information licensed under the Open Government Licence – Canada.

| Captured file | SHA-256 |
|---|---|
| price.zip | c2ef78832e19eab2d0e5860868834f99fd33c1d359d198a9380c964bdbb60985 |
| cnf15.zip | fb77503d88186844cc2c27b39432d755505f97a789c97fc5973a30d0cd4b0367 |
| food_name.csv | ee75a3208e8b79ee523ec5adffcf149f3f21806ac5d9942a9449077efe414c6c |
| nutrient_name.csv | 708a942fc8a6a4913b106cd964f4f3b116845ec72942a936477241be8889f785 |
| nutrient_amount.csv | c53803c72faadbdec9750ccaa1fc9a9cfd8732e0c784d2a66c62cd27d09b22d2 |
