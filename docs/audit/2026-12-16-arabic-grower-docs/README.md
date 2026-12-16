# Audit of the nine English grower pages before the Arabic translation

Date: 2026-12-16. Base commit: `fa3e2801` (version 0.7.3.dev0, branch `docs/arabic-grower-docs`).
Tracking issue: #531 "Arabic documentation for growers: first batch" (no earlier issue or pull request on Arabic or translation existed).
Spec: `docs/superpowers/specs/2026-12-16-arabic-grower-docs-design.md` (section "Audit (before drafting)").
Nothing in this audit changes an English page.

Status after the audit: the audit was run against `fa3e2801`. The English fixes for #532 to #537 then landed in PR 538 (merge commit `3df99267`, all six issues closed), and this branch was rebased onto main after that merge, so the English pages now include them. Findings below are kept as found and marked "Resolved by PR 538"; the safety statements in the last sections were re-checked against the merged English (2026-12-16) and are the list the Arabic is checked against.

The nine pages: `start/install`, `start/first-batch`, `start/choose-workflow`, `grower/index`, `grower/inputs`, `grower/run-a-batch`, `grower/batch-sheet`, `grower/mix-safely`, `explanation/scope-and-limits` (all under `docs/site/`).

## English issues filed

| Issue | Page | Problem | Fix before translation? | Status |
|---|---|---|---|---|
| #532 | `explanation/scope-and-limits` (also `grower/inputs`, `agronomist/batch-command`) | The command line applies a 10 % ammonium allowance by default as an assumption (#395, unreleased); the pages say the allowance is optional and must be selected | Yes. Validity statement: its own English PR first | | Resolved by PR 538: `scope-and-limits` (lines 70-77) now says the commands apply the default ammonium allowance as an assumption (10 %, at most 1.5 mmol/L, listed as "Assumed", declined with `flahax batch --ammonium-allowance 0`); `grower/inputs` (line 10) says the same |
| #533 | `grower/mix-safely` | Quotes the reason code `conflicting_targets`; the grower sheet and result screen print "conflicts with other targets" | Yes. Safety statement: its own English PR first | | Resolved by PR 538: `mix-safely` (lines 28-29) says "conflicts with other targets" and that the code `conflicting_targets` appears only in the agronomist report and `summary.json` |
| #534 | `grower/run-a-batch` | Last sentence introduces `flahax batch` steps that no longer exist on the page | Yes | | Resolved by PR 538: the dangling sentence is gone from `run-a-batch` |
| #535 | `grower/run-a-batch` | Names a third output choice "Developer or manager"; the wizard offers "Full report" | Yes | | Resolved by PR 538: `run-a-batch` (line 80) names **Full report** |
| #536 | `grower/index`, `grower/run-a-batch`, `grower/batch-sheet` | The pH reagent container is called "acid container" and "reagent container"; the sheet heading is "pH reagent" | Yes | | Resolved by PR 538: `run-a-batch` (lines 18, 78) and `batch-sheet` (line 30) say "reagent container" for the vessel and "pH reagent" for the sheet heading; `grower/index` (line 35) says "pH reagent" |
| #537 | `grower/inputs` | "Use `ro`" for RO water; `flahax mix` has no `ro` to type (it is the `--water` value of `flahax batch`) | Yes | | Resolved by PR 538: `inputs` (line 7) says choose *RO water (no ions)* in `flahax mix` and `--water ro` in `flahax batch` |

Findings in `mix-safely` and `scope-and-limits` (#532, #533) were not folded into the Arabic PR; the English correction (PR 538) is merged and the Arabic of those two pages is now written against the corrected text.

## Findings table

Kinds: version/date claim, quoted CLI text, outbound link, term, safety/validity statement. Dispositions: fix in English first, handle in Arabic, none.

### start/install

| Finding | Kind | Disposition |
|---|---|---|
| "Published **0.7.2** (2026-12-05)": true (tag `v0.7.2` dated 2026-12-05; `CHANGELOG.md` agrees) | version/date claim | handle in Arabic: do not carry the date or the next version into the Arabic body; say "the published release" and show `python -m pip install flahax` and `flahax --version`; keep any version number as an `ar-literal-exempt` line only if the spec's numbers check demands it |
| "This source checkout is **0.7.3.dev0**": true (`pyproject.toml`, `flahax --version` prints `FlahaX 0.7.3.dev0`); changes with every release | version/date claim | handle in Arabic, as above. The English page dates quickly: each release forces a hash update |
| `python -m pip install flahax==0.7.2`, `Python 3.11 or newer` | version/date claim | handle in Arabic: version numbers are digit strings the numbers check compares; if the Arabic drops `0.7.2` and `0.7.3.dev0`, name the exemption comment (see Review Focus in the plan) |
| `flahax --version`, `python -m flahax --version`: both work. Real output `FlahaX 0.7.3.dev0` | quoted CLI text | none |
| `.\.venv\Scripts\Activate.ps1`, `source .venv/bin/activate` in a bash block | quoted CLI text | none (fenced blocks stay identical) |
| Links leaving the nine pages: `first-recipe.md`, `offline.md`, `../reference/manual.md#installing-and-upgrading` (anchor exists via the included user guide) | outbound link | handle in Arabic: link to the English page and say so |
| External: `git+https://github.com/rafatahmed/Flahax.git@main` (inside a fenced block) | outbound link | none |

### start/first-batch

| Finding | Kind | Disposition |
|---|---|---|
| "It takes about five minutes" | version/date claim | handle in Arabic: keep "5" as digits |
| `RO water (no ions)`, `A packaged formula`, `The whole catalogue`, `No pH reagents available`: all match the real `flahax mix --plain` menus (steps 2/5, 3/5, 4/5 and pH reagents) | quoted CLI text | none; the Arabic keeps these labels in English verbatim |
| Target pH 5.8 default: real prompt `Target pH of the final solution [5.8]` | quoted CLI text | none |
| "who the sheet is for (grower, agronomist or full report)": real prompt `Output depth`, entries `Grower: tanks A and B, and the pH reagent`, `Agronomist: adds the nutrient table and the pH path`, `Full report` | quoted CLI text | none |
| Result views `Tanks`, `Nutrients`, `Notes`; a blocked plan opens on Notes (`mix_results.first_view`); `Not usable as planned` is the real blocked text; "Press Q and then Y to leave" matches `Leave the results? The sheets are saved in <folder>. Y/N` | quoted CLI text | none |
| Real replay output (`flahax mix sessions/NAME`) recalculates and prints the same sheets; `flahax mix sessions` lists sessions | quoted CLI text | none |
| Links leaving the nine pages: `../grower/sonneveld-walkthrough.md`, `migration.md` | outbound link | handle in Arabic |
| Terms: "reagent container" (consistent with the sheet's container wording) | term | none |

### start/choose-workflow

| Finding | Kind | Disposition |
|---|---|---|
| Mermaid diagram with English node labels (`flahax mix`, `flahax mix --sonneveld-batch`, `flahax batch`, `plan_fertilizer_workflow`); the page says the table replaces it when diagrams are unavailable | quoted CLI text | handle in Arabic: the table carries the content; diagram text is Arabic where it is prose and English where it is a command or function name. `plan_fertilizer_workflow` exists in `fertilizer_workflow.py` |
| From this page, twelve distinct pages are linked: `../agronomist/batch-command.md`, `../agronomist/reading-results.md`, `../agronomist/sonneveld-appendix-i.md` (also `#interpret-the-checks`), `../developer/python-api.md`, `../developer/verification.md`, `../developer/water-to-delivery.md`, `../explanation/how-a-recipe-is-calculated.md`, `../grower/sonneveld-walkthrough.md` (also three anchors), `../reference/api.md`, `../reference/file-formats.md` (also `#sonneveld-import-profile`), `first-recipe.md`, `migration.md`. Across the nine pages, links leave to twenty distinct English pages (recounted 2026-12-16 from the markdown links outside fenced blocks); all files and anchors exist | outbound link | handle in Arabic: link to the English pages and say so; the audience paths for agronomist and developer lead only to English pages |
| Audience labels Grower, Agronomist, Developer | term | handle in Arabic (Task 3 table) |

### grower/index

| Finding | Kind | Disposition |
|---|---|---|
| Mermaid diagram with five steps, labels in English | quoted CLI text | handle in Arabic |
| Command `flahax mix sessions/NAME`: real, works | quoted CLI text | none |
| Table row says "Tank A, tank B and the acid container" | term | fix in English first (#536); resolved by PR 538 (#536), Arabic follows the corrected English |
| Links leaving the nine pages: `sonneveld-walkthrough.md` (twice) | outbound link | handle in Arabic |

### grower/inputs

| Finding | Kind | Disposition |
|---|---|---|
| "use `ro`" is the `flahax batch --water ro` value, not something to type in `flahax mix` | quoted CLI text | fix in English first (#537); resolved by PR 538 (#537), Arabic follows the corrected English |
| "the incidental-ammonium allowance is an optional, separate policy" | safety/validity statement | fix in English first (#532); the Arabic is not written ahead of it; resolved by PR 538 (#532), Arabic follows the corrected English |
| Link leaving the nine pages: `../agronomist/batch-command.md` | outbound link | handle in Arabic |
| The lab report "entered as printed, in its own units": consistent with the real prompts `Enter = not measured, 0 = measured zero, <DL = below detection, e.g. <0.02` | quoted CLI text | none |
| `python -m pip install flahax`, `--upgrade` | version/date claim | none |

### grower/run-a-batch

| Finding | Kind | Disposition |
|---|---|---|
| Last sentence "The steps below do the same with `flahax batch`..." has nothing below it | quoted CLI text | fix in English first (#534); resolved by PR 538 (#534), Arabic follows the corrected English |
| "**Developer or manager**: both, plus the full report and `summary.json`" is not a wizard option (it is `Full report`) | quoted CLI text | fix in English first (#535); resolved by PR 538 (#535), Arabic follows the corrected English |
| "the acid container" (twice) | term | fix in English first (#536); resolved by PR 538 (#536), Arabic follows the corrected English |
| "Enter means not measured, `0` a measured zero, and `<0.02` below detection": matches the real prompt text | quoted CLI text | none |
| "at least 80 x 24": `mix_tui.MIN_WIDTH, MIN_HEIGHT = 80, 24` | version/date claim | handle in Arabic: keep `80 x 24` in digits |
| `flahax mix`, `flahax mix sessions/tomato-ro`, `flahax mix sessions/tomato-ro --review-reagents`, `flahax mix --plain`, `flahax mix --sonneveld-batch profile.json --output results`: all accepted by `flahax mix --help`; `--review-reagents` runs and saves `<name> reviewed` | quoted CLI text | none |
| "Space ticks the fertilizers you have": after typing a filter the key is Tab (`ticks-filtered` help text: `Tab Tick`) | quoted CLI text | none for now: true for the unfiltered list; noted so the Arabic does not claim more than the English |
| "Dry checklist amounts below 0.001 g are displayed as diagnostic quantities": the 0.001 g threshold is in `report_format.py` | version/date claim | handle in Arabic: keep `0.001` as digits |
| Links leaving the nine pages: `sonneveld-walkthrough.md` (twice), `../reference/file-formats.md#sonneveld-import-profile` | outbound link | handle in Arabic |
| Page lists the profile keys in code spans (`title`, `sonneveld`, `final_volume_litres`, ...) | quoted CLI text | handle in Arabic: all spans stay in English |

### grower/batch-sheet

| Finding | Kind | Disposition |
|---|---|---|
| Statuses `Calculation complete.`, `Review required.`, `Not usable as planned.`, `Preparation: does not fit.`: all appear in the real output (`Calculation complete, not physically validated.`, `Review required: unresolved qualifications remain.`, `Not usable as planned: ...`, `Preparation: does not fit`) | quoted CLI text | none |
| Card names `What the solution will contain`, `Check after mixing`, `Scientific qualifications`, `Full calculation evidence`: all appear in the real sheet. The pH reagent card is headed `pH reagent` on the sheet, not "Reagent container" | quoted CLI text | container wording fixed in English first (#536); resolved by PR 538: the page now says the heading is "pH reagent" and the vessel is the reagent container |
| Worked example (100 L tanks, 10 L reagent tank, 1:100): real run gives `Irrigation supplied: 10,000 L at 1:100`, `Each full fill: add 15.9 mL to water and make up to 10 L.`, `Use 10 fills total (9 refills) at 1:100 injection.` | quoted CLI text | none |
| Real sheet also prints `Never add acid to tank A.` and, in the tank A list, a line `Ammonium Nitrate numerical residue: 1.11029e-12 g`. The page is correct; the residue line is existing behaviour, not an English page problem (a similar console case was #472, closed) | quoted CLI text | none |
| `add acid to water, never water to acid` and `tank A must never be acidified` | safety/validity statement | none; listed under "Safety statements" below so the Arabic is checked claim by claim |
| `output 2 of flahax mix`: matches `... (flahax mix, output 2)` on the sheet | quoted CLI text | none |
| Mermaid diagram (tank layout, labels in English) | quoted CLI text | handle in Arabic |
| Link leaving the nine pages: `../agronomist/reading-results.md` | outbound link | handle in Arabic |
| Numbers: 100 L, 10 L, 1:100, 10,000 L, ten fills, nine refills | version/date claim | handle in Arabic: Western digits |

### grower/mix-safely (safety statements: see below)

| Finding | Kind | Disposition |
|---|---|---|
| "the reason `conflicting_targets`": the grower sheet prints "conflicts with other targets" (`grower_sheet.REASON_WORDS`); the code appears only in `summary.json`, the evidence block and the agronomist report | safety/validity statement | fix in English first (#533); the Arabic is not written ahead of it; resolved by PR 538 (#533), Arabic follows the corrected English |
| No link leaves the nine pages | outbound link | none |
| Terms: precipitation note, charge-imbalance warning, drainage EC | term | handle in Arabic (Task 3 table) |

### explanation/scope-and-limits (safety/validity statements: see below)

| Finding | Kind | Disposition |
|---|---|---|
| "no ammonium maximum is added unless the optional incidental-ammonium allowance is selected" | safety/validity statement | fix in English first (#532); the Arabic is not written ahead of it; resolved by PR 538 (#532), Arabic follows the corrected English |
| "Checked against pinned PHREEQC 3.8.6 (USGS)": matches `catalogue_chemistry.PHREEQC_MINTEQ_V4` | version/date claim | handle in Arabic: keep `3.8.6` as digits |
| "25 °C", "ionic strength up to 0.1 mol/kg water", "1 L of finished solution as 1 kg": match `aqueous_model` (limit 0.1) and the user guide | version/date claim | handle in Arabic: digits |
| "The available tank count" | term | none: the glossary avoids "Tank count" as a name for Required/Available tanks; here it is a plain count in a sentence. The Arabic says "available tanks" |
| "`flahax mix --plain` when the console cannot support full-screen": real | quoted CLI text | none |
| Links leaving the nine pages: `how-a-recipe-is-calculated.md`, `../models/reference-fixtures.md`, `../models/chemistry-coverage-matrix.md`, `../agronomist/stock-assignments.md`, `../evidence/physical-validation-protocol.md`, `../evidence/computational-review.md`, `../changelog.md`, `../start/migration.md` | outbound link | handle in Arabic |

## Quoted CLI text: method

Run on the base commit (`fa3e2801`, before PR 538; the later English edits touch wording only and were re-read, not re-run) in a clean worktree, `PYTHONPATH=src`, `py -3.13 -m flahax ...`, a scratch `FLAHAX_HOME`.

- `flahax mix --plain` with every prompt left at its default (RO water, Cucumber formula, whole catalogue, pH 5.8, grower depth): menus, defaults and result lines recorded above. Version line: `FlahaX 0.7.3.dev0 mix: five steps. Enter keeps the value in brackets; Ctrl+C stops.`
- Same with 100 L tanks, a 10 L reagent container, ratio 100: the batch-sheet example reproduces (`10 fills total (9 refills)`).
- `flahax mix sessions/NAME` replay, `flahax mix sessions` (prints `Saved sessions: ...`), `flahax mix ... --review-reagents --plain` (saves `<name> reviewed`).
- `flahax batch --formula "Tomato (Howard Resh)" --water ro --output DIR`: runs (`FlahaX 0.7.3.dev0: Tomato (Howard Resh) - ready`). Without `--water` the command prints its usage and exits: no page quotes batch output, so there was nothing else to compare.
- The full-screen wizard was not driven; its text was read from `mix_tui.py` and `mix_results.py` (view names, quit prompt, minimum size, key help).

## Safety statements to check claim by claim

### grower/mix-safely (every claim, re-checked against the merged English)

1. FlahaX plans a batch; it does not dose anything; results are calculations to check; after mixing, measure.
2. Measure pH and EC of the final solution at the dripper or tank outlet after a few minutes of mixing; write both on the sheet.
3. If pH is off target, adjust in small steps and measure again; never add more acid than the sheet plans in one go.
4. EC: compare with the estimated EC and its range; if substantially different, check weighing, product grade, water analysis and measurement conditions; use individual nutrient analysis to verify delivered concentrations.
5. Each concentrate tank is checked for undissolved product or cloudiness; tank A must not be cloudy.
6. Keep the sheet with its measured values; re-run with a new analysis when the water source, the season or the product grade changes.
7. Call an agronomist when: the sheet is blocked and the reason is not fixable by the grower; the sheet requires review and a reason (especially a precipitation note or the chemistry assumption) cannot be judged; a large charge-imbalance warning cannot be explained or the water breaks a limit even at a small share; targets are missed with the reason "conflicts with other targets" (the code `conflicting_targets` appears only in the agronomist report and `summary.json`; the search has not found a satisfactory fit; review products and constraints; this does not prove the formula impossible); measured pH or EC differs a lot with no weighing or product error found; plants show deficiency or toxicity symptoms or drainage EC or pH drifts between irrigations.

### explanation/scope-and-limits (every claim, re-checked against the merged English)

1. FlahaX turns targets, source water and products into a practical batch recipe; the user reviews and chooses.
2. Supported workflows (six rows): finished-feed recipe; feed targets revised from observations (auditable Sonneveld A to D targets and a preview bound to grower approval); alternative recipe within a search budget; verified rounded preparation; concentrate delivery plan; review and repeat.
3. The ordinary interview plans nutrient tanks and a separate reagent channel; the Sonneveld path can verify direct preparation of a stated final volume with separate product stocks; tank count and compatibility determine layouts; missing mixture evidence stays visible.
4. Root-zone samples inform an explicitly approved adjustment; the grower or agronomist chooses the correction and judges the crop response; season-long crop management, automatic control of recirculation or drainage, and operating pumps or valves are outside the supported workflow.
5. A passing result establishes only the checks and assumptions used; numerical acceptance, the rounded-preparation tolerance and crop suitability are separate decisions; a bounded search reports its scope and a budget-limited result can leave recipes unexplored.
6. Rounded preparation uses the stated uncertainty; bounds, sampled pH and nominal saturation screening have the coverage the result states; an unmeasured supplier assay or equipment error needs qualification; root-zone approval does not certify physical preparation.
7. Chemistry model: 25 °C, Davies activity coefficients, ionic strength up to 0.1 mol/kg water; concentrated stock tanks are outside the model; oxidation states and carbon condition explicit; 1 L of solution taken as 1 kg of solvent; speciation and saturation indices support a thermodynamic assessment, and precipitation rates and what forms during mixing need physical evidence; checked against PHREEQC 3.8.6.
8. Preparation and measurement table (four rows): nutrient delivery, pH and EC, stock assignment, feed suitability, each with the physical qualification that remains.
9. Concentrated mixtures need applicable evidence through the stock qualification workflow; single-product solubility alone leaves a shared stock mixture unqualified; products without applicable data are identified.
10. User-declared maxima apply as supplied; when no ammonium requirement is declared no ammonium maximum is added to the fit, yet `flahax mix` and `flahax batch` apply a default ammonium allowance as an assumption (10 % of the nitrogen target, at most 1.5 mmol/L, Dutch soilless practice), listed as "Assumed", not changing the recipe; `flahax batch --ammonium-allowance 0` declines it and then added ammonium nitrogen needs a declared maximum or the recipe requires review; the library preset `max_ammonium_fraction` is separate and stays opt-in; review the limits actually used (re-based on the corrected English, #532).
11. Validation status: computational reference and software-test evidence; laboratory and field validation remain open; the author's assessment records its scope.
12. Read review notes; for a blocked preparation resolve the input, equipment or constraint issue and recalculate; record measured pH and EC with the sheet; analyse individual nutrients when checking delivered composition; the full-screen TUI supports the tested console interactions, `flahax mix --plain` otherwise.

### Safety statements in other pages (checked against the Arabic as well)

- `grower/inputs`: the commands apply a default ammonium allowance (10 % of the nitrogen target, at most 1.5 mmol/L) as an assumption shown as "Assumed"; maxima such as Na and Cl are declared explicitly; for RO water choose *RO water (no ions)* in `flahax mix` (`--water ro` in `flahax batch`), and no lab report is needed for RO or desalinated water alone.
- `grower/batch-sheet`: tank A never takes acid and is never acidified; calcium and micronutrients stay together, apart from sulfates and phosphates; for acid products add acid to water, never water to acid; "Calculation complete" does not establish physical validation, supplier compatibility or measured performance; a blocked or non-fitting plan gives diagnostic quantities only, no preparation instructions or tick boxes; a positive small dose is never shown as zero; digits are computational precision, not measurement accuracy; the reagent is split into one-tenth fills, not the whole amount in the first fill; the sheet heading is "pH reagent" and the vessel is the reagent container.
- `start/first-batch`: read every status and qualification before using a result; an old acceptance does not authorise a changed result; blocked quantities are diagnostic.
- `grower/run-a-batch`: the wizard's third output choice is "Full report" (everything in Agronomist plus the complete report and `summary.json`); a blocked batch shows diagnostic quantities without preparation instructions; capacity never waives an incompatibility; missing or condition-limited solubility evidence stays qualified; changed inputs or model sources need review; no terminal action grants result acceptance.

## Review by a second reader

`mix-safely` and `scope-and-limits` need a second reader from the field (a grower or agronomist who reads Arabic) before they become `reviewed`. Reader and date: not yet chosen (to be recorded here by the author).

## Terms used by the nine pages

Match with `GLOSSARY.md`: "yes" means the term and its meaning are the glossary's; "partly" means the page uses a variant or the sheet's wording; "no" means the glossary does not define it.

| Term as the pages use it | In GLOSSARY.md | Note |
|---|---|---|
| formula, crop formula, packaged formula | yes (Formula) | mg/L targets in the finished feed |
| recipe | yes (Recipe) | |
| catalogue, The whole catalogue | yes (Catalogue) | the menu label stays English |
| pH reagent, pH reagents | yes (pH reagent) | pages also say "acid" and "acids and bases" ("acid container" was removed by PR 538, #536) |
| reagent container | no | the vessel; sheet heading is "pH reagent" (#536, resolved by PR 538) |
| Tank A, Tank B, tank A / tank B | yes (Tank A / Tank B) | calcium and micronutrients in A, sulfates, phosphates, magnesium sulfate in B |
| stock assignment, tank assignments | yes (Stock assignment) | |
| available tanks ("tank count") | yes (Available tanks) | page wording "tank count" only in a sentence |
| single-product solubility | yes (Single-product solubility) | |
| status: Calculation complete / Review required / Not usable as planned | partly (Status: ready, review, blocked) | the sheet wording is not the glossary's |
| ready, review, blocked | yes (Ready, Review, Blocked) | |
| Preparation (does not fit / not verified) | yes (Preparation) | |
| standing qualification, qualification | partly (Standing qualification) | "qualification" alone is used for open items |
| precipitation risk, precipitation note | partly (Precipitation risk) | |
| EC range, estimated EC | yes (EC range) | |
| stated model condition, chemistry model conditions | partly (Stated model condition) | |
| acceptable range, acceptable deviation range | partly (Acceptable deviation range) | page says "your acceptable range" |
| ammonium allowance, incidental-ammonium allowance | yes (Ammonium allowance) | see #532 (resolved by PR 538: default allowance, declinable) |
| Sonneveld target design, Sonneveld profile | yes (Sonneveld target design) | |
| root-zone feedback, root-zone sample, guide values | yes (Root-zone feedback) | |
| rounded preparation, rounded quantities | yes (Rounded preparation) | |
| target fit, chemical stability, model basis | yes | appear in the glossary; pages use plain words ("targets are missed", "stock that does not dissolve") |
| grower, agronomist, developer | no | audiences |
| water analysis, water report, lab report | no | |
| RO water, desalinated water | no | |
| measured pH, bicarbonate, alkalinity | no | |
| charge balance, charge imbalance | no | |
| below detection, not measured, measured zero | no | prompt wording |
| mg/L, meq/L, mmol/L, mol/kg | no | units, symbols stay Latin |
| injection ratio, injector, litres of irrigation per litre of stock | no | |
| stock, stock batch, stock temperature, concentrate, concentrate tank | no | |
| fill, refill, reagent fill | no | |
| tank capacity, final volume | no | |
| irrigation, dripper, drainage EC | no | |
| EC, pH | no | symbols |
| fertilizer, product, chemical, compound, custom product | no | "chemical" and "compound" are the two product kinds in step 4 |
| label analysis, assay, certificate of analysis, density, strength | no | |
| nitrogen forms, NO3, NH4, urea, P2O5, K2O, micronutrients, chelating agent | no | |
| maximum concentration, declared maximum, limit | no | |
| target, nutrient target | no | |
| achieved, difference, residual | no | |
| session, saved session, replay, migration, stale | no | |
| batch sheet, agronomist report, summary.json, notes | no | outputs |
| full screen (TUI), plain mode, line by line | no | `flahax mix --plain` |
| diagnostic quantities | no | |
| scientific qualifications, uncertainty, model/source identifier | no | |
| physical validation, laboratory validation, field validation | no | |
| activity coefficients (Davies), ionic strength, speciation, saturation index, thermodynamic, phase | no | model terms in scope-and-limits |
| oxidation state, closed analytical inorganic carbon, solvent mass | no | |
| PHREEQC | no | proper noun, stays Latin |
| supersaturation, precipitation, undissolved product, cloudiness | no | |
| search budget, candidate, alternative recipe | no | |
| rounding increment, tolerance, nutrient ceiling, nutrient bounds | no | |
| virtual environment, PATH, checkout, development version, upgrade, force-reinstall | no | install page |
| Windows Terminal, PowerShell, cmd | no | product names, stay Latin |
