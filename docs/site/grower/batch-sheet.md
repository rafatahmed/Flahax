# Read the batch sheet

The batch sheet (`batch-sheet.html`) is a printable record of the calculated plan. The full screen
shows the same on its **Tanks** view.

```{mermaid}
---
caption: Illustrative tank layout; actual assignments depend on qualified conditions
---
flowchart LR
    A[Tank A<br/>calcium nitrate,<br/>micronutrients<br/>never acid] -->|1 : ratio| I[Irrigation water]
    B[Tank B<br/>sulfates and phosphates,<br/>magnesium sulfate] -->|1 : ratio| I
    C[Reagent container<br/>refill as needed] -->|same ratio, separate injector| I
    I --> D[Drippers]
```

## What each card tells you

- **What the solution will contain.** Each nutrient with a target: the target, what the recipe
  achieves in mg/L and the difference in percent. A target counts as met when the result is
  within 10 % of it, either side. The five-step interview of `flahax mix` always uses 10 % and
  you cannot change it there; only `flahax batch` can (`--range-percent`). A Sonneveld batch
  (`flahax mix --sonneveld-batch`) uses no range: every target is judged strictly. A difference inside the range is not marked red
  and does not by itself make the recipe need review. A difference outside it is marked red.
  Under **Scientific qualifications** the sheet calls this "the acceptable range"; with no range,
  as in a Sonneveld batch, it counts each miss as "missed". Below the cards, one line counts the chemistry notes kept for your agronomist
  (ion balance, assay differences, saturation, model limits); they are in the agronomist report,
  output 2 of `flahax mix`. The output choice is saved with the session, so for output 2 of the
  same batch answer the five steps again and choose it; `summary.json` in the same folder
  already records every note. Only what changes what you do stays on the page: the reason a recipe
  needs review, a limit that is exceeded and a stock that does not dissolve.
- **Tank A and tank B.** How many litres to prepare in your tank, then each product with the grams
  to weigh and a box to tick. In fill mode the smaller nutrient tank sets the batch; a larger
  nutrient tank is partly filled. The separate reagent container does not limit A or B.
  A product below 0.001 g has no box to tick. The sheet shows it as "... g (below 0.001 g)", or
  as "numerical residue: ... g" when the amount is a leftover of the calculation, practically
  zero. The sheet does not ask you to weigh these; if such a product matters for your crop, ask
  your agronomist. A very small dose that has a box, such as 0.001 g, still needs a scale that
  can weigh it.
- **Tank A never takes acid.** Calcium stays apart from sulfates and phosphates, and the
  micronutrients stay with calcium, so tank A must never be acidified.
- **pH reagent.** The card is headed "Acid" when an acid is dosed and "pH reagent"
  otherwise, for example for a base such as potassium hydroxide; the vessel you fill with it is
  the reagent container. The card gives the total liquid reagent amount, the amount per fill, and the number
  of fills at the same injection ratio as A and B. A final partial fill has its own scaled dose.
  For 100 L A/B tanks and a 10 L reagent tank at 1:100, prepare 100 L in A and B for 10,000 L
  irrigation. Prepare ten 10 L reagent fills (one initial fill and nine refills), each containing
  one-tenth of the total reagent amount. Do not put the total batch amount into the first fill.
  For acid products, **add acid to water, never water to acid.**
- **Check after mixing.** The pH to expect and, when it can be estimated, the EC. Write your
  measured values on the sheet.

## Calculation status

- **Calculation complete.** The calculation checks passed. This does not establish physical
  validation, supplier compatibility or measured performance.
- **Review required.** Unresolved qualifications remain; read the notes with your agronomist.
- **Not usable as planned.** The recipe is blocked. Quantities are diagnostic only: the sheet suppresses
  preparation instructions, reagent preparation and completion boxes. Resolve the recorded
  reason and calculate a new result.

The status is the worst of three checks of the recipe: **Target fit** (the nutrient targets and
maximum concentrations), **Chemical stability** (precipitation risk) and **Model basis** (whether
the chemistry model and the pH plan cover the recipe). Each check is ready, review required or
blocked. The sheet names a check only when it has a reason, and gives that reason. The **Tanks**
view of the full screen shows all of them on its top line, for example
`Target fit ready | Chemical stability ready | Model basis ready | Preparation not verified`.

**Preparation** is judged separately against your equipment and never changes the status:

- **Preparation: fits your equipment.** You have enough tanks, each stock fits its tank, the
  reagent dose is within its limit, and each product was checked against its own solubility value
  at your stock temperature and stays below it. This still does not prove that the mixed stock
  dissolves and stays clear.
- **Preparation: not verified.** A product's solubility could not be checked: it has no usable
  value, or its value was recorded at another temperature or at one the source does not state. The line names the products. This is common.
  The tick boxes stay: this verdict alone does not stop preparation. After mixing, check each
  tank for undissolved product or cloudiness ([Mix safely](mix-safely.md), step 4).
- **Preparation: does not fit.** The recipe keeps its status, but the stock cannot be made with your declared
  equipment (tank count, capacity, solubility or reagent volume). Quantities are diagnostic only, exactly as for a
  blocked recipe: no tick boxes and no preparation instructions. Change the injection ratio or the equipment and
  calculate again.

Every depth retains **Scientific qualifications**: separate result statuses, EC applicability,
uncovered species, uncertainty status and model/source identifiers. When some species have no
conductivity value the EC is a range: the low end counts the known species and the high end adds
an upper limit for the rest. No uncertainty interval is invented.

The expandable **Full calculation evidence** contains the exact summary as inert, escaped JSON,
including calculation and export identities. It works offline without scripts or network access.
Human-readable amounts may be rounded; retained digits are computational precision, not a claim
of measurement accuracy. A positive small dose is never displayed as zero in a dosing quantity.

**Next:** [Mix safely](mix-safely.md). For the full nutrient table, see
[Reading the results](../agronomist/reading-results.md).
