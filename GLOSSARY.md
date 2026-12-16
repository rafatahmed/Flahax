# FlahaX

FlahaX turns crop-feed targets, source-water analyses and available products into candidate
batch recipes with pH-reagent accounting and preparation checks. Growers and agronomists
review the achieved nutrients, modeled chemistry, rounded doses and remaining qualifications.

## Language

**Formula**:
A crop's target nutrient concentrations in the finished feed (mg/L).
_Avoid_: Nutrient solution, program, mix

**Recipe**:
The fertilizer quantities calculated for a formula and a given water, with achieved nutrient
concentrations and residuals retained for review.
_Avoid_: Blend, result, plan

**Catalogue**:
The packaged products and formulas.
_Avoid_: Library, database

**pH reagent**:
A supplied acid or base product offered for pH adjustment. Its nutrient contributions enter
the finished-feed accounting.
_Avoid_: Acid, base, adjuster

**Label reconciliation**:
The charge a product label's ions cannot balance, reported and not refused.
_Avoid_: Label check, identity check, charge gate

**Acceptable deviation range**:
A range around a positive target (a symmetric percentage, with per-nutrient shortage and excess in percent or mg/L). The
five-step interview of `flahax mix` and `flahax batch` apply 10 % by default (`DEFAULT_RANGE_PERCENT`); `flahax batch`
can set another or turn it off, and a Sonneveld batch applies none. Assess classifies the result against it; Require
constrains the search by it. It never relaxes a zero target or a declared maximum, and a miss is reported, not widened.
_Avoid_: Tolerance, allowance

**Acceptable pH interval**:
A pair `(low, high)` given as the target pH. It is judged against its bounds: a mix inside needs no reagent, a mix outside
is moved to the nearest bound. No midpoint is ever used.
_Avoid_: Target range midpoint, pH setpoint range

**Total nitrogen target**:
Elemental N (`N`, mg/L) summed over nitrate, ammonium and urea; urea that is not asked for is a zero requirement, not an
unknown. Alone it imposes no form split. With a nitrate target and a positive ammonium target the forms determine it and it
must agree with their sum; otherwise both are scored and the overlap is reported. It is a target only, never water, a maximum
or an assay.
_Avoid_: Total N conversion, N split

**Ammonium allowance**:
Two separate settings share the amount: the smaller of 10 % of the nitrogen target and 1.5 mmol/L ammonium, applied
when the NH₄ target is absent or zero. The five-step interview of `flahax mix` and `flahax batch` assume it by default:
NH₄-N the products add up to that amount needs no declared maximum, the result lists it as "Assumed", and the recipe does
not change. `flahax batch --ammonium-allowance 0` declines it; then such ammonium needs a declared maximum or the recipe requires review. The library
preset `max_ammonium_fraction` is the other setting, off by default: it adds the amount as an NH₄-N maximum that limits
the fit. An absent or zero NH₄ target is otherwise no requirement and no maximum. A declared NH₄-N maximum takes
precedence over both.
_Avoid_: Ammonium ban, zero ammonium

**Precipitation risk**:
A warning label from a phase known to form readily (brushite, gypsum, calcite) above saturation, or from an allocated solid.
_Avoid_: Saturation block, precipitation gate

**Phase information**:
A supersaturated phase that is not a precipitation risk, reported with the basis of its constant.
_Avoid_: Review finding, saturation review

**EC range**:
The low–high conductivity estimate, with no midpoint.
_Avoid_: EC value, mean EC, estimated EC

**Stated model condition**:
A limit reported with the result, such as closed carbon, 25 °C or 1 L of solution taken as 1 kg of water.
_Avoid_: Declaration, assumption to confirm

**Status**:
The overall verdict on a recipe: ready, review or blocked. It is the worst of the recipe's three cells (target fit, chemical
stability, model basis), and every finding names its cell. Preparation is a separate verdict.
_Avoid_: Verdict, safety rating, approval

**Ready**:
Every target is met within the numerical tolerance or the declared acceptable deviation range, every declared maximum holds,
and the chemistry model covers the recipe. Preparation is reported separately and never changes it. The calculation is complete;
the mix is not thereby safe or physically validated.
_Avoid_: Safe to mix, approved, validated

**Review**:
At least one finding the grower must judge before using the recipe; the recipe stands once judged.
_Avoid_: Warning, caution, needs checking

**Blocked**:
A finding that makes the recipe unusable as planned, such as a declared maximum exceeded. Equipment never blocks a recipe,
and a pH plan that cannot be made is a model-basis review.
_Avoid_: Do not mix, rejected, failed, unsafe

**Target fit**:
The kind of finding about whether the achieved nutrients meet the formula's targets and the declared maximums. It is agronomic.
_Avoid_: Agronomic review, nutrient check

**Chemical stability**:
The kind of finding about whether the final solution stays dissolved in the model: a readily forming phase above saturation is a
precipitation risk and makes it review. It never blocks, and a supersaturated phase that is not a precipitation risk is phase
information only.
_Avoid_: Precipitation gate, solubility check

**Status matrix**:
The per-cell result of a recipe (target fit, chemical stability, model basis, each ready, review or blocked) with its findings,
beside the separate preparation verdict.
_Avoid_: Status table, scorecard

**Preparation**:
A separate verdict, beside the recipe status, on whether the stock can be made with the declared equipment (tank count,
tank capacity, single-product solubility, reagent volume): fits, not verified or does not fit, naming the need. It never changes
the recipe status.
_Avoid_: Physical review, equipment check

**Model basis**:
The kind of finding about whether the chemistry model covers the recipe, such as a pH that cannot be planned or an ionic
strength beyond the activity model's range.
_Avoid_: Chemical review, model error

**Standing qualification**:
A limit true of every recipe, such as tank separation without mixture approval, or delivery and physical behaviour not being
validated. It is reported with the result and is never a reason for review.
_Avoid_: Unqualified mixture review

**Tank A / Tank B**:
The usual nutrient stock channels, with calcium and micronutrients in A and sulfates and
phosphates in B. This is a usual layout, not a limit: the assignment may use more than two tanks (named A, B, C and so on),
and the effective assignment is in the result (`tanks.tanks`). Layouts depend on separation constraints and mixture evidence.
_Avoid_: Part A / Part B, Stock 1 / Stock 2

**Stock assignment**:
The grouping of a recipe's products into concentrate tanks so that no separation rule is broken, found without any
mixture approval. It uses the fewest tanks and does not depend on how many tanks the grower has.
_Avoid_: Tank grouping, Tank assignment, Separation assignment

**Required tanks**:
The number of tanks the stock assignment needs (`tanks.required_tanks`), set by the separation rules alone.
_Avoid_: Tank count, Tanks needed

**Available tanks**:
The tanks the grower declares (`--available-tanks`, `tanks.available_tanks`). When none are declared two are assumed
and the summary says so (`available_tanks_declared` false).
_Avoid_: Tank count, Owned tanks

**Equipment fit**:
Whether the available tanks, and their declared capacities, hold the required tanks' stock (`tanks.equipment.fit`).
A mismatch is reported and blocks; the recipe and the equipment are never changed to make it fit.
_Avoid_: Tank check, Capacity gate

**Single-product solubility**:
A product's own recorded solubility compared with its stock concentration. It is never mixed-stock approval, and its
qualification lists what stays unverified: the mixture, and the temperature when the value was recorded at another one.
_Avoid_: Solubility check, Mixture solubility

**Sonneveld target design**:
The A–D calculation from a crop/system baseline, explicit nutrient corrections and irrigation
EC to finished-feed targets.

**Root-zone feedback**:
A dated sample and guide comparison reviewed with explicit feed corrections approved by
the grower for the exact preview.

**Rounded preparation**:
The dry weights, separate product-stock volumes and reagent dose checked after rounding
under declared uncertainty and preparation tolerances.
