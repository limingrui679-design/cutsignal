# Which baskets can a linear score miss?

With frozen peas unavailable in the Ontario scenario, an extra four cents per day raised the largest tolerable change in one category from 0.35% to 0.74%. Both choices met the revised nutritional constraints. At a later budget of CAD 6.70, the cheaper one passed in two of 22 months and the other in none. A better tolerance guarantee can consume money needed for a price increase.

[Explore every comparison](https://limingrui679-design.github.io/cutsignal/frontier.html) · [Input, units and licences](README.md) · [All points and decisions](frontier.json) · [Independent cross-checks](test_frontier.py)

## What can be selected?

For each held-out province, nine other provinces supply the 216 monthly price vectors used for selection in 2023–24. Repeat with all categories present, then remove each category in turn **before** choosing. These removals are hypothetical. Use the [original one-day demo](README.md#exact-design-and-checks), including its CAD 14 cap. Of 531,441 count vectors, 30,711 satisfy variety and 2015 nutrient bounds before exclusions.

Call a basket efficient when no cheaper or equally priced alternative is at least as resilient with one strict improvement. For exact ties retain the lexicographically first count vector. Two objectives drive selection.

* **Cost** is the exact sum across training price vectors divided by their count and the integer currency scale. Decisions use the integer numerator.
  The download stores each sum as a pair of whole Canadian dollars and remaining subunits. To recover its mean, add the remainder divided by `units_per_dollar` to the dollar amount and divide the result by `price_vectors`.
* **Resilience** is the largest fractional change in [0, 1] that the constraints can tolerate when any **one** category changes in either direction. For each nutrient bound, divide the slack by the largest single category contribution to that nutrient. Ignore zero denominators and take the smallest of these ratios and 1. Each ratio bounds the worst change on that row. Changing a category that attains the minimum in the adverse direction makes the bound tight when the ratio is below 1. This stress model allows different rows to have different worst categories.

The full search visits candidates in increasing cost order, retaining strictly improving radii and resolving ties at each cost. A weighted score maximises radius minus a nonnegative multiple of cost. The points that can win for at least one weight make up the upper concave envelope, including collinear ties. The connecting line in the chart describes the slopes. Only individual baskets can be chosen.

For both rules we take the highest radius available inside the **same** premium over the cheapest basket in that scenario. The weighted comparison considers every supporting weight, with ties resolved in its favour. No weights or thresholds are fitted on the held-out province.

| Setting | Scenarios | Efficient pairs | Supported by a weight | Missed by all weights |
| --- | ---: | ---: | ---: | ---: |
| No removal | 10 | 206 | 60 | 146 |
| One removal | 120 | 2,119 | 711 | 1,408 |

## Did additional choices help later?

Check the selected basket once against the 2026 coefficients, then against 22 observed monthly price vectors from the destination province in January 2025–October 2026. A pass requires **both** checks. The later budget is 10% above the training cost of the cheapest **intact** basket in that fold. It stays fixed across exclusions, selection allowances and rules.

| Selection premium | Changes of choice / 120 | Revised pass, full / weighted | Joint passes, full / 2,640 | Joint passes, weighted / 2,640 |
| ---: | ---: | ---: | ---: | ---: |
| 0% | 0 | 100 / 100 | 584 | 584 |
| 1% | 10 | 105 / 105 | 584 | 591 |
| 2% | 10 | 120 / 120 | 612 | 619 |
| 5% | 20 | 120 / 120 | 587 | 597 |
| 10% | 89 | 120 / 120 | 77 | 550 |

At 2%, only the ten frozen-pea exclusions changed baskets. Manitoba and Ontario lost two passes each, Saskatchewan lost three. With a 10% selection premium, spending more up front on resilience left 473 fewer passes. The full search offers a larger choice set. The rule that spends available budget on resilience explains why a larger set can score worse on a different objective.

The earlier fixed **5% nutrient shift** rule also passed 587 times. It chooses the cheapest basket meeting a fixed tolerance. The **5% spending allowance** instead maximises tolerance under a cost limit. Their matching totals at this one buffer do not make those policies interchangeable.

These are exploratory comparisons on a previously inspected panel. The 120 scenarios reuse ten provinces, overlapping training data and 220 later province-months. The table supports a paired description of these cases. It cannot identify the best future premium, real stockout frequencies or individual checkout costs.

## Reproduce offline

From an installed source checkout run

```bash
python -B -m transfer.basket.frontier --check
python -B -m unittest transfer.basket.test_frontier transfer.basket.test_study
cmp transfer/basket/frontier.json showcase/frontier.json
```

The tests reconstruct each frontier in descending radius order, intersect exact admissible weight intervals at every point, and compare every original feasible basket with explicit positive and negative 5% changes. Replacing later prices and revised coefficients leaves every selected basket unchanged. The [source panel](panel.json) is shared with the original study and verified by digest.
