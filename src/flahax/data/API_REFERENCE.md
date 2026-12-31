# FlahaX 0.7.3.dev0 - Public API reference

Generated from `flahax.__all__`, runtime signatures and source docstrings.
Do not edit this inventory by hand. Regenerate with
`PYTHONPATH=src python tools/generate_api_reference.py` (PowerShell:
`$env:PYTHONPATH="src"; python tools/generate_api_reference.py`).

Start with the [User Manual](USER_GUIDE.md) for units, complete examples,
input provenance, errors and scientific limits. This inventory is not a
substitute for the linked workflow contracts or a claim of field validation.

## Choosing an entry point

| Task | Entry point | Contract |
|---|---|---|
| Nutrient fit | `recommend`, `solve_weights` | Elemental mg/L in; product g/L out |
| Staged site workflow | `plan_fertilizer_workflow` | Explicit water; inspect every stage status |
| One mixed chemistry solve | `solve_catalogue_product_doses` | Product g/kg water; fixed pH |
| Calculated pH | `calculate_equilibrium_ph` | Complete analytical mol/kg-water totals |
| Nitric reagent volume | `plan_equilibrium_delivery` | Final solvent mass, assay and density |
| Standard acid candidates | `plan_acid_options` | Workflow restricts to nitric/phosphoric |
| Stock compatibility | `plan_stocks` | Sourced rules and solubility limits required |
| Measured titration | `plan_ph` | Matching measured curve, not inferred water chemistry |
| Approximate EC | `estimate_manufacturer_ec` | Restricted pre-acid irrigation screening |
| Calibrated EC | `plan_ec_delivery` | Matching measured profiles |
| Injector requirements | `size_injection_requirements` | Volume/flow only, not model selection |
| Calibrated delivery | `plan_pump_command`, `compose_delivery_plan` | Planning only; no hardware I/O |

## Compatibility and error handling

Only the names listed here are the top-level import surface. Submodule
helpers are not automatically public contracts. Legacy single-system kernels
remain available for compatibility and reference tests; do not combine their
independent results as a substitute for the coupled mixed solver.
Signatures show keyword-only arguments after `*`; omitted defaults do not
supply missing measured chemistry. Handle `InputError` and `DeliveryError`
as described in the manual. A returned result is not necessarily an approved
plan: inspect feasibility, stage status, residuals and warnings.

## flahax.acid_selection

### `AcidCandidate`

```text
AcidCandidate(product_id: str, formula: str, status: str, dose_molal: float | None = None, reagent_mass_g: float | None = None, reagent_volume_litres: float | None = None, nutrient_contribution: dict | None = None, rows: tuple = (), loss: float | None = None, target: object = None, error_code: str | None = None, message: str | None = None, product_record: dict | None = None, incidental_assessment: dict | None = None) -> None
```

One acid product tried for the pH target: its dose, reagent
amount, nutrient contribution and score, or the error code and
message why it was not usable.

Record fields: `product_id`, `formula`, `status`, `dose_molal`, `reagent_mass_g`, `reagent_volume_litres`, `nutrient_contribution`, `rows`, `loss`, `target`, `error_code`, `message`, `product_record`, `incidental_assessment`.

Source module: `flahax.acid_selection`. Import with `from flahax import AcidCandidate`.

### `AcidSelection`

```text
AcidSelection(candidates: tuple, selected_product_id: str | None, selection_policy: str, post_mix_measurement_required: bool = True) -> None
```

Every acid candidate tried and the selected product (None when
none fits); the pH must still be measured after mixing.

Record fields: `candidates`, `selected_product_id`, `selection_policy`, `post_mix_measurement_required`.

Source module: `flahax.acid_selection`. Import with `from flahax import AcidSelection`.

### `plan_acid_options`

```text
plan_acid_options(totals, initial_ph, target_ph, *, products, water_mass_kg, final_volume_litres, achieved, targets, maximum_reagent_volume_litres, maximum_nutrient_error_percent=None, preferred_product_id=None, phases=(), maximum_concentrations=None)
```

Rank accepted single-acid plans by nutrient loss, or respect an
explicit ID.

Products: id, source, revision, recordedAt, chemicalFormula,
massFraction (pure acid mass / aqueous product mass), densityKgPerL.
No acid blending, cost optimization, dosing execution or open-CO2
prediction is performed.

Source module: `flahax.acid_selection`. Import with `from flahax import plan_acid_options`.

## flahax.ammonia

### `AmmoniaSpeciation`

```text
AmmoniaSpeciation(total_ammoniacal_nitrogen_molal: 'float', ph: 'float', ionic_strength: 'float', ammonium_molal: 'float', ammonia_molal: 'float', ammonium_activity: 'float') -> None
```

Total ammoniacal nitrogen split into ammonium and dissolved
ammonia at a pH and ionic strength (molal).

Record fields: `total_ammoniacal_nitrogen_molal`, `ph`, `ionic_strength`, `ammonium_molal`, `ammonia_molal`, `ammonium_activity`.

Source module: `flahax.ammonia`. Import with `from flahax import AmmoniaSpeciation`.

### `ammonia_speciation`

```text
ammonia_speciation(total_ammoniacal_nitrogen_molal: 'float', ph: 'float', ionic_strength: 'float') -> 'AmmoniaSpeciation'
```

Split analytical NHx between NH4+ and neutral NH3 at fixed
pH/I.

Source module: `flahax.ammonia`. Import with `from flahax import ammonia_speciation`.

## flahax.aqueous_model

### `AcidResult`

```text
AcidResult(initial: flahax.aqueous_model.AqueousResult, target: flahax.aqueous_model.AqueousResult, nitric_acid_molal: float, post_mix_measurement_required: bool = True) -> None
```

Nitric acid needed to move a solution from its initial pH to the
target, with both solved states; the pH must still be measured
after mixing.

Record fields: `initial`, `target`, `nitric_acid_molal`, `post_mix_measurement_required`.

Source module: `flahax.aqueous_model`. Import with `from flahax import AcidResult`.

### `AqueousResult`

```text
AqueousResult(totals: dict, ph: float, ionic_strength: float, species: dict, activities: dict, saturation_indices: dict, precipitated: dict, residuals: dict, iterations: int, charge_balance: float, water_activity: float, model_limitations: tuple = (), model_domain: dict = <factory>, numerical_diagnostics: dict = <factory>) -> None
```

A solved solution: totals, pH, ionic strength, species,
activities, saturation indices, precipitated phases, residuals
and charge balance.

model_limitations identifies omitted positive ligand/metal
competition and selected profile assumptions. model_domain states
the numerical/chemical conventions; a converged result does not
establish physical applicability.

Record fields: `totals`, `ph`, `ionic_strength`, `species`, `activities`, `saturation_indices`, `precipitated`, `residuals`, `iterations`, `charge_balance`, `water_activity`, `model_limitations`, `model_domain`, `numerical_diagnostics`.

Source module: `flahax.aqueous_model`. Import with `from flahax import AqueousResult`.

## flahax.batch_summary

### `summarize_batch`

```text
summarize_batch(workflow, products, *, title, water_label, injection_ratio=100, rules=(), temperature_c=20, available_tanks=None, tank_capacities_litres=None, requested_ec_ms_cm=None, incidental_amounts=None, stock_volumes=None)
```

Plain data for a grower report and batch sheet.

``workflow`` is a ``plan_fertilizer_workflow`` result with a final
volume; ``products`` are the product records it was planned with
(they give the tank grouping its chemistry); ``rules`` are extra
``compatibilityRule`` records. When a pH plan is selected its
refitted recipe, which counts the reagent's nutrients, is the recipe
to weigh. Each concentrate is compared with that product's own
solubility value (catalogue data first, then the historical table),
per litre of stock solution. Missing or incomparable limits
require review.

``available_tanks`` and ``tank_capacities_litres`` declare the
equipment (D3). Undeclared, two tanks are assumed and the summary
says so (``available_tanks_declared`` false). Capacities are listed
in tank order, one per available tank; a tank that cannot hold its
stock volume is reported as a preparation that does not fit (the recipe
is not blocked), and the recipe and equipment are never changed to
make it fit.

Source module: `flahax.batch_summary`. Import with `from flahax import summarize_batch`.

## flahax.calculated_ec

### `estimate_manufacturer_ec`

```text
estimate_manufacturer_ec(doses_g_per_litre, *, water_ec_ms_cm=None, water_tds_ppm=None, tds_factor=None, temperature_c=25, channel='irrigation', acid_added=False)
```

Approximate EC25 = source-water EC25 + sum(dose * brochure anchor).

A no-new-measurements, pre-acid screening estimate.
Linearity/additivity are assumptions, not manufacturer validation. A
total fertilizer loading cap of 1 g/L is a conservative software
policy, NOT a validated range. No uncertainty bound or model for
concentrated A/B stocks is asserted. Unknown or disputed products
never disappear into a falsely complete total. Positive Magsul doses
return disputed_product_ec_evidence; its published value is retained
as disputed evidence, not replaced by a model prediction.

Source module: `flahax.calculated_ec`. Import with `from flahax import estimate_manufacturer_ec`.

## flahax.calculated_ph

### `calculate_equilibrium_ph`

```text
calculate_equilibrium_ph(totals, *, phases, temperature_c=25.0, carbon_boundary='closed', residual_charge=0.0)
```

Return AqueousResult at the net charge ``residual_charge`` within
the Davies domain.

``residual_charge`` (eq/kg water) is the charge the measured water
carried that no ion accounts for: the solve reproduces it instead of
forcing zero, so a measured imbalance is neither hidden nor
corrected with an invented ion (decision G11). Zero means a balanced
solution. A nutrient table alone gives no carbon: the caller
supplies the carbon inventory (``CO3-2``, zero for measured
carbon-free water). Charge adjustment changes only pH.

Source module: `flahax.calculated_ph`. Import with `from flahax import calculate_equilibrium_ph`.

## flahax.canonical_result

### `CanonicalResult`

```text
CanonicalResult(payload: str) -> None
```

Immutable JSON snapshot of inputs, source fingerprints and
completed workflow state.

Record fields: `payload`.

Source module: `flahax.canonical_result`. Import with `from flahax import CanonicalResult`.

## flahax.catalogue_chemistry

### `ProductChemistry`

```text
ProductChemistry(name: 'str', family: 'str', components: 'tuple[str, ...]', source_profile: 'str', temperature_c: 'float' = 25.0, ions: 'tuple' = ()) -> None
```

Source-versioned chemical identity; not a nutrient-assay
replacement.

Record fields: `name`, `family`, `components`, `source_profile`, `temperature_c`, `ions`.

Source module: `flahax.catalogue_chemistry`. Import with `from flahax import ProductChemistry`.

### `assert_catalogue_coverage`

```text
assert_catalogue_coverage(products: 'list[Mapping[str, object]]') -> 'None'
```

Require exact one-to-one coverage of the package fertilizer
catalogue.

Source module: `flahax.catalogue_chemistry`. Import with `from flahax import assert_catalogue_coverage`.

### `chemistry_for_product`

```text
chemistry_for_product(name: 'str') -> 'ProductChemistry'
```

Return a product's explicit equilibrium identity or fail
closed.

Source module: `flahax.catalogue_chemistry`. Import with `from flahax import chemistry_for_product`.

## flahax.competition

### `CalciumSulfateStruviteCompetition`

```text
CalciumSulfateStruviteCompetition(gypsum_si: 'float', struvite_si: 'float') -> None
```

Gypsum and struvite saturation indices in a mixed calcium,
sulfate, magnesium, ammonium and phosphate solution.

Record fields: `gypsum_si`, `struvite_si`.

Source module: `flahax.competition`. Import with `from flahax import CalciumSulfateStruviteCompetition`.

### `CarbonateCompetition`

```text
CarbonateCompetition(calcite_si: 'float', gypsum_si: 'float', struvite_si: 'float') -> None
```

Calcite, gypsum and struvite saturation indices when carbonate
competes for calcium and magnesium.

Record fields: `calcite_si`, `gypsum_si`, `struvite_si`.

Source module: `flahax.competition`. Import with `from flahax import CarbonateCompetition`.

### `calcium_sulfate_struvite_competition`

```text
calcium_sulfate_struvite_competition(calcium_activity: 'float', sulfate_activity: 'float', magnesium_activity: 'float', ammonium_activity: 'float', phosphate_activity: 'float') -> 'CalciumSulfateStruviteCompetition'
```

Compare gypsum and struvite SI at supplied free-ion
activities.

Source module: `flahax.competition`. Import with `from flahax import calcium_sulfate_struvite_competition`.

### `carbonate_competition`

```text
carbonate_competition(calcium_activity: 'float', carbonate_activity: 'float', sulfate_activity: 'float', magnesium_activity: 'float', ammonium_activity: 'float', phosphate_activity: 'float') -> 'CarbonateCompetition'
```

Compare calcite, gypsum, and struvite SI from free-ion
activities.

Source module: `flahax.competition`. Import with `from flahax import carbonate_competition`.

## flahax.composition

### `InputError`

The caller passed a profile or a salt the balance cannot use.

Source module: `flahax.composition`. Import with `from flahax import InputError`.

## flahax.conductivity

### `ECDeliveryPlan`

```text
ECDeliveryPlan(water_ec_ms_cm: float, predictions: dict, injections: dict, pump_commands: tuple, audit: dict, warnings: tuple = <factory>, post_mix_measurement_required: bool = True) -> None
```

Predicted EC, injection volumes and pump commands for an existing
recipe, with the audit record and the limits of an empirical EC
estimate.

Record fields: `water_ec_ms_cm`, `predictions`, `injections`, `pump_commands`, `audit`, `warnings`, `post_mix_measurement_required`.

Source module: `flahax.conductivity`. Import with `from flahax import ECDeliveryPlan`.

### `ECPrediction`

```text
ECPrediction(status: str, ec_ms_cm: float | None = None, profile_id: str | None = None, profile_sha256: str | None = None, error_code: str | None = None, message: str | None = None, uncertainty_ms_cm: float | None = None, uncertainty_components: dict = <factory>) -> None
```

An EC estimate in mS/cm from an irrigation profile, with its
uncertainty, or the error code and message why none was made.

Record fields: `status`, `ec_ms_cm`, `profile_id`, `profile_sha256`, `error_code`, `message`, `uncertainty_ms_cm`, `uncertainty_components`.

Source module: `flahax.conductivity`. Import with `from flahax import ECPrediction`.

### `ec_recipe_key`

```text
ec_recipe_key(stocks, channel='irrigation', *, reagent_doses_g_per_l=None)
```

Bind calibration to dose, identity, shipped assays and separate
reagents.

Changing a product, dose or included reagent requires a new profile.
Caller provenance must additionally identify commercial grades/lots
and protocol.

Source module: `flahax.conductivity`. Import with `from flahax import ec_recipe_key`.

### `plan_ec_delivery`

```text
plan_ec_delivery(stocks, *, profiles, water_source_id, water_ec_ms_cm=None, water_tds_ppm=None, tds_factor=None, reference_temperature_c=25, reagent_doses_g_per_l=None, pump_calibrations=None, available_volumes=None, as_of=None)
```

Estimate each stock and the combined final solution
independently.

The configured source must be represented by the profiles, even if
another source has the same EC. Calibration strength 1 is the
stock-plan recipe in g/L of final solution; stock strength is the
physical injection ratio. Pump plans are optional and require all
used tank calibrations/inventories.

Source module: `flahax.conductivity`. Import with `from flahax import plan_ec_delivery`.

### `water_ec25`

```text
water_ec25(*, ec_ms_cm=None, tds_ppm=None, tds_factor=None)
```

TDS is a meter-equivalent value: ppm = factor * EC in microS/cm.

No conversion of gravimetrically measured dissolved-solids mass is
implied.

Source module: `flahax.conductivity`. Import with `from flahax import water_ec25`.

## flahax.delivery_contracts

### `make_audit_record`

```text
make_audit_record(request: 'dict', *, model_version: 'str') -> 'dict'
```

Return a deterministic audit record for a validated delivery
request.

Source module: `flahax.delivery_contracts`. Import with `from flahax import make_audit_record`.

### `validate_delivery_request`

```text
validate_delivery_request(payload: 'Any') -> 'dict'
```

Validate the P0 batch-planning request envelope and its
referenced records.

Source module: `flahax.delivery_contracts`. Import with `from flahax import validate_delivery_request`.

## flahax.delivery_plan

### `DeliveryPlan`

```text
DeliveryPlan(recipe: 'FinalSolutionRecipe', stocks: 'StockPlan', ph_plan: 'PhPlan | EquilibriumPhPlan | None', commands: 'tuple[PumpCommand, ...]', audit_record: 'dict[str, Any]', warnings: 'tuple[str, ...]', state: 'str' = 'draft') -> None
```

A recipe, its stock tanks, pH plan and pump commands, with the
audit record, warnings and its approval state (``draft`` first).

Record fields: `recipe`, `stocks`, `ph_plan`, `commands`, `audit_record`, `warnings`, `state`.

Source module: `flahax.delivery_plan`. Import with `from flahax import DeliveryPlan`.

### `compose_delivery_plan`

```text
compose_delivery_plan(recipe: 'FinalSolutionRecipe', stocks: 'StockPlan', ph_plan: 'PhPlan | EquilibriumPhPlan | None', commands: 'Iterable[PumpCommand]', audit_record: 'Mapping[str, Any]', warnings: 'Iterable[str]' = ()) -> 'DeliveryPlan'
```

A draft DeliveryPlan after checking that every stage plans the
same recipe; raises DeliveryError when a stage does not match.

Source module: `flahax.delivery_plan`. Import with `from flahax import compose_delivery_plan`.

### `delivery_report`

```text
delivery_report(plan: 'DeliveryPlan') -> 'str'
```

A short plain-text summary of the plan: state, volume, tanks,
pump commands, pH target and warnings.

Source module: `flahax.delivery_plan`. Import with `from flahax import delivery_report`.

### `transition_plan`

```text
transition_plan(plan: 'DeliveryPlan', target: 'str') -> 'DeliveryPlan'
```

The plan moved to ``target`` state; raises DeliveryError when the
move is not allowed or a validated plan lacks its pH plan,
commands or clean equilibrium.

Source module: `flahax.delivery_plan`. Import with `from flahax import transition_plan`.

## flahax.delivery_quantities

### `DurationMinutes`

```text
DurationMinutes(value: 'float') -> None
```

A duration in minutes, finite and not negative.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import DurationMinutes`.

### `FinalSolutionRecipe`

```text
FinalSolutionRecipe(final_volume: 'VolumeLitres', feasible: 'bool', salts: 'tuple[SaltDose, ...]') -> None
```

A recommendation expressed for a concrete final batch volume.

``feasible`` is True when the recipe can be planned: it breaks no
declared maximum. A recipe that misses a target is still a recipe;
its deviations are reported (G25).

Record fields: `final_volume`, `feasible`, `salts`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import FinalSolutionRecipe`.

### `FlowLitresPerMinute`

```text
FlowLitresPerMinute(value: 'float') -> None
```

A flow in litres per minute, finite and above zero.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import FlowLitresPerMinute`.

### `GramsPerLitre`

```text
GramsPerLitre(value: 'float') -> None
```

A concentration in grams per litre, finite and not negative.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import GramsPerLitre`.

### `InjectionRatio`

```text
InjectionRatio(value: 'float') -> None
```

Final-solution litres produced per one litre of injected
stock.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import InjectionRatio`.

### `MassGrams`

```text
MassGrams(value: 'float') -> None
```

A mass in grams, finite and not negative.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import MassGrams`.

### `MilliEquivalentsPerLitre`

```text
MilliEquivalentsPerLitre(value: 'float') -> None
```

A concentration in milliequivalents per litre, finite and not
negative.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import MilliEquivalentsPerLitre`.

### `MilligramsPerLitre`

```text
MilligramsPerLitre(value: 'float') -> None
```

A concentration in milligrams per litre, finite and not
negative.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import MilligramsPerLitre`.

### `SolventBasis`

```text
SolventBasis(final_volume_litres: 'float', water_mass_kg: 'float') -> None
```

Final solution volume and final solvent-water mass, including
carrier/hydrate water.

Neither density nor volume alone determines solvent mass. A stated
final inventory already includes water supplied by reagents and
dissolved hydrates; never add it twice. These are accounting inputs,
not independently verified measurements. More water per litre than a
litre of solution can weigh is refused (#476, #481).

Record fields: `final_volume_litres`, `water_mass_kg`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import SolventBasis`.

### `TemperatureCelsius`

```text
TemperatureCelsius(value: 'float') -> None
```

A temperature in degrees Celsius, not below absolute zero.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import TemperatureCelsius`.

### `VolumeLitres`

```text
VolumeLitres(value: 'float') -> None
```

A volume in litres, finite and above zero.

Record fields: `value`.

Source module: `flahax.delivery_quantities`. Import with `from flahax import VolumeLitres`.

### `elemental_contribution`

```text
elemental_contribution(reagent_mass: 'MassGrams', elemental_mass_fractions: 'Mapping[str, Any]', final_volume: 'VolumeLitres') -> 'dict[str, MilligramsPerLitre]'
```

Convert a reagent's elemental mass fractions into final ppm
additions.

Source module: `flahax.delivery_quantities`. Import with `from flahax import elemental_contribution`.

### `final_solution_recipe`

```text
final_solution_recipe(recommendation: 'Mapping[str, Any]', final_volume: 'VolumeLitres') -> 'FinalSolutionRecipe'
```

Adapt a FlahaX recommendation to exact salt masses for a final
batch.

The function consumes ``result['salts']``, ``feasible`` and
``limitViolations``. The recipe can be planned unless it breaks a
declared maximum: a missed target is a reported deviation, not a
block (G25). Without a ``limitViolations`` list the ``feasible``
flag is kept as given. It does not reinterpret the solver's nutrient
balance or round doses.

Source module: `flahax.delivery_quantities`. Import with `from flahax import final_solution_recipe`.

### `rescore_weighed_recipe`

```text
rescore_weighed_recipe(products: 'list[dict]', masses: 'Mapping[str, MassGrams]', final_volume: 'VolumeLitres', targets: 'Mapping[str, Any]', water: 'Mapping[str, Any] | None' = None, *, maximum_concentrations: 'Mapping[str, Any] | None' = None) -> 'dict'
```

Recalculate nutrient results from actual masses without fitting
new doses.

``masses`` maps product IDs to weighed grams. Omitted products
contribute zero. Supply the original targets, water and effective
maxima, including any caller ammonium policy. Feasibility is
recalculated; no planned flag is inherited. This nutrient assessment
does not establish pH, stock or physical suitability.

Source module: `flahax.delivery_quantities`. Import with `from flahax import rescore_weighed_recipe`.

### `rescore_with_reagent`

```text
rescore_with_reagent(achieved: 'Mapping[str, Any]', targets: 'Mapping[str, Any]', contribution: 'Mapping[str, MilligramsPerLitre]') -> 'tuple[float, list[dict]]'
```

Add a reagent's ppm contribution and score the resulting ion
balance.

Source module: `flahax.delivery_quantities`. Import with `from flahax import rescore_with_reagent`.

## flahax.engine

### `gap_for`

```text
gap_for(targets: 'dict', water: 'dict | None' = None) -> 'dict'
```

Return target minus water in elemental mg/L, without clipping
deficits.

Missing water concentrations default to zero in this low-level
helper. Water-only symbols have a None gap; negative gaps mean water
exceeds the target, not that fertilizer can remove the excess.
Invalid nutrient maps raise InputError. This is nutrient accounting,
not an acid/base analysis.

Source module: `flahax.engine`. Import with `from flahax import gap_for`.

### `load_library`

```text
load_library() -> 'dict'
```

Salt library, water profiles, and crop formulas shipped with the
package.

Source module: `flahax.engine`. Import with `from flahax import load_library`.

### `recommend`

```text
recommend(library: 'list[dict]', targets: 'dict', water: 'dict | None' = None, *, allow_ions: 'frozenset[str] | set[str] | None' = None, allow_carbonates: 'bool' = False, ridge: 'float' = 0.0, maximum_concentrations: 'dict | None' = None, max_ammonium_fraction: 'float | None' = None, deviation_ranges: 'dict | None' = None) -> 'dict'
```

Select eligible products and fit non-negative product g/L.

Args:
    library: Product records with id, name, formula and elemental
        mass percentages in elements. Use load_library()['salts']
        deliberately.
    targets: Required nonempty elemental mg/L map; nitrogen forms
        are separate N_NO3, N_NH4 and N_UREA keys, not generic total
        N. Each form is its own requirement (decision D1): N_NO3 as
        declared, N_UREA as declared or 0 when absent, and N_NH4
        only when above 0. An absent or zero N_NH4 sets no row and
        no ban; the ammonium allowance below applies instead. Total
        N is reported in totalN as the sum of the forms, never
        fitted. For other nutrients an explicit zero prohibits
        positive contribution, unlike a missing key.
    water: Source-water elemental mg/L; omitted entries default to
        zero.
    allow_ions: Explicit exceptions to the default restricted-ion
        filter.
    allow_carbonates: Permit carbonate products in nutrient fitting
        only; this does not establish dissolution or stock
        compatibility.
    ridge: Retained compatibility argument; must be zero. Nonzero
        dose regularization raises InputError because it degrades
        target accuracy.
    maximum_concentrations: Optional hard mg/L ceilings for any
        nutrient, for example {"Cl": 70}. An ion with a positive
        ceiling is admitted like allow_ions. Untargeted nutrients
        are not penalized up to their ceiling; a fit above it is
        solved again with the ion held on the ceiling as a
        constraint, and any excess that cannot be removed is
        reported in limitViolations with feasible False. Omitted
        keeps the default.
    max_ammonium_fraction: Selects the optional ammonium allowance
        preset. Omitted (None), nothing limits incidental NH4-N: an
        absent or zero N_NH4 target is no requirement and no
        maximum. Given a number in [0, 1], and when targets declare
        no NH4-N requirement and no N_NH4 maximum is given,
        incidental NH4-N may reach this share of the total target N
        (N_NO3 + N_NH4 + N_UREA), capped at 1.5 mmol/L NH4
        (AMMONIUM_CAP_MG_PER_L, 21.01 mg/L N). AMMONIUM_FRACTION
        (0.10) is the Dutch soilless practice value (G23);
        ammoniumLimit reports the limit with its basis. A declared
        N_NH4 maximum always replaces the preset. Untargeted
        nutrients do not enter the objective.
    deviation_ranges: Optional acceptable deviation ranges for
        positive targets: ``percent`` (symmetric), ``overrides`` (a
        nutrient's ``shortage_percent``, ``shortage_mg_per_l``,
        ``excess_percent`` or ``excess_mg_per_l``) and ``mode``.
        ``assess`` (default) classifies the result against the ranges
        and changes nothing; ``require`` fits with each upper bound as
        a hard maximum and raises the weight of a nutrient below its
        lower bound, keeping the candidate and naming the unmet
        requirement if a bound is not reached. Reported as
        ``deviationRanges``. None sets no range; a range never relaxes
        a zero target or a declared maximum.

Returns:
    Dictionary containing identity-bearing salts with gramsPerLitre,
    nutrient rows, feasibility, incidental review, warnings and
    exclusions. Each salt carries provenance (recordId, identityId,
    analysisBasis, documents, flags) taken from the record that
    produced it, or analysisBasis "unattributed"; identitiesSha256
    pins the catalogue. Supported counterions are included in the
    fitting and forward nutrient inventory. materialInventory
    exposes conserved components and limitations; eligibility policy
    still uses the declared assay and explicit permissions. The raw
    grams vector follows the internal eligible/recovered product
    order, NOT necessarily the original library order. Use salts for
    product-to-dose mapping. Feasible requires every positive target
    met within the numerical tolerance (requirement_fit.met: 1e-5
    relative), satisfied zero requirements and maxima, and no
    requirement conflicts; a missed target is a deviation reported
    in rows and unmetTargets. requirementConflicts identifies
    targets above maxima and water above limits. substitutionSearch
    records supplied and attempted product IDs and whether a
    nutrient-feasible candidate was found. Recovery never expands
    the supplied inventory; exhausted search is not a global
    infeasibility certificate. This is not chemical, stock or
    operational approval.

Raises:
    InputError: Invalid targets/water or no eligible products.
        Inspect exclusions and warnings for skipped or recovered
        candidates.

Source module: `flahax.engine`. Import with `from flahax import recommend`.

### `solve_weights`

```text
solve_weights(salts: 'list[dict]', targets: 'dict', water: 'dict | None' = None, ridge: 'float' = 0.0, *, max_ammonium_fraction: 'float | None' = None) -> 'dict'
```

Fit nonnegative g/L by positive-target squared relative error.
ridge must be zero.

Nitrogen forms and the ammonium allowance follow ``recommend``: each
form is its own row, a zero N_NH4 sets no row and no ban, and no
ammonium maximum is added unless max_ammonium_fraction selects the
allowance preset: incidental NH4-N is then held within
min(max_ammonium_fraction x total target N, 1.5 mmol/L), reported in
ammoniumLimit with its basis. totalN reports the sum of the forms.

Source module: `flahax.engine`. Import with `from flahax import solve_weights`.

## flahax.equilibrium

### `CalciteCo2Equilibrium`

```text
CalciteCo2Equilibrium(ph: 'float', ionic_strength: 'float', calcium_molal: 'float', bicarbonate_molal: 'float', carbonate_molal: 'float', co2_molal: 'float', si_calcite: 'float', si_co2_gas: 'float') -> None
```

Open-CO2 calcite equilibrium at 25 °C, using the Davies model.

Record fields: `ph`, `ionic_strength`, `calcium_molal`, `bicarbonate_molal`, `carbonate_molal`, `co2_molal`, `si_calcite`, `si_co2_gas`.

Source module: `flahax.equilibrium`. Import with `from flahax import CalciteCo2Equilibrium`.

### `GypsumEquilibrium`

```text
GypsumEquilibrium(ionic_strength: 'float', free_calcium_molal: 'float', free_sulfate_molal: 'float', calcium_sulfate_molal: 'float', total_calcium_molal: 'float', total_sulfate_molal: 'float', si_gypsum: 'float', si_anhydrite: 'float') -> None
```

Pure-water gypsum equilibrium at 25 °C using Davies activities.

The supported aqueous species are free ``Ca+2`` and ``SO4-2`` plus
the neutral ``CaSO4`` ion pair. It does not include HSO4-, Mg,
phosphate, background electrolyte, or temperature correction.

Record fields: `ionic_strength`, `free_calcium_molal`, `free_sulfate_molal`, `calcium_sulfate_molal`, `total_calcium_molal`, `total_sulfate_molal`, `si_gypsum`, `si_anhydrite`.

Source module: `flahax.equilibrium`. Import with `from flahax import GypsumEquilibrium`.

### `calcite_co2_reference_values`

```text
calcite_co2_reference_values(result: 'CalciteCo2Equilibrium') -> 'dict[str, float]'
```

Map the supported kernel result to PHREEQC-fixture output
names.

Source module: `flahax.equilibrium`. Import with `from flahax import calcite_co2_reference_values`.

### `davies_gamma`

```text
davies_gamma(charge: 'int', ionic_strength: 'float') -> 'float'
```

Activity coefficient from the Davies equation at 25 °C.

Source module: `flahax.equilibrium`. Import with `from flahax import davies_gamma`.

### `gypsum_reference_values`

```text
gypsum_reference_values(result: 'GypsumEquilibrium') -> 'dict[str, float]'
```

Map the supported gypsum kernel result to fixture output
names.

Source module: `flahax.equilibrium`. Import with `from flahax import gypsum_reference_values`.

### `solve_calcite_co2_equilibrium`

```text
solve_calcite_co2_equilibrium(log_pco2: 'float', temperature_c: 'float' = 25.0) -> 'CalciteCo2Equilibrium'
```

Solve open-CO2 calcite equilibrium with charge balance and Davies
activities.

Supported domain is exactly 25 °C. The equations are mass action for
CO2, carbonic acid, water, and calcite; electroneutrality; and
iterative ionic strength/activity-coefficient consistency. It
deliberately excludes ion pairing and all other phases, so it is a
reference-tested kernel rather than a general replacement for
PHREEQC.

Source module: `flahax.equilibrium`. Import with `from flahax import solve_calcite_co2_equilibrium`.

### `solve_gypsum_equilibrium`

```text
solve_gypsum_equilibrium(temperature_c: 'float' = 25.0) -> 'GypsumEquilibrium'
```

Solve gypsum-saturated pure water at 25 °C.

For the dissolution reaction ``Gypsum = Ca+2 + SO4-2 + 2 H2O``, this
solves ``a_Ca * a_SO4 = 10**logK``. Electroneutrality gives equal
free calcium and sulfate molalities; their divalent charge gives ``I
= 4 m_free``. The neutral complex obeys ``m_CaSO4 = 10**logBeta *
a_Ca * a_SO4`` and contributes to totals but not ionic strength.
Anhydrite is evaluated at the same ion activity product. This is
deliberately a pure-water, 25 °C kernel.

Source module: `flahax.equilibrium`. Import with `from flahax import solve_gypsum_equilibrium`.

## flahax.equilibrium_delivery

### `EquilibriumPhPlan`

```text
EquilibriumPhPlan(recipe: flahax.delivery_quantities.FinalSolutionRecipe, water_analysis_id: str, water_mass_kg: float, reagent_id: str, reagent_channel_id: str, target_ph: float, equilibrium: flahax.aqueous_model.AcidResult, reagent_mass: flahax.delivery_quantities.MassGrams, reagent_volume_litres: float, nutrient_contribution: dict, loss: float, rows: tuple, audit: dict, warnings: tuple[str, ...], post_mix_measurement_required: bool = True, mode: str = 'catalogue-equilibrium-nitric', incidental_assessment: dict | None = None) -> None
```

An acid dose for the target pH, solved by equilibrium for one
recipe and water, with the reagent amount, nutrient contribution,
audit and warnings.

Record fields: `recipe`, `water_analysis_id`, `water_mass_kg`, `reagent_id`, `reagent_channel_id`, `target_ph`, `equilibrium`, `reagent_mass`, `reagent_volume_litres`, `nutrient_contribution`, `loss`, `rows`, `audit`, `warnings`, `post_mix_measurement_required`, `mode`, `incidental_assessment`.

Source module: `flahax.equilibrium_delivery`. Import with `from flahax import EquilibriumPhPlan`.

### `plan_equilibrium_delivery`

```text
plan_equilibrium_delivery(recipe, *, water_mass_kg, water_totals, water_analysis_id, initial_ph, target_ph, reagent, reagent_channel_id, maximum_reagent_volume, targets, maximum_nutrient_error_percent=None, temperature_c=25.0, phases=(), maximum_concentrations=None, analytical_water_totals=None)
```

Convert molal HNO3 into assay-qualified mass/volume and rescore
nutrients.

`water_mass_kg` is the explicitly defined final solvent inventory,
including reagent carrier water; final recipe volume is the make-up
volume. No density or g/L == g/kg approximation is made. `phases` is
the explicit equilibrium policy; positive target SI or solid
formation prohibits delivery validation.

`water_totals` drive the acid dose. Nutrient rows, target deviations
and maximum concentrations use `analytical_water_totals`, the
laboratory analysis (#84). Pass a `BalancedWaterAnalysis` as
`water_totals` and both come from it; a plain mapping without
`analytical_water_totals` is taken as the analysis itself, as
before.

Source module: `flahax.equilibrium_delivery`. Import with `from flahax import plan_equilibrium_delivery`.

## flahax.fertilizer_equilibrium

### `FertilizerEquilibrium`

```text
FertilizerEquilibrium(totals: 'FertilizerTotals', ph: 'float', ionic_strength: 'float', species: 'Mapping[str, float]', activities: 'Mapping[str, float]', saturation_indices: 'Mapping[str, float]', phase_allocations: 'tuple[PhaseAllocation, ...]') -> None
```

Species, activities, saturation indices, and equilibrium
allocations.

Record fields: `totals`, `ph`, `ionic_strength`, `species`, `activities`, `saturation_indices`, `phase_allocations`.

Source module: `flahax.fertilizer_equilibrium`. Import with `from flahax import FertilizerEquilibrium`.

### `FertilizerTotals`

```text
FertilizerTotals(calcium: 'float' = 0.0, magnesium: 'float' = 0.0, phosphate: 'float' = 0.0, carbonate: 'float' = 0.0, sulfate: 'float' = 0.0, ammonium: 'float' = 0.0, nitrate: 'float' = 0.0, potassium: 'float' = 0.0, sodium: 'float' = 0.0, chloride: 'float' = 0.0) -> None
```

Analytical molal totals for the supported 25 °C aqueous
system.

Record fields: `calcium`, `magnesium`, `phosphate`, `carbonate`, `sulfate`, `ammonium`, `nitrate`, `potassium`, `sodium`, `chloride`.

Source module: `flahax.fertilizer_equilibrium`. Import with `from flahax import FertilizerTotals`.

### `NitricAcidTargetPlan`

```text
NitricAcidTargetPlan(initial: 'FertilizerEquilibrium', target: 'FertilizerEquilibrium', nitric_acid_molal: 'float') -> None
```

Closed-carbon initial acid requirement at a requested target
pH.

Record fields: `initial`, `target`, `nitric_acid_molal`.

Source module: `flahax.fertilizer_equilibrium`. Import with `from flahax import NitricAcidTargetPlan`.

### `plan_nitric_acid_target`

```text
plan_nitric_acid_target(totals, initial_ph, target_ph, *, trace_totals=None)
```

Nitric acid adds conserved nitrate in the full mixed aqueous
model.

Source module: `flahax.fertilizer_equilibrium`. Import with `from flahax import plan_nitric_acid_target`.

### `solve_fertilizer_equilibrium`

```text
solve_fertilizer_equilibrium(totals, ph, *, allow_precipitation=True)
```

Public macro entry point; uses the same model as product/mixed
solves.

Source module: `flahax.fertilizer_equilibrium`. Import with `from flahax import solve_fertilizer_equilibrium`.

## flahax.fertilizer_workflow

### `FertilizerWorkflow`

```text
FertilizerWorkflow(recommendation: dict, water: dict, nutrient_gap: dict, target_ph: float, stages: dict = <factory>, post_mix_measurement_required: bool = True, maximum_concentrations: dict | None = None, water_basis: dict | None = None, canonical_result: flahax.canonical_result.CanonicalResult | None = None, remedies: dict = <factory>, ph_interval: tuple | None = None, deviation_ranges: dict | None = None) -> None
```

The recommendation, water, nutrient gap and pH target, with each
stage's result; the pH must still be measured after mixing.

Record fields: `recommendation`, `water`, `nutrient_gap`, `target_ph`, `stages`, `post_mix_measurement_required`, `maximum_concentrations`, `water_basis`, `canonical_result`, `remedies`, `ph_interval`, `deviation_ranges`.

Source module: `flahax.fertilizer_workflow`. Import with `from flahax import FertilizerWorkflow`.

### `WorkflowStage`

```text
WorkflowStage(status: str, value: object = None, required_inputs: tuple = (), error_code: str | None = None, message: str | None = None) -> None
```

One workflow stage: its status, value, the inputs it still needs,
or the error code and message that stopped it.

Record fields: `status`, `value`, `required_inputs`, `error_code`, `message`.

Source module: `flahax.fertilizer_workflow`. Import with `from flahax import WorkflowStage`.

### `plan_fertilizer_workflow`

```text
plan_fertilizer_workflow(salts, targets, water, target_ph, *, final_volume=None, equilibrium=None, nitric=None, titration=None, stocks=None, acids=None, maximum_concentrations=None, ph_adjustment=None, remedy_options=(), max_remedy_evaluations=20, volumetric_stocks=None, equipment_check=None, deviation_ranges=None)
```

Run available stages; expose missing inputs and rejected stages
separately.

Water nutrient mg/L is mandatory ({} explicitly denotes zero
nutrients). It is never silently promoted to a complete acid/base
analysis. Optional configurations are mappings documented in
docs/water-to-delivery.md. No stage performs external writes, mixing
or equipment operation. remedy_options declares catalogue bundles,
treated-water analyses or stock equipment alternatives. Up to
max_remedy_evaluations scenarios are re-run with unchanged
targets/limits; no candidate is adopted automatically.

ph_adjustment (products, maximum_reagent_volume_litres, optional
preferred_product_id and joint) plans the recipe and its pH reagent
together (#74): acids or bases, with the reagent's nutrients counted
as supply. It needs the equilibrium configuration and final_volume;
see ph_adjustment.plan_coupled_ph. volumetric_stocks optionally
verifies and locally refits the rounded recipe. joint requires
explicit controls, solvent_mass_kg, reagent_solvent_fractions and
maximum_reagent_mass_g. Its final solvent basis must match the
equilibrium water_mass_kg. Optional starting_points are never
accepted without verification.

Source module: `flahax.fertilizer_workflow`. Import with `from flahax import plan_fertilizer_workflow`.

## flahax.injector_sizing

### `size_injection_requirements`

```text
size_injection_requirements(*, duration_hours, channels, equipment_type, final_volume_litres=None, active_area_m2=None, gross_depth_mm=None)
```

Use final batch volume OR active irrigated area * gross depth.

Channel fields: final_litres_per_stock_litre,
available_stock_litres. Ratios use FINAL volume, not motive-water
volume; output both definitions. One mm over one m2 is one litre.
Area is the concurrently irrigated zone, not necessarily the whole
farm. Gross depth already includes losses.

Source module: `flahax.injector_sizing`. Import with `from flahax import size_injection_requirements`.

## flahax.inputs

### `DeliveryError`

```text
DeliveryError(code: 'str', message: 'str', **details)
```

A delivery-planning input failure with a stable machine-readable
code.

``details`` holds optional machine-readable facts about the failure, for example the stage,
iteration count and residual of a solver that did not converge (#348).

Source module: `flahax.inputs`. Import with `from flahax import DeliveryError`.

## flahax.irrigation_ec

### `DeclaredPureWater`

```text
DeclaredPureWater(water_id: str, kind: str = 'RO') -> None
```

EXPERIMENTAL: declared ion-free water (RO or distilled) with an
id.

Record fields: `water_id`, `kind`.

Source module: `flahax.irrigation_ec`. Import with `from flahax import DeclaredPureWater`.

### `IrrigationECResult`

```text
IrrigationECResult(status: str, ec25_ms_cm: float | None, known_species_subtotal_ms_cm: float | None, contributions_ms_cm: dict, transport_numbers: dict, missing_species: tuple, unrecorded_counterions_eq_per_kgw: float | None, assay_charge_residual: dict, reason: str | None, ph: float | None, ionic_strength: float | None, precipitated_molal: dict, warnings: tuple, audit: dict, qualifier: str = 'Model: McCleskey et al. (2012); its reported accuracy (-0.7 ± 5 %) is for natural waters, not fertilizer solutions. Measure EC after mixing.', bounded: bool = False, ec25_range_ms_cm: tuple | None = None, uncertainty_ms_cm: float | None = None, uncovered_bound_ms_cm: float | None = None, uncertainty_components: dict = <factory>) -> None
```

EXPERIMENTAL irrigation EC25 result; see
calculate_ec_from_totals.

``ec25_range_ms_cm`` is (low, high): low sums the species with a
coefficient and high adds the bound of those without. ``ec25_ms_cm``
is the single estimate only when low equals high; there is no
midpoint. Numerical, input and model uncertainty are separately
reported as unquantified; absence of a quantified uncertainty is
never zero uncertainty.

Record fields: `status`, `ec25_ms_cm`, `known_species_subtotal_ms_cm`, `contributions_ms_cm`, `transport_numbers`, `missing_species`, `unrecorded_counterions_eq_per_kgw`, `assay_charge_residual`, `reason`, `ph`, `ionic_strength`, `precipitated_molal`, `warnings`, `audit`, `qualifier`, `bounded`, `ec25_range_ms_cm`, `uncertainty_ms_cm`, `uncovered_bound_ms_cm`, `uncertainty_components`.

Source module: `flahax.irrigation_ec`. Import with `from flahax import IrrigationECResult`.

### `assay_charge_residual`

```text
assay_charge_residual(doses_g_per_kg_water: collections.abc.Mapping[str, float], *, materials=None) -> dict
```

EXPERIMENTAL: declared-form charge residual of catalogue doses.

Returns {'eq_per_kgw', 'percent'}; percent = 100 * sum(z m) / sum(|z| m),
pH-independent, computed from each product's declared ion forms.
Products in ``materials`` (resolved user grades or lots) use their
own assays, so the O5 gate tests the analysis actually dosed.

Source module: `flahax.irrigation_ec`. Import with `from flahax import assay_charge_residual`.

### `calculate_ec_from_totals`

```text
calculate_ec_from_totals(totals_molal: collections.abc.Mapping[str, float], *, solution_id: str, ph_mode: str, ph: float | None = None, phase_policy: str, phases: collections.abc.Sequence[str] = (), carbon_boundary: str = 'closed', temperature_c: float = 25.0, assay_charge_residual_eq_per_kgw: float = 0.0, assay_charge_residual_percent: float | None = None, audit_inputs: collections.abc.Mapping | None = None, residual_charge_eq_per_kgw: float = 0.0) -> flahax.irrigation_ec.IrrigationECResult
```

EXPERIMENTAL: irrigation EC25 (mS/cm) from analytical totals in
mol/kgw.

In ``ph_mode='calculated'`` the pH solve reproduces
``residual_charge_eq_per_kgw``, the charge the measured water
carries that no ion accounts for, instead of forcing zero.

kappa25 = sum(lambda_i(25 C, I) * m_i) over charged species of one speciation
(McCleskey 2012 Eq. 8) gives the low end. The high end adds |z| * 80 * m for each charged
species without a coefficient (``missing_species``), for H2PO4- /
HPO4-2 beyond the recorded fit ionic strength (Pethybridge et al.
2006 Table III, data to I = 0.014) and for the charge a supplied pH
leaves unbalanced. The result is never refused for these: status
'estimated' (low equals high, ``ec25_ms_cm`` is that value) or
'range' (``ec25_ms_cm`` is None; ``ec25_range_ms_cm`` is (low,
high); no midpoint). Only a state the activity model cannot solve
returns 'not_supported'; invalid input raises DeliveryError. The
assay residual is reported in ``assay_charge_residual`` (the
declared-form percent when ``assay_charge_residual_percent`` is
given, otherwise the residual over the speciated absolute
equivalents) and never changes the status. The audit retains
supplementaryCoefficients and phosphate_fit_max_ionic_strength.
Above the dilute fit, audit['phosphate_interpolation'] reports a
separate experimental EC range where Eiberweiser anchors apply.
It never replaces the reported range or supplies a point estimate.
Accuracy on fertilizer mixtures has not been established. The factor
80 is an assumed allowance; the range is not a confidence interval
or a guaranteed physical bound.

Source module: `flahax.irrigation_ec`. Import with `from flahax import calculate_ec_from_totals`.

### `calculate_irrigation_ec`

```text
calculate_irrigation_ec(doses_g_per_kg_water: collections.abc.Mapping[str, float], *, recipe_id: str, water: flahax.measured_water.BalancedWaterAnalysis | flahax.irrigation_ec.DeclaredPureWater, water_analysis_id: str | None = None, reagent_additions_molal: collections.abc.Mapping[str, float] | None = None, reagent_id: str | None = None, ph_mode: str, ph: float | None = None, phase_policy: str, phases: collections.abc.Sequence[str] = (), carbon_boundary: str = 'closed', temperature_c: float = 25.0, materials: collections.abc.Mapping | None = None) -> flahax.irrigation_ec.IrrigationECResult
```

EXPERIMENTAL: irrigation EC25 of a catalogue recipe in stated
water.

Water is a BalancedWaterAnalysis (with water_analysis_id) or a
DeclaredPureWater. Reagent additions are acid-base-neutral totals
(protons implicit) and are excluded from the assay residual.
``materials`` optionally maps dosed product names to
ResolvedMaterial (user grade or lot); the audit records every dosed
product's provenance under 'materials'. A blend of undisclosed
composition gives not_supported / composition_undisclosed. Accuracy
on fertilizer mixtures has not been established.

Source module: `flahax.irrigation_ec`. Import with `from flahax import calculate_irrigation_ec`.

### `calculate_irrigation_ec_band`

```text
calculate_irrigation_ec_band(doses_g_per_kg_water: collections.abc.Mapping[str, float], *, materials: collections.abc.Mapping | None = None, joint_scenarios: collections.abc.Mapping | None = None, **kwargs) -> dict
```

EXPERIMENTAL: irrigation EC25 chemistry at nominal and nutrient
band ends.

Takes the arguments of calculate_irrigation_ec. Returns ``nominal``,
``minimum`` and ``maximum`` (each an IrrigationECResult with its own
pH, warnings and EC) and a ``note``. The minimum end sets every
dosed product to its band minimum and the maximum end to its band
maximum: corner cases, not statistical bounds. An end where any
dosed product has an open band end (a shipped product has none) is
not_supported / band_end_open; nothing is substituted. Each end's
audit records ``band_end``; ``audit['materials']`` carries the
nominal provenance. An open end reports no nominal numbers (its
audit assay residual is None too). Optional joint_scenarios maps
named scenarios to complete material mappings for all dosed
products. Each mapping describes a coherent joint assay realization;
no independence, probability or statistical bounds are inferred.
Results in scenarios retain individual domain/coverage failures,
never an envelope promise.

Source module: `flahax.irrigation_ec`. Import with `from flahax import calculate_irrigation_ec_band`.

### `calculate_irrigation_ec_from_plan`

```text
calculate_irrigation_ec_from_plan(plan: flahax.equilibrium_delivery.EquilibriumPhPlan, *, phase_policy: str = 'dissolved') -> flahax.irrigation_ec.IrrigationECResult
```

EXPERIMENTAL: irrigation EC25 on an EquilibriumPhPlan's own
target state.

The plan's solved target state is used as supplied at plan.target_ph
and is never re-solved; carbon boundary is closed. A plan that
carries phases needs phase_policy='equilibrated'. Accuracy on
fertilizer mixtures has not been established.

Source module: `flahax.irrigation_ec`. Import with `from flahax import calculate_irrigation_ec_from_plan`.

### `compare_measured_ec`

```text
compare_measured_ec(prediction: flahax.irrigation_ec.IrrigationECResult, *, measured_ec25_ms_cm: float, meter_reference_temperature_c: float) -> dict
```

EXPERIMENTAL post-mix comparison: the difference or range
membership, no verdict or tolerance.

An 'estimated' prediction gives the difference from its single value;
``ec25_range_ms_cm`` and ``within_range`` are None. A 'range'
prediction has no single value, so the predicted value and both
differences are None; ``ec25_range_ms_cm`` is its range and
``within_range`` is True when the measurement lies inside it (both
ends inclusive). Neither is a pass/fail. A 'not_supported'
prediction raises incomplete_prediction.

Source module: `flahax.irrigation_ec`. Import with `from flahax import compare_measured_ec`.

## flahax.joint_problem

### `JointProblem`

```text
JointProblem(fertilizers: tuple[flahax.joint_problem.JointSource, ...], reagent: flahax.joint_problem.JointSource, targets: collections.abc.Mapping, water: collections.abc.Mapping, water_components: collections.abc.Mapping | None, final_volume_litres: float, solvent_mass_kg: float, target_ph: float, reference_charge_mol_per_kg: float, maximum_reagent_mass_g: float, maximum_concentrations: collections.abc.Mapping = <factory>, maximum_reagent_volume_litres: float | None = None, phases: tuple[str, ...] = ()) -> None
```

One fixed-target problem with one explicitly offered reagent per
candidate.

reference_charge_mol_per_kg is the declared charge/proton closure on
the same final-solvent basis; it must not be inferred from a
nutrient subtotal. Analytical nutrient totals and
dissolved/precipitated chemistry remain distinct outputs.

Record fields: `fertilizers`, `reagent`, `targets`, `water`, `water_components`, `final_volume_litres`, `solvent_mass_kg`, `target_ph`, `reference_charge_mol_per_kg`, `maximum_reagent_mass_g`, `maximum_concentrations`, `maximum_reagent_volume_litres`, `phases`.

Source module: `flahax.joint_problem`. Import with `from flahax import JointProblem`.

### `JointSource`

```text
JointSource(product_id: str, nutrients: collections.abc.Mapping, components: collections.abc.Mapping | None, solvent_fraction: float = 0.0, density_kg_per_litre: float | None = None) -> None
```

One permitted product with explicit coefficients and
solvent/density data.

None components means missing chemistry; an empty map explicitly
declares no conserved components. Solvent fraction is declared,
never inferred from assay remainder. The caller is responsible for
coefficient provenance and product roles.

Record fields: `product_id`, `nutrients`, `components`, `solvent_fraction`, `density_kg_per_litre`.

Source module: `flahax.joint_problem`. Import with `from flahax import JointSource`.

## flahax.joint_solver

### `solve_joint_problem`

```text
solve_joint_problem(problem, fertilizer_doses, reagent_dose, *, dose_steps, charge_scale, charge_tolerance, loss_tolerance, sensitivity_tolerance, trust_radius, max_iterations, max_backtracks, objective_gap_tolerance=None, stationarity_tolerance=None, active_bound_tolerance=None, sensitivity_method='finite_difference', curvature_block=False, whole_mix=False)
```

Search one immutable JointProblem from an explicitly supplied
start.

dose_steps maps every fertilizer/reagent ID to a positive g/L
finite-difference scale. trust_radius bounds the infinity norm of
steps in those scaled variables. Charge controls are mol/kg solvent;
loss_tolerance bounds the original summed squared relative nutrient
errors. sensitivity_tolerance is relative agreement of differences
at h and h/2. All controls are caller inputs, not scientific
defaults.

whole_mix optionally tries a constrained simultaneous step when
recent stationarity checks stall. Its linear model never supplies a
success certificate.

Optional objective_gap_tolerance bounds the certified absolute
objective gap, not the nutrient loss. Optional
stationarity_tolerance (relative KKT residual) and
active_bound_tolerance (distance in scaled variables) must be
supplied together. They enable local first-order stationarity, not a
minimum proof. These modes use linearized charge equality, adaptive
derivative probes and an L1 merit weight above the equality
multiplier outside charge feasibility. Feasible comparisons use
exact nutrient loss plus the signed charge multiplier term to avoid
masking progress with charge roundoff. All are opt-in caller policy.

Returns numerical_candidate only after fresh final
residual/constraint checks; accepted is always False pending
separate model/phase/acceptance qualification. Exhaustion, bad
trials, failed sensitivities and stalled local searches return
search_incomplete, never a global infeasibility or optimality claim.

Source module: `flahax.joint_solver`. Import with `from flahax import solve_joint_problem`.

## flahax.material_chemistry

### `material_chemistry`

```text
material_chemistry(record: 'Mapping', *, check: 'bool' = True) -> 'ProductChemistry'
```

The chemistry of a material record, from what it puts in the
water.

In order: (1) a ``declared_ions`` grade: its analysis (Task 4); (2)
``ions``, a mapping of ion to count per formula unit (e.g. ``{"K+":
1, "H2PO4-": 1}``), with an optional ``chelating_agent`` that turns
its metals into their complexes; (2b) the ``ion_forms`` of its
identity (``identityId``, or a single grade's ``identity_id``): the
catalogue's data; (3) ``formula``, parsed into fertilizer ions plus
hydrate water; otherwise ``material_undefined``. With ``check``, the
``elements`` of a record that is not a grade must fit its ions (the
grade's own analysis is checked by ``make_grade``).

Source module: `flahax.material_chemistry`. Import with `from flahax import material_chemistry`.

## flahax.materials

### `DocumentReference`

```text
DocumentReference(supplier: str, title: str, issued: str, entered: str, url: str | None = None, sha256: str | None = None) -> None
```

The supplier document a value comes from: title, issue and entry
dates, and optionally its URL and SHA-256.

Record fields: `supplier`, `title`, `issued`, `entered`, `url`, `sha256`.

Source module: `flahax.materials`. Import with `from flahax import DocumentReference`.

### `Grade`

```text
Grade(grade_id: str, identity_id: str | None, supplier: str, product: str, typical: dict, minimum: dict, maximum: dict, impurity_limits: dict, composition: str, components: tuple, oxide_conversions: dict, document: flahax.materials.DocumentReference, flags: tuple = (), form_split: dict = <factory>, charge_residual_percent: float | None = None, chelating_agent: str | None = None, chelating_agent_stated: bool = False) -> None
```

A supplier grade: typical, minimum and maximum analysis, impurity
limits, composition kind and its source document.

Record fields: `grade_id`, `identity_id`, `supplier`, `product`, `typical`, `minimum`, `maximum`, `impurity_limits`, `composition`, `components`, `oxide_conversions`, `document`, `flags`, `form_split`, `charge_residual_percent`, `chelating_agent`, `chelating_agent_stated`.

Source module: `flahax.materials`. Import with `from flahax import Grade`.

### `Lot`

```text
Lot(lot_id: str, grade_id: str | None, identity_id: str | None, measured: dict, uncertainty: dict, document: flahax.materials.DocumentReference, oxide_conversions: dict = <factory>) -> None
```

A measured lot: its analysis, uncertainty and certificate.

Record fields: `lot_id`, `grade_id`, `identity_id`, `measured`, `uncertainty`, `document`, `oxide_conversions`.

Source module: `flahax.materials`. Import with `from flahax import Lot`.

### `ResolvedMaterial`

```text
ResolvedMaterial(name: str, identity_id: str, record: dict, basis: dict, band_minimum: dict, band_maximum: dict, composition: str, provenance: dict, flags: tuple = (), components: tuple = (), chelating_agent: str | None = None, declared_check: flahax.materials.DeclaredCheck | None = None) -> None
```

A material ready for formulation: the record, the analysis basis
and band, composition kind, provenance and flags.

Record fields: `name`, `identity_id`, `record`, `basis`, `band_minimum`, `band_maximum`, `composition`, `provenance`, `flags`, `components`, `chelating_agent`, `declared_check`.

Source module: `flahax.materials`. Import with `from flahax import ResolvedMaterial`.

### `identity_for_product`

```text
identity_for_product(name: str) -> dict
```

Return the identity record of a catalogue product name, or fail
closed.

Source module: `flahax.materials`. Import with `from flahax import identity_for_product`.

### `load_identities`

```text
load_identities() -> dict
```

Return the cached identity records keyed by id (treat as
read-only).

Source module: `flahax.materials`. Import with `from flahax import load_identities`.

### `make_grade`

```text
make_grade(record: collections.abc.Mapping) -> flahax.materials.Grade
```

Validate a technical-data-sheet grade; oxide inputs are converted
to elemental %.

Source module: `flahax.materials`. Import with `from flahax import make_grade`.

### `make_lot`

```text
make_lot(record: collections.abc.Mapping) -> flahax.materials.Lot
```

Validate a certificate-of-analysis lot linked to exactly one
grade or one identity.

Source module: `flahax.materials`. Import with `from flahax import make_lot`.

### `nutrient_band`

```text
nutrient_band(doses_g_per_litre: collections.abc.Mapping[str, float], *, materials: collections.abc.Mapping[str, flahax.materials.ResolvedMaterial] | None = None) -> dict
```

Delivered nutrient (mg/L) at nominal and band-end assays for the
same doses.

Linear re-evaluation (mg/L = g/L x % x 10); the solver is never
called. A nutrient whose contributor has an open band end gets
``None`` for that end of the total. Products without a resolved
material use the shipped record with no band.

Source module: `flahax.materials`. Import with `from flahax import nutrient_band`.

### `resolve_material`

```text
resolve_material(product_name: str, *, grade: flahax.materials.Grade | None = None, lot: flahax.materials.Lot | None = None) -> flahax.materials.ResolvedMaterial
```

Pick each nutrient's assay: lot measured > grade typical > grade
minimum > identity theory.

With neither grade nor lot, the shipped catalogue record is used
with its declared basis. With a grade or lot, ``record['id']`` is
the catalogue id suffixed with the grade and lot ids, so a resolved
record is never mistaken for the shipped product; ``record['name']``
stays the product name. A ``declared_ions`` grade (a compound
entered from its data sheet) names the product itself; its record id
is the grade id.

Provenance separates sourceStatus (document supplied or
unattributed), assumptionStatus and atomicMassConvention.
Documentation is not independent verification of a composition,
grade or lot.

Source module: `flahax.materials`. Import with `from flahax import resolve_material`.

## flahax.measured_water

### `BalancedWaterAnalysis`

```text
BalancedWaterAnalysis(totals: dict, measured_ph: float, state: flahax.aqueous_model.AqueousResult, balance_ion: str | None, analysed_balance_ion_molal: float, balance_adjustment_molal: float, imbalance_percent: float, inorganic_carbon_molal: float, carbon_source: str, analytical_totals: dict = None, alkalinity_eq_per_kg: float | None = None, analysis_id: str | None = None, dilution_fraction: float = 1.0, phases: tuple = (), units: str = 'mol/kg water', reconciliation: str = 'unchanged', residual_charge_eq: float = 0.0, fixed: tuple = (), below_detection: dict = None, balance_ion_uncertainty_percent: float | None = None) -> None
```

A water analysis closed at its measured pH: the laboratory record
and the model, kept apart.

``analytical_totals`` are the analysis as entered (mol/kg water) and
decide every nutrient target and concentration limit. ``totals`` are
the charge-balanced model used for chemistry. ``measured_ph`` and
``alkalinity_eq_per_kg`` are source measurements; ``state`` is the
computed state of this (possibly diluted) water.
``dilution_fraction`` is the share of the source water in ion-free
water. ``residual_charge_eq`` (eq/kg water) is the charge of the
measured water at its measured pH that no ion accounts for; the pH
solves that follow reproduce it (decision G11).

Record fields: `totals`, `measured_ph`, `state`, `balance_ion`, `analysed_balance_ion_molal`, `balance_adjustment_molal`, `imbalance_percent`, `inorganic_carbon_molal`, `carbon_source`, `analytical_totals`, `alkalinity_eq_per_kg`, `analysis_id`, `dilution_fraction`, `phases`, `units`, `reconciliation`, `residual_charge_eq`, `fixed`, `below_detection`, `balance_ion_uncertainty_percent`.

Source module: `flahax.measured_water`. Import with `from flahax import BalancedWaterAnalysis`.

### `balance_water_analysis`

```text
balance_water_analysis(totals, *, measured_ph, alkalinity_eq_per_kg=None, phases=(), temperature_c=25.0, analysis_id=None, below_detection=None)
```

Speciate a water analysis at its measured pH, as measured.

``totals`` are analytical totals in mol/kg water. A component given
as 0 is a measured zero and stays zero; an omitted component is not
measured. ``below_detection`` maps components reported below
detection to their detection limit (mol/kg); they enter the
chemistry as 0, are recorded, and are never adjusted. Supply
inorganic carbon either as ``totals['CO3-2']`` (0 for explicitly
carbon-free water) or as ``alkalinity_eq_per_kg`` (titrated total
alkalinity on the supported inorganic proton reference), never both,
including an explicitly zero carbon inventory. Organic/trace-metal
alkalinity without a qualified proton reference is rejected rather
than attributed to carbonate.

The composition is speciated at the measured pH and taken as
measured. Its charge imbalance is returned as ``imbalance_percent``
and carried as ``residual_charge_eq``; no ion is adjusted to close
it and no imbalance size rejects it (decision G11). The analysis
itself is kept unchanged in ``analytical_totals`` (#84).

Source module: `flahax.measured_water`. Import with `from flahax import balance_water_analysis`.

### `carbonate_alkalinity`

```text
carbonate_alkalinity(state)
```

Carbonate alkalinity (eq/kg water) of a solved state.

Each carbon species counts 2 x carbon - H+ relative to H2CO3; OH-
and H+ count +1 and -1. Phosphate, borate and organic bases are not
included.

Source module: `flahax.measured_water`. Import with `from flahax import carbonate_alkalinity`.

### `total_alkalinity`

```text
total_alkalinity(state)
```

Supported inorganic proton balance in eq/kg solvent water.

Includes carbonate, phosphate relative to H2PO4-, borate, ammonia,
sulfate protonation, water and complexes of supported major ions.
Active species with an unqualified proton reference (including
organic ligands and trace metals) are rejected. No seawater
constants or salinity assumptions are used.

Source module: `flahax.measured_water`. Import with `from flahax import total_alkalinity`.

## flahax.mixed_equilibrium

### `MixedFertilizerEquilibrium`

```text
MixedFertilizerEquilibrium(macro: flahax.fertilizer_equilibrium.FertilizerEquilibrium, trace: flahax.trace_equilibrium.TraceEquilibrium | None, ionic_strength: float, iterations: int, aqueous: flahax.aqueous_model.AqueousResult) -> None
```

The macro and trace results of one mixed equilibrium, with the
full aqueous solution.

Record fields: `macro`, `trace`, `ionic_strength`, `iterations`, `aqueous`.

Source module: `flahax.mixed_equilibrium`. Import with `from flahax import MixedFertilizerEquilibrium`.

### `solve_mixed_fertilizer_equilibrium`

```text
solve_mixed_fertilizer_equilibrium(totals, ph, *, trace_totals=None, allow_precipitation=True)
```

The mixed equilibrium of fertilizer and optional Ch micro totals
at a pH; raises DeliveryError for the wrong types.

Source module: `flahax.mixed_equilibrium`. Import with `from flahax import solve_mixed_fertilizer_equilibrium`.

## flahax.ph_adjustment

### `PhAdjustmentPlan`

```text
PhAdjustmentPlan(target_ph: float, unadjusted_ph: float, direction: str, candidates: tuple, selected_product_id: str | None, selection_policy: str, unadjusted_recommendation: dict | None = None, post_mix_measurement_required: bool = True, unadjusted_state: object | None = None, interval: tuple | None = None) -> None
```

Every pH reagent tried and the selected one; the pH must still be
measured after mixing.

Record fields: `target_ph`, `unadjusted_ph`, `direction`, `candidates`, `selected_product_id`, `selection_policy`, `unadjusted_recommendation`, `post_mix_measurement_required`, `unadjusted_state`, `interval`.

Source module: `flahax.ph_adjustment`. Import with `from flahax import PhAdjustmentPlan`.

### `catalogue_ph_reagents`

```text
catalogue_ph_reagents()
```

Reagent records for the catalogue's sourced pH products (#75),
ready for plan_coupled_ph.

The packaged catalogue lists potassium hydroxide, bicarbonate and
carbonate to raise the pH and phosphoric and nitric acid to lower
it. A record you supply from your own supplier certificate (assay
and density) is evaluated beside them.

Source module: `flahax.ph_adjustment`. Import with `from flahax import catalogue_ph_reagents`.

### `plan_coupled_ph`

```text
plan_coupled_ph(salts, targets, water, target_ph, *, products, mix: collections.abc.Callable[[dict], flahax.aqueous_model.AqueousResult], water_mass_kg, final_volume_litres, maximum_reagent_volume_litres, preferred_product_id=None, phases=(), maximum_concentrations=None, joint=None, correct_mixed_ph=False, water_components=None, residual_charge=0.0)
```

Fit the recipe and its pH reagent together; one candidate per
offered product.

mix(recommendation) returns the mixed state (water and products,
before any reagent) at its calculated pH. Explicit joint
configuration supplies controls, final solvent mass, reagent solvent
fractions and mass caps; optional starting points are checked as
search seeds. water_components supplies the declared final-basis
water inventory; residual_charge (eq/kg water) is the charge it
carries uncancelled, the joint problem's reference charge (decision
G11). Joint mode evaluates every offered reagent unless
correct_mixed_ph restricts the search to the initial mix's
correction direction. Each fit independently calculates final pH.
Legacy mode retains directional fitting, with bounded zero-reagent
recovery when no matching direction is offered. A candidate's
quantities and unresolved numerical status remain inspectable.

Source module: `flahax.ph_adjustment`. Import with `from flahax import plan_coupled_ph`.

### `reagent_dose`

```text
reagent_dose(totals, initial_ph, target_ph, formula, *, phases=(), initial=None)
```

Moles of reagent per kg water that bring an electroneutral
solution to target_ph.

Returns (dose_molal, state at target_ph). The reagent is neutral, so
the solution's residual charge at the new pH must equal its residual
at the initial pH; the dose adds the reagent's conserved ions (an
acid's anion, a base's K+ and carbonate) with its protons or
hydroxide implicit.

Source module: `flahax.ph_adjustment`. Import with `from flahax import reagent_dose`.

## flahax.ph_candidate

### `PhCandidate`

```text
PhCandidate(product_id: str, formula: str, direction: str, status: str, dose_molal: float | None = None, reagent_mass_g: float | None = None, reagent_volume_litres: float | None = None, nutrient_contribution: dict | None = None, recommendation: dict | None = None, mixed: flahax.aqueous_model.AqueousResult | None = None, target: flahax.aqueous_model.AqueousResult | None = None, iterations: int = 0, loss: float | None = None, error_code: str | None = None, message: str | None = None, product_record: dict | None = None, saturation: dict | None = None, joint_result: dict | None = None) -> None
```

One pH reagent tried in one direction: its dose, reagent amount,
nutrient contribution and solved solutions, or why it was not
usable.

Record fields: `product_id`, `formula`, `direction`, `status`, `dose_molal`, `reagent_mass_g`, `reagent_volume_litres`, `nutrient_contribution`, `recommendation`, `mixed`, `target`, `iterations`, `loss`, `error_code`, `message`, `product_record`, `saturation`, `joint_result`.

Source module: `flahax.ph_candidate`. Import with `from flahax import PhCandidate`.

### `make_joint_problem`

```text
make_joint_problem(salts, reagent, targets, water, *, reagent_solvent_fraction, **conditions)
```

Compile a fixed-target contract from supplied nutrient and
reagent records.

conditions supplies the explicit water components, final solvent
mass/volume, target pH, reference charge and reagent mass cap
required by JointProblem. Reagent solvent fraction is declared
separately; assay remainder is not water. This compiler does not run
the sequential or joint optimizer. Fertilizer carrier or hydrate
solvent is not inferred; use explicit JointSource records when
needed.

Source module: `flahax.ph_candidate`. Import with `from flahax import make_joint_problem`.

## flahax.ph_planning

### `PhPlan`

```text
PhPlan(water_analysis_id: 'str', titration_curve_id: 'str', reagent_id: 'str', direction: 'str', target_ph: 'float', source_alkalinity: 'MilliEquivalentsPerLitre', demand: 'MilliEquivalentsPerLitre', reagent_volume_litres: 'float', reagent_mass: 'MassGrams', nutrient_contribution: 'dict[str, MilligramsPerLitre]', loss: 'float', rows: 'tuple[dict, ...]', post_mix_measurement_required: 'bool' = True, final_volume: 'VolumeLitres | None' = None, reagent_channel_id: 'str' = 'acid') -> None
```

A bounded initial pH-adjustment plan with re-scored nutrient
balance.

Record fields: `water_analysis_id`, `titration_curve_id`, `reagent_id`, `direction`, `target_ph`, `source_alkalinity`, `demand`, `reagent_volume_litres`, `reagent_mass`, `nutrient_contribution`, `loss`, `rows`, `post_mix_measurement_required`, `final_volume`, `reagent_channel_id`.

Source module: `flahax.ph_planning`. Import with `from flahax import PhPlan`.

### `alkalinity_meq_per_litre`

```text
alkalinity_meq_per_litre(value: 'MilligramsPerLitre') -> 'MilliEquivalentsPerLitre'
```

Convert alkalinity reported as mg/L as CaCO3 into meq/L.

Source module: `flahax.ph_planning`. Import with `from flahax import alkalinity_meq_per_litre`.

### `plan_ph`

```text
plan_ph(water_analysis: 'Mapping[str, Any]', titration_curve: 'Mapping[str, Any]', reagent: 'Mapping[str, Any]', target_ph: 'float', final_volume: 'VolumeLitres', maximum_reagent_volume: 'VolumeLitres', achieved: 'Mapping[str, Any]', targets: 'Mapping[str, Any]') -> 'PhPlan'
```

Calculate a bounded initial dose and re-score its nutrient
addition.

The source water must include measured pH and alkalinity. The
measured curve, not a generic acid formula, determines the dose at
the target pH.

Source module: `flahax.ph_planning`. Import with `from flahax import plan_ph`.

## flahax.phase_allocation

### `PhaseAllocation`

```text
PhaseAllocation(phase: 'str', initial_moles: 'float', final_moles: 'float', delta_moles: 'float') -> None
```

Moles of one solid phase before and after equilibrium.

Record fields: `phase`, `initial_moles`, `final_moles`, `delta_moles`.

Source module: `flahax.phase_allocation`. Import with `from flahax import PhaseAllocation`.

### `phase_allocation`

```text
phase_allocation(phase: 'str', initial_moles: 'float', final_moles: 'float') -> 'PhaseAllocation'
```

Record a phase result; positive delta means dissolution to
aqueous phase.

Source module: `flahax.phase_allocation`. Import with `from flahax import phase_allocation`.

## flahax.phosphate

### `OrthophosphateSpeciation`

```text
OrthophosphateSpeciation(total_phosphate_molal: 'float', ph: 'float', ionic_strength: 'float', po4_molal: 'float', hpo4_molal: 'float', h2po4_molal: 'float', h3po4_molal: 'float', po4_activity: 'float', hpo4_activity: 'float', h2po4_activity: 'float', h3po4_activity: 'float') -> None
```

Uncomplexed phosphate species at a specified pH and ionic
strength.

Record fields: `total_phosphate_molal`, `ph`, `ionic_strength`, `po4_molal`, `hpo4_molal`, `h2po4_molal`, `h3po4_molal`, `po4_activity`, `hpo4_activity`, `h2po4_activity`, `h3po4_activity`.

Source module: `flahax.phosphate`. Import with `from flahax import OrthophosphateSpeciation`.

### `orthophosphate_speciation`

```text
orthophosphate_speciation(total_phosphate_molal: 'float', ph: 'float', ionic_strength: 'float') -> 'OrthophosphateSpeciation'
```

Distribute total uncomplexed orthophosphate among four
protonation states.

The calculation uses ``a_H = 10**(-pH)`` and the PHREEQC mass-action
reactions ``PO4-3 + nH+ = H_nPO4``. Davies coefficients convert
activity to molality. The declared domain is 0 <= ionic strength <=
0.1 mol/kgw; outside it, this reduced Davies model is deliberately
rejected.

Source module: `flahax.phosphate`. Import with `from flahax import orthophosphate_speciation`.

## flahax.phosphate_complexes

### `CalciumMagnesiumPhosphateSpeciation`

```text
CalciumMagnesiumPhosphateSpeciation(calcium_molal: 'float', magnesium_molal: 'float', phosphate_molal: 'float', sodium_molal: 'float', ph: 'float', ionic_strength: 'float', free_calcium_molal: 'float', free_magnesium_molal: 'float', free_phosphate_molal: 'float', hpo4_molal: 'float', h2po4_molal: 'float', calcium_hpo4_molal: 'float', magnesium_hpo4_molal: 'float', hydroxyapatite_si: 'float') -> None
```

Species and hydroxyapatite SI for a fixed-pH, fixed-I
solution.

Record fields: `calcium_molal`, `magnesium_molal`, `phosphate_molal`, `sodium_molal`, `ph`, `ionic_strength`, `free_calcium_molal`, `free_magnesium_molal`, `free_phosphate_molal`, `hpo4_molal`, `h2po4_molal`, `calcium_hpo4_molal`, `magnesium_hpo4_molal`, `hydroxyapatite_si`.

Source module: `flahax.phosphate_complexes`. Import with `from flahax import CalciumMagnesiumPhosphateSpeciation`.

### `calcium_magnesium_phosphate_speciation`

```text
calcium_magnesium_phosphate_speciation(calcium_molal: 'float', magnesium_molal: 'float', phosphate_molal: 'float', sodium_molal: 'float', ph: 'float', ionic_strength: 'float') -> 'CalciumMagnesiumPhosphateSpeciation'
```

Solve source-defined Ca/Mg phosphate complexes at fixed pH and I.

The model is limited to 25 °C and I <= 0.1 mol/kgw. It includes the
phosphate acid forms, Ca/Mg phosphate complexes, and NaHPO4-; it
does not solve charge balance, pH, ionic strength, precipitation, or
other ligands.

Source module: `flahax.phosphate_complexes`. Import with `from flahax import calcium_magnesium_phosphate_speciation`.

### `hydroxyapatite_hpo4_activity_at_equilibrium`

```text
hydroxyapatite_hpo4_activity_at_equilibrium(calcium_activity: 'float', ph: 'float') -> 'float'
```

Return the HPO4-2 activity at SI(Hydroxyapatite) = 0.

Uses the `phreeqc.dat` reaction ``Hydroxyapatite + 4H+ = 5Ca+2 +
3HPO4-2 + H2O``. It is a thermodynamic boundary, not a
precipitation-kinetics prediction.

Source module: `flahax.phosphate_complexes`. Import with `from flahax import hydroxyapatite_hpo4_activity_at_equilibrium`.

## flahax.product_conversion

### `ProductAnalyticalTotals`

```text
ProductAnalyticalTotals(chemistry: 'ProductChemistry', dose_g_per_kg_water: 'float', totals: 'Mapping[str, float]', counterions: 'Mapping[str, float]', ligands: 'Mapping[str, float]', inert_mass_fraction: 'float') -> None
```

Molal analytical components arising from a stated g/kg-water
dose.

Record fields: `chemistry`, `dose_g_per_kg_water`, `totals`, `counterions`, `ligands`, `inert_mass_fraction`.

Source module: `flahax.product_conversion`. Import with `from flahax import ProductAnalyticalTotals`.

### `catalogue_dose_totals`

```text
catalogue_dose_totals(doses: 'Mapping[str, float]', *, materials=None, products=None)
```

Convert every assayed catalogue element into one conserved basis.

Hydration water/inert carrier is outside mol/kg *water* totals. Iron
sulfate retains Fe(II); declared iron chelates retain Fe(III). Urea
stays neutral and unhydrolysed. Rounded product assays do not
establish unassayed counterions. ``materials`` optionally maps dosed
product names to ``ResolvedMaterial`` (user grade or lot);
``products`` supplies material records by name, for materials the
catalogue does not hold; see ``catalogue_dose_contributions``.

Source module: `flahax.product_conversion`. Import with `from flahax import catalogue_dose_totals`.

### `component_nutrient_masses`

```text
component_nutrient_masses(totals)
```

Nutrient grams from analytical component moles, retaining the
input denominator.

Thus mol/kg water produces g/kg water, and mol/g product produces
g/g product. Organic ligand N and carbon remain in their analytical
components; they are not relabelled as available nitrogen or
carbonate.

Source module: `flahax.product_conversion`. Import with `from flahax import component_nutrient_masses`.

### `convert_catalogue_product_dose`

```text
convert_catalogue_product_dose(product: 'Mapping[str, object]', dose_g_per_kg_water: 'float') -> 'ProductAnalyticalTotals'
```

Catalogue adapter (the ``PRODUCT_CHEMISTRY`` view). Any material:
``convert_material_dose``.

Source module: `flahax.product_conversion`. Import with `from flahax import convert_catalogue_product_dose`.

### `convert_product_dose`

```text
convert_product_dose(product: 'Mapping[str, object]', chemistry: 'ProductChemistry', dose_g_per_kg_water: 'float') -> 'ProductAnalyticalTotals'
```

Convert a library assay using an explicit chemistry profile.

Assays are elemental mass fractions, used as declared except the
charge the profile's ions cannot balance: that surplus is not
converted (decision G5, ``label_reconciliation``); a blend's label
is used as declared. Counterions and ligands the assay does not
state follow from the profile's ions (``unstated_amounts``): chelate
ligands and D2 sodium, carbonate, citrate, a salt's missing
counterion. Unassayed remainder, the unassigned surplus included, is
retained as inert carrier.

Source module: `flahax.product_conversion`. Import with `from flahax import convert_product_dose`.

### `material_inventory`

```text
material_inventory(product, *, material=None)
```

One gram of material: assayed/derived nutrients and conserved
chemistry components.

Nutrients are mass percent; analytical components are mol/g product.
Ligand nitrogen is retained in its ligand, never relabelled as
plant-available N. Unknown chemistry retains an explicitly
incomplete assay-only inventory; callers requiring equilibrium must
reject that status. Source records are not modified, and supplied
assays take precedence over inferred counterions.

Source module: `flahax.product_conversion`. Import with `from flahax import material_inventory`.

### `plan_catalogue_nitric_target`

```text
plan_catalogue_nitric_target(doses, initial_ph, target_ph, *, water_totals=None, phases=())
```

Nitric acid to bring catalogue doses plus water from the initial
pH to the target.

Source module: `flahax.product_conversion`. Import with `from flahax import plan_catalogue_nitric_target`.

### `solve_catalogue_product_doses`

```text
solve_catalogue_product_doses(doses: 'Mapping[str, float]', ph: 'float', *, water_totals=None, allow_precipitation=True)
```

Solve the actual catalogue doses and stated water through one
model.

Source module: `flahax.product_conversion`. Import with `from flahax import solve_catalogue_product_doses`.

## flahax.pump_planning

### `PumpCommand`

```text
PumpCommand(calibration_id: 'str', channel_id: 'str', requested_volume: 'VolumeLitres', runtime: 'DurationMinutes', volume_uncertainty: 'VolumeLitres', requires_operator_verification: 'bool' = True) -> None
```

A volume for one calibrated pump channel and its run time; the
operator verifies it.

Record fields: `calibration_id`, `channel_id`, `requested_volume`, `runtime`, `volume_uncertainty`, `requires_operator_verification`.

Source module: `flahax.pump_planning`. Import with `from flahax import PumpCommand`.

### `plan_pump_command`

```text
plan_pump_command(calibration: 'Mapping[str, Any]', requested_volume: 'VolumeLitres', available_volume: 'VolumeLitres', runtime_standard_deviation_minutes: 'float' = 0.01, *, as_of: 'datetime | None' = None, max_calibration_age_days: 'float' = 30.0) -> 'PumpCommand'
```

Calculate a bounded command; this function performs no device
I/O.

Source module: `flahax.pump_planning`. Import with `from flahax import plan_pump_command`.

## flahax.ratio_recipe

### `plan_ratio_recipe`

```text
plan_ratio_recipe(*, cation_shares, anion_shares, ph, counted_mmol_l, volume_litres, water, water_mass_kg, ph_range=None, selected_phases=None, mass_decimals=5, saturation_margin=0.0, uncertainty=None, stock_dosing=None, stock_evidence=None, batch_stability=None, ph_reagents=None, products=None, maximum_concentrations=None, nutrient_ceiling_reserve=0.0)
```

Return a full-precision pure-salt recipe and its modeled
chemistry.

Ratios use charge equivalents and total phosphate reported as H2PO4.
Strength sums six analytical mmol/L quantities. Explicit final water
mass converts concentrations to mol/kg for the supported 25 C
aqueous model. The allocation supports SOURCES plus explicitly
permitted HNO3. Water nutrients and both pH reagents count toward
the final analytical targets.

Source module: `flahax.ratio_recipe`. Import with `from flahax import plan_ratio_recipe`.

## flahax.ratio_search

### `search_ratio_recipe`

```text
search_ratio_recipe(*, strength_range, strength_tolerance=1e-05, scan_points=33, saturation_margin=0.3, **recipe_options)
```

Scan strength and refine every observed passing-to-failing
transition.

Rounded doses can create discontinuities. Report search coverage and
the strongest verified candidate found, with no global optimality
assertion.

Source module: `flahax.ratio_search`. Import with `from flahax import search_ratio_recipe`.

## flahax.report_html

### `render_batch_sheet`

```text
render_batch_sheet(summary)
```

Printable A4 batch sheet from ``summarize_batch``.

Source module: `flahax.report_html`. Import with `from flahax import render_batch_sheet`.

### `render_report`

```text
render_report(summary)
```

Self-contained HTML report from ``summarize_batch``.

Source module: `flahax.report_html`. Import with `from flahax import render_report`.

## flahax.result_acceptance

### `accept_result`

```text
accept_result(summary, *, actor, reason)
```

Record explicit consent to this exact proposal, without changing
any result status.

Actor is caller-supplied attribution, not authenticated identity.
Consent does not waive constraints, certify EC, or authorize
physical delivery.

Source module: `flahax.result_acceptance`. Import with `from flahax import accept_result`.

### `load_result`

```text
load_result(record)
```

Validate a saved result and return its detached payload,
preserving old provenance.

Source module: `flahax.result_acceptance`. Import with `from flahax import load_result`.

### `save_result`

```text
save_result(summary, acceptance=None)
```

Build a detached versioned archive; no acceptance is inferred by
saving.

Source module: `flahax.result_acceptance`. Import with `from flahax import save_result`.

### `verify_acceptance`

```text
verify_acceptance(summary, acceptance)
```

Reject stale or malformed consent. Success leaves every
calculation guard intact.

Source module: `flahax.result_acceptance`. Import with `from flahax import verify_acceptance`.

## flahax.stock_planning

### `StockPlan`

```text
StockPlan(recipe: 'FinalSolutionRecipe', injection_ratio: 'InjectionRatio', temperature: 'TemperatureCelsius', tanks: 'tuple[StockTankPlan, ...]', compatibility_rule_ids: 'tuple[str, ...]', solubility_limit_ids: 'tuple[str, ...]', mixture_approved: 'bool' = False, status: 'str' = 'requires_review', mixture_assessments: 'tuple[dict, ...]' = (), assignments_evaluated: 'int' = 0, search_complete: 'bool' = True, unverified: 'tuple[dict, ...]' = (), qualification: 'tuple[dict, ...]' = ()) -> None
```

A capacity-checked assignment with explicit mixture qualification
and search status.

Record fields: `recipe`, `injection_ratio`, `temperature`, `tanks`, `compatibility_rule_ids`, `solubility_limit_ids`, `mixture_approved`, `status`, `mixture_assessments`, `assignments_evaluated`, `search_complete`, `unverified`, `qualification`.

Source module: `flahax.stock_planning`. Import with `from flahax import StockPlan`.

### `StockSaltDose`

```text
StockSaltDose(salt_id: 'str', name: 'str', concentration: 'GramsPerLitre') -> None
```

One fertilizer's concentration in a stock tank.

Record fields: `salt_id`, `name`, `concentration`.

Source module: `flahax.stock_planning`. Import with `from flahax import StockSaltDose`.

### `StockTank`

```text
StockTank(tank_id: 'str', capacity: 'VolumeLitres') -> None
```

A physical tank available for a prepared stock solution.

Record fields: `tank_id`, `capacity`.

Source module: `flahax.stock_planning`. Import with `from flahax import StockTank`.

### `StockTankPlan`

```text
StockTankPlan(tank: 'StockTank', stock_volume: 'VolumeLitres', salts: 'tuple[StockSaltDose, ...]') -> None
```

One stock tank: its volume and the fertilizers dissolved in
it.

Record fields: `tank`, `stock_volume`, `salts`.

Source module: `flahax.stock_planning`. Import with `from flahax import StockTankPlan`.

### `plan_stocks`

```text
plan_stocks(recipe: 'FinalSolutionRecipe', injection_ratio: 'InjectionRatio', tanks: 'Iterable[StockTank]', compatibility_rules: 'Iterable[Mapping[str, Any]]', solubility_limits: 'Iterable[Mapping[str, Any]]', temperature: 'TemperatureCelsius', *, products=(), mixture_model=None, max_assignments=100000) -> 'StockPlan'
```

Assign a feasible recipe to compatible concentrated-stock tanks.

Optional products supply the same ID-bound evidence as the
batch check. Explicit limits remain independently enforceable.
Stock concentration is ``final_g_per_litre * injection_ratio`` and
each used tank holds ``final_volume / injection_ratio``. The planner
chooses the first qualified assignment using the fewest tanks, then
tank-id order. Only assignments that keep the separations are
evaluated; ``max_assignments`` bounds how many, and bounds the
placements tried to that number times the product count. Without a
reviewed mixture model, return a structural requires_review plan,
never mixing approval. The callable receives (StockTankPlan,
temperature) and must report matched product IDs, basis, source,
review and domain bounds. Search evaluates alternatives after
mixture rejection; exhaustion is explicit.

Source module: `flahax.stock_planning`. Import with `from flahax import plan_stocks`.

## flahax.struvite

### `struvite_saturation_index`

```text
struvite_saturation_index(magnesium_activity: 'float', ammonium_activity: 'float', phosphate_activity: 'float') -> 'float'
```

Return SI for MgNH4PO4:6H2O; inputs must be free-ion
activities.

Source module: `flahax.struvite`. Import with `from flahax import struvite_saturation_index`.

## flahax.struvite_mixture

### `ChargeBalancedStruviteMixture`

```text
ChargeBalancedStruviteMixture(ph: 'float', ionic_strength: 'float', charge_residual: 'float', mixture: 'StruviteMixtureSpeciation', gypsum_si: 'float | None' = None, free_calcium_molal: 'float' = 0.0, free_sulfate_molal: 'float' = 0.0, calcium_sulfate_molal: 'float' = 0.0) -> None
```

A struvite mixture solved for charge balance, with the gypsum
check when calcium and sulfate are present.

Record fields: `ph`, `ionic_strength`, `charge_residual`, `mixture`, `gypsum_si`, `free_calcium_molal`, `free_sulfate_molal`, `calcium_sulfate_molal`.

Source module: `flahax.struvite_mixture`. Import with `from flahax import ChargeBalancedStruviteMixture`.

### `StruviteMixtureSpeciation`

```text
StruviteMixtureSpeciation(magnesium_molal: 'float', ammoniacal_nitrogen_molal: 'float', phosphate_molal: 'float', sodium_molal: 'float', ph: 'float', ionic_strength: 'float', free_magnesium_molal: 'float', ammonium_molal: 'float', free_phosphate_molal: 'float', struvite_si: 'float') -> None
```

Free magnesium, ammonium and phosphate and the struvite
saturation index of a mixture at a pH.

Record fields: `magnesium_molal`, `ammoniacal_nitrogen_molal`, `phosphate_molal`, `sodium_molal`, `ph`, `ionic_strength`, `free_magnesium_molal`, `ammonium_molal`, `free_phosphate_molal`, `struvite_si`.

Source module: `flahax.struvite_mixture`. Import with `from flahax import StruviteMixtureSpeciation`.

### `solve_charge_balanced_struvite_mixture`

```text
solve_charge_balanced_struvite_mixture(magnesium_molal: 'float', ammoniacal_nitrogen_molal: 'float', phosphate_molal: 'float', sodium_molal: 'float', chloride_molal: 'float', calcium_molal: 'float' = 0.0, sulfate_molal: 'float' = 0.0) -> 'ChargeBalancedStruviteMixture'
```

Solve pH/I for the reduced Mg/NHx/P/Na/Cl aqueous system.

This is not a complete fertilizer-water solver: calcium, sulfate,
carbonate, other counter-ions, and solid precipitation are excluded.

Source module: `flahax.struvite_mixture`. Import with `from flahax import solve_charge_balanced_struvite_mixture`.

### `struvite_mixture_speciation`

```text
struvite_mixture_speciation(magnesium_molal: 'float', ammoniacal_nitrogen_molal: 'float', phosphate_molal: 'float', sodium_molal: 'float', ph: 'float', ionic_strength: 'float') -> 'StruviteMixtureSpeciation'
```

Solve Mg/P and NHx mass balances at supplied pH and ionic
strength.

Source module: `flahax.struvite_mixture`. Import with `from flahax import struvite_mixture_speciation`.

## flahax.tank_grouping

### `ConcentrateTank`

```text
ConcentrateTank(name: str, products: tuple, acid_allowed: bool, notes: tuple = ()) -> None
```

One concentrate tank: its products, whether acid may go in, and
notes.

Record fields: `name`, `products`, `acid_allowed`, `notes`.

Source module: `flahax.tank_grouping`. Import with `from flahax import ConcentrateTank`.

### `TankGrouping`

```text
TankGrouping(tanks: tuple, reagent_channel: tuple, separations: tuple, waived: tuple = (), source: str = 'Yara, Fertilizantes para fertirrigación, p. 65 mixing compatibility table and p. 63 mixing rules', solubility_checked: bool = False) -> None
```

Products grouped into tanks, the pH reagent channel, the pairs
kept apart and the pairs a waived rule lets share a tank.

Record fields: `tanks`, `reagent_channel`, `separations`, `waived`, `source`, `solubility_checked`.

Source module: `flahax.tank_grouping`. Import with `from flahax import TankGrouping`.

### `TankProduct`

```text
TankProduct(product_id: str, name: str, grams_per_litre: float, basis: str) -> None
```

A product placed in a tank: its final-solution dose and why it is
there.

Record fields: `product_id`, `name`, `grams_per_litre`, `basis`.

Source module: `flahax.tank_grouping`. Import with `from flahax import TankProduct`.

### `default_compatibility_rules`

```text
default_compatibility_rules(products, *, recorded_at='2026-10-22T00:00:00Z')
```

The default table as ``compatibilityRule`` records for
``plan_stocks``.

One "separate" record per incompatible pair among ``products``
(catalogue or grade records with ``id``, ``elements`` and optional
``formula``). Micronutrient products retain elemental separation
screens; no small-dose waiver applies.

Source module: `flahax.tank_grouping`. Import with `from flahax import default_compatibility_rules`.

### `group_tanks`

```text
group_tanks(salts, products, *, rules=(), max_tanks=None, max_search_nodes=100000)
```

Find a minimum-tank separation assignment; no mixture approval is
implied.

With max_tanks=None, report the required equipment rather than waive
a rule. An explicit tank count is a hard equipment limit. Search is
deterministic and bounded; exhaustion is reported separately from
proven incompatibility. Reagent products use a separate channel.
Every separation is conservative even outside its source temperature
envelope; it never becomes permission.

Source module: `flahax.tank_grouping`. Import with `from flahax import group_tanks`.

## flahax.thermodynamics

### `MineralPhase`

```text
MineralPhase(name: 'str', dissolved_species: 'Mapping[str, float]', log_k: 'float', database: 'str', temperature_c: 'float') -> None
```

A dissolution phase with log K for one named database and
temperature.

Record fields: `name`, `dissolved_species`, `log_k`, `database`, `temperature_c`.

Source module: `flahax.thermodynamics`. Import with `from flahax import MineralPhase`.

### `phase_saturation_index`

```text
phase_saturation_index(phase: 'MineralPhase', activities: 'Mapping[str, float]') -> 'float'
```

Return SI = log10(IAP) - log K from explicitly supplied activities.

Source module: `flahax.thermodynamics`. Import with `from flahax import phase_saturation_index`.

## flahax.trace_equilibrium

### `ChMicroProductDose`

```text
ChMicroProductDose(product_g_per_kg_water: 'float') -> None
```

Declared CH-micro assay converted from g product per kg water.

Product identity (project-declared): Fe-EDTA, Mn-EDTA, Zn-EDTA,
Cu-EDTA, borax, and sodium molybdate.  One EDTA ligand per chelated
metal is an exact stoichiometric consequence of those names.

Record fields: `product_g_per_kg_water`.

Source module: `flahax.trace_equilibrium`. Import with `from flahax import ChMicroProductDose`.

### `ChMicroTotals`

```text
ChMicroTotals(iron: 'float' = 0.0, manganese: 'float' = 0.0, zinc: 'float' = 0.0, copper: 'float' = 0.0, edta: 'float' = 0.0, dtpa: 'float' = 0.0, eddha: 'float' = 0.0, citrate: 'float' = 0.0, boron: 'float' = 0.0, molybdate: 'float' = 0.0, calcium: 'float' = 0.0, magnesium: 'float' = 0.0) -> None
```

Analytical molal totals for the declared CH-micro components.

Record fields: `iron`, `manganese`, `zinc`, `copper`, `edta`, `dtpa`, `eddha`, `citrate`, `boron`, `molybdate`, `calcium`, `magnesium`.

Source module: `flahax.trace_equilibrium`. Import with `from flahax import ChMicroTotals`.

### `TraceEquilibrium`

```text
TraceEquilibrium(totals: 'ChMicroTotals', ph: 'float', ionic_strength: 'float', species: 'Mapping[str, float]', activities: 'Mapping[str, float]') -> None
```

Mass-balanced EDTA competition and B/Mo acid-base species at
fixed pH.

Record fields: `totals`, `ph`, `ionic_strength`, `species`, `activities`.

Source module: `flahax.trace_equilibrium`. Import with `from flahax import TraceEquilibrium`.

### `solve_ch_micro_equilibrium`

```text
solve_ch_micro_equilibrium(totals: 'ChMicroTotals', ph: 'float', ionic_strength: 'float') -> 'TraceEquilibrium'
```

Fixed-I view of the same simultaneous aqueous mass-action
model.

Source module: `flahax.trace_equilibrium`. Import with `from flahax import solve_ch_micro_equilibrium`.
