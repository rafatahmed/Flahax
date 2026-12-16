# Changelog

Notable changes for growers, agronomists and developers. Versions follow
[PEP 440](https://peps.python.org/pep-0440/); before 1.0 a minor release can
change interfaces and behavior. Each release describes the final difference
from its predecessor. Detailed notes retain sources, limitations and migration.

## [Unreleased]

Development checkout: 0.7.3.dev0.

### Added

- `flahax batch` and `flahax ratio` write progress lines to standard error while they calculate (for example `pH and recipe search, iteration 13/60`, `scanning strength 12/33`, `uncertainty scenario 40/128`), at most one a second; `--quiet` turns them off, and `flahax mix` shows the stage next to its spinner. Results and standard output are unchanged; there is no time limit (#525)
- Arabic grower documentation under `docs/site/ar`: nine pages for a first batch (install, first batch, choosing a workflow, grower index, inputs, running a batch, the batch sheet, mixing safely, scope and limits), an Arabic term list, and `tools/arabic_docs.py` with a test that fails when an English source page changes until its Arabic page is reviewed again (#531)

### Changed

- `examples/steiner-nutrient-reserve-search.json` searches strength to 0.01 mmol/L (was 0.00001), so it finishes in about 4 minutes (it did not finish in 290 s before); it now reports 1.262 mmol/L (was about 1.268), and the benchmark run times it with its own search settings (#522)
- A batch on reverse-osmosis water calculates about twice as fast (13-formula median 11.4 s to 6.0 s): the search keeps a step along a binding cap only when it improves stationarity by more than 10 %. Statuses, target fit and doses to 0.1 g are unchanged; doses can differ by up to 9 mg and recipe identities change, so recalculate saved RO recipes (#523)
- The performance budgets checked by every test run now also count the work of a reverse-osmosis batch (Tomato Stage.2: solves, Newton iterations, charge gradients, cap refinements, joint evaluations) and of `examples/steiner-ratio-search.json`, so a change that makes these searches do more work fails the tests (#524)

### Fixed

- The batch report and sheet say "Nutrient targets met" with the card's definition: a miss inside the declared range counts as met, and the sentence and the formulation explanation give how many targets are inside the range. With no range, a miss is still a miss (#519)
- When the pH reagent refit changes the recipe, "Before adjustment" gives the pH of the recipe to weigh and names the first recipe's pH beside it, matching the reagent line (#520)
- After a pH reagent refit, product notes describe the recipe to weigh: stored-assay notes and the counterion sodium note are written again from its products and doses, and an "is included" note stays only for a product still dosed (#521)
- Result lines match the inputs: the five-step `flahax mix` interview declares tanks A and B (a Sonneveld batch still says two tanks are assumed), the sheet names assumed amounts when no maximum is declared, and `flahax batch` prints the status in the sheet's words. Recipes and statuses are unchanged; `summary.json` `tanks.available_tanks_declared` is now true for interview results (#542)
- The result words no longer call the default 10 % range "declared": they say "the acceptable range", and with no range (`flahax batch --range-percent 0`, a Sonneveld batch in `flahax mix`) a miss is counted as "missed" instead of "outside the declared range". A miss inside the range still counts as met; statuses and recipes are unchanged (#540)
- `flahax mix --plain` heads step 5 "5/5 pH reagents and target pH" before the pH reagent questions (they appeared under step 4), and names an acid "Acid:" in the result, as the sheet and the full-screen result do (#547)
- The grower pages match the program: the default 10 % acceptable range and where it applies, the three recipe checks and the preparation verdicts, where answers and sheets are saved, every interview question with pH reagents in step 5, the "Acid" card and a base, and very small doses. Inline code no longer breaks at the hyphens of a flag (#540, #541, #543, #544, #545, #548, #549)

## [0.7.2] - 2026-12-05

A reliability update for growers, agronomists and developers: a status matrix with a separate
preparation verdict, a one-page grower sheet, corrected formula targets and acid masses, and
many wrong inputs refused by name. Python 3.11 or newer; no runtime dependencies. Default
recipes and statuses can differ from 0.7.1: recalculate saved recipes.
[Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.7.2.md).

### Added

- `flahax mix --plain` prints `Calculating the recipe, pH and tanks` before it calculates, instead of staying silent for several seconds (#495)
- Calmag, a calcium magnesium nitrate, joins the packaged catalogue (30 products) from the Flaha Agri Tech analysis (CaO 16.7 %, MgO 6.0 %, total N 13.5 %); it does not close the calcium shortfall of Strawberry Drip Irrigation (126 of 200 mg/L with RO water), and ADR 0003 records why calcium chloride stays out (#367).
- `summary['matrix']` reports a verdict per cell (target fit, chemical stability, model basis) with findings that name their code, and a separate preparation verdict (fits, not verified, does not fit); `summary['status']` is now the worst of the three cells and can be `ready` (#369).

### Changed

- A tank count, tank capacity, stock solubility or reagent volume that does not fit no longer blocks the recipe or makes `flahax batch` and `flahax mix` exit 3: the `Preparation:` line and `matrix.preparation` report it. Recalculate saved recipes and read the matrix (#369).
- When the preparation does not fit, the grower sheet, batch sheet, report and command line list the quantities as diagnostic only, with no tick boxes; the recipe status and exit code are unchanged (#371).
- A 10 % acceptable range applies by default (`--range-percent 0` turns it off) and the stock temperature for the solubility check is 20 °C (was 25 °C), so more mixes are `ready` and catalogue solubility values at 20 °C can be checked; the chemistry stays at 25 °C (#380)
- Every output names a target miss the same way (outside the declared range) and is written in plain figures: the full report says "Targets met: Yes" for a recipe inside its range, the agronomist table and the full-screen view show no signed zero, the EC uncertainty and uncovered species are sentences instead of Python data, and a reason is listed once per page (#387, #388)
- The EC range is narrower: phosphate beyond the ionic strength of its fit is bounded at its own limiting conductivity (36 and 57 per charge) instead of 80, which cuts every packaged formula's range by 40 to 46 % (cucumber 2.243 to 2.325 mS/cm, was 2.389); the species without a coefficient keep the 80 bound, and the developer page says why (#392)
- Ammonium the products add up to the allowance (10 % of the nitrogen target, at most 1.5 mmol/L) and sodium up to 5 mg/L need no declared maximum, so a recipe that was review only for these is ready; they are listed as assumptions on every output, never change a recipe, and can be declined (`--ammonium-allowance 0`, `--trace-sodium 0`) (#395)
- The grower sheet and the `flahax mix` result are one clean page: status and its reasons, what the solution will contain (target against achieved), the tanks, the reagent and the checks; chemistry notes (ion balance, assay differences, saturation, model limits) are counted in one line and listed at the agronomist depth (#385)
- Statuses, stage messages and warnings are written from the same findings as the status matrix, so a `ready` recipe no longer lists a stage under review or a "targets missed" warning, and a review reason appears once; `statuses['stock']` is `qualified` when the preparation fits (#382)
- An incidental nutrient needs a declared maximum only for the part the products add: sodium or chloride that comes only from the water, or whose product share is under 1 %, no longer keeps a recipe under review (#383)
- `statuses['stock']` reads `does_not_fit` (was `blocked`) when the tanks, capacities or a single-product solubility cannot hold the stock, matching the preparation verdict; a matrix line shows each message once, the review reason includes model-basis messages, and the results screen colours the matrix line (#375).
- A pH plan that cannot be made is a model-basis review, and a precipitation risk makes chemical stability review; `blocked` now reads "not usable as planned" and `ready` "calculation complete, not physically validated" (#369).
- Explaining missed targets reads each product's inventory once instead of once per target and product, so a recipe with missed targets calculates about twice as fast (Lettuce General with well water: 5.3 s to 2.7 s); recipes, explanations and statuses are unchanged (#412).
- The pH search solves its exact charge sensitivity with integer arithmetic and differentiates each distinct equilibrium once, so a batch on reverse-osmosis water calculates 2 to 3 times faster (Tomato Howard Resh 11.1 s to 5.0 s); every gradient, recipe and status is bit for bit unchanged (#411, #414).
- Documentation and benchmark tooling: myst-parser 5.2.0, furo 2025.12.19, sphinx-design 0.8.0, numpy 2.5.5 and matplotlib 3.11.2, with the hashed CI locks recompiled; a test refuses a lock that misses a source pin, and Dependabot opens one grouped change (#454).
- The hashed CI locks are renamed to `.lock`, so Dependabot proposes source pins and cannot rewrite a lock without its build backend; ruff is proposed on its own (#458).
- The documentation is built with sphinx 9.2.0; building the site from source now needs Python 3.13 or later, while FlahaX itself still runs on 3.11 (#456).
- Hosted coverage runs on Python 3.14 through `sys.monitoring` (four shards per system), Python 3.13 joins the compatibility jobs (three shards per version) and shard weights are rebuilt from job logs with `tools/ci_weights.py`; the gate stays at exactly 100% (#421).

### Removed

- The 0.3.0 source distribution, which held a third-party PDF, is deleted from PyPI and from the GitHub release; the 0.3.0 wheel stays. Git history and the `v0.3.0` tag still hold the PDF (#415).

### Fixed

- Saving a new item in the `flahax mix` store no longer leaves a hidden `.tmp` copy beside it (#490)
- Stopping `flahax mix` after it saved the answers no longer says nothing was saved; a reagent review now also prints where the new answers are (#491)
- `compare_measured_ec` compares a range prediction and says whether the measurement is inside the range; it refused every range, so `within_range` was always `None` (#492)
- The irrigation EC functions refuse wrong types, a non-finite residual charge and a conductivity equation result that is negative or not finite, instead of a traceback or a silent value (#493)
- A water file that declares more than 2 kg of water per litre (grams typed as kilograms, kg/m3 as kg/L) is refused; it could end `ready` with a conductivity hundreds of times too low and a wrong acid dose (#476)
- A number too large for a float in a water file is refused by name instead of ending in a traceback (#477)
- The water file `id` must be a non-empty string without control, hidden or unpaired surrogate characters; surrogates are also refused in product and reagent names (#478)
- A `below_detection` that is not an object (such as `[]`, `0` or `false`) is refused instead of ignored, and so is a detection limit above 2,000,000 mg/L (#479)
- The `flahax batch` tank list labels a product that is only a numerical residue, as the sheets do, instead of listing it like a product to weigh (#472)
- The line printed after saving a mix session names the saved file in its replay command (`flahax mix sessions/tomato-ro-grower-s`), not the typed name, which could not be pasted when it held spaces or brackets (#473)
- Recipe and preparation lines that join several sentences no longer print a full stop before the semicolon (#474)
- Documentation: the band example's quoted output (pH is about 7.0 at all three ends, not 6.5 to 8.8), the Appendix I EC range (upper end 2.149521 mS/cm) and the conductivity page's width figures are current, and tests compare them with the calculation (#468, #469, #470)
- The equilibrium kernel page states that its reference solvers' constants differ from PHREEQC 3.8.6 and the library's main chemistry, with the compared revisions and results; no constant changed (#471)
- Dependabot is handed the documentation, benchmark and report pins again: since the locks were renamed to `.lock` its updates of the CI requirements failed on a missing included file; a comment-only `.txt` file in `.github/requirements` restores the includes (#462).
- Pepper (Howard Resh) stores the original sulfate 360 as sulfur 120.1499 (was 360, a threefold error) and iron 2.25, the midpoint of the original 1.5 to 3.0 (was 5); its charge subtotal goes from 39 % out of balance to 1 %, and it now meets its own targets (#403)
- Hoagland solution stores molybdenum 0.01, the value in Hoagland and Arnon solution 1 (was 0.05); DEFAULT keeps the upstream 0.05. The formula page now gives every formula a provenance state and lists each adaptation with its source value, and a test keeps the page and the catalogue in step (#390)
- Tomato Stage.3 stores calcium 197, the value in Resh (2022), Table 3.7 (was 400, equal to its potassium); its charge subtotal goes from 29 % out of balance to under 1 % (#401)
- The README, the formula page, the method page and the packaged user guide state the catalogue's own counts (30 products: 25 fertilizers and 5 pH products; 23 without a product-level source), and a test fails when one of them differs from the data ([#409](https://github.com/rafatahmed/Flahax/issues/409))
- A JSON key repeated in one object (a water file merged by hand) is refused by name instead of keeping the last copy, and an unknown top-level water field such as `alkalinity_meq_per_liter` is refused with the closest valid key (#413, #416).
- Malformed input ends in a named error, not a traceback: a fertilizer row without an id, name or elements map, an integer too large for a float or past the JSON digit limit, a file that is not UTF-8, a UTF-8 byte-order mark on standard input, JSON nested too deeply, and a JSON file or standard input over 10 MB (#417, #422, #423, #434).
- A product, fertilizer or catalogue name that carries a control character is refused, so a crafted name cannot rewrite the terminal output (#430).
- An output folder is checked before the calculation and written whole (temporary folder, then renamed), so a full or unwritable disk ends in a named error, never a traceback or partial folder (#419, #426). Saved items are flushed, retried if Windows holds them, not silently replaced by another session (#427, #433). Ratio output is byte-identical under any hash seed (#428).
- The release workflow tests, builds and uploads the one commit its tag resolved to, and a half-uploaded PyPI release can be completed by re-running the publish job (#418, #424, #431). Every CI job has a time limit and installs hash-checked lock files; Dependabot watches them (#425, #432).
- The Calmag PHREEQC record and the brand archive no longer name a maintainer's home folder, and new captures record the database by file name (#436). Local run folders are ignored by Git, and agent notes stay out of the source distribution (#435).
- `plan_stocks` drops a placement as soon as it breaks a separation, so more products or tanks no longer end in `stock_search_limit` while a valid layout exists. The chosen layout is unchanged; `assignments_evaluated` and `max_assignments` now count only layouts that keep the separations and use every tank of the count (#420).
- `flahax ratio` and `workflow` refuse more than 2 kg of water per litre, as water files do: `water_mass_kg` 10000 for 10 L turned a failing saturation check into `passed`. `SolventBasis` refuses it too. A smaller mistake is not detected (#481)
- An integer too large for a float is refused by name in ratio requests, product ions (also `flahax batch --products`) and the other input checks, instead of an `OverflowError` traceback (#482)
- `flahax ratio` refuses product names and `water.analysis_id` that carry control or hidden characters, and an unknown nutrient key is shown escaped, so a file cannot rewrite the terminal (#483)
- Tests now fail if a check on stock, volume, batch pH or stability records is deleted, or if a failed or missing check reports `passed`, and CI checks that the built documentation carries the audit data (#485, #486, #487, #488).
- Tests now fail on defects that every test passed before: blocked reagent output, a changed packaged data file or stored total nitrogen, equilibrium constants and mass balances, and 33 input refusals (#499, #500, #501, #502)
- The molar masses of the four pH acids come from `composition.ATOMIC`: sulfuric acid is 98.07168 g/mol (was 98.07848), the others move by at most 0.0021 %, and the Appendix I walkthrough's nitric acid dose rounds to 127.75 mL instead of 127.76 mL (#505, #512).
- The retained legacy nitric planner counts the Ca, Mg and Na phosphate complexes, NH3 and H3PO4 in alkalinity; its dose was about 10 % below PHREEQC in the reference case and is now within 0.2 %. Only `plan_legacy_phreeqc_nitric` changes (#507, #510).
- The two PHREEQC fixtures for the reduced phosphate models state a limit for each value instead of one absolute 0.05, which accepted a zero molality; each limit is 1.2 times the measured difference, up to 16 % for free sulfate (#504).
- The retained legacy phosphate solver conserves total phosphate: six Ca and Mg complex terms applied the divalent activity coefficient twice, so species added up to 2.5 to 58 % more than the input in the tested cases; only `solve_legacy_phreeqc_macro` and `plan_legacy_phreeqc_nitric` change (#503).

## [0.7.1] - 2026-11-28

A hardening and speed update for growers, agronomists and developers: ammonium and total
nitrogen handled explicitly, acceptable ranges and pH intervals, equipment-fit checks,
qualified solubility, clearer failures, stricter inputs, and faster import and solves.
Python 3.11 or newer; no runtime dependencies. Default recipes can differ from 0.7.0 because
the ammonium allowance is now opt-in: recalculate saved recipes.
[Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.7.1.md).

### Added

- `python -m tools.performance_budgets check` compares import, first-call and solver work with the budgets in `benchmarks/budgets.json`: module, solve and Newton-iteration counts fail when they exceed their ceiling (also in the test suite), and timings relative to a calibration loop are reported (#347).
- Every result and report states that no real-mixture predictive accuracy is claimed, and `docs/physical-validation-protocol.md` drafts the staged physical validation that issue #41 asks to have reviewed; it authorizes no laboratory work (#314).
- The summary and report list the dissolved species and any predicted precipitate apart from the nutrient totals, and state that meeting a target does not establish that nutrients stay dissolved or available (`chemistry.species_mol_per_kg`, `chemistry.precipitated_mol_per_kg`) (#312).
- Total nitrogen (`N`, mg/L as N) is a target in `recommend`, the workflow and `flahax batch`, alone or with nitrogen forms. Alone it imposes no form split; with a nitrate and a positive ammonium target it must agree with their sum (an absent urea counts as zero); with other forms both are scored and `totalN.overlapForms` lists the overlap (#291, #311).
- `flahax batch` takes `--available-tanks` and `--tank-capacity`; the report lists the tanks the recipe needs against yours, and a tank too small for its stock blocks without changing the recipe (#293).
- Acceptable deviation ranges, none by default: `deviation_ranges` on `recommend` and the workflow, and `--range-percent`, `--range` and `--require-ranges` on `flahax batch`. Assess classifies the result; Require constrains the fit and keeps an unmet candidate. A zero target or declared maximum is never relaxed (#305).
- `target_ph` accepts an acceptable interval `(low, high)` (`--ph-min` and `--ph-max` on `flahax batch`): a mix inside needs no reagent, otherwise the plan aims at the nearest bound, never a midpoint; single-purpose pH stages refuse an interval (#304).
- `--fit-equipment` and `available_product_search(on_equipment_miss=True)` search other products for a recipe that fits the declared tanks; tanks and separation rules never change, and the mode and equipment are saved in `remedies` (#294).
- A saved result keeps `supplied_inputs`, bound to its input fingerprint, and `saved_input_differences` names what a recalculation changed (#297).

### Changed

- The release workflow installs `build`, `twine` and setuptools from `tools/release/requirements-release.txt` with `--require-hashes` and builds without isolation, so artifacts are made by reviewed tool versions; other jobs pin `build==1.6.1` and Dependabot proposes monthly updates (#348).
- `compose_delivery_plan`, `delivery_report` and `transition_plan` refuse a stage value whose own fields contradict each other (`cross_stage_constraint`): a changed pH plan (blank ids, target outside pH 0-14, reagent volume with zero mass or demand), a pump command with no calibration id or runtime, a stock plan whose approval disagrees with its status (#348).
- A solver that gives up names where: the message keeps its wording and adds the stage, iteration count and residual (Newton, line search, phase active set, ionic strength, root search, pH bracketing, dose bracketing), and `DeliveryError.details` carries the same facts; `solve` also lists the earlier warm-start and cold-start failures. Successful results are unchanged (#348).
- `import flahax` loads no submodule: public names resolve on first use, so import time no longer grows with the package (#335).
- The first `recommend` call takes about 67 ms instead of 90 ms: packaged data is read directly through `importlib.resources` and `pathlib` is imported only when needed (#342).
- The aqueous solve is faster and returns bit-identical results (#337), and each pH point of the uncertainty grid starts from its nearest solved pH (#339).
- Sixteen helpers that other modules import lose their leading underscore and gain a docstring where they had none, for example `canonical_result.digest`, `engine.recipe_report` and `stock_evidence.required_text`. Code that imported the old private names uses the new ones; nothing is exported from `flahax` and no result differs.
- The nitrogen rules live in `flahax.nitrogen`: the three forms, `nitrogen_rows`, `fitted_targets`, `total_nitrogen`, the ammonium allowance and `total_n_report`, moved from `composition` and `engine`. `evaluate_remedies` takes the planner as an argument, so `fertilizer_workflow` and `evaluated_remedies` no longer import each other. No recipe, total-N report or ammonium cap differs.
- `run_batch` and `BatchOptions` move from `flahax.batch_cli` to `flahax.batch_request`, the water reader to `flahax.water_input`, and `read_json` to `flahax.inputs`; `flahax batch`, `flahax mix` and `flahax.batch_cli.main` behave as before and no output differs. Code that imported those names from `batch_cli` imports them from the new modules.
- `flahax.grower_report` is split into `batch_summary`, `report_html`, `result_wording` and `report_format`. `summarize_batch`, `render_report` and `render_batch_sheet` import from `flahax` as before and no report, sheet or summary differs. Other names move to the new modules; the reason and row helpers lose their underscore.
- One number check, `flahax.inputs.number`, replaces nine private copies in the engine modules and three guards in `flahax batch`. Error codes are unchanged. A numeric string is no longer coerced to a number in delivery contracts, and the stock, pH and stability evidence checks raise `DeliveryError` (still a `ValueError`) for a malformed number.
- Targets are validated by one function, `validate_targets`; `validate_profile` is only for water, maxima and assays and no longer takes the `total_n` flag that let an entry point keep the old rule (#316).
- `tools/check_numeric_review.py` reports `fully_classified` and `scientifically_qualified` as separate outcomes and no longer prints one `valid` flag, so a complete audit cannot be read as scientific qualification (#309).
- The batch report and `plan_stocks` qualify a solubility value through one function (`qualify_single_product`): `verified` only where the recorded temperature range and the concentration basis support it, otherwise the gap is named. `StockPlan.qualification` is new and a solubility-limit record may state an optional `basis` (#307).
- The glossary no longer implies a fixed A/B: the stock assignment may use more than two tanks and the result lists every one (`tanks.tanks`) (#308).
- An absent or zero `N_NH4` target is no requirement and no maximum. The ammonium allowance is now an opt-in preset (`max_ammonium_fraction`), so default recipes may use ammonium nitrate and report NH4-N for review (#290).
- Products sharing an exact name are rejected as `ambiguous_product_name` before dose resolution (#288).
- `plan_stocks` no longer raises `missing_solubility_limit`: with no limit at the temperature it keeps the quantities, lists the product in `StockPlan.unverified` and approves nothing (#295).

### Fixed

- A measured concentration (water, target or assay) above 2,000,000 mg/L, or a `True`/`False`, is an `InputError` instead of an `OverflowError` or non-finite masses; a maximum stays an upper bound, so 1e9 still means no limit. A water file whose `measured_ph` is NaN or infinite is refused (#348).
- The aqueous solver and `nitric_target` raise `DeliveryError` (`out_of_range`, `invalid_totals`, `activity_model_out_of_range`) for a pH, total or ionic strength that is not a number, instead of a `TypeError`; a pH of `True` is no longer read as 1 (#348).
- Sums of floats give the same digits on Python 3.11 and 3.12 or newer: 3.12 changed the built-in `sum`, so results differed in the last digits. The emitted total is compared with `float_sum` in tests (#334).
- Total nitrogen counts an absent urea as a zero requirement: a declared nitrate and a positive ammonium now determine the total, a total that disagrees with them is rejected before fitting (for example `N` 150 with `N_NO3` 100 and `N_NH4` 30), and a consistent total is scored once (#303).
- Coupled recipes are assessed at the emitted reagent dose, and search provenance survives dose reassessment (#288).
- Each solubility row states that it is a single-product value and whether its temperature is verified; a value recorded at another temperature is flagged, not silently accepted (#295).
- The glossary defines stock assignment, required and available tanks, equipment fit and single-product solubility (#296).
- Workflow stage statuses are one documented set (`calculated`, `requires_review`, `needs_input`, `blocked`, `not_calculated`) and a stage with any other status is refused; the developer guide no longer omits `not_calculated` (#300).
- The report and summary now state the numeric criterion for a met target (1e-05 relative, 1e-06 mg/L for a declared zero) instead of "configured tolerances"; the constants are unchanged (#299).
- The README troubleshooting row cites the error codes the CLI emits (#287).
- Catalogue lookups, the sensitivity matrix and cold-solve memory no longer make the full test suite take about an hour (#289).

## [0.7.0] - 2026-11-19

A recipe-design and verification update for growers and agronomists: Sonneveld
feed targets, broader fertilizer search, practical rounded product stocks and
reviewed root-zone feedback. Python 3.11 or newer; no runtime dependencies.
All 135 package-level export names from 0.6.0 remain and 16 are added, but input,
status, solver and saved-session contracts change. Recalculate and review old
workflows. Physical validation remains separate in #41.
[Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.7.0.md).

### Added

- Sonneveld A-D feed-target design from a crop/system baseline, explicit nutrient
  corrections and irrigation EC, integrated with batch and mix. Root-zone samples
  and guide comparisons support grower-approved feed changes, not automatic crop
  control (#264, #266).
- Bounded search over eligible alternative fertilizer combinations, retaining
  verified candidates if later attempts fail. Rank tolerance attainment before
  declared preferences and report the best result found within the budget (#261, #266).
- Rounded volumetric product stocks in batch and TUI preparation, including
  practical copper dosing, carrier-water accounting, dry/product/reagent
  uncertainty, nutrient reserves and pH-range saturation screening (#257, #263, #266, #270).
- Joint fertilizer/reagent problem and search APIs, actual-weighed-recipe
  rescoring, shared material inventories and immutable result archives. Acceptance
  binds exact input/source/result content; a local search result is not a global
  optimality proof (#161, #177, #179, #181, #232).
- Executable Appendix I cases, profile import, saved-session review and repeat,
  grower/agronomist walkthroughs, strict file-format reference and offline
  documentation assets. The 1,000 L examples remain illustrative (#259, #275).

### Changed

- Fit nitrate-N, ammonium-N and urea-N separately; report their sum as total N.
  Absent urea is zero. Absent/zero ammonium is no requirement, with a default
  allowance min(10% of target N, 1.5 mmol/L); an explicit cap replaces it and
  max_ammonium_fraction=None disables the allowance (#209, #213).
- Minimize positive-target relative error without hidden dose or incidental-ion
  penalties. Nonzero ridge is rejected. Preserve positive dose precision and
  hard maxima; report target misses separately from invalid/blocked results (#161, #196, #210).
- Use numerical tolerances of 1e-5 relative for positive targets, 1e-6 mg/L for
  declared zeros and 1e-4 pH. Preparation tolerances are explicit inputs;
  reagent-change tolerance has no default. These are not agronomic safety bands (#210).
- Retain measured-water inventories and residual charge without inventing or
  changing ions. Infer carbon from applicable alkalinity accounting and state
  solvent/carbon assumptions. Reconcile supported product labels and disclose
  unassigned assay amounts (#214, #215, #216).
- Report calculated EC as estimated or range, without a midpoint. The upper
  estimate uses the disclosed 80-per-charge convention for uncovered contributions;
  it is not a proven physical bound. Withhold the disputed Magsul screening total (#224, #244).
- Report feed saturation as risk or information, not precipitation kinetics.
  Solubility rows retain product basis and temperature; a single-product check
  does not qualify a mixed tank. Preserve applicable separation and delivery
  qualifications (#221, #226, #227).
- Use the current catalogue of 24 fertilizers, five pH products and 13 formulas,
  with declared composition/provenance and retained source/model limitations.
  Explicit custom records remain supported (#201, #206, #245).
- Make reagent availability explicit, including acids, bases, empty/custom lists
  and separate reagent refills. Show solid reagents in grams; recompute reports
  from final returned quantities (#229, #231).
- Organize documentation by audience and task; define the Python style policy
  and reviewed exceptions. Compatible prose/import-layout changes preserve
  calculations and scientific data (#271, #273, #275).

### Removed

- The five University of Florida tomato presets and extension-based feed-pH and
  residual-bicarbonate advice. Choose reviewed targets explicitly; user-saved
  targets are not silently rewritten
  ([094b4e0](https://github.com/rafatahmed/Flahax/commit/094b4e0)).
- Obsolete water balance-ion/completeness inputs, label-charge refusals, EC
  partial/refusal statuses and phase blocks fields. Migrate using the documented
  replacement inputs/statuses; do not transfer old acceptance (#214, #215, #216, #221, #224).

### Fixed

- Separate pre-upload release finalization from verified publication receipts,
  enforce matching valid manual/changelog dates, and make packaged README
  documentation links portable to PyPI (#278).

- Reconstruct sequential nutrient rows and limits from the actual returned
  reagent dose; preserve zero-cap sources during joint proposals/refinement
  without loosening numerical limits (#237, #238).
- Validate custom record IDs/names, duplicate names, assays and reagent densities;
  accept valid product names beginning with test_ (#240, #241, #242).
- Preserve native terminal input, Unicode editing and cleanup; integrate verified
  preparation into the TUI and retain source-bound session review (#127, #182, #183, #268, #269).
- Make unchanged Sonneveld sessions replay deterministically across processes.
  Independently schedule all 13 real catalogue formula checks without raising
  timeout or chemistry limits (#272, #274).
- Reconcile current readiness/support references with completed software
  acceptance and separate physical validation. Curate this changelog, restore
  proven encoding damage and check duplicate categories, orphan bullets and
  complete wrapped-entry length (#276, #277).

## [0.6.0] - 2026-10-24

The grower release: FlahaX becomes a tool a grower or agronomist can run without code
(`flahax mix`, `flahax batch`), plans the recipe and its pH reagent together, checks stock
solubility, and moves to Beta. No breaking API change (14 names added, none removed); Python 3.11
or newer, still with no runtime dependencies. Known limits: the full-screen `flahax mix` is alpha
(`--plain` always works; typing "à" on Windows swallows the next key, #127), solubility checks are
single-salt lower bounds, and there is no physical validation yet (#41).
[Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.6.0.md).

### Added

- Troubleshooting for installing, upgrading and the full-screen `flahax mix` in the user guide and the README.
- `flahax mix`: five steps (specification, water analysis, crop formula, fertilizers available, target pH) that save waters, formulas, product stores, acids and sessions under `$FLAHAX_HOME` (default `~/.flahax`) and write a batch sheet for the grower, the agronomist or the full report; `flahax mix sessions/NAME` repeats a batch.
- Full-screen `flahax mix` in a terminal, standard library only (#124): arrow keys, type-to-filter lists, tick lists, and Tanks, Nutrients and Notes views. `--plain`, scripts and pipes keep the line-by-line questions.
- `flahax batch`: one formula and one water to `batch-sheet.html`, `report.html` and `summary.json`, with the pH plan (#79); `--water-share` blends a measured water with RO water (#84).
- Recipe and pH reagent planned together (`plan_coupled_ph`), with pH-up reagents (#74-#77).
- Sourced stock solubility for 20 products (CRC Handbook, Yara, U.S. Coast Guard CHRIS), checked at the stock temperature.
- Materials defined by what they put in the water (`material_chemistry`): a chemical formula, its ions, or a supplier analysis.
- Public API: `plan_coupled_ph`, `reagent_dose`, `catalogue_ph_reagents`, `PhAdjustmentPlan`, `PhCandidate`, `material_chemistry`, `group_tanks`, `default_compatibility_rules`, `TankGrouping`, `ConcentrateTank`, `TankProduct`, `summarize_batch`, `render_report`, `render_batch_sheet`.
- An error-code reference in the user guide covering all 91 codes, checked by a test.
- `SECURITY.md`, a code of conduct (Contributor Covenant 2.1), Codecov coverage, README status badges, and CI on Windows and macOS (#150).
- A draft physical-validation protocol (#41) and the Irriblend-DSW optimiser in the competitor benchmark (#40).

### Changed

- The documentation site is organised for its readers (Diátaxis): Get started, a grower, an agronomist and a developer and researcher guide, Reference (command line, Python API, input files, error codes), Explanation, Evidence and Project, with diagrams; moved pages redirect from their old addresses.
- `flahax --help` describes every command, with examples and links to the documentation and the issue tracker; the README follows the order a reader needs (installation, quick start, commands, troubleshooting); the changelog follows Keep a Changelog 1.1.0 for every release.
- Supplier labels may differ from their chemical's charge balance by up to 1 % (was 0.1 %) (#93).
- A water report without chloride closes its charge balance on alkalinity instead of being blocked (#100).
- Concentration limits and targets use the laboratory water analysis; the charge-balanced water is for chemistry only (#84).
- Untargeted nutrients are assessed once, with the products that supply them; ammonium keeps the 10 % allowance, shown with its source (#92).
- Phases that do not form at feed conditions (hydroxylapatite, goethite, MnHPO4, vivianite) make a plan `requires_review` with the reason, instead of rejecting it (#78).
- The growers page is a task path with a worked example that a test re-runs (#80).
- Development status Beta; Python 3.14 supported; maintainers, affiliation, a full NOTICE of data sources and verified references in `CITATION.cff`.
- Code style: PEP 8 at 99 columns enforced in CI, file headers, and docstrings on every public definition (#120-#122).

### Fixed

- `recommend()` raised "NNLS did not reach optimality" when the water alone exceeded one declared maximum while another was binding (#86).
- Bad input at any entry point, or a damaged session file, gives a plain message instead of a traceback (#117, #149).
- First field tests of `flahax mix`: the formula list (#98), the start screen and `--version` (#102), saved sessions and small weights (#105), unknown acid formulas (#112), repeated notes (#113) and titles (#114).
- Every output of one batch agrees: pH path, weights, acid volume and notes on the terminal, sheet and report (#107-#110).
- The maintainer's trial of the full-screen mode: Windows arrow keys (#135), readable key help (#137), confirm before leaving (#138), filter and tick keys (#139), number display (#140), wrapping (#141), grower words (#142), and #125-#132, #143-#147.
- The 0.5.0 manual and changelog kept the release-candidate wording; publishing now has a finalize step before tagging (#71).

## [0.5.0] - 2026-10-20

Faster and more reliable formulation and equilibrium, chloride products, material traceability
and irrigation EC, with the first fully passing Benchmark v1. Recommended doses change for 20 of
the 26 shipped formulas (catalogue corrections below).
[Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.5.0.md).

### Added

- `recommend()` reports `targetIonBalance` (warning beyond 10 %) and `unmetTargets`, each missed target with its reason (#39).
- Incidental-ion ceilings in the fit (`maximum_concentrations`); any excess is reported in `limitViolations`.
- Potassium chloride and calcium chloride (dihydrate) in the catalogue (30 products), used only when chloride is targeted or allowed.
- Material traceability: identities, grades and lots, `resolve_material` and `nutrient_band`; every catalogue product names its identity, analysis basis and source.
- Experimental irrigation EC25 from speciation (McCleskey 2012), with bounded estimates for uncovered species, phosphate coefficients fitted to Pethybridge et al. (2006), and `calculate_irrigation_ec_band`.
- Per-salt provenance and `identitiesSha256` in `recommend()` results.
- Feed-pH notes against Dutch soilless practice and a residual-bicarbonate warning in the acid plan.
- Documentation site at https://flahax.readthedocs.io/.
- Benchmark v1 snapshot 2026-10-20-linux-df0d30b, the first with every correctness gate passing (#66).

### Changed

- `recommend()` is 2.8-4.0x faster (#59); equilibrium solves are 3-5x and their searches 10-25x faster (#37, #61), with numerically equivalent results.
- Incidental NH4-N is allowed up to the smaller of 10 % of total N and 1.5 mmol/L when the formula has no N_NH4 (#54).
- Incidental-ion ceilings reach their limit in one refit (#56).
- Catalogue: Mg Nitrate is Mg(NO3)2·6H2O; Phosphoric Acid (75%) is a 75 % solution; Calcium Nitrate cites the Haifa sheet; ammonium sulfate and urea cite ChemicalBook sheets.
- Chelates carry their sodium counterions in chemistry, and formulation reports that sodium as incidental Na.
- Chlorine uses 35.45 g/mol everywhere.
- NNLS raises `InputError` at its iteration cap instead of returning a non-optimal fit (#55).

### Fixed

- NNLS stopped early on near-dependent or small-scale problems (#36) and gave start-dependent recipes under ceilings (#68).
- The equilibrium solver failed between pH 4.2 and 5.05 for chelate-rich solutions (#52) and stalled at some near-singular states.
- Catalogue chemistry dropped chloride and assumed a calcium salt carried nitrate.
- Benchmark v1 measured no timings (#64).

### Removed

- Internal specifications and plans from the repository.

## [0.4.0] - 2026-10-17

The first release under the Apache License 2.0, with water analyses speciated at their measured
pH. [Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.4.0.md).

### Added

- `balance_water_analysis`: a laboratory water analysis speciated at its measured pH, carbon from the analysis or titrated alkalinity, and the remaining charge closed on Cl- or Na+ (imbalances above 5 % rejected). The workflow accepts `measured_ph` and reports `water_balance`.
- Publication drafts under `docs/publication/`, excluded from the source distribution.
- The author's ORCID in `CITATION.cff`.

### Changed

- Licence: Apache License 2.0 with a `NOTICE` file. Releases up to and including 0.3.1 remain under the Flaha Free Use License 1.0.
- The release workflow uploads only a tag that matches a new package version, after the full tests, clean installs, the live PHREEQC replay and reviewer approval, via PyPI Trusted Publishing.
- The documentation covers 0.3.1 and 0.4.0.

### Removed

- Two unreferenced 0.2.0 images from `docs/` and the source distribution.

## [0.3.1] - 2026-10-17

Replaces the yanked 0.3.0, whose source distribution contained a third-party PDF, and adds the
planning commands and reports. [Full notes](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.3.1.md).

### Added

- Command-line workflow, EC screening and injector sizing (interactive or JSON); the original stdin contract is unchanged.
- Pre-acid EC screening for the exact SQM brands (unknown accuracy) and channel volume and flow sizing for pump, venturi and Dosatron injectors.
- Recipe-calibrated EC25 for stock tanks and the irrigation solution, meter TDS conversion, and recipe-preserving injection and pump planning.
- Source-water-to-formulation orchestration, calculated pH, and single-acid planning for nitric, phosphoric, sulfuric and citric acids, with four PHREEQC acid references.
- An offline HTML capability report with accessible charts, runnable `examples/`, a complete public API inventory and seven manual examples.

### Changed

- FlahaX is described as a plant-nutrient chemistry engine (planned for FlahaFAST, not yet integrated).
- The standard workflow offers nitric and phosphoric acids; zero-target incidental nutrients are separated from the positive-target fit.

### Removed

- The supplied YaraVita guide and other manufacturer PDFs from Git tracking and the source distribution; their SHA-256 hashes are recorded.

## [0.3.0] - 2026-09-27 [YANKED]

Yanked on PyPI on 2026-10-17, after 0.3.1 was published: its source distribution contained a
third-party PDF. Use 0.3.1. Core `recommend` and CLI input contracts are unchanged, with no
third-party runtime dependencies; the chemistry boundary is 25 °C, Davies I ≤ 0.1 mol/kg water,
fixed product oxidation states and closed analytical inorganic carbon. Hosted checks were blocked
by account billing; the maintainer approved publication on verified local evidence.
[Release record](https://github.com/rafatahmed/Flahax/blob/main/docs/releases/0.3.0.md).

### Added

- One bounded mixed aqueous model for all 28 catalogue product conversions, with preserved PHREEQC product, phase and nitric-acid reference evidence.
- Assay-qualified equilibrium-to-delivery planning: explicit water mass, reagent density, nitrate contribution, nutrient rescoring and source hashes.
- Dedicated acid-channel checks and rejection of target supersaturation or formed solids during delivery validation.
- Isolated wheel and sdist verification, hash-pinned external PHREEQC provisioning and a required live-reference CI job.
- A self-contained user manual shipped in the wheel and source distribution, with tested Python examples.

### Changed

- Public nitric-target functions return `AcidResult`; use `EquilibriumPhPlan` for reagent-volume planning. Earlier reduced-model fixtures keep explicitly named legacy solvers.
- Delivery record schema `0.1` and chemistry model identifiers are versioned independently of the package.

### Fixed

- Identical initial and target pH return exactly zero nitric acid.
- CLI examples supply the required salts array; historical chemistry notes are archived separately.
- Test calibration dates are deterministic; runtime calibration expiry remains enforced.

## [0.2.0] - 2026-09-25

The package baseline for fertilizer formulation, published with a PyPI trusted publisher. Earlier
development history remains in Git; this changelog does not claim it for the 0.2.0 artifact.

### Changed

- Releases are published to PyPI with a trusted publisher.

## [0.1.0] - 2026-09-25

### Added

- The first FlahaX package on PyPI, with its release workflow.

[unreleased]: https://github.com/rafatahmed/Flahax/compare/v0.7.2...HEAD
[0.7.2]: https://github.com/rafatahmed/Flahax/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/rafatahmed/Flahax/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/rafatahmed/Flahax/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/rafatahmed/Flahax/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/rafatahmed/Flahax/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/rafatahmed/Flahax/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/rafatahmed/Flahax/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/rafatahmed/Flahax/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/rafatahmed/Flahax/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/rafatahmed/Flahax/releases/tag/v0.1.0
