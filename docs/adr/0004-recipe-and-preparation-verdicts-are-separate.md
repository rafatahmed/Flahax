# The recipe verdict and the preparation verdict are separate

Date: 2026-11-29

A recipe used to get one word, `requires_review` or `blocked`, and `ready` was never assigned. The word mixed four questions (did the recipe reach what was asked, will the solution stay dissolved, can the model speak for it, can the grower's equipment make it), so a good recipe was blocked by a tank count, and every recipe stayed under review because the tank separation is an assignment, not a mixture approval. We now report a status matrix: target fit, chemical stability and model basis, each ready, review or blocked, whose worst state is the recipe status (and can be `ready`); preparation (fits, not verified, does not fit) is a separate verdict that never changes the recipe status.

## Considered options

- **Additive matrix (chosen):** keep `summary['status']` as the recipe verdict and add `summary['matrix']` with the cells and their findings. No API break; equipment gates move to preparation.
- **View only:** build the matrix in the report layer from the existing stages. Cheapest, but the engine would still block a recipe on equipment.
- **Per-cell only:** drop the single status. Cleanest model, but it breaks the API, the sheets and many tests.

## Consequences

- A tank count, tank capacity, stock solubility or reagent volume that does not fit no longer blocks the recipe or makes `flahax batch` and `flahax mix` exit 3. The exit code follows the recipe status; the `Preparation:` line and `summary['matrix']['preparation']` carry the equipment result. The sheets list the quantities as diagnostic only (no tick boxes) when the preparation does not fit (#371).
- A pH plan that cannot be made (solver incomplete, no reagent offered, model out of range) is a model-basis review, not a block, in line with ADR 0001. A precipitation risk, a warning until now, makes chemical stability review.
- A declared maximum that is exceeded still blocks. A missed target and an incidental nutrient without a declared maximum still mean review (amended 2026-11-29: a miss inside a declared range is not a miss, and an incidental nutrient needs a maximum only for the part the products add, so an ion that comes only from the water needs none; amended again 2026-11-30: ammonium the products add up to the documented allowance and sodium up to 5 mg/L need none either, as assumptions printed on every output, so `ready` is reachable without typing a maximum), so `ready` is uncommon on the shipped catalogue: it needs every target met, every incidental nutrient given a maximum, a planned pH and no precipitation risk.
- The tank-separation caveat and the unvalidated delivery and physical behaviour are standing qualifications, reported with every result and never a reason for review. `ready` reads "calculation complete, not physically validated"; no safety or accuracy claim is made.
- Ion balance stays information only (G10). Evidence from the published papers (Steiner 1960, Sonneveld and Voogt 1994, Sonneveld, Voogt and Spaans 1999, Nancollas et al. 1976) is reference material, not a default trigger.
