# FlahaX development roadmap

Updated 2026-10-17. Status: proposed priorities, not scheduled releases. The
published baseline is [0.4.0](https://pypi.org/project/flahax/0.4.0/)
(Apache-2.0, measured-pH water balancing).
The [implementation ledger](implementation-roadmap.md) retains P0–P7
acceptance and historical audits.

Site planning ([site planning](site/developer/site-planning.md), [source review](site/evidence/source-sheet-review.md)),
the water-to-delivery workflow and the EC/injection planner shipped in 0.3.1.
General concentrated A/B EC, acid-adjusted full-recipe conductivity and
manufacturer-qualified equipment model selection remain open; brochure anchors
do not close these gaps.

## Assumptions and baseline

FlahaX remains a dependency-free Python planning library and CLI. Preserve the existing `recommend` contract, explicit g/L versus g/kg-water boundaries, model identifiers, source hashes and error semantics. FlahaFAST integration is owned by its separate project. No dates, staffing or expansion of the chemical domain have been agreed.

The repository already implements catalogue conversion, coupled equilibrium, measured-curve and nitric-acid pH planning, stocks, pump-planning values and composed delivery plans. It has golden PHREEQC evidence, failure reproducers and isolated distribution checks. Hardening should extend these assets instead of replacing them with a new solver or removing older exported compatibility APIs.

Hosted acceptance P6.6/P6.7 is closed: Python 3.11–3.13 jobs and the pinned live PHREEQC replay pass on `main` (first on `2e257d5`, run `38967066279`). The 0.4.0 candidate passes 162 local tests with live PHREEQC. From 0.4.0, publication runs the same checks inside the [hardened release workflow](publishing.md).

## Milestones and acceptance

The [water-to-delivery](site/developer/water-to-delivery.md) workflow (0.3.1) does not
authorize a commercial dose from an incomplete water analysis. 0.4.0 anchors
source water at its measured pH; a field evaluation against measured pH, acid
demand and laboratory nutrient analyses is planned
([publication drafts](publication/README.md)). The
[EC/injection planner](site/developer/conductivity.md) still lacks real calibration packs and
hold-out validation; synthetic interpolation tests are not physical accuracy
evidence. Automatic EC-setpoint dosing and a universal concentrated-stock
conductivity model are not claimed.

Version labels below are proposals. Assign a responsible maintainer before starting each milestone; publish only after review and explicit release authorization.

| Order / candidate | Work and code anchors | Acceptance before completion | Suggested accountable role |
|---|---|---|---|
| M1 / 0.3.1 — done | Close P6.6/P6.7; `.github/workflows/test.yml`, `tools/verify_distribution.py`; reconcile release records | Successful Python 3.11–3.13 hosted distribution jobs and required pinned PHREEQC replay for the reviewed revision; retain run URLs, artifact hashes and actual skip counts; fresh PyPI install verification recorded | Maintainer; GitHub account holder for billing |
| M2 / 0.3.x | Expand input and numerical robustness in `aqueous_model.py`, `product_conversion.py`, `equilibrium_delivery.py` and planning contracts | Reproducible edge-case corpus; finite-input rejection, conservation, phase complementarity and convergence checks; failure cases return documented errors; existing golden tolerances and source provenance preserved | Numerical/model maintainer |
| M3 / 0.5.0 candidate | Stabilize consumer contracts, diagnostics and repeatable reports; `delivery_contracts.py`, `delivery_plan.py`, public exports | Documented serialization/version policy, round-trip and invalid-record tests, stable error codes and migration notes; compatibility tests for existing API/CLI examples | API maintainer |
| M4 / later minor releases | Choose one validated capability extension from the opportunity table | Approved scope and source data first; independent reference cases and rejection boundaries; documented compatibility and performance impact | Maintainer with model reviewer |

M1 is complete: hosted checks passed on `main` at `2e257d5` (run `38967066279`; see the [0.3.1 release audit](site/evidence/release-evidence.md#031-release-audit---2026-10-17)) and 0.3.1 was verified by a fresh PyPI installation. 0.4.0 added measured-pH balancing outside these milestones. M2 can progress in parallel. M3 depends on agreed contracts; M4 chemistry changes depend on M2 regression coverage and their own scientific evidence. No future release inherits the 0.3.0 CI exception automatically.

## Hardening backlog

| Priority / ID | Concrete next increment | Evidence required |
|---|---|---|
| Done H1 | Hosted jobs failing on an account restriction | Resolved for 0.3.1: passing jobs with supported-version artifact checks and zero-skip reference replay |
| P1 H2 | Extend tests for NaN/infinity, negative/zero values, unknown ions, pH endpoints, I near 0.1, temperature rejection and extreme assay/volume inputs | Parameterized public-entry-point cases assert documented results/errors; no incidental traceback or plausible-looking invalid plan |
| P1 H3 | Exercise phase onset, disappearance, near-zero totals, competing phases and difficult Newton/active-set cases | Seeded generated cases; component residuals within declared tolerances, nonnegative solids and phase complementarity; retain minimized failures |
| P1 H4 | Improve convergence diagnostics around the existing iteration limits and line search | Failures identify stage, iteration count and residual without changing successful return contracts; deterministic regression cases |
| P1 H5 | Expand composed-plan rejection tests across mismatched record IDs, assay changes, stale calibration, acid-channel conflicts and altered recipe/stock data | Complete measured-curve and equilibrium paths reject inconsistent evidence and preserve atomic validation |
| Done H6 (#347) | Benchmark baselines and budgets: `python -m tools.performance_budgets` checks module, solve and iteration counts (hard) and calibrated timings (reported) against `benchmarks/budgets.json`. Earlier scope: baselines for formulation, mixed equilibrium and nitric-target planning | Fixed representative fixtures, machine/Python metadata, median and tail timing plus iteration counts; agree budgets after measurement, then compare changes |
| P2 H7 | Add development-only lint/type checks incrementally around public contracts and numerical code | Reviewed annotations/check configuration, clean selected modules and full regression pass; no new mandatory runtime dependency |
| P2 H8 | Release supply chain. Done for 0.4.0: tag/version guard, no re-upload, tests and live replay before build, reviewer-gated Trusted Publishing, protected `main`. Actions are pinned by full commit SHA (version in a trailing comment) and `.github/dependabot.yml` opens monthly update PRs; pins take effect for tags created after the change. Done (#348): `build`, `twine` and setuptools are installed from `tools/release/requirements-release.txt` with `--require-hashes` and the release builds without isolation; other jobs use the same `build` pin and Dependabot updates `/tools` monthly | Reviewed build-tool pinning policy and artifact provenance; distribution verification still passes |

These are test and review targets, not claims that the inspected code is defective. Existing tests already cover many guards; each increment should document the additional cases it contributes. Do not loosen scientific tolerances merely to make a new test pass.

## Development opportunities

| Opportunity | User value | Prerequisite and bounded first deliverable |
|---|---|---|
| Explainable formulation and infeasibility | Helps users understand missed targets and excluded salts | Report existing objective, residuals and exclusion reasons without changing `recommend` defaults; golden examples for feasible and infeasible targets |
| Versioned product/stock evidence packs | Reduces repeated caller data entry | Licensed, sourced assay and temperature-qualified compatibility/solubility records, with provenance and missing-data rejection; computational acceptance does not certify commercial lots |
| Uncertainty and sensitivity reports | Shows how assay, water or calibration variation changes a plan | Explicit input intervals and assumptions; compare against hand-checkable perturbations; distinguish sensitivity ranges from statistical confidence |
| Batch/scenario comparison | Compares water analyses or candidate recipes reproducibly | Stable serialization and benchmark baseline first; deterministic reports with units, warnings and source/model identifiers |
| Cost-aware formulation | Evaluates price versus nutrient fit | Versioned caller-supplied prices and availability, explicit objective tradeoffs and infeasibility tests; opt-in API preserves default results |
| Additional acids/bases, temperatures or gas boundaries | Serves more planning scenarios | Separate model proposal, thermodynamic sources, elemental/charge balances and independent reference fixtures for each extension; never extrapolate the current HNO3/25 °C/closed-carbon model silently |
| Optional FlahaFAST adapter | Makes package plans reviewable in the application | Package contract tests first; application-owned feature flag and explicit persistence approval; no application implementation in this roadmap increment |

Prioritize explainability and evidence packs before expanding the chemical domain. Their likely value is inferred from the current caller-supplied data burden and API boundaries; customer demand and effort have not yet been measured. Autonomous dosing and unrestricted concentrated-stock chemistry require separate scope and validation decisions.

## Working and release policy

Use phase-, issue-, stage- or release-based branch names under the
[development conventions](../CONTRIBUTING.md). See [current status](development-status.md)
for the release in preparation.

Keep one focused branch per increment. Delete merged branches only after checking for unique commits and active worktrees. Preserve source-backed scientific captures, failed-reference reproducers and released-artifact evidence; ignored build outputs and environments are not automatically disposable.

For each increment, record who is responsible, its acceptance cases, dependency, compatibility impact and validation outcome. Run relevant tests plus the full suite for numerical/contract changes. Run isolated wheel/sdist checks when packaging, exported APIs or shipped assets change. Preserve real skipped-test counts and distinguish local results from hosted results.

Before the next release, require the [publishing checklist](publishing.md), reviewed changelog, supported-version evidence and explicit publication approval. Keep package, record-schema and chemistry-model versions independent. Broader operational claims require separately authorized measurement evidence.

## Internal import cycles (#555)

Run `python -m unittest tests.test_import_cycles` from the repository root. CI discovers
the same check. It parses the top-level Python files in `src/flahax` without importing
them. At `b24a2d02`, 103 files had no module-level cycles. Including imports inside
functions gave six strongly connected groups covering 20 modules.

The check counts explicit imports, including aliases such as `from . import joint_solver as solver`.
Class bodies and conditional blocks outside functions count at module scope, even if a
condition is false at runtime. Dynamic lookups such as the lazy public API in
`__init__.py` are outside this static check. Only groups of two or more modules count.

The same check follows explicit imports from `mix_store`, `mix_session`,
`lab_workbook` and `planning_request` through helpers, including imports inside
functions (#576). A path to a module ending in `_cli` or `_tui`, or to `__main__`,
fails even without a cycle. It reports a shortest path to each first adapter
with the file and line of every import. For example, a failure might read
`lab_workbook.py:8 -> helper_probe.py:3 -> planning_cli`. The check stops at
the adapter. CLI modules may compose other CLI modules, and application modules
may call one another subject to the cycle rules.

Adapter names are checked even if the target file is absent. The check does
not follow helpers outside these top-level files, resolve re-exported symbols
or determine which conditional branches run. Keep the behavior tests in
`tests/test_application_boundaries.py` alongside it.

Removing `mix_store` from the interface cycle (#556) left six groups covering
19 modules. After #577, five groups covered 17 modules. Removing the
joint pH cycle (#598) leaves four groups covering 15 modules. There
are still no module-level cycles.

| Group | Ownership and deferred calls |
|---|---|
| Catalogue and formulation | `engine` owns `load_library` and `catalogue_salts_by_name`. `catalogue_chemistry` defines `ProductChemistry` and calls `material_chemistry` for resolved chemistry. `materials` owns identity loading and grade resolution, used by `label_reconciliation` and `product_conversion`. The latter owns ion totals and `material_inventory`, used by `nutrient_acceptance`. |
| Mix interface | `mix_cli` owns the interview and calls `mix_tui.run_tui`. `mix_tui` supplies screen helpers to `mix_results` and calls its result handlers. |
| Equilibrium | `fertilizer_equilibrium` supplies fertilizer result types and `trace_equilibrium` supplies trace types. Both use `mixed_equilibrium` for the shared solve or its views. |
| Evidence | `ph_evidence` uses record checks from `stock_evidence`. Stock verification calls back for `preparation_fingerprint` and `check_batch_ph`. |

Failures list group members and the internal import sites. Module-level cycles always
fail. With deferred imports included, each group must fit wholly inside one group in
`BASELINE` in `tests/test_import_cycles.py`. When a group shrinks, splits or disappears,
narrow the baseline in the same change so the old cycle cannot return unnoticed.
Keep numerical modules separate when their interfaces remain small, as described in
[ADR 0002](adr/0002-small-single-entry-modules-stay-separate.md).

See the [catalogue dependency assessment](catalogue-dependencies.md)
for import sites, extraction options and the decision to defer (#599).

### Joint polishing (#577)

`joint_solver` still calls `joint_polishing.block_polish_direction` for
correlated sources. Both modules import the same three operations from
`joint_step_geometry`. They use `_chemical_widths` for local trust widths,
`_fraction` for feasible steps and `_implicit_matrix` for the scaled
nutrient and charge derivatives. Polishing has no import path back to
the solver. The solver retains control of trial evaluation and acceptance.

On Windows CPython 3.14.0, the #574 Tomato profile matched the pre-change
run at `b35ea625` across all 16 progress events and every work category.
Both runs reached first-order stationarity after 14 joint iterations with
180 joint evaluations, 330 solves, 3,858 Newton iterations, 103 charge
gradients and two refinements. Only the source fingerprint, result ID
and export digest differed between summaries. Both export seals verified.

### Joint pH candidates (#598)

`ph_adjustment` selects the adjustment path and calls
`joint_workflow.joint_candidate` for joint fitting or zero-dose
recovery. The workflow runs the solver and verifies the reconstructed
candidate. Neither the workflow nor its dependencies import the
adjustment planner.

`ph_candidate` owns the shared reagent definitions, product checks,
joint problem construction, candidate record, recipe reconstruction
and acceptance rules. It calls neither orchestrator. Both public
names `PhCandidate` and `make_joint_problem` resolve directly to this
module. Their previous imports from `ph_adjustment` still resolve to
the same objects. The package export list is unchanged.

Run `python -m unittest tests.test_import_cycles tests.test_lazy_imports`
and the #574 Tomato profile on clean checkouts with `PYTHONPATH=src`.
On Windows CPython 3.14.0, `e213db0a` and `f9410c57` returned the same
selected recipe, pH evidence and 16 progress events. Both reached
`ready` with first-order stationarity after 14 joint iterations,
76 joint evaluations, 226 solves, 2,413 Newton iterations, 59 charge
gradients and one refinement. All operation counts and cap trials
matched.

The source fingerprint covers the package files, so moving code
changed it and the derived result ID and export digest. These were
the only differences in the batch summaries. Both export seals
verified. Input, recipe and state digests were unchanged.

## Saved answers and planning requests

`mix_session` checks answer fields and saved metadata. Both `mix_cli` and `mix_store`
use it. The store still binds and verifies references and model sources.
`planning_request` executes requests and converts results to JSON values for both
`lab_workbook` and `planning_cli`. Existing CLI helper imports remain available.

## Which recipe to weigh (#557)

`plan_fertilizer_workflow` keeps the first fit in `workflow.recommendation`
and records the pH plan separately. `CanonicalResult.capture` preserves both.
After canonical verification, `summarize_batch` uses the same
`evaluated_remedies.weighed_recommendation` as equipment checks and remedy
evaluation. A selected candidate takes precedence, then the plan's unadjusted
fit, then the original workflow fit. Rejected candidates supply diagnostics only.

| Evidence | Source |
| --- | --- |
| Weights and product warnings | Multiply the weighed recipe's salt doses by batch litres. Start with its warnings, then add the applicable chemistry, equipment and stage notes. |
| Before-adjustment pH | Use the selected candidate's mixed state before adding reagent. Keep the first fit's pH separately as `unadjusted_ph`. The selected target state supplies final chemistry and EC. |
| Nutrient verdict | Assess the weighed rows against the requested ranges. `result_wording.target_attainment` distinguishes strict misses inside a range from misses outside it. |
| Identity | The calculation ID covers the captured workflow, inputs and sources. The summary binds the weighed recipe and final state individually. Renderers verify the sealed summary. |

Two regression cases trace this through the grower sheet and HTML reports.
In `test_canonical_result.py`, a 100 L batch without a pH plan keeps the
original potassium nitrate dose (10.1 g displayed). In
`test_weighed_recipe_wording.py`, Cucumber on RO water at pH 5.8 drops
potassium nitrate and adds Calmag. The first recipe mixes at pH 4.89 and
the weighed recipe at 4.59 before adjustment. Six strict misses are within
the acceptable range and none are outside it.

## Comparing search performance

From a clean Git checkout, use the same Python environment and an idle runner for both runs.
Run these commands sequentially. Each starts a fresh process and can take several minutes.

```console
python -m tools.performance_budgets time-searches --repeats 3 --output build/search-a.json
python -m tools.performance_budgets time-searches --repeats 3 --output build/search-b.json
```

Each run counts one Tomato Stage 2 RO batch and one standard Steiner search
(`examples/steiner-ratio-search.json`) as warm-up. The counters are then removed.
Each repeat times the batch followed by the search in the same process. Wall times in
seconds cover the Python calls, excluding input loading, outcome checks and report writing.
Every pass must converge for Tomato and find a recipe that passes rounded verification
for Steiner. A failed outcome stops the command before it writes the report.

Check `metadata` for the revision, tracked edits, interpreter, runner and sample count.
Match `inputs` across reports. Compare `counts` first, then inspect `samples_s` and
`median_s` for each workload. Repeat the same revision to estimate local variation
before comparing revisions. Equal counts with slower samples can reflect either runner
load or more work per solve. Repeat under comparable conditions before attributing a
change to code. The timings are informational. Routine PR checks retain their existing
work ceilings and do not run this command.

### Search history and latency distributions (#589)

Use a clean checkout and put `src` on `PYTHONPATH`. Run each command
sequentially on the same idle machine. Give each machine or runner pool
a stable, distinct label. Use a new output filename per run. Keep reports
in ignored `build/` or outside the checkout.

```console
python -m tools.search_history record standard --runner lab-a --repeats 10 --output build/a.json
python -m tools.search_history record standard --runner lab-a --repeats 10 --output build/b.json
python -m tools.search_history compare build/a.json build/b.json
python -m tools.search_history record reserve --runner lab-a --repeats 3 --output build/reserve.json
```

Repeat a baseline first to estimate local variation. Then record the
candidate on the same runner with the same series and repeat count.
Compare each candidate with its corresponding baseline. Archive the
original files alongside the comparison. Record only one series per
process. The reserve series is expensive and must be requested separately.

Schema 1 stores the UTC recording time, Git revision, environment, full
workload arguments, work counts, successful status and verification,
and raw elapsed seconds. Standard uses the counted warm-up and alternating
Tomato and standard Steiner calls from #553. Reserve uses one ordinary
and one instrumented warm-up from #575 with complete result equality.
Only subsequent uninstrumented executions enter the samples. Each timed
result must pass the same outcome checks as #572. Counts describe the
warm-up, not a sum over timed repetitions.

For reserve records, `reserve_rebuild_passed` means each timed result
matched the independently traced warm-up after timing. The selected
recipe must pass uncertainty verification and complete its scenario
plan within the input cap. Intermediate candidates may fail. Earlier
reserve records marked `rounded_passed` lack this evidence and must
be recorded again for comparison. Standard histories are unchanged.

A minimum of three samples gives a median and range. With at least ten
samples, p90 is the observation at rank `ceil(0.9 * n)` in ascending order.
Below ten, p90 is null. Even ten is a noisy tail estimate. Compare work
deltas before medians. Treat the count of candidate samples at or below
3 s for Tomato and 8 s for standard Steiner as local evidence only.
Neither ambition changes the regression ceilings. A nonzero command exit
means no valid comparison. Reject failed or incomplete histories and
mismatched inputs, environments, sample counts or series. Do not compare
the timing of a profiled reserve call with ordinary search timings.

#### Reporting and retention

The [Search history workflow](../.github/workflows/search-history.yml)
is manual only. Use **Run workflow** on the chosen revision. Download the
JSON artifact, identified by series, SHA, run ID and attempt, and run
`compare` locally. The workflow uses a single Ubuntu 24.04 runner, Python
3.13, read-only repository contents and a 60-minute job timeout. Artifacts
expire after 30 days. Retain longer histories outside Actions if needed.

A standard job runs eleven workload pairs including warm-up. A reserve
job runs five full reserve searches including warm-up. The commented
Monday 04:17 UTC schedule requires explicit approval and a separate
workflow change. It would run standard only, at most 60 runner minutes
per invocation, up to 300 per five-Monday month before retries. Hosted
runner hardware, image versions and load can vary. Compare only matching
reports and repeat on a controlled host before attributing a speedup.

#### Local repeatability check

Two sequential Windows 11 CPython 3.14.0 runs of `d4a68039` on the same
eight-logical-CPU runner reproduced all nine work counts. Each row lists
the three raw samples in seconds, rounded to milliseconds.

| Search | Run A | Run B | Medians A / B | Within ambition |
|---|---|---|---|---|
| Tomato | 2.623, 2.922, 2.630 | 2.647, 2.694, 2.669 | 2.630 / 2.669 | 6 of 6 |
| Standard Steiner | 4.321, 4.343, 4.687 | 4.422, 4.388, 4.634 | 4.343 / 4.422 | 6 of 6 |

Both runs used 330 Tomato solves and 3,905 standard Steiner solves.
These samples establish neither a production speedup nor a timing gate.

The separate reserve series returned `found` with rounded verification
on all three timed runs (58.441, 57.660 and 56.191 s). Its warm-up
reproduced 768 completed scenarios, 41,696 solves and 325,936 Newton
iterations. Neither series had enough samples per report for p90.

### Workload growth and process peaks (#590)

Use a clean checkout with `src` on `PYTHONPATH`. The full sweep is
opt-in. Use a new output path for each run. To select rows, append
`--case batch-1 --case scan-33`, for example.

```console
python -m tools.workload_growth --repeats 2 --output build/growth.json
```

`tools.workload_growth.cases()` builds the inputs from the shipping
library, RO Tomato Stage 2 request and two Steiner JSON examples.
The first three rows run those controls unchanged. Compare within
each series only.

- **Catalogue** uses nested JSON files of 21, 25 and 30 products. Keep
  the twelve Tomato ingredients and add other library entries in
  library order. File creation is outside the timer. Reading the file
  and deriving excluded-product remedies are part of batch execution.
- **Batch** runs one, two or four sequential requests in one worker,
  retaining all replies. The default catalogue is unchanged.
- **Scan** changes only the standard search's initial point count.
  Transition refinement can change the total number of strengths.
- **Assay** fixes the reserve recipe at 1.2 mmol/L. Hold water, mass,
  volume, physical preparation and blend bounds fixed. Vary only the
  first one, three or six elemental assay factors in input order over
  [0.99, 1]. Keep the scenario cap at 128. This series isolates
  verification from search and allocation changes across strengths.

Each row gets one untimed reference with work counters. Batch results
must be `ready` and meet the existing stationarity check. Searches
must be `found` with passing rounded verification. The selected reserve
recipe must also pass uncertainty verification. Scenario counts sum
over nominally passing candidates, including the independent rebuild.
Required counts cover mandatory points. Planned counts also include
additional samples. Each executed set must complete its plan within
the cap.

Each subsequent sample runs in a fresh interpreter. Time starts after
imports and request decoding and ends when the responses return.
The worker then reads the process lifetime high-water mark before
serializing the results. Every response must match the counted
reference by SHA-256 of sorted JSON. The report records wall seconds,
peak bytes, work per reference run and individual scenario sets.
Windows uses PeakWorkingSetSize. Linux and macOS use ru_maxrss,
converted from KiB on Linux. Peaks include interpreter startup,
imports, inputs and responses. They exclude the parent process.
These figures cannot establish retained memory or concurrent
throughput. See #591 for that assessment.

#### Observed growth

Revision `24a0312b`, Windows 11 build 26200, CPython 3.14.0 x64,
Intel family 6 model 140, eight logical CPUs. The two elapsed and
peak columns list samples in matching order. One MiB is 1,048,576
bytes. The two samples show variation and do not establish a timing
threshold or a scaling law.

| Case | Outcome | Seconds | Peak MiB | Solves | Newton iterations | Completed / required / planned |
|---|---|---|---|---:|---:|---|
| batch-1 | ready | 2.205, 1.975 | 36.73, 36.73 | 226 | 2,413 | - |
| scan-33 | found | 8.940, 8.400 | 34.48, 34.88 | 3,905 | 63,541 | - |
| reserve | found | 200.519, 197.380 | 36.31, 36.35 | 41,696 | 325,936 | 768 / 534 / 768 |
| catalogue-21 | ready | 1.870, 1.946 | 43.38, 43.10 | 224 | 2,399 | - |
| catalogue-25 | ready | 2.446, 1.962 | 42.74, 42.82 | 225 | 2,409 | - |
| catalogue-30 | ready | 2.260, 2.558 | 43.29, 43.26 | 226 | 2,413 | - |
| batch-2 | ready | 8.142, 9.972 | 37.54, 37.57 | 452 | 4,826 | - |
| batch-4 | ready | 18.619, 9.102 | 38.24, 38.45 | 904 | 9,652 | - |
| scan-9 | found | 2.532, 4.516 | 34.59, 34.68 | 2,262 | 35,135 | - |
| scan-65 | found | 19.290, 15.545 | 34.91, 34.65 | 6,375 | 106,080 | - |
| assay-1 | passed | 0.749, 0.874 | 35.24, 35.42 | 242 | 2,578 | 3 / 3 / 3 |
| assay-3 | passed | 1.647, 1.532 | 34.89, 35.41 | 854 | 7,030 | 15 / 13 / 15 |
| assay-6 | passed | 5.940, 5.980 | 35.31, 34.99 | 4,016 | 30,032 | 77 / 27 / 77 |

- Batch solve counts scaled exactly with the request count. Four
  batches took 9.10–18.62 s. Use the work counts for comparisons.
- The 9, 33 and 65 point scans evaluated 28, 50 and 81 distinct
  strengths. Each search also rebuilt its selected recipe.
- Increasing the catalogue from 21 to 30 entries added two solves.
  Peak working set varied by less than 1 MiB within that series.
  The explicit product file and default catalogue take different
  input paths even at the same size.
- Moving from one to six assay dimensions increased scenario count
  from 3 to 77 and solves by a factor of 16.6. The reserve control
  exercised 37 dimensions in each of six sets of 128, with 89
  mandatory points per set. One candidate failed nutrient limits
  after completing its plan. Its work is included. The rebuild passed.
  Sampling does not exhaust all corners of a 37-dimensional box.

#### Rejected and excluded cases

`budget-1` changes only the six-factor case's cap to one. The planner
reports its required points as planned but returns
`insufficient_sampling_budget` before running any of them. The work
below includes nominal planning. It is excluded from growth comparisons.

| Case | Outcome | Seconds | Peak MiB | Solves | Newton iterations | Completed / required / planned |
|---|---|---|---|---:|---:|---|
| budget-1 | incomplete | 1.029, 0.667 | 35.10, 34.74 | 89 | 1,465 | 0 / 27 / 27 |

Two preliminary catalogue trials using the same subset rule with 12
and 16 products returned `ready` but had stationarity residuals of
6.20e-7 and 6.54e-7, respectively. Both exceeded the existing 1e-7
benchmark limit. They were excluded before timing. No production
limits or benchmark ceilings changed.

### Sustained requests and process concurrency (#591)

From a clean checkout on Windows or Linux with `PYTHONPATH=src`, run
the opt-in benchmark in its own interpreter. Choose a new output file.
The command below runs **100 requests per mode**, plus controls and
warm-up. Omit both `--case` options for Tomato only. Repeat `--case`
to build any cycle of successful #590 inputs. One request is one
matrix row, so `batch-4` returns four batches within one request.
The sampler rejection `budget-1` cannot serve as a success control.

```console
python -m tools.sustained_throughput --requests 100 --workers 2 --case batch-1 --case assay-1 --output build/sustained.json
```

The coordinator first runs each distinct input sequentially with
the #590 checks. Counting hooks are removed before any worker starts.
For every request, a scoped listener captures the ordered progress
triples (stage, done, total). The worker checks the complete response
and progress separately against the control using SHA-256 of sorted
JSON. It returns verification flags, event count, process ID, memory
and timing data. The coordinator keeps these records in input order.
It does not retain full responses.

The three modes use the same input sequence with the spawn start
method. They run in the following order.

1. **Isolated** starts one fresh process per request, sequentially.
   Cold start is part of the comparison. There is no warm-up.
2. **Serial** reuses one worker for the entire sequence.
3. **Parallel** reuses two to eight workers, with at most one request
   in flight per worker. The next free worker gets the next input.
   Completion order and the mix handled by each worker can vary.

Every reusable worker first runs each distinct input once. These
verified requests appear under `warmup` and do not enter the measured
distribution. A bad control or warm-up aborts measurement. During the
measured run, application exceptions and result or progress mismatches
count as failures. The CLI writes the report and exits unsuccessfully
if any occurred. Infrastructure errors such as a broken pool abort
the run. Workers and temporary catalogue files are scoped to the run.

Throughput divides verified requests by wall seconds. Latency runs
from dispatch to coordinator receipt, including serialization,
verification, memory sampling and fresh startup where applicable.
Isolated throughput also includes process teardown. Reusable pool
setup and teardown are outside the timer. The per-request `service_s`
field measures the calculation with progress collection, before
verification. See #589 for the nearest-rank p90 rule. These are
bounded, continuously supplied workers, without a waiting queue.

After releasing each result and clearing its events, the worker
records current resident bytes and its lifetime peak. Windows uses
WorkingSetSize and PeakWorkingSetSize. Linux uses resident pages
from `/proc/self/statm` times the page size and ru_maxrss in KiB
converted to bytes. Read samples by worker and completion time.
The measurements include the interpreter and allocator. They exclude
the coordinator, and pages can be shared between workers. Summing
worker peaks would not give simultaneous physical memory use.

#### One long run

On `bc31d00e`, Windows 11 build 26200, CPython 3.14.0 x64, Intel
family 6 model 140 with eight logical CPUs, each mode alternated
50 Tomato batches and 50 one-assay verifications. Each Tomato
response was `ready` with 16 progress events. Each ratio check
passed with three events. All 300 requests and six warm-ups
matched their controls, including the order of events.

| Mode | Workers | Warm-ups | Failures | Wall s | Verified/s | Median s | p90 s | Range s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Isolated | 1 at a time | 0 | 0 | 223.948 | 0.447 | 2.237 | 3.349 | 1.139–4.194 |
| Serial | 1 | 2 | 0 | 291.496 | 0.343 | 2.833 | 6.014 | 0.922–7.615 |
| Parallel | 2 | 4 | 0 | 218.939 | 0.457 | 4.391 | 6.357 | 2.281–7.055 |

Two workers processed slightly more requests per second than fresh
processes but had higher latency. Tomato median latency was 2.771,
3.321 and 6.048 s respectively. The corresponding ratio medians were
1.497, 1.462 and 2.631 s. Serial reuse was slower than starting
fresh in this run. Fixed mode order, machine load and one run per
mode prevent attributing the differences to worker count alone.

Worker memory in MiB (1,048,576 bytes) follows. Group the JSON
records by PID within each reusable mode. Read resident memory
after the last warm-up and at each worker's first, halfway and last
measured request. Peak is the largest reported lifetime peak.

| Worker | Requests | Warm | First | Halfway | Last | Peak |
|---|---:|---:|---:|---:|---:|---:|
| Serial | 100 | 38.55 | 39.78 | 38.86 | 39.34 | 40.18 |
| Parallel, Tomato first | 50 | 38.30 | 39.61 | 38.84 | 39.43 | 40.21 |
| Parallel, assay first | 50 | 38.65 | 38.70 | 40.34 | 39.94 | 40.35 |

Fresh workers ended between 36.39 and 39.07 MiB with a maximum
peak of 39.38 MiB. Each reused worker ended within 1.30 MiB of
its last warm-up. These samples cannot establish or exclude a leak,
predict longer runs or demonstrate thread safety. The harness does
not change runtime concurrency.

### Where the Tomato batch spends work (#574)

From a clean checkout with `src` on `PYTHONPATH`, run each command in
its own process. The profiler temporarily installs solver counters and
a Python call observer. Use its counts only. The observer adds overhead.

```console
python -m tools.tomato_joint_profile --output build/tomato-a.json
python -m tools.tomato_joint_profile --output build/tomato-b.json
```

Each command runs the #572 Tomato fixture once normally and once with
instrumentation. It requires identical complete summaries and progress
events, a ready batch and first-order stationarity with residual in
`[0, 1e-7]`. Check revision, tracked edits, interpreter, platform and
inputs before comparing reports. The full profile is opt-in.

On Windows 11 with CPython 3.14.0 and package sources from `ae61d7b6`,
two runs agreed on every count. Both reported a residual of `1.94e-8`
and 16 progress events including 14 joint iterations. The batch reports
`iterationsUsed`, so the profiler counts iteration notifications starting
at one. Evaluations count requests, even when rejected or served from
memory. Gradients count actual charge-gradient computations.

| Exclusive operation | Joint evaluations | Solves | Newton iterations | Gradients |
| --- | ---: | ---: | ---: | ---: |
| Search outside the named operations | 3 | 3 | 48 | 13 |
| Shared direction trials | 12 | 12 | 121 | 0 |
| Single-coordinate polishing proposal | 9 | 9 | 65 | 9 |
| Block polishing proposal | 18 | 18 | 131 | 9 |
| Cap refinement, direction probes | 52 | 52 | 1,612 | 52 |
| Cap refinement, subsequent trials | 83 | 83 | 669 | 19 |
| Plain whole-mix trial | 2 | 2 | 18 | 0 |
| Final joint verification | 1 | 1 | 31 | 1 |
| Equilibrium pH calculations outside the search | 0 | 148 | 1,101 | 0 |
| Fresh joint candidate check | 0 | 1 | 31 | 0 |
| Batch summary chemistry and EC | 0 | 1 | 31 | 0 |
| **Total** | **180** | **330** | **3,858** | **103** |

Sum only `exclusive` rows. Each event belongs to the innermost named
operation. Missing metrics in a row mean zero. The `inclusive` subtotals
and `refinement_attempts` describe the same work. The two calls to
`_face_direction` account for both refinements. The profiler reconciles
all six metrics against the same run's counters and selected joint result.

**Investigate backtracking during cap refinement first.** The first
refinement used 104 solves, 1,445 Newton iterations and 44 gradients
without returning a step. A plain whole-mix trial followed. The second
refinement returned a step after 31 solves, 836 iterations and 27 gradients.

### Why the Tomato refinements returned different results (#592)

Run the same opt-in profiler above. The new `cap_trials` entries use
one-based progress iterations. For each attempt, add `probes` once and
the `initial`, `corrections` and `stationarity` rows for each trial.
The sum must equal that attempt's existing work. Never add these rows
again to the batch totals. Plain fallback work stays in `joint/whole_mix`.

On Windows CPython 3.14.0 with package sources at `90303a71`, both runs
matched the ordinary summary and 16 progress events. All six counters
matched #574, including two refinements and 14 joint iterations.

| Iteration | Operation | Solves | Newton iterations | Gradients |
|---|---|---:|---:|---:|
| 12 | Direction probes | 26 | 806 | 26 |
| 12 | Initial evaluations | 20 | 161 | 0 |
| 12 | Charge corrections | 58 | 478 | 0 |
| 12 | Stationarity checks | 0 | 0 | 18 |
| 13 | Direction probes | 26 | 806 | 26 |
| 13 | Initial evaluation | 1 | 6 | 0 |
| 13 | Charge corrections | 4 | 24 | 0 |
| 13 | Stationarity check | 0 | 0 | 1 |

At iteration 12 the first two trials failed the objective condition.
The next 18 reached stationarity testing. The best relative residual
was 0.007125751 against a starting value of 0.007125775, far short of
the decrease required by #523. The plain fallback returned a step.
At iteration 13 the first trial improved the residual from 1.11e-5 to
1.94e-8 and returned a step. No initial evaluation was infeasible.
All 21 correction loops ended on a non-improving correction. This
stops charge correction only. The previous endpoint can still pass.

The observer reads Python frames and locals in `whole_mix_trial`.
It distinguishes an initial endpoint from a correction by its starting
point, records evaluator failure codes and observes the actual stationarity
callback. Recheck that mapping if the solver changes. These counts cannot
establish a safe stopping rule.

### Trying the plain step before a cap refinement (#595)

On first entering whole-mix search after stagnation, the last two
stationarity checks can show lower loss but a higher relative residual.
For an eligible binding cap in that case, try the plain step first.
If it fails, try the full refinement. Subsequent iterations retain
refinement first and plain fallback. Both paths keep their own acceptance
tests, charge restoration and backtracking. The 10% stationarity decrease
for refinement, cold verification, hard limits and budgets are unchanged.

This is a choice of order. Neither the direction of loss nor the residual
proves that a refinement will fail. An earlier experiment using a rising
residual alone added 45 solves to the general Tomato zero-ammonium case
where loss rose too. The final rule keeps both successful refinements
there. Other inputs could still take a different acceptable step when
both proposals would succeed.

#### Matched searches

Compare clean revisions `f50299da` and `92296d7f`, in that order, using
the #589 standard commands above with `--runner local-win11 --repeats 10`
and separate files. Windows 11 build 26200, CPython 3.14.0, AMD64,
Intel family 6 model 140, eight logical CPUs. These are local elapsed
seconds after warm-up, rounded to milliseconds.

| Search | Revision | Median | p90 | Samples in run order |
|---|---|---:|---:|---|
| Tomato | f50299da | 2.736 | 2.755 | 2.817, 2.733, 2.714, 2.742, 2.755, 2.725, 2.709, 2.749, 2.709, 2.740 |
| Tomato | 92296d7f | 1.682 | 1.696 | 1.666, 1.678, 1.672, 1.683, 1.704, 1.688, 1.686, 1.682, 1.679, 1.696 |
| Steiner | f50299da | 4.485 | 4.565 | 4.486, 4.485, 4.565, 4.454, 4.526, 4.474, 4.592, 4.467, 4.521, 4.482 |
| Steiner | 92296d7f | 4.524 | 4.606 | 4.481, 4.773, 4.468, 4.533, 4.490, 4.523, 4.495, 4.606, 4.525, 4.553 |

Tomato used 180 then 76 joint evaluations, 103 then 59 charge gradients
and two then one cap refinements. The plain step at progress iteration 12
and successful 31-solve refinement at 13 gave the same 14 iterations,
16 events, `ready` batch and `first_order_stationarity` reason. The final
relative residual was 1.94e-8 and absolute charge residual 6.78e-14
against a 2e-12 tolerance. The 150 solves outside joint search remained.
Steiner used 3,905 solves, 63,541 Newton iterations and 50 strength
evaluations both times. Its median rose 0.039 s. Run order and host
variation limit timing conclusions. Neither ambition is a timing gate.

#### Tomato work ceilings after #603 (#614)

Run `python -m tools.performance_budgets check --output build/work.json`
with `PYTHONPATH=src`. The existing budget test also records Tomato
counts in the CI worker log. At `ea554c65` Windows CPython 3.11 through
3.14 agreed on every count. Keep the search allowance of 10% rounded
up or two extra units, whichever is larger, for numerical variation.
Only the Tomato limits below supersede the original budget recording.

| Metric | Before #603 | Measured | Ceiling |
|---|---:|---:|---:|
| Joint evaluations | 180 | 76 | 84 |
| Charge gradients | 103 | 59 | 65 |
| Solves | 330 | 226 | 249 |
| Newton iterations | 3,858 | 2,413 | 2,655 |
| Refinements | 2 | 1 | 3 |
| Joint iterations | 14 | 14 | 16 |

The earlier workload now exceeds four ceilings. Refinement count
alone cannot distinguish the two paths. The joint iteration limit
is unchanged. No timing threshold is added.

#### Reusing the initial mixed pH

The chemistry stage already solves the unadjusted mixture. The coupled
planner reconstructs its own candidate and can reuse a copy of that
state once, only when the ordered molal totals, charge residual,
temperature, carbon boundary and phase sequence match exactly. A
different first mix consumes the opportunity too. All refits and final
checks still solve independently.

For the standard RO Tomato batch, the repeated root at pH
4.879376143217087 cost 30 solves and 247 Newton iterations. Windows
CPython 3.11 through 3.14 agreed on these counts against `e85dc956`.
The two ceilings below replace the corresponding ceilings above using
the same 10% allowance. Other budgets stay unchanged.

| Metric | Before | After | Ceiling |
|---|---:|---:|---:|
| Equilibrium solves | 226 | 196 | 216 |
| Newton iterations | 2,413 | 2,166 | 2,383 |

For elapsed time, run the `tools.performance_budgets` Tomato input
through `run_batch` in separate persistent processes, one per revision.
On Windows CPython 3.14, two runs each warmed both processes once and
alternated execution order for 12 pairs. The median of all 24 calls
per revision fell from 3.757 to 3.730 seconds. The change was faster
in 18 pairs, but ranges overlapped (3.446-4.344 and 3.040-4.056 seconds).
The work reduction is reproducible. The local timings do not establish
a general speedup.

#### Batch controls

Use the standard Tomato inputs from `tools.performance_budgets` and
`tools.tomato_joint_profile._batch` with each override below. General,
Stage 1 and Stage 3 select the corresponding Howard Resh Tomato formula
from the catalogue. Zero means `limit=[['N_NH4', 0]]`. Use this synthetic
water file with `acid=['HNO3:0.60:1.37:nitric:0.40']` for the three
non-RO cases. Blend sets `water_share=50` and blocked sets
`limit=[['Na', 5]]` on unblended water.

```json
{"water_mass_kg":0.999,"final_volume_litres":1,"measured_ph":7.4,
 "mg_per_litre":{"Ca":40,"Mg":12,"Na":15,"Cl":22},"alkalinity_meq_per_litre":2}
```

Use `counted_search_work()` separately for the counts. For each revision
(candidate first here), warm each case once while saving the joint
solver's diagnostics history, then time three ordinary calls with
`time.perf_counter()`. Compare all summaries and progress events.
Counts below are solves / Newton iterations. Timings are seconds.
Positive median changes indicate slower local observations.

| Case | Status | Baseline work | Candidate work | Baseline samples | Candidate samples | Median change |
|---|---|---:|---:|---|---|---:|
| Stage 2 | ready | 330 / 3858 | 226 / 2413 | 2.764, 2.742, 2.783 | 1.673, 1.670, 1.686 | -1.090 |
| General | ready | 331 / 3887 | 331 / 3887 | 2.829, 2.837, 2.845 | 2.927, 2.935, 2.828 | +0.089 |
| Stage 2 zero | requires_review | 347 / 4894 | 347 / 4894 | 12.232, 12.185, 12.252 | 12.281, 12.221, 12.153 | -0.012 |
| Water | requires_review | 269 / 2463 | 269 / 2463 | 2.558, 2.507, 2.543 | 2.493, 2.534, 2.484 | -0.050 |
| Blend | ready | 288 / 2581 | 288 / 2581 | 2.485, 2.483, 2.493 | 2.478, 2.525, 2.486 | +0.001 |
| Blocked | blocked | 477 / 4227 | 477 / 4227 | 1.226, 1.228, 1.229 | 1.222, 1.217, 1.235 | -0.006 |
| Stage 2 pH 5.5 | ready | 321 / 3637 | 221 / 2290 | 2.681, 2.646, 2.660 | 1.664, 1.625, 1.601 | -1.035 |
| Stage 2 pH 6.2 | ready | 341 / 3966 | 341 / 3966 | 3.001, 2.902, 2.949 | 2.868, 2.893, 2.897 | -0.057 |
| General zero | requires_review | 354 / 4976 | 354 / 4976 | 12.122, 12.097, 12.095 | 12.050, 12.432, 12.067 | -0.030 |
| Stage 1 | ready | 335 / 3817 | 230 / 2352 | 2.816, 2.798, 2.814 | 1.745, 1.720, 1.727 | -1.088 |
| Stage 3 | ready | 331 / 3851 | 233 / 2467 | 2.822, 2.782, 2.810 | 1.772, 1.779, 1.762 | -1.038 |

All eleven progress streams and recorded iteration histories matched.
Summaries matched exactly apart from joint evaluation counts on the four
improved cases and the source, result and export identities. Editing a
package file changes the source fingerprint and the derived identities.
Doses, verification, warnings and failure outcomes matched. The water
cases are synthetic controls and provide no independent physical validation.

### Where the Steiner searches spend work (#554)

Run either profile from the repository root in its own process. The profiler temporarily
wraps solver and verification functions, so do not use it alongside other calculations
in the same interpreter. Neither command is part of routine CI.

```console
python -m tools.ratio_search_profile standard --output build/standard.json
python -m tools.ratio_search_profile reserve --output build/reserve.json
```

The JSON lists candidates in execution order, including failed attempts. Strength is
in mmol/L. Each stage sums its candidates. Within each candidate, add the entries in
`work` once to reproduce `total`. Allocation includes recipe setup before verification.
The `nominal` and `scenario` entries exclude their pH grids. The corresponding
`_grid` entries count original grid points and `_refinement` counts additional points.
The profiler checks the sums against the whole-search counters before writing the file.

Observed with CPython 3.14.0 on Windows, using the shipped inputs and solver at
`7556c544`. These are observations, not new budget ceilings.

| Search | Stage | Recipe calls | Completed scenarios | Equilibrium solves | Newton iterations |
|---|---|---:|---:|---:|---:|
| Standard | Scan | 33 | 0 | 2,475 | 42,343 |
| Standard | Transition refinement | 17 | 0 | 1,358 | 20,132 |
| Standard | Rebuild | 1 | 0 | 72 | 1,066 |
| **Standard** | **Total** | **51** | **0** | **3,905** | **63,541** |
| Reserve | Scan | 33 | 128 | 8,401 | 77,745 |
| Reserve | Transition refinement | 7 | 512 | 26,678 | 199,238 |
| Reserve | Rebuild | 1 | 128 | 6,617 | 48,953 |
| **Reserve** | **Total** | **41** | **768** | **41,696** | **325,936** |

The standard search evaluated 50 distinct strengths. Of its 3,905 solves, 882 went to
allocation, 427 to other nominal checks, 2,193 to the nominal pH grid and 403 to adaptive
points. The scenario path already seeds neighbouring pH solves. The nominal-grid
experiment below evaluates this option for the standard search.

For reserve, four of 40 strengths passed (1, 1.2265625, 1.2548828125 and 1.261962890625).
Each took 6,616–6,617 solves and completed 128 scenarios. The failed 1.26904296875 point
also completed 128, as did the separate rebuild at 1.261962890625. The other 35 attempts
completed none. Scenario pH work alone cost 33,024 base-grid and 5,376 adaptive solves.
These counts do not establish that any scenario can safely be omitted.

### Reserve scenario setup (#575)

**Keep setup independent.** On the shipped reserve search, setup excluding
water equilibrium occupied 2.02–2.13% of profiled time. Base and adaptive pH
callbacks together accounted for 78.2–79.0%. Investigate pH solve work first.
Retain nominal early exits, all required scenarios, the existing warm-start
fallback, tolerances and an independent rebuild.

Run the reserve diagnostic separately from the standard search in an isolated
process with the package installed. It temporarily wraps solver functions.

```sh
python -m tools.reserve_setup_profile --output build/reserve.json
```

Two local comparisons on Windows 11, CPython 3.14.0, used package code and
inputs from `5ddb133c`. The repeat used the committed profiler at `14e8ee84`.
Both complete results matched ordinary execution. Both reproduced the reserve
work totals above, including the failed strength that ran all 128 scenarios.

| Stage | Setups | Water solves | Base solves | Adaptive solves | Setup seconds (A / B) |
|---|---:|---:|---:|---:|---:|
| Scan | 128 | 128 | 5,504 | 896 | 0.503 / 0.467 |
| Transition | 512 | 512 | 22,016 | 3,584 | 1.947 / 1.531 |
| Rebuild | 128 | 128 | 5,504 | 896 | 0.478 / 0.471 |
| **Total** | **768** | **768** | **33,024** | **5,376** | **2.928 / 2.469** |

| Elapsed seconds | A | B |
|---|---:|---:|
| Ordinary search | 133.498 | 125.151 |
| Profiled search | 137.260 | 122.458 |
| Water equilibrium | 2.555 | 2.298 |
| Base pH callbacks | 94.501 | 83.318 |
| Adaptive pH callbacks | 13.881 | 12.491 |
| Grid control | 1.565 | 1.395 |

Setup starts after each scenario progress notification and ends at grid entry.
It includes perturbations, mass and water accounting and product reconstruction,
with the nested water solve subtracted. Callback times include seed lookup and
any fallback. Grid control is the remaining time inside refinement. Allocation,
nominal checks, shared scenario planning and post-grid assessment fall outside
these buckets. The JSON reports nanoseconds and separates callback counts from
solver attempts, which can include retries.

Each pair runs ordinary first, then profiled. Wrappers, counters, clocks and
collection of distinct inputs add work. Run order and machine load also affect
the difference between full searches. These observations establish no timing
gate or predicted speedup.

Within a candidate, scenarios share the nominal base grid, selected phases
and SI threshold. Perturbed doses, solvent mass, water charge, reconstructed
totals and warm-start history belong to each scenario. Across 768 setups we
observed 72 distinct water solve inputs (totals, measured pH and phases) and
599 distinct aqueous totals. Repeated tuples alone cannot establish that the
full scenario state is interchangeable. The small setup share offers little
incentive to introduce a cache or share state across the rebuild.

### Inside reserve pH callbacks (#594)

Run from the checkout root in an isolated CPython process with `src`
on `PYTHONPATH`. Only the small regression fixtures run in routine CI.

```console
python -m tools.reserve_callback_profile --output build/reserve-callbacks.json
```

The tool runs the shipped reserve search once ordinarily and once with
instrumentation. It reuses #575 for scenario coverage, exact comparison
of the full result and the split between setup, callbacks and grid
control. #554 counts solves and iterations independently. The standard
search is separate. A nominal rejection has no scenario callback cost.

On Windows 11, CPython 3.14.0 at `a34ad4f7`, all 768 scenarios completed.
The ordinary and instrumented results matched. The last two columns
include allocation, nominal verification and other work outside these
callbacks. Base and adaptive counts are subsets of those totals.

| Stage | Scenarios | Base solves | Adaptive solves | Callback Newton iterations | All solves | All Newton iterations |
|---|---:|---:|---:|---:|---:|---:|
| Scan | 128 | 5,504 | 896 | 45,696 | 8,401 | 77,745 |
| Transition | 512 | 22,016 | 3,584 | 182,784 | 26,678 | 199,238 |
| Independent rebuild | 128 | 5,504 | 896 | 45,696 | 6,617 | 48,953 |
| Total | 768 | 33,024 | 5,376 | 274,176 | 41,696 | 325,936 |

Each scenario had one cold first point. Of 38,400 callbacks, 37,632
used a seed. The 116,736 saturation passes include repeated outer
iterations. No callback retried on this fixture. The forced-failure
test exercises cold retry and full-result agreement on a small search.

The exclusive rows below partition 274.351 s of scenario-grid time.
Base callbacks took 236.036 s and adaptive callbacks 34.710 s. Grid
control includes refinement decisions, crossing detection and checks
outside callbacks. Times are rounded independently.

| Operation | Base (s) | Adaptive (s) | Grid share |
|---|---:|---:|---:|
| Newton loop | 179.004 | 25.474 | 74.53% |
| Other solver work | 43.363 | 6.952 | 18.34% |
| Saturation evaluation | 10.196 | 1.634 | 4.31% |
| Grid control (3.605 s across both) | | | 1.31% |
| Callback dispatch and bookkeeping | 2.912 | 0.488 | 1.24% |
| Nearest seed lookup | 0.561 | 0.161 | 0.26% |
| Retries | 0 | 0 | 0% |

Use `scenario_grid_exclusive_ns` for the partition. Stage callback
times break down the existing base and adaptive totals. Never add
parents to their children. The observer times the nearest-pH minimum,
Newton loop and saturation table traversal. It subtracts the latter
two from each solver attempt. The remainder includes initialization,
outer updates and final state construction. Dispatch is the callback
remainder after lookup and solver attempts. Retried attempts have
their own rows. Attempted iterations include failed work. The #554
iteration count includes only returned states.

These hooks depend on the current `range(150)` Newton loop, prompt
iterator cleanup on CPython and the phase table's `items()` traversal.
Recheck those boundaries after solver edits. The tool checks per-solve
iteration counts, seed coverage, stage totals and nonnegative times.
Instrumentation changes execution cost, especially inside the loop.
The ordinary run took 318.460 s and profiling took 337.592 s (+6.0%).
An earlier development run took 113.879 and 121.670 s respectively
with the same counts. Machine load, run order and instrumentation
confound elapsed comparisons. No timing gate follows from these runs.

### Less work per reserve Newton iteration (#597)

The shared aqueous solver now carries an accepted line-search trial's
residuals, species amounts and component sums into the next iteration.
It forms the Jacobian only if the convergence check requires a step.
A damped step supplies a new vector and discards the previous trial.
Each change of active phases, ionic strength or water activity starts
a fresh loop. No trial crosses a solve, retry, scenario or rebuild.
This preserves the stopping rules and order of arithmetic while
removing duplicate evaluation. The iteration counter still counts
Newton iterations, including the final convergence check.

#### Identifying and checking the work

In a separate process, profile the first 800 scenario pH calls of
`examples/steiner-nutrient-reserve-search.json` (16 complete grids).
Wrap `ratio_analysis_uncertainty.solve` only for calls with an explicit
`start` keyword. Use `cProfile.Profile.runcall` on the original function
and group `getstats()` by code object. On the baseline, `evaluate`
including Jacobian construction took 0.888 s versus 0.364 s for
`linear`. Instrumented timings identify a target only.

| Calls in 800 solves | Baseline | Candidate |
|---|---:|---:|
| Residual evaluations including line search | 8,992 | 5,712 |
| Jacobian assemblies | 5,712 | 3,280 |
| Linear solves | 3,280 | 3,280 |
| Newton iterations | 5,712 | 5,712 |

Count baseline assemblies with the true `jacobian` argument of
`evaluate` and candidate assemblies with the new local `jacobian`
function. `tests.test_newton_work` checks accepted vectors, stalled
steps, forced cold retry and a change of active mineral phases.
To replay the grids, save the totals, pH and first-point flag
(`start is None`) in callback order. Reset `warm_started` at each
first point and use the same totals throughout that grid. All 800
returned states matched exactly. Alternating which revision ran first
over six uninstrumented pairs gave the following seconds.

- Baseline 1.684, 1.878, 1.839, 1.894, 1.742, 1.332 (median 1.791).
- Candidate 1.372, 1.390, 1.519, 1.439, 1.460, 1.141 (median 1.414).

#### Full search and controls

Use separate clean checkouts of `4eb368f1` and `9062d3de`, in that
order, on the same idle runner. Set `PYTHONPATH=src` in each checkout.
Run the #589 commands below separately in each, then compare each
series with its counterpart using `python -m tools.search_history compare`.
The reserve warm-up compares ordinary and profiled results including
the independent rebuild. The complete reserve run remains opt-in.

```console
python -m tools.search_history record reserve --runner local-win11 --repeats 3 --output build/reserve.json
python -m tools.search_history record standard --runner local-win11 --repeats 3 --output build/standard.json
python -m tools.ratio_search_profile reserve --output build/stages.json
```

Elapsed seconds on Windows 11, CPython 3.14.0, Intel family 6 model
140, eight logical CPUs. Each row excludes warm-up. These are local
observations with possible run-order effects. Three samples support
a median and range. A tail estimate needs at least ten samples.

| Workload | Baseline samples | Candidate samples | Median change (s) |
|---|---|---|---:|
| Reserve | 124.683, 108.389, 105.703 | 84.454, 85.281, 85.067 | -23.322 |
| Standard Steiner | 8.322, 8.874, 8.713 | 6.822, 6.751, 6.454 | -1.961 |
| Tomato | 3.262, 3.248, 3.251 | 2.933, 2.557, 2.763 | -0.489 |

Reserve median time fell from 108.389 to 85.067 s (21.5%).
All #589 work deltas were zero. No control median regressed.
All three stage records matched apart from timings.

| Stage | Candidates | Scenarios | Base solves | Adaptive solves | All solves | Newton iterations |
|---|---:|---:|---:|---:|---:|---:|
| Scan | 33 | 128 | 5,504 | 896 | 8,401 | 77,745 |
| Transition | 7 | 512 | 22,016 | 3,584 | 26,678 | 199,238 |
| Rebuild | 1 | 128 | 5,504 | 896 | 6,617 | 48,953 |
| Total | 41 | 768 | 33,024 | 5,376 | 41,696 | 325,936 |

For the cross-revision check, save the complete dictionary returned by
`execute('ratio', payload)` for each example after the timer stops.
Compare sorted JSON with nonfinite values disallowed. All three runs
of each search matched across revisions, including the 36 failed and
four passing reserve evaluations, selected strength 1.261962890625 mmol/L,
rounded pH, safety checks, scenario evidence and rebuilt recipe.
The standard search selected 1.7208611965179443 mmol/L. Tomato remained
`ready` with identical numerical output and 16 progress events. Only
the package source fingerprint and derived result and export IDs changed.
No budget, tolerance, fixture or reference record changed.

### Nominal Steiner pH warm starts (#573)

**Defer the runtime change.** The same recipe was selected, but 91 of 7,788
paired saturation indices (SI) differed by more than the absolute `1e-9`
reference in `tests/test_ph_warm_start.py`. Keep the cold nominal path and
existing tolerances. Any runtime proposal needs separate review and a new
equivalence check, including cases near the decision thresholds.

Run from the checkout root with `src` on `PYTHONPATH` in an isolated process.
The diagnostic temporarily wraps solver functions. It runs the shipped
`examples/steiner-ratio-search.json` twice, first cold and then with
`warm_started` scoped to each nominal grid. The first point is cold. Each
later point starts from the nearest solved pH with identical totals. Only
the small regression case runs in routine CI.

```console
python -m tools.nominal_warm_start --output build/nominal-warm-start.json
```

Runs on Windows 11 with CPython 3.11.17, 3.12.11, 3.13.15 and 3.14.0
used package sources from `204604cf`. All four reports agreed apart from
the interpreter version.

| Work or outcome | Cold | Seeded grid |
| --- | ---: | ---: |
| Total equilibrium solves | 3,905 | 3,889 |
| Newton iterations | 63,541 | 41,738 |
| Nominal grid solves including adaptive points | 2,596 | 2,596 |
| Rounded-pH root solves | 427 | 411 |
| Rounded passes including the separate rebuild | 11 | 11 |

The cold trace matched an ordinary search exactly. Across 50 strengths plus
the independent rebuild, all sampled pH values, refinement records, 11 SI
crossing brackets, rounded decisions and strength transition brackets agreed.
Both selected 1.7208611965179443 mmol/L. Of 2,545 seeded points none needed
cold fallback. A forced nonconvergence test verifies the cold retry. The
34.3% reduction in Newton iterations is a work count. Elapsed time was not
measured. The 16 fewer solves came from the root search, which still starts
cold but uses endpoint charges from the grid.

The largest SI difference was `1.10804e-9` for Hydroxylapatite at
1.79296875 mmol/L and pH 6.319969512195122. Maximum absolute differences
in charge balance and ionic strength were `1.17e-13` and `1.60e-12`.
No sampled SI switched sides at zero or at the guarded limit of
`-0.3000001`. The nearest sampled distances were `5.29e-7` and `1.44e-6`,
respectively. Adaptive sampling cannot rule out unsampled crossings.

The JSON lists changed fields. SI drift propagated to constraint values
and witnesses in the evaluations and observed strength limit. The rebuilt
recipe differed only in rounded verification evidence (charge residuals,
phase maxima, target-pH indices and rounded pH). Rounded pH shifted from
6.299945754831828 to 6.299945754831107. The doses did not change.

### Why nominal saturation evidence drifts (#593)

Keep the nominal path cold. From a clean checkout with `src` on
`PYTHONPATH`, run this diagnostic in its own process on each interpreter.

```console
python -m tools.nominal_drift --output build/drift.json
```

The tool runs the two #573 searches, pairs candidates by strength and
rebuild flag, and checks identical rounded analytical totals and pH
points. It records the actual nearest seed. It replays the largest
Hydroxylapatite difference and a nearby strength within the reference
at the same pH. The report includes the reaction, activity terms, seed,
residuals and convergence diagnostics. There are no precipitated solids
in these replays. SI is a saturation index for the imposed solution.

On Windows 11 with package sources from `9a898715`, all four reports
agreed apart from the Python version. The comparison is absolute.

| CPython | SI above 1e-9 / compared | Max SI difference | Max charge difference (mol/kg) | Max ionic strength difference | Warm retries | Threshold flips |
|---|---:|---:|---:|---:|---:|---:|
| 3.11.17 | 91 / 7,788 | 1.10804e-9 | 1.17038e-13 | 1.60372e-12 | 0 | 0 |
| 3.12.11 | 91 / 7,788 | 1.10804e-9 | 1.17038e-13 | 1.60372e-12 | 0 | 0 |
| 3.13.15 | 91 / 7,788 | 1.10804e-9 | 1.17038e-13 | 1.60372e-12 | 0 | 0 |
| 3.14.0 | 91 / 7,788 | 1.10804e-9 | 1.17038e-13 | 1.60372e-12 | 0 | 0 |

Both points use a seed from pH 6.32 at imposed pH 6.319969512195122.
Both took 15 cold and 6 seeded Newton evaluations. The log residual
limit is 2e-10. All comparisons below use the same reaction data.

| Strength (mmol/L) | Cold log residual | Seeded log residual | Absolute SI gap | Restart both | Restart at common ionic strength |
|---|---:|---:|---:|---:|---:|
| 1.79296875 | 1.845e-10 | 8.68e-16 | 1.10804e-9 | 1.474e-11 | 7.11e-15 |
| 1.715087890625 | 1.655e-10 | 7.71e-16 | 9.951e-10 | 1.396e-11 | 7.11e-15 |

At the worst point SI went from -0.1690671836980968 to
-0.16906718259005515. Recomputing from returned activities with
`math.fsum` differed by less than 3e-15 at both points. The fivefold
calcium log activity term contributed +9.206e-10 and the threefold
phosphate term +1.874e-10. The imposed proton term was identical
and the water term contributed about -9.31e-15. Neither final
summation rounding nor a different rounded dose explains the gap.

Restarting each endpoint from itself at unchanged pH and totals lets
the solver continue under the same stopping rules. The smaller gap
implicates termination at different acceptable residuals. Separately,
holding ionic strength at the cold endpoint for both restarts removes
most remaining disagreement. That control suppresses an outer update
and cannot replace a self-consistent solve. These tests isolate numerical
sensitivity within one model and give no independent accuracy estimate.

The maximum phase-peak difference was 1.09307e-9. Doses, crossings,
transition brackets and decisions matched, including selection of
1.7208611965179443 mmol/L. Charge differences changed the cold root
search work and the rebuilt pH and SI evidence described in #573.
The small tests straddle zero and -0.3000001 within 1e-7 SI, check
brackets and charge, and force every seeded solve in a reduced search
to fail. Cold retry recovered the entire cold result and rebuild.

Defer enabling this strategy in #596. Reopen the numerical proposal
when a seed or cold-recheck rule passes the unchanged 1e-9 reference
on all supported versions, preserves both threshold decisions and
rebuild evidence, and still saves work after rechecks. Proximity to a
threshold alone would miss the worst discrepancy above.

### Nominal cold rechecks after #607 (#596)

**Decision.** Keep production nominal solves cold. The proposed rule
passed the shipped search but failed a wider pH range. Reopen only
when a different seed or recheck rule meets the same pointwise limits
on both searches across supported interpreters, preserves decisions
and independent verification, and saves work including all rechecks.
A small residual at the first point cannot certify later points.

The acceptance criteria were fixed before the experiment. Keep the
absolute SI reference of `1e-9`, check both zero and the guarded limit,
pair every candidate and pH, and preserve brackets, doses, coverage,
cold recovery and the rebuilt result. No fixture, expected value,
production tolerance or work ceiling changed.

#### Candidate and counterexample

With `PYTHONPATH=src`, run `python -m tools.nominal_recheck` in its own
process. It prints both comparisons as JSON. The experiment starts each
nominal grid cold. Only if the first mass-action log residual is at most
`1e-9 / 8` does it seed interior base points from their predecessor.
The divisor reflects the five calcium and three phosphate terms in
#593. This heuristic gives no error bound. Both endpoints,
adaptive points, root searches and the independent rebuild stay cold.
The trial rechecks seeded points cold within `1e-7` SI of either threshold.
Product searches bypass the experiment.

The second case changes the standard request to pH 6.10–6.36, strength
1.4–1.736328125 mmol/L, three scan points and 0.2 mmol/L strength
tolerance. This diagnostic isolates drift over a broader interval.
The shipping example and its search resolution remain unchanged.

CPython 3.11.17, 3.12.11, 3.13.15 and 3.14.0 produced identical reports
apart from the Python version on Windows. Counts include the rebuild.

| Search | Points | SI above 1e-9 / compared | Max SI gap | Seeds | Solves each | Cold → trial Newton iterations |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 2,596 | 0 / 7,788 | 6.5681e-10 | 1,394 | 3,905 | 63,541 → 51,723 |
| Wider | 1,087 | 47 / 3,261 | 1.0687e-9 | 783 | 1,195 | 17,868 → 11,604 |

At 1.736328125 mmol/L and pH 6.359003831417625, Hydroxylapatite SI
moved from -0.018296647285097833 to -0.01829664621639182. Neither
threshold triggered a recheck. Both cases had zero threshold flips
and identical crossings, transitions, candidate outcomes, doses,
phase peaks and complete returned results. The standard search still
selected 1.7208611965179443 mmol/L. Looking only at the final report
would miss the pointwise failure. Neither run needed cold retry.
`tests.test_nominal_recheck` also forces seeded failures, exercises
both thresholds and checks product search isolation.

#### Matched history

Use clean checkouts with the same interpreter and `PYTHONPATH=src`.
At `484a44bd` run the following baseline command.

```console
python -m tools.search_history record standard --runner local-win11 --repeats 3 --output build/standard.json
```

At `d725bbb5` run this Python snippet in its own process. The context
enables the experimental policy only. The timed calls include wrapper
overhead and exclude the counted warm-up and pointwise diagnostic.

```python
import json
from pathlib import Path
from tools import nominal_recheck, search_history

with nominal_recheck.experiment():
    data = search_history.capture('standard', 'local-win11', 3)
Path('build').mkdir(exist_ok=True)
Path('build/trial.json').write_text(json.dumps(data, allow_nan=False))
```

Use `python -m tools.search_history compare BASELINE build/trial.json`,
substituting the baseline file path. The baseline ran first on
Windows 11, CPython 3.14.0, Intel family 6 model 140, eight logical CPUs.

| Workload | Baseline samples (s) | Trial samples (s) | Median change (s) |
|---|---|---|---:|
| Standard Steiner | 14.637, 14.112, 13.859 | 12.658, 12.466, 14.056 | -1.454 |
| Tomato control | 6.137, 5.787, 5.629 | 5.973, 4.592, 7.157 | +0.186 |

The only work delta was 11,818 fewer standard Newton iterations.
Tomato remained `ready` with unchanged work but a slower median.
Three samples, host load and run order limit timing conclusions.
These measurements describe a rejected experiment.

### Source hashing in batches and saved sessions (#558)

Run from the checkout root with `src` on `PYTHONPATH` in a dedicated
CPython process. Run the profile twice, sequentially. It temporarily wraps
`canonical_result.package_sources` and prints JSON to stdout. No files in
the user's session store are touched.

```console
python -B -m timeit -n 1 -r 10 -v -s "from flahax.canonical_result import package_sources" "package_sources()"
python -B -m tools.source_hash_profile
```

Measured on `ef7c785c` with unchanged package sources, CPython 3.14.0 x64,
Windows 11 build 26200, Intel family 6 model 140, eight logical CPUs.
Each scan enumerated the package and read and hashed 111 Python and JSON
files. The ten standalone calls took 27.7–34.6 ms. Filesystem caches were
not flushed. The following measurements use actual in-operation calls.

Each process discards one warm-up per path and records five rounds in
the order below. The timer covers the complete operation, including its
scans. Each scan timer covers only the original function. The profiler
records the direct caller, file count and nanoseconds per scan.

- **Batch** runs the #552 Tomato Stage 2 RO benchmark through `run_batch`.
  Capture records the source map and summary verification reads it again.
  The ready and joint convergence checks run after timing. Rendering is excluded.
- **Fresh** saves the Cucumber fixture's answers with catalogue reagents in
  a temporary store, reloads them and calls `verify_session`. Binding and
  verification each scan once. Loading alone checks structure and input
  integrity. Store setup and saving the referenced acid certificate are excluded.
- **Reviewed** explicitly migrates the historical Cucumber fixture with the
  same reagent selection, saves over the fresh file, reloads and verifies.
  Migration binds the current sources. Saving a bound session verifies it
  again before writing. Both session paths include the atomic write and
  flush, exclude recalculation and check the returned answers after timing.

Each sample shows cumulative scan time / elapsed time in milliseconds.
The final column is the median of the five individual percentages.

| Path | Scans | 1 | 2 | 3 | 4 | 5 | Median share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Batch A | 2 | 30.28 / 6468.45 | 28.67 / 6075.83 | 32.21 / 6650.49 | 39.53 / 6545.71 | 44.36 / 6778.54 | 0.48% |
| Batch B | 2 | 42.40 / 6726.40 | 36.61 / 5991.48 | 42.10 / 6318.07 | 34.75 / 6703.12 | 61.80 / 6744.79 | 0.63% |
| Fresh A | 2 | 40.31 / 63.82 | 31.69 / 49.28 | 31.62 / 49.06 | 38.05 / 63.81 | 50.45 / 70.64 | 64.30% |
| Fresh B | 2 | 31.77 / 47.88 | 40.58 / 60.71 | 43.14 / 69.04 | 38.51 / 58.10 | 32.42 / 46.25 | 66.35% |
| Reviewed A | 3 | 61.66 / 98.55 | 48.15 / 71.76 | 46.76 / 65.57 | 62.75 / 82.70 | 72.21 / 97.83 | 71.32% |
| Reviewed B | 3 | 62.28 / 86.46 | 70.26 / 103.41 | 53.23 / 78.34 | 51.98 / 78.96 | 52.05 / 71.35 | 67.95% |

**Decision.** Keep every check. Scans took under 1% of each measured
batch. They dominated these short session operations, costing 32–72 ms
in total per round trip. These samples cannot establish a timing budget.
Capture, save and later use are distinct points where the sources can
change. Even the read between explicit migration and save protects
callers that hold the reviewed record before writing it. No measured
pair is safe to combine under the current API. A future optimization
would need separate evidence and equivalent drift detection (#177).
The regression in `tests/test_source_hash_profile.py` changes Python
and JSON contents while preserving size and modification time. Both
canonical verification and saved-session verification reject the change.

## First three work items

1. Prepare the field-trial protocol inputs (water analyses with measured pH and alkalinity) and record build-tool versions (H8).
2. Add H2/H3 cases around current numerical boundaries, including measured-pH balancing near its imbalance limit, and retain every reproducible failure before changing solver behavior.
3. Specify M3 serialization and error contracts, then select an explainability increment with a concrete user example (for example, why the best mass balance can be chemically wrong).
