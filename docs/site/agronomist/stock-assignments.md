# Condition-qualified stock assignments

## Prepare an equipment-constrained plan

`group_tanks(salts, products, rules=(), max_tanks=None)` searches for a minimum
separation layout in the A/B form: the calcium products and every micronutrient
product go in tank A; magnesium sulfate, the phosphates and the other macro sulfates go
in tank B. Calcium is kept apart from phosphate and from sulfate among macro products,
and micronutrients from phosphate, with no small-dose waiver. Magnesium is not kept apart
from phosphate. An absence of a graph conflict is not solubility evidence.
Versioned caller rules add hard separations. Their bans are conservatively retained
outside temperature bounds rather than inverted into permission.

Set `max_tanks` to the available count. An impossible graph raises `too_many_tanks`;
a search-budget interruption raises `stock_search_limit`, not a claim of
infeasibility. Reagent-role products stay on their own channel. The report defaults
to two available tanks; a three-tank requirement blocks preparation and remains
visible. `available_tanks` changes this report equipment count, not chemistry.
For actual capacities and arbitrary tank IDs, use `plan_stocks` with `StockTank`
objects, injection ratio, final recipe volume, source limits and rules.

A batch that needs more tanks than are available reports a preparation that does not fit (the recipe is not blocked) and says why, naming the
pair and the rule: "needs a third tank: P cannot share with Q (reason)".

## Separate a layout from mixture qualification

`plan_stocks` checks capacity, per-product limits and separations, then evaluates
candidate layouts in increasing tank count and tank-ID order. With no mixture
model it returns the first structural layout with `status='requires_review'` and
`mixture_approved=False`. It does not turn single-product limits into common-ion
or mixed-stock validation. No built-in dilute-solution model is silently extended
to concentrated stocks.

For each `productId`, the planner compares all applicable limits per litre
of stock solution. For `basis="g product/L water"`, include both
`solutionDensityGPerMl` and `waterDensityGPerMl` in the limit record.
These densities must apply to the product and the entire stated temperature
range. See [source conversion](solubility-qualification.md#convert-a-source-basis).

The lowest comparable limit controls. Equal values use ascending record ID.
Conflicting records sharing an ID for the same product are rejected.
Only enforced IDs appear in `solubility_limit_ids`. An applicable record with
a missing basis or unavailable conversion appears in `unverified` with its ID
and aspect (`concentration_basis` or `water_conversion`). It prevents mixture
approval even when another limit is comparable. The qualification then
includes the comparable record in `enforced_limit`. A known exceedance still
fails. An unsupported temperature supplies no enforceable limit.

Provide a callable `mixture_model(tank_plan, temperature)` to evaluate each used
tank. Each compatible result must contain:

- `status='compatible'`, `reviewed=True`, nonempty `model_id`, `source`, `revision`
  and `review_id`;
- exact `product_ids` identifying the reviewed grades, and exact
  `evaluated_concentrations_g_per_l` keyed by those IDs;
- `basis='g_per_l_stock_solution'`, `temperature_min_c`, `temperature_max_c`,
  `ionic_strength`, `ionic_strength_max`, `total_concentration_max_g_per_l`;
- `mass_balance_verified=True` from the model's reviewed balance check.

The bounds must cover the evaluated stock. Missing review or a domain mismatch
returns unsupported qualification. Malformed model results raise a diagnostic.
The model may return `incompatible` or `not_supported` with a reason; neither
approves a mixture. The callback owns composition-specific applicability,
thermodynamics, grade identity and balance tolerances. Metadata is a caller
assertion, not independently authenticated evidence. No physical thresholds or
new constants are supplied by this interface.

Known mixture rejection triggers search of alternatives, including separated
stocks. Unknown model support remains unknown. The search drops a placement as soon
as it breaks a separation, so only assignments that keep every rule and use every
tank of the count are evaluated. `max_assignments` bounds how many; it also bounds
the products placed during the search to that number times the product count, so
dead ends cannot run without limit. On exhaustion a returned fallback has
`search_complete=False`, and without one the planner raises `stock_search_limit`.
`assignments_evaluated` and per-tank `mixture_assessments` expose what was
evaluated. A fallback is never approved. If every candidate is rejected, the planner
reports `no_stock_assignment`.

## Review downstream use

The fertilizer workflow labels unqualified stock layouts `requires_review`.
Delivery state transitions refuse `validated` without mixture qualification, even
when pH and pump records exist. Equipment changes, operator acknowledgement and
single-product screening cannot remove this gate. Reported structural alternatives
are not preparation instructions.

Tests compare all 64 four-vertex graphs with an independent exhaustive coloring
oracle, verify exact product mass conservation after splitting, and use a clearly
synthetic common-ion rejection witness to exercise alternative search. That witness
is not experimental validation or a physical common-ion model. Physical validation
remains a separate later stage; unsupported stock domains stay explicitly unsupported.
