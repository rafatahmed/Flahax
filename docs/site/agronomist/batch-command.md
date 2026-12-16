> The two-tank layout below is the current one: calcium and micronutrients in tank A,
> phosphates and magnesium sulfate in tank B. Assignments report any extra tank they
> need and do not approve a mixed stock. See [stock assignments](stock-assignments.md).

# A batch from files: `flahax batch`

Use `--reagents available-reagents.json` to restrict pH correction to a JSON array
of available product records. A saved mix reagent list uses this format. An empty
array offers no reagents; it never restores catalogue defaults. Without this flag,
batch uses catalogue pH reagents. Any explicitly supplied `--acid` certificates are
added to the chosen list. Direction selection then considers only these products.

Each reagent record declares `id`, `name`, `chemicalFormula`, `massFraction`,
`physicalForm`, `source`, `revision` and `recordedAt`. Liquid products declare
`densityKgPerL`; `solventMassFraction` is the known water fraction or null when
unknown. Supported identities are HNO3, H3PO4, H2SO4, C6H8O7, KOH, KHCO3 and K2CO3.
Joint fitting still requires the existing declared-solvent and mass-cap inputs;
selection does not supply missing chemical information or relax those limits.

This page takes you from a water analysis and a crop to a printed batch sheet in four steps with
`flahax batch`, then works through a tomato example on a real brackish well. FlahaX plans a batch;
it does not run pumps or dose anything. Its evidence is computational: it has not been validated in
the laboratory or in the field, so every sheet ends with measurements you take after mixing.
For an acid certificate, `--acid FORMULA:FRACTION:DENSITY:NAME:SOLVENT_FRACTION`
declares the solvent in grams per gram of product. If the certificate omits that
last field, batch can use a labelled sequential pH calculation. Joint fitting of
a dry reagent also needs `--max-solid-reagent-grams`, the maximum dry mass for
this batch. The liquid volume cap applies to liquids. Check the selected method
and limitations on the report.

For a restricted product store, repeat `--confirmed-product CATALOGUE_ID` for
each excluded fertilizer that is actually available. Batch calculates each
alternative separately and keeps the original recipe. A saved mix session accepts
the same IDs in `confirmed_products` and an optional `max_solid_reagent_grams`.

## On this page

- [Enter the water analysis](#step-1-enter-your-water-analysis)
- [Choose the crop formula](#step-2-choose-the-crop-formula)
- [Run the command](#step-3-run-the-command)
- [Sonneveld design and profile walkthrough](sonneveld-appendix-i.md)
- [Rounded volumetric doses](#rounded-volumetric-doses)
- [Read the batch sheet](#step-4-read-the-batch-sheet)
- [Brackish-well example and historical figures](#worked-example-tomato-on-a-brackish-well)
- [Current input contracts](#current-input-contracts)

## Step 1. Enter your water analysis

Save the analysis as a small JSON file, for example `well.json`:

```json
{"id": "station-104", "measured_ph": 7.8,
 "mg_per_litre": {"Ca": 244, "Mg": 100.8, "K": 44.2, "Na": 680, "Cl": 1280.4,
                  "S": 241.43, "N_NO3": 3.474, "HCO3": 196.9}}
```

Every value is mg/L **of the element**. Laboratories often report the ion
instead; convert with these factors:

| The laboratory reports | Enter | Multiply by |
|---|---|---|
| Nitrate, NO3 | `N_NO3` | 0.2259 |
| Ammonium, NH4 | `N_NH4` | 0.7765 |
| Sulfate, SO4 | `S` | 0.3338 |
| Phosphate, PO4 | `P` | 0.3261 |
| Alkalinity as CaCO3 | `HCO3` (as bicarbonate) | 1.2193 |
| Bicarbonate, HCO3 | `HCO3` | 1 |

The other keys are `Ca`, `Mg`, `K`, `Na`, `Cl`, `Fe`, `Mn`, `Zn`, `Cu`, `B`
and `Mo`.

- **Write measured zeros as 0.** `"Cl": 0` means the laboratory found no
  chloride, and FlahaX keeps it at zero. An ion you leave out counts as
  not measured, which is not the same as zero.
- **Below detection.** List the limit instead, for example
  `"below_detection": {"Mn": 0.01}`. FlahaX treats the value as zero,
  records the limit, and never adjusts it.
- **Bicarbonate is required with a measured pH.** Write `"HCO3": 0` only if
  the laboratory found none.

FlahaX uses the analysis as measured, at its measured pH. If the charges do not
balance, the imbalance is shown in the report and carried through the pH
calculation; no ion is added, removed or adjusted, and no imbalance size refuses
the analysis. Every target and limit is checked against your measured values.
Without `HCO3` (or an alkalinity) the pH shows "measure alkalinity (HCO3) of the
water", and the recipe is still produced.

**Blending with RO or desalinated water.** Add `--water-share 8` in step 3 to
use your analysed water as 8 % of the batch water and ion-free water for the
rest. For RO water alone, use `--water ro` instead of a file.

## Step 2. Choose the crop formula

List the packaged formulas, then pick one by its exact name:

```bash
flahax batch --list-formulas
```

`--crop tomato` accepts text that matches exactly one name; if it matches
several, FlahaX lists them and asks you to choose. To use your own targets,
write them in mg/L (N_NO3 and N_NH4 as N) and pass the file with `--targets`:

```json
{"N_NO3": 140, "P": 50, "K": 352, "Ca": 180, "Mg": 50, "S": 168,
 "Fe": 5, "Mn": 0.8, "Zn": 0.1, "B": 0.3, "Cu": 0.07, "Mo": 0.03}
```

## Step 3. Run the command

This worked example explicitly chooses an NH4-N maximum of 14 mg/L, including
the RO comparisons below. It is an illustrative caller constraint, not a crop
recommendation. Supply limits appropriate to your own requirements. A formula
with no NH4-N target (absent or 0) has no ammonium limit in the fit. By default
the command applies an ammonium allowance as an assumption: the NH4-N the
products add needs no declared maximum up to min(10 % of total N, 1.5 mmol/L),
Dutch soilless practice (De Kreij, Voogt et al.). The result lists it as
"Assumed" and the allowance never changes the recipe. For a total target N of
140 mg/L that is 14 mg/L, which is the `--limit N_NH4=14` below. Add
`--ammonium-allowance 0` to decline it; the incidental NH4-N is then reported for
review until you declare a maximum.

```bash
flahax batch --formula "Tomato (Howard Resh)" --water well.json --water-share 8 --acid "HNO3:0.60:1.37:Nitric acid 60%" --limit Na=68.97 --limit Cl=106.35 --limit N_NH4=14 --output tomato-batch
```

- `--acid` takes the formula, mass fraction and density (kg/L) from your
  certificate, plus an optional name. Repeat it to offer more than one acid.
- FlahaX also tries the packaged pH products: potassium hydroxide 45 %,
  potassium bicarbonate and potassium carbonate to raise the pH, and phosphoric
  acid 75 % and nitric acid 65 % to lower it.
- `--limit` sets each maximum in the final solution. A maximum also allows that
  ion in the recipe up to the limit. For example, `--limit Cl=...` lets FlahaX
  use a chloride fertilizer you supply with `--products` if it helps, while
  staying under the limit (the packaged catalogue has no chloride product).
- To try a sodium nitrate substitution, omit sodium nitrate from the available
  list passed with `--products` and include your declared sodium sulfate grade.
  Set `--limit Na=<ceiling>` in mg/L for the finished feed. In the 1,000 L
  Sonneveld Appendix I replay at pH 5.50, FlahaX selects sodium sulfate and
  rebalances potassium sulfate, potassium nitrate and nitric acid. The replay
  uses an illustrative sodium ceiling of 9 mg/L. Use the ceiling appropriate to
  your crop and water, and the composition of the actual sodium sulfate grade.
- Put any additional fertilizers you have available in a product-record JSON
  array and pass it with `--alternative-products`. If the first recipe misses a
  nutrient target, batch refits the original and additional products together
  with the same water, pH, targets and ceilings. If the expanded fit still
  misses, it can reuse a distinct joint starting point from the original fit
  and try focused eligible product additions within
  `--alternative-search-budget` (default 4). Repeat
  `--alternative-search-preference` to prioritize relative residual,
  incidental mg/L or product count after target attainment. The result retains
  all evaluated recipes and identifies the best candidate found in this search.
  For joint-fit misses, the saved calculation can include a lower bound on
  analytical nutrient error for the attempted reagent and product pool. A
  positive bound excludes an exact match in that pool's linear inventory model.
  A zero bound leaves the question open. This check omits charge and phases
  and leaves the normal pH and nutrient tolerance checks in force.
  Review the proposed doses before using them. Leave excluded products out of
  both product lists.
- `--volume` sets the batch size (default 1000 L), `--ph` the target pH
  (default 5.8) and `--ratio` the injection ratio (default 1:100).
- `--ph-min` with `--ph-max` gives an acceptable pH interval instead of one `--ph`. A feed that mixes
  inside the interval needs no reagent; otherwise the plan aims at the nearest bound, never a midpoint.
  Give both or neither, and not together with `--ph`. The interactive `flahax mix` takes one pH.
- `--range-percent` gives an acceptable deviation in percent either side of every positive target, and
  `--range SYMBOL=SHORTAGE:EXCESS` sets one nutrient's sides, each as `5%` or `3mg` (mg/L), for example
  `K=2%:5%` or `Ca=:4mg`. The default is 10 %; `--range-percent 0` turns the symmetric range off. Without
  `--require-ranges` the result is only assessed against the ranges; with it the fit is constrained by
  them (upper bounds as hard maximums, a nutrient below its lower bound weighted up). A zero target and a
  declared maximum are never relaxed, and a range that cannot be met is reported, never widened.
- `--available-tanks` states how many concentrate tanks you have and `--tank-capacity`
  (repeated once per tank, in litres) their sizes. The recipe does not change with the
  equipment: the report shows the tanks the recipe needs, whether yours are enough, and
  any tank too small for its stock. Without these options two tanks are assumed and the
  summary says the equipment was not declared.
- `--fit-equipment`, with `--alternative-products`, searches those products for a recipe that
  fits your declared tanks when the first recipe does not. Your tanks, injection ratio and the
  separation rules are never changed, nothing is searched without the flag, and the summary
  records the search mode and the equipment it was held to (`remedies.mode`,
  `remedies.declared_equipment`).

While it calculates, `flahax batch` writes progress lines to standard error, for
example `flahax batch: pH and recipe search, iteration 13/60`: each new stage at
once, then at most one line a second. Standard output, the summary and the sheets
do not change; `--quiet` turns the lines off. The interactive `flahax mix` shows the
same stage next to its spinner. There is no time limit: the search stops by its own
iteration and step counts. Measured on 2026-12-09 (Windows 11 desktop, CPython
3.14), the 13 packaged formulas took 1 to 23 s each with reverse-osmosis water
(median about 6 s), where the pH and recipe search does most of its work, and 3 to
7 s with a hard well water.

All options are listed in [batch report, sheet and tanks](reading-results.md).


For a complete reviewed profile with root-zone feedback, uncertainty and
rounded stock delivery, follow the [1,000 L Appendix I walkthrough](sonneveld-appendix-i.md).
The `--sonneveld-targets` option below takes only the design object, not that
walkthrough's full TUI import profile.

### Generate a feed target with Sonneveld A–D

Use `--sonneveld-targets design.json` as the batch target source. The example
below reproduces the recirculating tomato target design in [Sonneveld et al.,
Appendix I](https://ishs.org/ishs-article/481_38/). Keep the source-water
analysis in the separate `--water` input. To review the target design before
formulating, run `flahax batch --sonneveld-targets design.json --preview-targets`.

```json
{
  "baseline_mmol_l": {
    "N_NH4": 1, "K": 6.5, "Ca": 2.75, "Mg": 1,
    "N_NO3": 10.75, "P": 1.25, "S": 1.5,
    "Fe": 0.015, "Mn": 0.010, "Zn": 0.004,
    "B": 0.020, "Cu": 0.00075, "Mo": 0.0005
  },
  "adjustments_mmol_l": {"K": 2, "N_NH4": 0.5, "B": 0.010},
  "irrigation_ec_ds_m": 1.8
}
```

Use mmol/L for every entry, including the trace elements. For example,
20 micromol/L boron is 0.020 mmol/L. Declare all seven macronutrient ions in the
baseline. `P` is the analytical phosphate amount, counted as H₂PO₄⁻ for
charge design, and `S` is sulfate. Corrections are signed increments. When the
holdbacks for ammonium and phosphate change, the remaining ions in their
group rescale to preserve charge. The EC step scales the same groups to the
paper's empirical charge budget while retaining ammonium, phosphate and trace
levels. Optional `minimum_mmol_l` entries constrain the result in Column D. A
conflicting minimum names the affected nutrient.

The batch uses Column D at full precision, in elemental mg/L with both
nitrogen forms expressed as N. The JSON result contains A–D, charge totals
and the exact targets used. The input EC sets the paper's design strength.
The batch pH and modeled or measured EC are separate quantities. Use a feed
baseline appropriate to the crop and growing system. Root-zone measurements
can inform corrections chosen by the grower.

#### Use a root-zone sample to review the next feed

Add `root_zone_feedback` to the same design JSON. The following measurements
are illustrative. Use the nutrient concentrations from your root-zone sample
and the guide values for your crop and growing system.

```json
{
  "sample_id": "tomato-bed-1",
  "sampled_on": "2026-11-17",
  "measured_mmol_l": {"K": 6.5, "Ca": 10.2, "Mg": 4.0},
  "guide_mmol_l": {"K": 8.0, "Ca": 10.0, "P": 1.0}
}
```

1. Enter the proposed changes in `adjustments_mmol_l` and run the design with
   `--preview-targets`. The preview shows measured minus guide, unmatched
   nutrients, and the effect of the proposed changes on the full feed target.
   For example, measured K of 6.5 against a guide of 8.0 gives a root-zone
   difference of -1.5 mmol/L. The grower chooses the feed correction.
2. Review Columns A–D. When satisfied, add an `approval` object **inside**
   `root_zone_feedback` with `approved_by`, `reason`, and the exact
   `design_sha256` value from the preview.
3. Run the normal batch with the approved design and a separate source-water
   analysis. Changing the sample, guide values, or feed design requires a fresh
   preview and approval. The result stores the sample, comparison, and approval
   alongside the targets it used.
### Rounded volumetric doses

Pass `--volumetric-stocks dosing.json` when some fertilizer doses are measured
from separately prepared stocks. Use the exact names from the product records.
The batch first selects a pH-adjusted recipe, then verifies the quantities on the
rounded preparation sheet. The following settings are illustrative for the
1,000 L Sonneveld copper example.

```json
{
  "stock": {
    "basis": "product_mass",
    "carrier": "demineralized_water",
    "concentrations_g_l": {"copper sulfate pentahydrate": 1.0},
    "density_kg_l": {"copper sulfate pentahydrate": [0.998, 1.002]},
    "concentration_relative_error": 0.0003,
    "dose_error_ml": 0.05,
    "dose_decimals": 2
  },
  "dry_mass_decimals": 3,
  "reagent_volume_decimals": 2,
  "nutrient_tolerance_percent": 0.1,
  "ph_tolerance": 0.002
}
```

The stock carrier replaces an equal volume of source water in the calculation.
The model retains the declared final solvent mass. The JSON result includes
the rounded doses, bounds on analytical nutrients, sampled pH, estimated EC
and the nominal saturation screen. The supplied nutrient ceilings still apply.
The printable sheet gives the rounded quantities to review. If the first sheet
misses a check, the batch can try adjacent dispensing increments and declared
stock strengths. Set `alternative_stock_concentrations_g_l` to a map from
stocked product names to lists of additional strengths. The search is bounded.
Set `nutrient_ceiling_reserve` to `0.05` to leave 5% headroom below each declared
nutrient ceiling in this rounded preparation check.

Use the optional `uncertainty` object to supply measured preparation bounds.
`dry_product_error_g` and `dry_product_assay_relative_error` are maps keyed by
dry product name. The latter applies the declared relative error uniformly to
that product's disclosed components. `reagent_mass_error_g` and
`reagent_volume_error_ml` describe dispensing error.
`reagent_mass_fraction_bounds` and `reagent_density_kg_l_bounds` are
two-element intervals for the liquid reagent. Use separately prepared stocks.
Stock dissolution, concentrate stability, and the actual mixed batch require
physical validation.
FlahaX writes three files into the new folder:
- `batch-sheet.html`: one printable page for the person mixing;
- `report.html`: the full report with charts;
- `summary.json`: the same numbers, for your records or other software.

The command's exit code is 0 for a ready recipe or one that needs review, and 3
for a blocked recipe. A preparation that does not fit your equipment does not change it. A run whose formulation cannot meet a target, with no other
stage blocking it, ends **Requires review** (exit 0) and reports each shortfall.

## Step 4. Read the batch sheet

Read it from top to bottom before you weigh anything.

1. **The status box.**

   | Status | Meaning |
   |---|---|
   | **Calculation complete, not physically validated** | Every target is met, every declared maximum holds and the model covers the recipe; physical validation remains separate. |
   | **Requires review** | Review the stated evidence and conditions; this status alone does not approve mixing. |
   | **Not usable as planned** | The sheet says why: usually a limit your water already breaks. A mineral that would precipitate, or no acid or base that reaches the pH, is a review reason, not a block. |

   Below the box, the status matrix lists a line per cell with findings (target fit, chemical
   stability, model basis) and always a **Preparation** line: fits your equipment, not verified, or
   does not fit, with what is needed.

2. **Quantities and assignments.** Product mass follows final batch volume. A blocked
   sheet labels these as diagnostic and offers no preparation boxes. Assignments respect
   separation constraints: micronutrients and calcium in tank A, the phosphates and
   magnesium sulfate in tank B. If more than two tanks would be needed, the sheet names
   the pair and the rule. Each product's single-product solubility check and the
   unassessed mixed tank remain visible.

3. **pH.** Read the selected or rejected reagent diagnosis. Blocked quantities are not
   instructions to add a reagent.

4. **Limits.** Each maximum you declared, with the final concentration from
   your laboratory values and the decision. If you declared none, the sheet
   says so and names the assumed ammonium and sodium amounts listed in the
   status box as the only ones that apply, or says that none are assumed
   when there are none.

5. **Read before mixing.** Every warning and review reason, in plain words.

6. **Scientific qualifications.** Preserve EC status, model limits and uncertainty.
   Measurement fields appear only on nonblocked sheets; a computed value is not validation.

## Worked example: tomato on a brackish well

The figures below preserve a historical run. They are not current predictions or
mixing approvals: the earlier phase-name exemptions have been retired, and EC
fit/coverage limits may also prevent a complete estimate. Re-run the command and
use its current blocked/review diagnostics; do not reuse the historical dose or
EC as an operating instruction.

The well is station 104 from Shomar et al. (2024), *Groundwater*,
doi:10.1111/gwat.13411, at measured pH 7.80: the `well.json` above. It is
very salty. The goal is a Howard Resh tomato feed that keeps sodium and
chloride under 3 mmol/L each, 68.97 mg/L Na and 106.35 mg/L Cl (De Kreij,
Voogt and Baas 2003, open systems).

**How much well water can you use?** Divide each limit by the well's
concentration. Chloride decides:
- chloride: 106.35 ÷ 1280.4 = 8.3 %;
- sodium: 68.97 ÷ 680 = 10.1 %.

Take a whole percent below the chloride figure, 8 %, and blend the rest with
RO water. The products add a little sodium (the molybdate), so check the final
value on the sheet rather than relying on this arithmetic alone.

### Historical 0.6.0 figures

The following table and quoted doses are retained publication history, not current mixing instructions.
A current run of step 3 on the packaged catalogue (Flaha Agri Tech Analysis Ver 0.0)
gives different figures; read the reasons on its sheet rather than the figures below.
Product chloride can contribute up to the explicit final chloride limit; the water-only
chloride value below is not necessarily the current final concentration.

FlahaX 0.6.0 reported the following figures:

| Tank | Product | g per 1000 L | Concentrate g/L at 1:100 |
|---|---|---:|---:|
| A | Calcium Nitrate (ag grade) | 835.5 | 83.55 |
| A | Potassium Nitrate | 147.6 | 14.76 |
| A | Iron II Sulfate (Hepahydrate) | 24.9 | 2.49 |
| A | Mn EDTA | 6.2 | 0.62 |
| A | Boric Acid | 1.7 | 0.17 |
| A | Copper Sulfate (pentahydrate) | 0.3 | 0.03 |
| A | Zinc Sulfate (Monohydrate) | 0.3 | 0.03 |
| A | Sodium Molybdate (Dihydrate) | 0.1 | 0.01 |
| B | Potassium Sulfate | 501.7 | 50.17 |
| B | Magnesium Sulfate (Heptahydrate) | 423.3 | 42.33 |
| B | Potassium Monobasic Phosphate | 220.0 | 22.00 |

- **Tanks.** There are two tanks. By FlahaX's rule magnesium sulfate shares
  tank B with the phosphate, although Yara's compatibility table says not to
  mix them: keep tank B's strength within what your supplier says dissolves,
  and check it for cloudiness.
- **Targets.** Every target is met within 1 %.
- **pH.** The blend mixes at pH 5.84, so only **1.5 mL** of 60 % nitric acid
  per 1000 L brings it to 5.8.
- **Limits.** Cl is 102.4 mg/L and Na 55.1 mg/L, both within their limits.
- **EC.** The estimate is about 2.6 mS/cm. It is experimental, so measure it.

**Historical review findings.** The old sheet listed these reasons; a
supersaturated phase is now reported as information and never blocks:
- **Ammonium.** The recipe carries 9.2 mg/L NH4-N, a nutrient you did not
  target and gave no maximum for. Check it, or declare a maximum.
- **The well analysis is 3.5 % out of charge balance.** FlahaX used it as
  measured: the imbalance is reported and carried through the pH calculation,
  and no ion (chloride or any other) is added, removed or adjusted. Your limits
  were checked on the measured 1280.4 mg/L.
- **Hydroxylapatite and MnHPO4 are supersaturated.** They are reported as information
  with the basis of their constants; only brushite, gypsum or calcite above saturation
  marks the recipe with a precipitation risk ([saturation
  indices](../developer/water-to-delivery.md#saturation-indices-and-acceptance)).
- **Iron(II) sulfate.** The recipe uses it, and in an aerated feed iron(II)
  oxidizes and settles out with some phosphate. A chelated iron is the safer
  choice. To make FlahaX use one, pass a product list without iron sulfate
  (`--products`).

**What 9 % would do.** With `--water-share 9` the sheet is **Blocked**. The
water alone brings 115.2 mg/L chloride, over the limit, whatever the
fertilizers do.

**On RO water only** (`--water ro`), the same formula needs 47 mL of nitric
acid per 1000 L: RO water has no bicarbonate, and the mix sits at pH 6.9.
Historically, without an `--acid` the sheet was blocked: no base can lower the pH;
the packaged catalogue now includes phosphoric and nitric acid. A full,
scripted version of the brackish-well example, with charts, is in the
repository (`python -m examples.tomato_report --output tomato-report`).

## Current input contracts

### Concentration basis

Water JSON can declare final solvent mass/volume or final solution density and
complete nonwater mass. See [concentration and solvent mass](../models/concentration-basis.md)
for input examples, carrier/hydrate accounting and blend assumptions. Legacy
inputs retain a reported 1 kg solvent/L assumption with unquantified uncertainty.

### Titrated total alkalinity

Use `alkalinity_meq_per_litre` in water JSON for a signed total-alkalinity
measurement, separately from `mg_per_litre`. Do not combine it with `HCO3`,
including zero. Interactive entry now stores titrations in equivalents, not
as carbon. Legacy HCO3 carbon assumptions remain explicitly reported.

The supported proton reference includes carbonate, phosphate, borate, ammonia,
sulfate and major-ion complexes. Unqualified organic/trace-metal alkalinity is
rejected. Measured zeros and fixed carbon stay fixed; no chloride does not
authorize altering the titration. The original laboratory inventory continues
to determine nutrient limits.
