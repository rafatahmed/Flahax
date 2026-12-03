# Traceable materials: identity, grade and lot

FlahaX separates **chemical identity**, supplier grade and measured lot. Some
catalogue analyses have no source document; provenance records that absence rather
than implying verification. See [mass conventions and evidence status](../models/material-mass-convention.md).
Historical evidence:
[materials identity audit](../evidence/audit/2026-10-18-materials-identity/review.md).

Catalogue size does not measure chemical
coverage or model accuracy. FlahaX's chemistry approach uses explicit
chemical identities and composition assumptions. Its raw-material catalogue
should distinguish chemical identity from supplier grade and batch assay,
with traceable specifications and impurity information. Multiple commercial
products may represent the same underlying chemical source.

A factory blend has a declared nutrient analysis, but its exact ingredients,
proportions, counterions or additives may be incomplete or undisclosed. Some
manufacturers do disclose ingredients, so this varies by product.

FlahaX stays stateless: grades and lots are passed in, never stored.

## The three layers

| Layer | Holds | Source document | Shipped? |
|---|---|---|---|
| Identity | Name, formula, hydration, ion forms (including counterions), theoretical analysis | Reference material | Yes (`load_identities()`, `identity_for_product(name)`) |
| Grade | Owning identity (or a blend declaration), supplier, product, typical/minimum/maximum analysis, impurity limits | Technical data sheet | Reference grades only; users supply their own (`make_grade`) |
| Lot | Owning grade or identity, lot number, measured assay, optional uncertainty | Certificate of analysis | No; user supplied (`make_lot`) |

A grade belongs to one identity unless it is a blend. A lot points at a grade
or directly at an identity. `resolve_material(product_name, grade=, lot=)`
returns a `ResolvedMaterial` (assay per nutrient, basis, band ends, flags,
provenance). A grade or lot that names a different identity than the product is
rejected with `material_mismatch`.

## Document-reference rule

Every grade and lot needs a document reference: `supplier`, `title`, `issued`
(ISO date), `entered` (ISO date), optional `url`, optional `sha256`
(`DocumentReference`). A record without one is rejected with
`DeliveryError('missing_document_reference')`. Reference grades may name
commercial products with attribution (decision D3); they are examples, not
endorsements.

## Analysis basis

Analyses are elemental mass % keyed by form (`N_NO3`, `N_NH4`, `N_UREA`, `P`,
`K`, `Ca`, `Mg`, `S`, `Fe`, `Mn`, `Zn`, `Cu`, `B`, `Mo`, `Na`). Oxide input
(`P2O5`, `K2O`, `CaO`, `MgO`, `SO3`) is converted at load, with factors computed
from the atomic masses in `composition.ATOMIC`; each factor is recorded in the
provenance. Total `N` is accepted on a grade and split by the identity's
theoretical form ratio. A maximum-only analysis key is rejected, because a
maximum is not an assay.

| Available | Value used | Basis recorded | Flag |
|---|---|---|---|
| Lot certificate | Measured value | `lot_measured` | |
| Grade typical | Typical | `grade_typical` | |
| Grade minimum only | Minimum | `grade_minimum` | `lower_bound_grade_assay` |
| Identity only | Theoretical analysis | `identity_theoretical` | |
| Shipped catalogue analysis | Catalogue value | `declared_catalogue` | |

Selection follows the table, per nutrient. Other flags:

- A label that differs from its compound's proportions is not flagged. A label
  states guaranteed minimums, not exact stoichiometry: chemistry uses the
  compound in the amount its limiting declared nutrient supplies, and every
  other declared nutrient's surplus is reported as not assigned to an ion
  (potassium nitrate at 13.0 % N and 38.2 % K: "label analysis differs from
  KNO₃: 1.91 % K not assigned to an ion"). The nutrient fit keeps the label.
  The grade's charge residual is recorded as information. A product without a
  defined compound (a blend such as Micro Combi Mix 2) keeps its label as
  declared.
- `lot_outside_grade_range`: a lot measured outside the grade's minimum or
  maximum, with no uncertainty stated. The certificate value is used and the
  band end is widened to include it (grade N-NO3 13.5–13.9 % with a lot at
  14.3 % gives the band 13.5–14.3 %).
- `blend_analysis_unreconciled`: see disclosed blends below.
- `assumed_composition`: a project-assumed blend, such as the 33c5df2 catalogue's
  CH - micro. The packaged Micro Combi Mix 1 and 2 are declared blends and do
  not carry it.

## Nitrogen forms in a formula

A formula declares nitrogen by form: `N_NO3` (nitrate-N), `N_NH4` (ammonium-N) and
`N_UREA` (urea-N), each in mg/L as N. Each declared form is its own target and is fitted
on its own (decision D1). Total N, the sum of the three forms, is reported as `totalN`
(target, final and difference).

Total N can also be a target, written `N` (mg/L as N), alone or with forms (decision D2):

- `N` alone is one requirement on the sum of the three forms. It imposes no form split, and
  a urea-bearing product is still not used unless the formula declares urea.
- Total N is nitrate + ammonium + urea, and urea that is not asked for is a zero
  requirement, not an unknown. `N` with a nitrate target and a positive ammonium target:
  the forms determine the total, so they are scored once and the declared total is checked
  against their sum (urea counted as declared or zero). A disagreement is an error before
  any fitting. For example `N` 150 with `N_NO3` 100 and `N_NH4` 30 is rejected, because
  100 + 30 + 0 = 130.
- `N` with other forms (for example nitrate only, or an explicit zero `N_NH4`, which asks
  for nothing): both are scored and `totalN.overlapForms` lists the forms scored beside the
  total. No other form target is invented; the selected products decide the unspecified
  forms. Forms that add up to more than `N` are an error.
- `N` is accepted in targets only, not in water, maxima or product assays.

- `N_NO3` is fitted to its declared value.
- `N_UREA` absent means 0: a declared zero, met within 1e-6 mg/L. A urea-bearing
  product is then not used.
- A positive `N_NH4` target is fitted independently. An absent or zero target
  is removed from the fitted nitrogen rows and does not prohibit ammonium.

**Ammonium allowance (optional).** If `N_NH4` is absent or zero in the targets, there is no
ammonium requirement and, by default, no ammonium maximum: the ammonium the products bring is
reported for review. The allowance is a preset you select with `max_ammonium_fraction=0.10`
(or by declaring the resulting maximum yourself): when total target nitrogen is positive it permits
up to the smaller of that share of total target nitrogen and 21.01005 mg/L as N (1.5 mmol/L), and
`ammoniumLimit` reports it with its basis. A positive ammonium target prevents the preset. An
explicit maximum supplies its own limit.

The result's practice attribution is not a crop-specific agronomic qualification.
The [2016 nutrient-solution handbook, printed p.16](https://www.nmi-agro.nl/wp-content/uploads/2020/04/160905_manual_nutrient_solutions_digital_en-8mb.pdf#page=16)
describes 5–15% ammonium and 1–1.5 mmol/L in conditional pH-management guidance.
The exact 10% default and combined minimum above are software policy.
[De Kreij et al., brochure 196 (1999), Tables 8–9](https://edepot.wur.nl/273945)
includes 1.8 mmol/L for tomato under high-pH conditions, so 1.5 mmol/L is not a
universal prohibition. Crop and growing conditions still require qualification
in #161. An allowance is not evidence that a crop needs or tolerates it.

## When a target is met

A target is met only within the precision of the calculation (decision G25): the final
value must be within 1e-5 of the target, relative (0.001 %), for a positive target, and
within 1e-6 mg/L for a declared zero; a pH is met within 1e-4 pH units. A declared zero
is a hard limit judged by the same 1e-6 mg/L everywhere: 5e-7 mg/L of urea from the
water meets it, 2e-6 mg/L breaks it and blocks the recipe. These are
numerical tolerances, validated on 2026-10-24, not agronomic ranges. They replace the
former ±1 % band.

Anything beyond them is a deviation, and every deviation is reported: the row's
difference, `unmetTargets` with its reason, and the formulation stage, which then
reads "targets missed: …" and asks for review. A missed target does not block the
recipe; only a broken declared maximum does. For Lettuce 2 (Howard Resh) with water
free of nutrients, P finishes at 49.84 mg/L for 50 (-0.323 %): under the former band
that counted as met, now it is listed.

A deviation the formulation stage accepts never stops a later stage. The pH stages
(titration, nitric acid and acid selection) judge only what their own reagent changes:
they stop when the reagent pushes a nutrient past a declared maximum, or moves a
target by more than a percent you declare (`maximum_nutrient_error_percent`, no
default).

## Using materials in calculations

`catalogue_dose_totals(..., materials=)` and `calculate_irrigation_ec(...,
materials=)` accept a mapping of product name to `ResolvedMaterial`. The
provenance (identity, grade and lot ids, documents, basis, flags, identities
hash) appears in the irrigation EC audit and in `plan_equilibrium_delivery`
audits; `calculate_irrigation_ec_from_plan` copies the plan's `materials` and
`identitiesSha256` into its own audit.

A resolved grade or lot is not the shipped product, so its `record['id']` is
distinct: `<catalogue id>+<grade_id>`, `<catalogue id>+<grade_id>+<lot_id>`,
or `<catalogue id>+lot:<lot_id>` for a lot without a grade. `record['name']`
stays the shipped product name. To formulate with a grade or blend, pass
`resolved.record` in the product list given to `recommend`. That recipe's
chemistry goes through `calculate_irrigation_ec(..., materials=)`.
`plan_equilibrium_delivery` accepts shipped catalogue products only: a recipe
carrying a resolved record fails closed with `product_chemistry_mismatch`
instead of silently using the shipped assay.

A blend grade (no identity) records `identityId: None` and
`hostProduct` (the catalogue name it is dosed under) in its provenance, and
its record has `formula: None`, so the host product's formula is never
checked against the blend's analysis.

## Delivered-nutrient band

`nutrient_band(doses_g_per_litre, materials=)` re-evaluates the *same* doses
with the nominal and band-end assays (mg/L = g/L x % x 10). The solver is never
re-run, and chemistry (pH, precipitation, EC) is reported at the nominal assay
only. A lot with stated uncertainty gives its own band; otherwise the grade's
minimum and maximum apply. An open bound (a grade with a minimum only) gives
`None` for that end. FlahaX shows the band; it does not pick a "safe" end.
For pH, precipitation and EC at the band ends, use `calculate_irrigation_ec_band`
(below).

## Undisclosed blends

A grade with `composition: "undisclosed"` has a declared analysis but unknown
ingredients and counterions.

- Mass balance (formulation) works: the declared analysis supplies nutrients.
- Any chemistry call (speciation, pH, precipitation, EC) with such a blend in
  the mix raises `DeliveryError('composition_undisclosed')`;
  `calculate_irrigation_ec` reports `not_supported` /
  `composition_undisclosed`. The blend is never dropped while the rest is
  computed.
- A `disclosed` blend lists component identities with proportions and
  proceeds through chemistry normally. Its declared analysis is reconciled
  with the components: for each declared nutrient, implied % = sum of mass
  fraction x the component's shipped catalogue assay. If |implied − declared|
  exceeds max(5 % of declared, 0.05 % points) for any nutrient, the material
  gets `blend_analysis_unreconciled` and the implied analysis is recorded in
  provenance (`blendImpliedAnalysis`). The blend is never rejected for this;
  the flag reaches the irrigation EC audit.
- An undisclosed blend is accepted by `recommend` (its record) and by
  `nutrient_band`.

(decisions)=
## Catalogue composition assumptions

- **D1:** Mg Nitrate is Mg(NO3)2.6H2O theoretical (N 10.93 %, Mg 9.48 %).
- **D2:** Chelates are their defined sodium salts (Fe-EDTA 1, Mn/Zn/Cu-EDTA 2,
  Fe-DTPA 2, Fe-o,o-EDDHA 1 sodium per formula unit). Sodium enters chemistry
  totals only; it is not added to formulation `elements`, because Na is a
  restricted ion there. The declared Micro Combi Mix 1 and 2 chelates carry
  the same sodium.
- **D3:** Reference grades may name commercial products with attribution and a
  document reference.

Phosphoric Acid (75%) now lists P 23.71 % (75 % w/w, dosed by product mass) and
borax carries the Na2B4O7.10H2O ion forms.

## Example

A data-sheet grade (stated as K2O) and a lot certificate, resolved and used in
`nutrient_band`:

```python
from flahax import make_grade, make_lot, resolve_material, nutrient_band

doc = {
    "supplier": "Example Fertilisers Ltd",
    "title": "Potassium nitrate TDS rev 3",
    "issued": "2026-03-01",
    "entered": "2026-10-19",
}
grade = make_grade(
    {
        "grade_id": "example-kno3-tds",
        "identity_id": "idn-potassium-nitrate",
        "supplier": "Example Fertilisers Ltd",
        "product": "KNO3 crystal",
        "document": doc,
        "analysis": {
            "N_NO3": {"minimum": 13.5, "typical": 13.85, "maximum": 13.9},
            "K2O": {"minimum": 45.5, "typical": 46.6, "maximum": 46.8},
        },
    }
)
lot = make_lot(
    {
        "lot_id": "L-2026-0412",
        "grade_id": "example-kno3-tds",
        "document": {
            "supplier": "Example Fertilisers Ltd",
            "title": "CoA lot L-2026-0412",
            "issued": "2026-09-30",
            "entered": "2026-10-19",
        },
        "measured": {"N_NO3": 13.85},
    }
)
material = resolve_material("Potassium Nitrate", grade=grade, lot=lot)
print("basis:", material.basis)
print("flags:", material.flags)
band = nutrient_band({"Potassium Nitrate": 0.5}, materials={"Potassium Nitrate": material})
for key, row in band["nutrients"].items():
    print(key, row)
print(band["note"])
```

Output:

```text
basis: {'N_NO3': 'lot_measured', 'K': 'grade_typical'}
flags: ()
N_NO3 {'nominal_mg_per_l': 69.25, 'minimum_mg_per_l': 67.5, 'maximum_mg_per_l': 69.5}
K {'nominal_mg_per_l': 193.4252534088641, 'minimum_mg_per_l': 188.8594212468523, 'maximum_mg_per_l': 194.25540471104807}
Band applies to nutrient amounts only; chemistry is reported at the nominal assay.
```

The lot supplies N-NO3 (`lot_measured`); K comes from the grade typical. The
lot gave no uncertainty, so the band is the grade's minimum to maximum.

## Provenance, counterion sodium and band-end chemistry

**Provenance on formulation results.** `recommend` results (and so the
workflow recommendation) attach `provenance` to every salt entry: `recordId`,
`identityId`, `analysisBasis`, `documents` and `flags`, taken from the record
that produced the salt. A record without provenance reports
`analysisBasis: "unattributed"`; a basis is never guessed. `analysisBasis` is a
string for shipped records and a per-nutrient dict for resolved materials. The
result also carries `identitiesSha256`, which pins the shipped catalogue.
`solve_weights` and `forward` use the shared nutrient inventory.

**Counterion sodium in formulation rows.** Supported formula counterion sodium
not already assayed as elemental Na (chelate sodium and the molybdate sodium of
the Micro Combi blends) enters the matrix before fitting. It affects the selected doses
and the resulting Na row, including a supplied Na target or maximum. The source
`elements` and existing eligibility/permission policy remain unchanged. A warning
identifies the selected products' counterion sodium contribution.

**Chemistry at the band ends.** `calculate_irrigation_ec_band` takes the
arguments of `calculate_irrigation_ec` and returns `nominal`, `minimum` and
`maximum` results (each with its own pH, warnings and EC) plus a `note`. The
minimum end sets every dosed product to its band minimum and the maximum end
to its band maximum.

- The ends are corner cases (every product at its minimum, or every product at
  its maximum), not statistical bounds.
- A charge residual that remains at an end is reported with that end and does not
  change its EC status.
- Each end's `audit['materials']` shows the nominal provenance; `audit['band_end']`
  tells which end it is.
- An end where any dosed product has an open band end (a shipped product has
  none) returns `not_supported` / `band_end_open`. Nothing is substituted.

```python
from flahax import make_grade, resolve_material, calculate_irrigation_ec_band
from flahax.irrigation_ec import DeclaredPureWater

doc = {
    "supplier": "Example Fertilisers Ltd",
    "title": "Potassium nitrate TDS rev 3",
    "issued": "2026-03-01",
    "entered": "2026-10-19",
}
grade = make_grade(
    {
        "grade_id": "example-kno3-tds",
        "identity_id": "idn-potassium-nitrate",
        "supplier": "Example Fertilisers Ltd",
        "product": "KNO3 crystal",
        "document": doc,
        "analysis": {
            "N_NO3": {"minimum": 13.8, "typical": 13.85, "maximum": 13.9},
            "K2O": {"minimum": 46.4, "typical": 46.6, "maximum": 46.8},
        },
    }
)
material = resolve_material("Potassium Nitrate", grade=grade)
band = calculate_irrigation_ec_band(
    {"Potassium Nitrate": 0.5},
    materials={"Potassium Nitrate": material},
    recipe_id="band-example",
    water=DeclaredPureWater("ro-1"),
    ph_mode="calculated",
    phase_policy="dissolved",
)
for end in ("minimum", "nominal", "maximum"):
    r = band[end]
    print(end, r.status, r.ec25_ms_cm, r.ph, r.audit.get("band_end"))
print(band["note"])
```

Output:

```text
minimum estimated 0.6891996081969496 6.99853852391243 minimum
nominal estimated 0.6916889540055282 6.998538702726364 None
maximum estimated 0.694137737723238 6.998538821935654 maximum
Band ends are corner cases (every product at its minimum, or every product at its maximum), not statistical bounds.
```

All three ends stay near pH 7.00. A grade's assay is converted through its identity's
ions, and a surplus those ions cannot balance (here the potassium above what the
nitrate pairs with) is not converted into the chemistry (decision G5), so no end
carries an assay charge residual. This is not a buffered-solution prediction.

## Check material contributions before fitting

The fit includes supported formula counterions, including chelate sodium. Inspect
`recommend(...)["materialInventory"]` to see each selected material's assay,
derived nutrients, conserved components and limitations. For a source record,
use `material_inventory(record)`; supply `material=resolved` for a resolved
supplier grade or lot. Check `assay_component_difference_percent` when a blend's
label and ingredients disagree. An `assay_only` result cannot qualify chemistry.
See the [inventory contract](../models/material-inventory.md).


## Current catalogue provenance

The packaged catalogue contains 30 products and 13 formulas. Of the product
records, 23 have no product-level `source` value. The catalogue-wide declaration
and analysis review do not replace a supplier certificate or a measured lot
analysis. A supplied reference is traceability information, not independent
verification of its contents. Hydration, counterions and blend composition retain
the qualifications described in [material evidence](../models/material-mass-convention.md).

The formula names below are retained catalogue attributions. They do not establish
that the current targets reproduce an original publication verbatim. Nitrogen
values are mg/L as N, shown as nitrate-N / ammonium-N.

Each formula has one state:

- **confirmed**: every stored value equals the original source, rounding aside.
- **confirmed with adaptations**: every other value equals the source; the values that differ are
  listed under [adaptation records](#adaptation-records) with the source value beside them and the reason.
- **candidate source**: no original table for the formula was found; the closest published
  formula is named and its differences are listed.

| Formula | Stored N forms | State | Original-source status |
| --- | ---: | --- | --- |
| Cucumber (Howard Resh) | 140 / 0 | confirmed with adaptations | Confirmed against the archived Resh table (see the original sources checked below): generic N140 from calcium nitrate; S150 is the lower endpoint of the original 150–250 |
| DEFAULT | 210 / 0 | confirmed with adaptations | The upstream HydroBuddy default, identical to its Hoagland row: the macronutrients of Hoagland and Arnon solution 1 rounded to whole mg/L, and its trace elements except molybdenum (0.05, source 0.01); iron 2.9 has no mg/L figure in the source. Both are adaptations |
| Hoagland solution | 210 / 0 | confirmed with adaptations | Confirmed against Hoagland and Arnon solution 1 (printed p.31): the macronutrients are its molarities rounded to whole mg/L and the trace elements are as printed. Molybdenum was 0.05 and is now the source's 0.01 ([#390](https://github.com/rafatahmed/Flahax/issues/390)); iron 2.9 has no mg/L figure in the source (adaptation) |
| Lettuce 2 (Howard Resh) | 165 / 15 | confirmed with adaptations | Confirmed against the archived Resh table; Ca, Mg and Fe are range midpoints (180–200, 40–50, 3–5); S113 is not in the original and was added |
| Lettuce General (Howard Resh) | 165 / 15 | confirmed with adaptations | Confirmed against the archived Resh table; Ca, Mg and Fe are range midpoints; S65 is not in the original and was added |
| Melons (Douglas Peckenpaugh) | 215 / 0 | confirmed with adaptations | Confirmed value by value against Peckenpaugh (2004), p.85 (page image); the page prints "Phosphate" and "Molybdate" without a mass basis, which stays unresolved |
| Pepper (Howard Resh) | 190 / 18 | confirmed with adaptations | Confirmed against the archived Resh table. Corrected in [#403](https://github.com/rafatahmed/Flahax/issues/403): the original sulfate (SO4) 360 is stored as sulfur 120.1499 (360 x 32.06 / 96.06, the conversion the water inputs use), and iron as 2.25, the midpoint of the original 1.5–3.0 |
| Strawberry Drip Irrigation (schundler.com) | 80 / 0 | confirmed with adaptations | Confirmed against the Schundler article for every element it lists (generic N80); S180 is not in the article and was added |
| Strawberry Fruiting (growing edge) | 128 / 0 | confirmed with adaptations | Confirmed value by value against *The Best of Growing Edge 3*, p.39 (page image); the page prints generic "Nitrogen" and "Molybdate" without a basis, which stays unresolved |
| Tomato (Howard Resh) | 140 / 0 | confirmed | Confirmed against the archived Resh table: N140 comes from calcium nitrate and potassium nitrate, so it is nitrate-N by source; Fe 5 from 2 g of iron chelate per 10 US gallons |
| Tomato Stage.1 - 10-14 days (Howard Resh) | 100 / 0 | candidate source | Candidate source: Resh (2022), Table 3.7, University of British Columbia 1971 formula A; original stage table not found (see the cross-check below) |
| Tomato Stage.2 - first cluster (Howard Resh) | 130 / 0 | candidate source | Candidate source: Resh (2022), Table 3.7, University of British Columbia 1971 formula B; original stage table not found (see the cross-check below) |
| Tomato Stage.3 - to plant maturity (Howard Resh) | 180 / 0 | candidate source | Candidate source: Resh (2022), Table 3.7, University of British Columbia 1971 formula C; calcium corrected from 400 to the table's 197 in [#401](https://github.com/rafatahmed/Flahax/issues/401) |

[Hoagland and Arnon, printed page 31](https://www.ars.usda.gov/ARSUserFiles/50820500/GPRG/Hoagland_WaterCultureMethodForGrowingPlantsWithoutSoil.pdf)
specifies solution 1 with 5 mmol/L potassium nitrate and 5 mmol/L calcium nitrate:
15 mmol/L nitrate-N, approximately 210 mg/L as N. With 1 mmol/L potassium phosphate and 2 mmol/L
magnesium sulfate, the stored macronutrients are its amounts rounded to whole mg/L (nitrogen 210.1,
potassium 234.6, calcium 200.4, magnesium 48.6, phosphorus 31.0, sulfur 64.1). Its trace elements are
boron 0.5, manganese 0.5, zinc 0.05, copper 0.02 and molybdenum 0.01 ppm; iron is added as a 0.5 % tartrate
solution without a ppm figure. Solution 2 has a different nitrogen split.

[Pinho et al. (2024), Methods](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0295811)
reports nitrate-N 165 and ammonium-N 15 in its lettuce experiment. The target
profile matches Lettuce General; Lettuce 2 has a different sulfur target.
This establishes the experiment's recipe; the original Resh webpage independently supports its nitrogen split but omits sulfur.

Issues #201 and [#390](https://github.com/rafatahmed/Flahax/issues/390) record the provenance audit. It is
complete: every formula is confirmed against a primary source or listed with its adaptations, and the three
staged tomato formulas have a named candidate source. An unresolved source does not establish either
correctness or an error, and does not authorize converting nitrate targets into total-N targets.

### Recovered original formula sources

Ten of the 13 current formula target profiles, including DEFAULT, numerically match
[HydroBuddy's formulation database](https://github.com/danielfppps/hydrobuddy/blob/master/formulations_win.dbf)
(blob `5232e894cd911ca7aeba6462c410e4222e814f52`). The other three, Pepper (Howard Resh),
Tomato Stage.3 and Hoagland solution, were corrected to their sources in #403, #401 and #390 and now
differ from HydroBuddy's values (sulfur 360 and iron 5; calcium 400; molybdenum 0.05). This establishes an upstream
matching record, not the scientific validity of the original attribution or proof
of the historical import mechanism.

Archived author tables provide original evidence for
[Resh cucumber](https://web.archive.org/web/20230203170159/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-cucumbers/),
[general tomato](https://web.archive.org/web/20221127114539/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-tomatoes/),
[pepper](https://web.archive.org/web/20230203165222/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-culture-peppers-ii/), and
[lettuce](https://web.archive.org/web/20230330111900/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-lettuce-production-i/).
The pepper sulfate heading differs from the catalogue's elemental sulfur heading;
this establishes a label discrepancy, not authority to silently convert the target.
The three staged tomato tables have no original stage table yet; a candidate source is in the
cross-check below.

The [original Schundler strawberry article](http://www.schundler.com/strawberries.htm)
and [Perlite Institute version](https://www.perlite.org/wp-content/uploads/2018/03/hydroponic-culture-strawberries-perlite.pdf)
provide N80 and the other listed elements but no sulfur row.
Publisher-permitted, page-indexed preview text identifies the melon table in
[Peckenpaugh, Hydroponic Solutions (2004), p.85](https://books.google.com/books?id=Wzgh9qy30KIC&jscmd=SearchWithinVolume2&q=215)
and the fruiting-strawberry table in
[The Best of Growing Edge 3, p.39](https://books.google.com/books?id=lZD95wlLhxIC&jscmd=SearchWithinVolume2&q=128).
Full page-image verification and the original mass basis of phosphate/molybdate
labels remain outstanding. Generic Nitrogen is not an explicit nitrate-N label.

### Original sources checked on 2026-11-30

Each source below was read and compared with the stored targets value by value. The two book
pages were checked as page images; the web pages are archived captures. Where a value is "added",
the source does not contain it.

| Formula | Source | Result |
| --- | --- | --- |
| Cucumber | [Resh, Hydroponic Cucumbers, archived 2023-02-03](https://web.archive.org/web/20230203170159/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-cucumbers/) | Every value matches. S is given as 150–250; 150 is stored. N140 (calcium nitrate) is generic. |
| Tomato | [Resh, Hydroponic Culture of Tomatoes, archived 2022-11-27](https://web.archive.org/web/20221127114539/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-tomatoes/), Table 1 and the note under Table 2 | Every value matches, including Fe 5. The page says tomato formulations come at three levels for commercial growers but prints only the general one. |
| Pepper | [Resh, Hydroponic Culture Peppers II, archived 2023-02-03](https://web.archive.org/web/20230203165222/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-culture-peppers-ii/), Table 1 | Matches. Sulfate (SO4) 360 was stored as sulfur 360 and iron 1.5–3.0 as 5; they are now sulfur 120.1499 and iron 2.25 ([#403](https://github.com/rafatahmed/Flahax/issues/403)). |
| Lettuce 2, Lettuce General | [Resh, Hydroponic Lettuce Production I, archived 2023-03-30](https://web.archive.org/web/20230330111900/http://howardresh.com/dr-howard-resh-hydroponic-services/hydroponic-lettuce-production-i/) | Every value matches; Ca 180–200, Mg 40–50 and Fe 3–5 are stored as midpoints. The page has no sulfur, so S113 and S65 were added. |
| Strawberry Drip Irrigation | [Schundler, Hydroponic Culture of Strawberries in Perlite](http://www.schundler.com/strawberries.htm) | Every listed element matches (N80, P45, K100, Ca200, Mg50, Fe3, B, Mn, Zn, Cu, Mo). No sulfur row, so S180 was added. |
| Melons | Peckenpaugh, *Hydroponic Solutions* (2004), p.85 | Every value matches: N215, phosphate 86, K343, Mg85, Ca175, sulfur 113, Fe6.8, Mn1.97, Zn0.25, B0.7, Cu0.07, molybdate 0.05. Labels "Phosphate" and "Molybdate" have no stated basis. |
| Strawberry Fruiting | *The Best of Growing Edge 3*, p.39 | Every value matches: N128, P58, K211, Mg40, Ca104, S54, Fe5, Mn2, Zn0.25, B0.7, Cu0.07, molybdate 0.05. Generic "Nitrogen"; "Molybdate" has no stated basis. |

### Cross-check against Resh (2022)

Howard M. Resh, *Hydroponic Food Production: A Definitive Guidebook for the Advanced Home Gardener
and the Commercial Hydroponic Grower* (2022), Table 3.7, book pages 56 and 57, lists the
composition of many published nutrient solutions in mg/L. Its columns are Ca, Mg, Na, K, N as
NH4, N as NO3, P, S, Cl, Fe, Mn, Cu, Zn, B and Mo; the sulfur column is headed "S as SO4", and
this page does not read its basis beyond that. The book has no pepper, melon or strawberry formula.
It was compared with each catalogue formula value by value on 2026-11-30. Where a row is called
confirmed or matching, the values that differ are kept beside it; no catalogue value was changed
by this comparison.

| Catalogue formula | Row in Table 3.7 (book page) | Result | Values that differ (catalogue, book) |
| --- | --- | --- | --- |
| DEFAULT, Hoagland solution | Hoagland and Snyder 1933, 1938 (56) | Confirmed | Mg 49, 48; K 235, 234 (rounding: solution 1 gives 48.6 and 234.6). Mo: Hoagland solution 0.01 and DEFAULT 0.05, book cells 0.016 and 0.01 |
| Tomato Stage.1 | University of British Columbia 1971, A (57) | Matches P and K; Ca and Mg within 2 mg/L | Ca 100, 98; Mg 20, 22; N 100 as nitrate, 80 nitrate plus 10 ammonium; S 53, 83.2; Fe 3, 2; Mn 0.8, 0.5; Cu 0.07, 0.03; Zn 0.1, 0.05; B 0.3, 0.5; Mo 0.03, 0.02 |
| Tomato Stage.2 | University of British Columbia 1971, B (57) | Matches P, K and Mg; Ca within 2 mg/L; total N equal (130 = 110 + 20) | Ca 150, 148; N stored as nitrate only; S 109, 144.3; same trace elements as Stage.1 |
| Tomato Stage.3 | University of British Columbia 1971, C (57) | Matches P, K and Ca; Mg within 1 mg/L | Mg 45, 44; N 180, 175 (145 + 30); S 144, 197.5. Calcium was stored as 400 and is now the table's 197 ([#401](https://github.com/rafatahmed/Flahax/issues/401)) |
| Lettuce 2 | Resh Lettuce, Florida 1989 and California 1993 (57) | Matches K, P, nitrate-N, S, Mn, Zn, Cu, B and Mo | Ca 190, 200; Mg 45, 40; ammonium-N 15, 25; Fe 4, 5: kept as adaptations (range midpoints on the original web page) |
| Lettuce General | none | No matching row | The closest row (Anguilla 2010) differs in several values, among them nitrate-N (165, 190) |
| Cucumber, Tomato | none | No matching row | The book's cucumber and tomato rows are other formulas (Florida 1990, Anguilla 2010); their original web tables remain the source |
| Pepper, Melons, both strawberry formulas | none | Not in this book | Unchanged: sources as recorded above |

The three tomato stage formulas match the University of British Columbia 1971 formulas in P and K
and agree within 2 mg/L in Ca (except stage 3) and Mg, which makes that table a candidate for the original stage table. It
does not settle the nitrogen basis: the book splits nitrogen into ammonium and nitrate, and the
catalogue stores nitrate only.

The original staged tomato tables were searched for in this book and on the web and were not found. The only
copies online are spreadsheets that repeat HydroBuddy's catalogue values, which are not an original, so the
three stage formulas stay *candidate source*. The two book pages print "Phosphate" (melons) and "Molybdate"
without a basis. The stored values are element P and Mo; for melons, the nutrient charge subtotal is -2.7 %
with the 86 read as phosphorus and +4.9 % if it were phosphate mass, which supports the element basis.
Both are listed below.

### Adaptation records

Every stored value that is not the source's own figure, with the source value beside it. A value that
equals its source (rounding aside) is not listed.

| Formula | Nutrient | Stored | Source value | Reason |
| --- | --- | ---: | --- | --- |
| Cucumber | S | 150 | 150–250 | lower endpoint of the original range |
| DEFAULT | Mo | 0.05 | 0.01 (Hoagland and Arnon solution 1) | the upstream HydroBuddy default value, kept |
| DEFAULT, Hoagland solution | Fe | 2.9 | no mg/L figure (0.5 % iron tartrate, 1 cc per litre about twice a week) | the upstream value; the source states no concentration |
| Lettuce 2, Lettuce General | Ca | 190 | 180–200 | midpoint of the original range |
| Lettuce 2, Lettuce General | Mg | 45 | 40–50 | midpoint of the original range |
| Lettuce 2, Lettuce General | Fe | 4 | 3–5 | midpoint of the original range |
| Lettuce 2 | S | 113 | not in the source | added; the original lists no sulfur |
| Lettuce General | S | 65 | not in the source | added; the original lists no sulfur |
| Melons | N | 215 | "Nitrogen 215", no form split | stored as nitrate-N |
| Melons | P | 86 | "Phosphate 86", no basis | stored as element P (charge subtotal -2.7 %; +4.9 % as phosphate mass) |
| Melons | Mo | 0.05 | "Molybdate 0.05", no basis | stored as Mo (about 0.03 if it were molybdate mass) |
| Pepper | S | 120.1499 | sulfate (SO4) 360 | converted to sulfur with the ion mass 96.06 ([#403](https://github.com/rafatahmed/Flahax/issues/403)) |
| Pepper | Fe | 2.25 | 1.5–3.0 | midpoint of the original range ([#403](https://github.com/rafatahmed/Flahax/issues/403)) |
| Strawberry Drip Irrigation | N | 80 | "N 80", no form split | stored as nitrate-N |
| Strawberry Drip Irrigation | S | 180 | not in the source | added; the article lists no sulfur |
| Strawberry Fruiting | N | 128 | "Nitrogen 128", no form split | stored as nitrate-N |
| Strawberry Fruiting | Mo | 0.05 | "Molybdate 0.05", no basis | stored as Mo (about 0.03 if it were molybdate mass) |
| Tomato Stage.1, 2, 3 | N | 100, 130, 180 | University of British Columbia 1971 A, B, C: nitrogen 90, 130, 175 (nitrate plus ammonium) | stored as nitrate-N |
| Tomato Stage.1, 2, 3 | S | 53, 109, 144 | 83.2, 144.3, 197.5 | basis of the source's sulfur column not stated |
| Tomato Stage.1, 2, 3 | Fe, Mn, Cu, Zn, B, Mo | 3, 0.8, 0.07, 0.1, 0.3, 0.03 | 2, 0.5, 0.03, 0.05, 0.5, 0.02 | the candidate row's trace elements differ; the stored Mn, Cu, Zn, B and Mo are those of the general tomato table, and Fe is 3 |

### Custom formulas and blends

A formula is a caller's desired nutrient concentrations, not a claim that a
publication recommends them. Custom targets need no author attribution or
catalogue match. They must use the supported nutrient keys and concentration
units. Nitrogen-form targets retain the separate fitting contract described
above; a generic total-N source must not be silently converted to nitrate-N.

Likewise, a custom product's declared analysis is sufficient for nutrient mass
accounting. Manufacturer identity and independent assay certification are not
prerequisites for that calculation. Provenance describes the evidence supplied;
it does not turn an unattributed analysis into an invalid nutrient input.

Chemical equilibrium needs the relevant ion forms, ligands, counterions and
other composition information. An elemental analysis alone does not determine
these. FlahaX uses the supported declared composition and reports its model
limits; if that information is unavailable, nutrient fitting and chemical
speciation have different capabilities. A manufacturer name cannot fill in
missing chemical information automatically.

Micro Combi Mix 2 is a custom blend. Its retained declaration uses Fe-EDTA and
boric acid alongside the other declared constituents. Matching nutrient
percentages in a manufacturer's different product neither establishes identity
nor authorizes replacing those constituents. Manufacturer sheets may be
comparators, but are not required validation evidence for this blend. Its
physical properties remain declared reference inputs rather than independently
measured mixture behavior.

The source audit above concerns the attribution of named presets only. Missing
original tables, selected range endpoints, and unexplained differences are
recorded as unresolved attribution or adaptation, not solver defects or reasons
to reject a custom formula. No target values were changed by that audit.
