# Water, nutrient targets and acid selection

Released in 0.3.1; measured-pH water balancing added in 0.4.0. This workflow
plans; it does not operate equipment or certify agronomic suitability.

## Separate inputs and separate acceptance

Crop targets and source-water contributions are nutrient concentrations in
mg/L of final working solution. For the pepper example, Ca target 104 minus
water contribution 20 gives an 84 mg/L fertilizer gap. Neither number is an
alkalinity measurement. `water={}` explicitly declares zero nutrient
contributions; omitting water is an error.

A zero nutrient target means no intentional requirement, not a prohibition on
counterions present in real fertilizers. `recommend` and `solve_weights` retain
their positive-target fit calculation and report additional fields:

- `incidentalContributions`: zero/omitted-target nutrients, actual ppm and review status.
- `limitViolations`: final ppm exceeding caller-supplied absolute maxima.
- `requiresReview`: incidental additions without a declared maximum.

Percentage deviation from zero remains `None`, not infinity or a fabricated
percentage. An explicit `maximum_concentrations={'N_NH4': 0}` does prohibit
ammonium. Without a declared maximum, incidental ammonium has no limit and is
reported for review; the optional allowance that `recommend` reports in `ammoniumLimit`
when `max_ammonium_fraction` selects it (min(10% of total N, 1.5 mmol/L), Dutch soilless
practice (De Kreij, Voogt et al.)) is not applied by default. The batch and mix commands use the same
amount differently: ammonium the products add up to it needs no declared maximum (the batch summary lists it in
`assumed_limits`), and it never limits the recipe.
The optimizer's existing objective is unchanged; maxima are post-solve checks,
not a new constrained optimization algorithm. A rejected recipe is not proof
that every alternative recipe is infeasible.

With the supplied pepper targets, twelve selected catalogue products and
water Ca 20 mg/L, the regression recipe has approximately 4.845193 mg/L NH4-N
and 0.047919 mg/L Na. Each positive target missed beyond the numerical tolerance
(1e-5 relative) is a reported deviation; the NH4-N is reported as an incidental
contribution with no declared maximum, and the Na requires review. These are catalogue-assay calculations, not a dosing
authorization. Since the 2026-10-18 catalogue correction, `Phosphoric Acid (75%)`
lists 23.706035% P (a 75% w/w aqueous product, dosed by product mass) and
Mg Nitrate is Mg(NO3)2·6H2O theory; the actual grade of each product still
requires confirmation before physical use.
See [traceable materials](../agronomist/formula-and-products.md) for supplying that grade or lot.

## Public orchestration

```python
from flahax import load_library, plan_fertilizer_workflow

library = {p['name']: p for p in load_library()['salts']}
result = plan_fertilizer_workflow(
    [library['Calcium Nitrate (ag grade)']],
    targets={'Ca': 104, 'N_NO3': 84 * 14.4 / 19, 'N_NH4': 0},
    water={'Ca': 20},
    target_ph=6.5,
)
assert result.nutrient_gap['Ca'] == 84
# N_NH4 0 is no ammonium requirement and no maximum: calcium nitrate stays eligible, and its
# NH4-N is reported for review (select the optional allowance with max_ammonium_fraction).
assert result.stages['formulation'].status == 'requires_review'
(ammonium,) = result.recommendation['incidentalContributions']
assert ammonium['symbol'] == 'N_NH4' and ammonium['assessment'] == 'requires_review'
assert ammonium['maximumPpm'] is None and result.recommendation['ammoniumLimit'] is None
assert result.stages['chemistry'].status == 'needs_input'
```

Each `WorkflowStage` exposes `status`, `value`, `required_inputs`, `error_code`
and `message`. Status is `calculated`, `requires_review`, `needs_input`, `blocked`
or `not_calculated` (the model's range is exceeded, for example an ionic strength
above 0.1 mol/kg). Any other status is refused when the stage is made. A calculated
stage is not a validated hardware delivery plan.
Earlier calculated stages remain available when a later stage is blocked.

`final_volume=VolumeLitres(...)` enables batch conversion. Additional keyword
configurations are mappings:

| Configuration | Required entries | Meaning |
|---|---|---|
| `equilibrium` | `water_totals`, `water_mass_kg`, `water_analysis_id`, `temperature_c`, `phases` | Analytical component totals in mol/kg-water (carbon as `CO3-2`, 0 for carbon-free water); explicit final solvent inventory, 25 C, explicit phase list; closed carbon is the stated model condition (`carbon_boundary`, default `'closed'`, is never a declaration); optional `measured_ph` (with `alkalinity_eq_per_kg`) speciates the water at its measured pH and carries its charge imbalance instead of solving pH from charge balance |
| `acids` | `products`, `maximum_reagent_volume_litres` | Evaluate single-acid candidates; optional `preferred_product_id` forbids automatic fallback; optional `maximum_nutrient_error_percent` limits the acid's own change to each target (no default) |
| `ph_adjustment` | `products`, `maximum_reagent_volume_litres` | Plan the recipe and its pH reagent together, acid or base, with the reagent's nutrients counted as supply (see below); optional `preferred_product_id` |
| `nitric` | `reagent`, `reagent_channel_id`, `maximum_reagent_volume` | Existing assay-qualified HNO3 delivery adapter; volume is `VolumeLitres`; optional `maximum_nutrient_error_percent` limits the acid's own change to each target (no default) |
| `titration` | `water_analysis`, `curve`, `reagent`, `maximum_reagent_volume` | Existing matched-record measured-curve API; optional `maximum_nutrient_error_percent` limits the reagent's own change to each target (no default) |
| `stocks` | `injection_ratio`, `tanks`, `compatibility_rules`, `solubility_limits`, `temperature` | Existing typed stock planner, with sourced records and temperature-qualified limits |

`maximum_concentrations` is a separate top-level mapping of nutrient symbol to
maximum final mg/L. Checks include reagent nutrient contributions. Stock
compatibility calculations remain possible for an unapproved formulation;
they do not approve that formulation. A measured water titration curve is not
a measurement of the final fertilizer mixture; post-mix verification remains
mandatory. Nitric equilibrium plans with unreviewed incidental additions
cannot pass `validated_equilibrium` delivery composition.

## Measured-pH water balancing

**Two inventories, two uses (#84).** Nutrient targets and maximum
concentrations are always decided on the laboratory analysis after blending,
plus everything added (products and pH reagent), at the final volume. The
composition passed to the chemistry is the same analysis, plus the inorganic
carbon taken from a titrated alkalinity: an input to the chemistry only (pH,
speciation, saturation, EC and the reagent dose). A water analysis is taken as
measured: its charge imbalance is reported and carried, and no ion is added,
removed or adjusted to close it (decision G11).

`balance_water_analysis(totals, measured_ph=..., alkalinity_eq_per_kg=None,
phases=(), temperature_c=25, analysis_id=None, below_detection=None)`
speciates a laboratory analysis at its measured pH.

- **Zero, not measured, below detection.** A component given as 0 is a measured
  zero and is held fixed; an omitted component is not measured.
  `below_detection` records detection limits (mol/kg); those components enter
  the chemistry as 0 and are never adjusted. Inorganic carbon comes from
  `totals['CO3-2']` (0 for water measured carbon-free) or from titrated
  alkalinity (carbonate alkalinity: each carbon species counts 2 x C - H+
  relative to H2CO3, plus OH- - H+), never both; carbon not reported at all is
  `missing_carbon`.
- **As measured.** The composition is speciated at the measured pH. Its charge
  imbalance is returned as `imbalance_percent` and carried as
  `residual_charge_eq`; no imbalance size rejects the analysis, and no balance
  ion, chloride, sodium or carbonate is adjusted. If the charge closes within
  `CLOSURE_TOLERANCE` (0.0001 % of its total ionic charge, a numerical
  tolerance), `reconciliation` is `'unchanged'`; otherwise it is
  `'imbalance_reported'`. The pH solves that follow (`calculate_equilibrium_ph`
  with `residual_charge`) reproduce the residual instead of forcing zero, and the
  reagent dose is found from charge differences.
- **The record.** `analytical_totals` keeps the analysis as entered,
  `totals` the chemistry inventory; `imbalance_percent`, `residual_charge_eq`,
  `reconciliation`, `fixed`, `below_detection` and `analysis_id` record what was
  done (`balance_ion` stays `None`). `diluted(fraction)` blends it with
  ion-free water: both inventories scale and the blend's chemistry is
  recomputed; the source's measured pH stays as metadata. Blending two real
  waters needs both analyses and is not supported.

In `plan_fertilizer_workflow`, either pass the laboratory totals with
`measured_ph` (and optional `alkalinity_eq_per_kg`, `below_detection`) in the
`equilibrium` record, or pass a prepared `water_balance` record (for example a
diluted blend) instead of `water_totals`. The `water` mg/L must be the
laboratory analysis; `water_balance` together with `measured_ph` or with
different `water_totals` is rejected. The result's `water_basis` lists the
laboratory and chemistry water side by side with the imbalance. A water with
neither `HCO3` nor an alkalinity gives the chemistry stage `needs_input` ("measure
alkalinity (HCO3) of the water"), and an ionic strength above 0.1 mol/kg gives
`not_calculated`; the recipe is produced in both cases. `plan_equilibrium_delivery` takes
`analytical_water_totals` (or a `BalancedWaterAnalysis` as `water_totals`): its
nutrient rows and limits use the analysis, its dose the chemistry. A plain
mapping without it keeps its previous meaning.

Why: calculated pH from charge balance alone is extremely sensitive to
analytical error in brackish water. For Shomar et al. (2024) station 104
(measured pH 7.80), charge balance alone gives pH 3.8. Matching the measured pH
would need 9.5% less chloride, and a further 0.5% change in chloride would still
move the calculated pH by about 0.45 units. Routine analyses carry errors of
that size, so the measured pH anchors the water and the imbalance is carried as
measured instead of being turned into an invented ion adjustment.

## Calculated pH and model boundary

`calculate_equilibrium_ph(totals, phases=[], carbon_boundary='closed',
temperature_c=25, residual_charge=0.0)` solves charge balance using the existing
coupled aqueous solver, to the net charge `residual_charge` (eq/kg water; zero is
a balanced solution). It does not infer missing chloride, carbon, alkalinity,
oxidation states or balancing salts, and it needs no completeness declaration:
closed carbon, 25 °C and 1 L of solution taken as 1 kg of water are stated model
conditions in the summary. Water totals must also agree with the independently
supplied water nutrient ppm on the declared mass/volume basis. Catalogue identity, formula and assay must
match before the chemistry stage converts fertilizer doses.

The 25 C reaction set, Davies ionic-strength bound, phase allocation and
convergence errors remain enforced. `phases=[]` means aqueous-only modelling,
not proof that precipitation is impossible. Solids, or supersaturation of a
phase that forms readily at feed conditions, prevent acid-plan acceptance; see
[saturation indices and acceptance](#saturation-indices-and-acceptance). Calculated pH is restricted to [0,14], with a
charge residual of at most 1e-12 mol-charge/kg-water. The present complete
mixed reference is checked within 0.01 pH units at initial and acidified states.

Solvent mass and final volume are explicit fixed-final-inventory quantities;
include reagent carrier water in that inventory. Do not interpret them as
an arbitrary initial tank mass followed by unaccounted dilution. Gas exchange,
redox evolution, temperatures other than 25 C and concentrated-stock activity
models are not added here.

USGS documents concentration units and `pH ... charge` in the
[PHREEQC SOLUTION reference](https://water.usgs.gov/water-resources/software/PHREEQC/documentation/phreeqc3-html/phreeqc3-48.htm).
That charge-balance method does not make a nutrient-only water table complete.

## Acid candidates

The standard `plan_fertilizer_workflow` accepts **HNO3 and H3PO4 only**.
The lower-level `plan_acid_options` retains aqueous HNO3, H3PO4, H2SO4 and
C6H8O7 support for compatibility with existing scientific fixtures; sulfuric
and citric acids are not offered by the standard site workflow.
Each record supplies `id`, `source`, `revision`, `recordedAt`,
`chemicalFormula`, `massFraction` (pure acid/product mass, 0–1) and
`densityKgPerL`. Hydrated citric solids must first be represented by a defined
aqueous stock; no density or purity is guessed.

Demand is solved against the same mixed model by adding conserved nitrate,
phosphate, sulfate or citrate respectively. Citric acid is not inorganic
carbon, and its complexes remain part of the model. Commercial mass/volume
and nitrate-N/P/S additions are calculated and rescored against the crop
targets. Candidates may be accepted, rejected or require incidental review.
Only accepted candidates can be selected. Automatic ranking minimizes final
nutrient loss, with input order breaking ties; this is not a recommendation
that the lowest-loss acid is operationally or agronomically best. No acid
blending, cost optimization, handling protocol or autonomous dosing is added.

## Recipe and pH reagent together

The `acids` stage evaluates an acid against a recipe that already meets every
target, so the acid's own nitrate, phosphorus or sulfur pushes the recipe past
its targets and the plan is rejected. `ph_adjustment` plans them together:

1. The recipe is fitted without pH reagents. Acids (nitric, phosphoric,
   sulfuric, citric) are not offered as nutrient salts here: phosphoric acid
   chosen as a P source drove five shipped formulas to pH 3.0-3.4 in RO water.
2. The mixed feed is speciated at its calculated pH. Below the target it needs
   a base; above it, an acid. Products of the other direction are reported as
   `not_applicable`.
3. For each applicable product, the dose that brings the mixed feed to the
   target pH is solved on the same equilibrium model. Its nutrients (N from
   nitric acid, P from phosphoric acid, K from the bases) are counted as supply,
   like the water's, and the recipe is fitted again. This repeats until the
   recipe and the dose agree; if the recipe switches products between nearby
   doses, the two bracketing product recipes are blended. Charge balance is solved
   on each actual mixture; pH values are never interpolated. A trial that crosses
   to the opposite reagent direction bounds the search but cannot be returned as
   a plan. The final dose is independently recalculated, and nutrient rows, limits,
   source attribution and unmet-target diagnostics are rebuilt from that recipe.
   A missing charge bracket or dose disagreement reports nonconvergence.
4. Every candidate reports its dose (mol/kg water, product grams and, with a
   density, litres), nutrient contribution, recipe and target-pH state, even
   when it is rejected. A plan is selected only from accepted candidates, by
   lowest final nutrient loss.

This search is not a global joint-optimization certificate. Recipe selection can
change when the nutrient objective changes; an acid-only inventory may become
inapplicable if the new unadjusted recipe needs a base. Existing targets and
maximum concentrations remain unchanged.

A recipe that misses a target still gets a pH plan: the miss stays in the
recipe's `unmetTargets`. Bases are added as K+ with implicit hydroxide (KOH),
or with inorganic carbon (KHCO3, K2CO3) under the closed carbon boundary.
`catalogue_ph_reagents()` returns sourced records for the catalogue's three
pH-up products (Potassium Hydroxide (45% solution), Potassium Bicarbonate,
Potassium Carbonate); acids are supplied by the user with the assay and density
from the supplier's certificate. A supersaturated phase never rejects a plan; it is
reported (next section).

### Acceptable deviation ranges

`recommend(..., deviation_ranges=...)` and `plan_fertilizer_workflow(..., deviation_ranges=...)` take
`dict(percent=..., overrides={symbol: {shortage_percent | shortage_mg_per_l, excess_percent |
excess_mg_per_l}}, mode='assess' | 'require')`. The API has no default: no setting means no range.
`flahax batch` and the `flahax mix` interview apply `DEFAULT_RANGE_PERCENT` (10 %) unless told
otherwise (`flahax batch --range-percent`). A range
exists only for a positive target; an override for a nutrient with no positive target raises
`range_without_positive_target`, and a zero target is never relaxed. The result's `deviationRanges`
holds the `effective` ranges (`low`, `high`, None for an open side), the `assessment` (each nutrient
`inside`, `below` or `above`, and by how many mg/L) and, in `require` mode, a `requirement` with
status `met` or `search_incomplete`. `assess` leaves the recipe unchanged. `require` fits with each
upper bound as a hard maximum and doubles the weight of a nutrient below its lower bound, up to 24
times; a candidate that still misses is kept, `feasible` is false, the unmet nutrients are named and
nothing is widened (this is a candidate, not a proof that no recipe qualifies). In the workflow the
final recipe, with the pH reagent, is classified in `summary['deviation_ranges']`; a missed required
range asks for review. The settings are saved with the inputs.

### An acceptable pH interval

`target_ph` may be a pair `(low, high)` (a list in the JSON workflow) instead of one number. The
interval is judged against its bounds and no midpoint is used: a mix already inside it needs no
reagent (`direction` is `none`, `target_ph` is the mix's own pH), and a mix outside it is moved to
the nearest bound, the smallest change that qualifies. `PhAdjustmentPlan.interval` and
`FertilizerWorkflow.ph_interval` hold the pair, `workflow.target_ph` is the bound the plan aimed at
(None until `ph_adjustment` has run) and the summary carries `target_ph_interval` and
`ph.interval`. A zero-width interval is the point target. Only `ph_adjustment` accepts an interval:
`nitric`, `titration` and `acid_selection` plan a reagent to one pH, so they report
`unsupported_ph_interval` and choose no point. `low` above `high`, or a value outside 0 to 14, is
refused.

## Saturation indices and acceptance

A positive saturation index is a thermodynamic finding, not a precipitation rate, and
nothing in the precipitation screen refuses a candidate or a plan (decisions G12-G14).

`assess_saturation(state)` returns four keys:

- `risk`: the `(phase, SI)` of each readily forming phase above saturation, and of each
  allocated solid. The readily forming phases are `RISK_PHASES`: `CaHPO4:2H2O`
  (brushite), `Gypsum` and `Calcite`. Gypsum is there only to detect the by-product of
  bad mixing in the final solution; it is never an input, a product, a reference value
  or a remedy. A risk marks the recipe with a visible label and warning, for example
  "The recipe carries a precipitation risk: CaHPO4:2H2O SI 0.16."
- `information`: the `(phase, SI, basis)` of every other supersaturated phase, such as
  Hydroxylapatite, Goethite, MnHPO4 and Vivianite. The basis names the constant: MnHPO4 is
  "unmeasured constant (Plummer et al. 1976 program data)"; every other phase is
  "database constant (minteq.v4), not individually reviewed".
- `advisories`: "Iron(II) is held at a fixed oxidation state; in an aerated tank it
  oxidizes." appears when the solution holds Fe+2. The model gives no oxidation half-life
  and does not predict which real solids form.
- `solids`: the allocated solids by amount.

There is no `blocks` key, no evidence or applicability input, and no SI uncertainty
input. The comparison guard (1e-7) is numerical only. A phase with a non-finite SI, and
an index of negative infinity (an absent reactant), is left out.

The batch summary carries `chemistry.risk` and `chemistry.information`, and
`statuses.phase` is `requires_review` when there is a risk and `assessed` otherwise.
The pH reagent search, the acid selection and the delivery plan no longer reject a
candidate for saturation.

## Reproducible evidence

`tests/test_water_workflow.py` covers water subtraction, incidental review and
explicit maxima, calculated pH against the existing mixed PHREEQC reference,
synthetic end-to-end stock/acid planning and rejection boundaries.
`tests/test_acid_reference.py` checks four additional independent acid cases,
charge balance, component conservation, hashes and live replay.

Captures are under `tests/fixtures/phreeqc/acid_selection/{HNO3,H3PO4,H2SO4,C6H8O7}`.
Each contains input, full output, screen output, selected output and expected
JSON with hashes/provenance/tolerances. These are synthetic NaCl-background
references, not validation of every possible real-water acid combination.
Dose tolerance is 3% relative plus 1e-9 mol/kg-water, pH tolerance 0.01, and
PHREEQC charge error must not exceed 0.1%. The existing database and all prior
product/phase/failure captures are preserved.

Generate review candidates using
`python tools/acid_selection_evidence.py --output NEW_DIRECTORY`.
The destination must be new and outside the immutable historical fixture tree;
existing captures and their comparison budgets are never replaced by this command.
It uses the pinned external 3.8.6-17100 installation and temporarily merges
unchanged `minteq.v4.dat` with the existing chelate and phase extensions. No
executable or merged database is checked in.

(local-validation-2026-09-28)=
## Historical validation

Dated development checks are preserved in the
[planning validation history](../evidence/planning-validation-history.md#water-to-delivery-validation).
They record those runs only and do not establish current release validation.

See [total alkalinity and carbon inference](../models/total-alkalinity.md) for the
qualified inorganic proton reference and distinct water JSON titration field.


## Size channels and reconcile delivery

Use `size_injection_requirements` with final batch litres, or concurrently active
area in m2 times gross depth in mm, plus duration in hours. Specify each channel's
final-litres-per-stock-litre ratio and actual available prepared stock litres.
For a 120 L batch over two hours, ratios 100, 200 and 400 require 1.2, 0.6 and
0.3 L respectively; their additive carrier remainder is 117.9 L. Per-channel
flows are 0.6, 0.3 and 0.15 L/h. These numbers follow direct division and summation,
not empirical equipment performance.

Transfer each required channel volume to `plan_pump_command` using its own
calibration and inventory. Include every fertilizer channel and the separately
planned reagent channel once. A pump command's runtime is litres divided by
calibrated litres/minute. Reconcile the resulting commands with
`compose_delivery_plan` before advancing the draft.

A final-volume ratio is not a motive-water injector setting. Common-carrier
percentages use the shared carrier remainder; serial devices see different local
flows. Manufacturer operating curves, pressure differential, turndown and stock
properties remain necessary to select hardware. No contact-time, contraction or
hydraulic mixing model is supplied, and no equipment is operated.


## Canonical calculation and export identity

`plan_fertilizer_workflow` retains a `canonical_result`: an immutable JSON snapshot
of normalized inputs, complete stage values (including selected and rejected
candidates), package version and SHA-256 fingerprints of packaged Python/JSON
model sources. Its `result_id` identifies that exact calculation content.
`to_dict()` returns a detached copy. Changing the workflow after calculation or
supplying different product records to `summarize_batch` raises
`canonical_result_mismatch`; rerun the calculation with the intended inputs.

The summary retains `calculation_identity` with the calculation ID and input,
source, weighed-recipe and actual-state fingerprints. An unavailable state has
no state fingerprint. `export_identity` binds all final export fields. Batch
metadata is added before final export sealing. Report-time tank ratios, temperatures
and display metadata belong to the export identity; the calculation ID identifies
the preceding workflow snapshot. HTML, sheets and terminal views
check bound exports and reject later edits. The same calculation reference
appears in reports, sheets and the plain terminal summary. These hashes establish
content identity, not authenticity, independent review or scientific validity.

Legacy manually assembled workflows have `legacy_unverified` identity and cannot
claim a bound calculation. Synthetic presentation fixtures explicitly remove their
calculation identity; they are not production acceptance evidence. A stored export
can still be rendered on a newer installation: its identity describes its retained
calculation, whereas a live workflow rejects model-source changes before reporting.

The `statuses` mapping preserves independent formulation, chemistry, phase, pH,
EC, stock, delivery, physical and overall qualifications. Numerical convergence is
`not_reported` because the legacy recommendation does not expose a convergence
certificate; feasibility is not substituted for one. Delivery and physical
validation remain `not_validated`. Overall blocking retains the existing precedence;
no successful stage promotes an unrelated unsupported stage to success.


## Evaluate remedies without changing the original plan

Pass `remedy_options` and an explicit `max_remedy_evaluations` budget to
`plan_fertilizer_workflow`. The default budget is 20 workflow evaluations.
Each option has a unique `id`, `kind` and `changes` mapping:

- `catalogue`: `changes.products` is a bundle of product records to add to the
  supplied pool. `available: true` confirms the whole bundle is available.
  All products are fitted together, retaining permissions, targets and maxima.
  Changed assays need new record IDs; an existing record cannot be overwritten.
- `treatment`: `changes.water` supplies the treated nutrient analysis and
  `changes.equilibrium` supplies its equilibrium configuration. `evidence.source`
  and `evidence.revision` identify the supplied analysis. No removal efficiency,
  water composition or treatment performance is invented. Missing chemistry
  inputs remain unresolved even when nutrient constraints improve.
- `equipment`: `changes.stocks` supplies the complete stock-planning configuration.
  Tank capacity, separation, solubility and mixture-model qualification are
  rechecked. Additional tanks alone do not establish mixture compatibility.

Call template: supply the named records described on this page; this fragment is not a standalone example. For a complete synthetic repository example, run `python -m examples.calculated_site_planning` from the checkout.

```text
workflow = plan_fertilizer_workflow(
    available_products, targets, measured_water, target_ph,
    final_volume=VolumeLitres(100),
    remedy_options=[{
        "id": "available-bundle", "kind": "catalogue", "available": True,
        "changes": {"products": additional_available_products},
    }],
    max_remedy_evaluations=5,
)
```

`workflow.remedies.requirements` provides a next action for every unmet nutrient,
violated maximum and unfinished stage. Scoped structural proofs remain attached;
failed numerical searches never become global impossibility claims. The original
recipe and water are retained. Explicitly rerun with the chosen inputs to adopt a
scenario; there is no automatic replacement or external action.

Each option reports `potential_remedy`, `not_evaluated`, `evaluation_failed`,
`evaluated_no_resolution` or `evaluated_candidate`. An evaluated candidate resolves
at least one baseline requirement; it can still introduce or retain other issues.
Inspect `resolved_requirements`, `introduced_requirements` and
`remaining_requirements`, plus the immutable candidate `snapshot` and
`calculation_id`. These results do not imply delivery or physical approval.

**Equipment-aware search.** `available_product_search(products, on_equipment_miss=True)`
also runs when the declared equipment cannot hold the recipe: the stocks stage failed
with an error such as `too_many_tanks`, `tank_too_small` or `solubility_exceeded`, which
adds the requirement `equipment:fit`. Every candidate keeps the declared tanks, injection
ratio, temperature and separation rules; only the products change, and a candidate that
fits lists `equipment:fit` in `resolved_requirements`. Without the option nothing is
searched. `workflow.remedies.mode` records `analyze_supplied_doses` when no scenario was
evaluated and `find_suitable_doses` when one was, and `declared_equipment` records the
tanks (id and litres), injection ratio, temperature and the number of rules and limits,
so a saved result shows the equipment the search was held to. A caller that judges equipment
itself, as `flahax batch` does in its report, passes `equipment_check` to
`plan_fertilizer_workflow`: a callable that takes the workflow and returns None when the recipe
fits or `{error_code, message}`; an object with a `declaration` attribute has that record saved
as `declared_equipment` and, in the saved inputs, as `equipment_declaration`.

The search covers only the supplied scenarios and product bundles. It does not
combine separate options automatically, enumerate the whole market, prove a
minimum-cost equipment solution or select a manufacturer model. Budget skips and
conditional options make `search_incomplete` explicit. `declared_options_evaluated`
only means the supplied scenarios were attempted, not that a solution exists.

The JSON `workflow` command accepts the same option fields. Its equipment options
use the existing stock JSON shape (`final_litres_per_stock_litre`, `temperature_c`
and tanks with `id`/`capacity_litres`). Python callers use the typed stock values.


## Exact-result acceptance and saved-state schemas

`flahax.result_acceptance.accept_result(summary, actor=..., reason=...)` records
explicit consent to the exact proposal in a bound summary. It does not change
calculation statuses or waive any guard. Actor and reason are explicit caller
inputs; attribution is not authenticated. A blocked zero/hard limit stays blocked,
an unassessed EC stays unassessed, and physical validation stays separate.

The schema-version-1 acceptance record contains `scope=exact_result_proposal`,
`actor`, `reason`, a timezone-qualified `recorded_at`, `result_id` and
`export_sha256`. `verify_acceptance` rejects changed doses, inputs, state, evidence,
source identity or export metadata, including a modified export that was resealed.
Recalculation requires fresh explicit acceptance if its content differs. Hashes
identify content; they do not establish authenticity or scientific validity.

`save_result(summary, acceptance=None)` builds an archive with `schema_version=1`,
`payload={summary, acceptance}` and the payload `sha256`. Saving alone creates no
consent. `load_result` validates both the archive and its nested identities and
returns a detached payload. `Store.save('results', name, archive)` and
`Store.load('results', name)` validate the same contract. Use
`batch_cli.render_saved_result(archive)` to validate before rendering an archived
result. Historical results preserve their historical source identities; rendering
is not recalculation against the current engine.

The summary keeps `supplied_inputs`: the targets, water, volume, pH, limits, equipment and
every product record with its assay, exactly as supplied. `calculation_identity.input_sha256`
is the hash of that object, and `load_result` rejects a saved result whose inputs no longer
match it. Results saved before this field existed still load, but carry no inputs.
`saved_input_differences(saved, recalculated)` (from `flahax.result_acceptance`) lists each
input path that differs between two results as `{path, saved, recalculated}`, so a
recalculation with changes names what changed; it needs both results to carry their inputs.
The equipment the stock check used and its defaults are in `tanks`, and the search mode and
declared equipment are in `remedies`.

New saved mix sessions retain their answer fields and add `saved_state` with
`schema_version=1`, `inputs_sha256`, named-item `references` fingerprints and
package `sources` fingerprints. Execution rejects changed answers, referenced
water/formula/product/reagent files or model sources. Unknown schema versions and
malformed metadata fail explicitly. Both terminal interfaces use the shared store
and option conversion; neither grants consent automatically.

### Migrating saved sessions

Legacy answer-only sessions remain readable and rerun using current inputs. They
have no asserted historical provenance or result consent. Legacy `accepted` or
`acceptance` fields are rejected on ordinary load: they cannot become approval of
another result. No files in the user's home are migrated automatically.

After reviewing the answers and current referenced records, call
`mix_store.migrate_session(store, old_answers)` to obtain a new bound session,
then save it under a reviewed name with `store.save('sessions', name, migrated)`.
Migration discards old consent and old fingerprints; it captures current inputs,
not reconstructed history. The original dictionary/file is unchanged. Rerun the
calculation and review the new result before creating any new acceptance record.


## Public command and file contracts

`recommend` is a nutrient-fit JSON adapter: its supported keyword fields match
`recommend` in Python, with `salts` providing the product library and legacy
`allowIons`/`allowCarbonates` aliases retained. Duplicate aliases, unknown fields
and string-valued permission booleans are errors. Explicit hard maxima are passed
to the same engine. A successful calculation can still be infeasible.

The `workflow` JSON adapter accepts `salts`, `targets`, `water`, `target_ph`,
`final_volume_litres`, `stocks`, `equilibrium`, `acids`, `maximum_concentrations`,
`remedy_options` and `max_remedy_evaluations`. Other Python-only configurations
are rejected, never silently applied or approximated. Its serialized canonical
result retains the immutable `payload`; reconstruct `CanonicalResult(payload)`
to obtain its result ID. Missing chemistry stays `needs_input`.

Batch/plain mix JSON summaries and HTML outputs refer to the same canonical
calculation and export identity. Blocked outputs contain diagnostic quantities,
not preparation instructions. Saved-result archives are a separate versioned
format; raw session answers and legacy summaries do not imply acceptance. The
Python acceptance/archive functions are now top-level exports documented in the
[API inventory](../reference/api.md).

Use the user guide's command-specific exit contract: JSON calculators use zero
for a returned result, while batch/mix return three for a written blocked result.
Always inspect the result rather than using process success as an approval gate.


## Terminal lifecycle and platform validation

The full-screen adapter calls the shared saved-session validation and batch
workflow. It renders the same content-bound summary as plain mode, with no
separate formulation calculation. Modified summaries fail identity verification;
stale saved sessions fail before the workflow runs. Resize and result-navigation
paths do not change calculated state.

`Terminal` attempts screen/cursor cleanup and restores the captured console mode
on normal exit and errors. A failed entry write/flush triggers best-effort screen
cleanup while preserving the original exception. POSIX EOF terminates input
instead of repeatedly reading an empty descriptor; buffered keys are delivered
before a subsequent EOF. POSIX `termios.error` is normalized explicitly: failed
mode probing returns unavailable, failed setup attempts rollback, and failed
restoration raises a handled `OSError`. Windows uses native console keys and ANSI mode; POSIX
uses the captured termios state and cbreak input.

Run `python -m unittest tests.test_terminal tests.test_terminal_platform
 tests.test_mix_tui tests.test_mix_results` with `PYTHONPATH=src;.` on Windows
(`PYTHONPATH=src:.` on POSIX). Native Windows testing creates a hidden, isolated
child console and verifies Unicode input and mode restoration. Native POSIX
testing uses a real PTY in an isolated child session and verifies input, cbreak
mode and exception restoration. The child ignores its PTY teardown hangup so
closing the test PTY cannot terminate the test runner. Cygwin uses this POSIX path;
record its runtime explicitly rather than claiming Linux/macOS validation.
Each native check skips on the other runtime. Controlled-interface tests exercise both
adapters but are not substitutes for native-platform evidence. Record both native
runs before claiming cross-platform validation; a skipped native check remains
unverified on that host.
