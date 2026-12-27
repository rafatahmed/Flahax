# Catalogue and formulation dependencies (#599)

## Decision

Keep the deferred imports for now. In the [Phase 4 baseline](https://github.com/rafatahmed/Flahax/tree/0e5a7a7f1f325a09bb0194cdebb3c0be599dd6ac/src/flahax)
after #611, no module-level cycle or protected application path to an
adapter exists. The seven modules form a maintenance risk when changing
catalogue sources or assay rules. No single import removal separates
all seven. Reopen extraction when a second catalogue provider needs
the same index, a second caller needs independent assay validation,
or a change would introduce an eager cycle. No implementation issue
is proposed under [#588](https://github.com/rafatahmed/Flahax/issues/588).

## Who owns each decision?

- **Library and formulation.** `engine.py:84-106` reads fresh library
  JSON but shares a read-only salt index keyed by loader. Formulation
  calls inventory and incidental assessment, then imports the identity
  digest at line 1404 for reporting. A product name alone cannot
  distinguish a historical catalogue from the packaged one.
- **Identity and grades.** `materials.py:117-144` validates unique
  identities and product mappings and caches both indexes. It owns
  grade construction, material resolution and nutrient bands. The
  declared-ion check at line 624 delegates charge arithmetic to
  conversion. The band calculation also calls conversion to validate
  the supplied materials (line 1063).
- **Chemistry and assay.** `catalogue_chemistry` defines
  `ProductChemistry` and builds the name mapping on first access
  (lines 102-110). `material_chemistry` constructs the chemistry for
  a record using identity, grade and declared ion data.
  `label_reconciliation.py:121-145` resolves identity and removes
  unassigned charge contributions from the analysis used for chemistry.
  A blend keeps its label. Preserve the original declared analysis.
- **Conversion and acceptance.** `product_conversion` owns ion totals
  and `material_inventory` (line 417). `nutrient_acceptance` judges
  incidental contributions (line 71) and consults inventory to name
  their sources (line 133), including counterion sodium. Keep the
  acceptance decision separate from the conversion arithmetic.

## Import evidence

Each row gives the importing file under `src/flahax`, the import
line and the target module. M means module level and D means inside
a function. These are static dependencies, not measured calls.
There are 7 M and 16 D sites across 18 ordered pairs. Repeated sites
matter because redirecting only one leaves the dependency in place.

```text
catalogue_chemistry.py:104 D engine
catalogue_chemistry.py:105 D material_chemistry
engine.py:43 M nutrient_acceptance
engine.py:44 M product_conversion
engine.py:1404 D materials
label_reconciliation.py:24 M material_chemistry
label_reconciliation.py:122 D materials
material_chemistry.py:22 M catalogue_chemistry
material_chemistry.py:380 D materials
material_chemistry.py:399 D materials
material_chemistry.py:400 D product_conversion
materials.py:631 D product_conversion
materials.py:794 D engine
materials.py:1063 D product_conversion
nutrient_acceptance.py:133 D product_conversion
product_conversion.py:20 M catalogue_chemistry
product_conversion.py:25 M label_reconciliation
product_conversion.py:26 M material_chemistry
product_conversion.py:307 D materials
product_conversion.py:354 D materials
product_conversion.py:375 D engine
product_conversion.py:432 D materials
product_conversion.py:535 D engine
```

## What would have to change?

Redirecting the four imports of `engine` to an independent reader
would remove both `engine` and `nutrient_acceptance` from the group.
The other five modules would still be mutually reachable.

Holding module-level imports fixed, exactly one smallest set of
directed pairs breaks every cycle in this group. It covers eight
sites in three areas.

1. Library access from `catalogue_chemistry`, `materials` and
   `product_conversion` to `engine` (104, 794, 375 and 535).
2. First-use construction from `catalogue_chemistry` to
   `material_chemistry` (105).
3. Validation and totals from `materials` and `material_chemistry`
   to `product_conversion` (631, 1063 and 400).

This calculation deletes pairs in the current graph. A replacement
helper that imports its caller could restore the cycle. Six pairs
does not imply six modules or six changes are necessary.

### Reproduce the assessment

Run this Python from the repository root at the linked revision.
It uses the #555 scanner and enumerates subsets of deferred-only
pairs in order of size. The first output after the sites lists the
groups remaining after redirecting library access. The last output
lists all minimum cuts. Dynamic lookups and nested package files are
outside the scanner's scope.

```python
import ast
from tests.test_import_cycles import PACKAGE, imports, cyclic_groups
files = {p.stem: p.read_text(encoding="utf-8") for p in PACKAGE.glob("*.py")}
edges = [(s, n, t, d) for s, code in files.items()
         for t, n, d in imports(ast.parse(code)) if t in files]
graph = {s: set() for s in files}
for s, n, t, d in edges:
    graph[s].add(t)
from itertools import combinations
group = next(g for g in cyclic_groups(graph) if "engine" in g)
sites = sorted(e for e in edges if e[0] in group and e[2] in group)
for s, n, t, d in sites:
    print(f"{s}.py:{n}", "D" if d else "M", t)

pairs = {(s, t) for s, _, t, _ in sites}
fixed = {(s, t) for s, _, t, d in sites if not d}

def remaining(cut):
    sub = {s: set() for s in group}
    for s, t in pairs.difference(cut):
        sub[s].add(t)
    return [sorted(g) for g in cyclic_groups(sub)]

print(remaining({p for p in pairs if p[1] == "engine"}))
for size in range(1, len(pairs - fixed) + 1):
    cuts = [c for c in combinations(sorted(pairs - fixed), size)
            if not remaining(c)]
    if cuts:
        print(cuts)
        break
```

## Sequence if a trigger occurs

Use one reviewable change at a time. Test modules below live in
`tests/`. Stop after the first change that meets the triggering need.

1. **Separate library access first for a new provider.** Put the reader
   and loader-keyed index below formulation. Keep `engine.load_library`
   and the lazy package export compatible. Resolve the active loader
   at use time. Capturing it at import or sharing a single unkeyed
   cache could mix historical and current records. Validation is
   relatively small but must exercise packaged, historical and
   restored catalogues in one process. Use `test_packaged_catalogue`,
   `test_grower_outputs_incidental` and `test_lazy_imports` with
   `catalogue_history.historical_catalogue`.
2. **Separate record definitions from first-use construction only
   if lookup still pulls in the builder recursively.** Let the
   builder depend on the record and material chemistry. Moving only
   the record leaves the lookup path through conversion to check.
   Preserve `ProductChemistry` identity, the public lookup and the
   lazy mapping across fixture changes. This needs fresh-interpreter
   and cache reset checks in `test_lazy_imports`,
   `test_catalogue_chemistry` and `test_material_chemistry`.
3. **For independent assay validation, isolate the shared arithmetic
   before moving orchestration.** Give grade checks and conversion
   one lower-level implementation of declared charges and totals.
   Keep the dose/material consistency check separate if it requires
   resolution. Moving arithmetic alone leaves line 1063. Preserve
   grade and inventory APIs, identity digest and source records.
   This has the widest validation scope. Compare rejected assays,
   blend labels, open bands, ion totals and incidental limits with
   `test_materials`, `test_label_reconciliation`,
   `test_product_conversion`, `test_material_inventory`,
   `test_assay_validation_boundaries` and `test_incidental_maximum`.

Before and after each change run
`python -m unittest tests.test_import_cycles tests.test_application_boundaries tests.test_lazy_imports`
with `src` on the Python path. Recompute the graph. Revert the step
if its intended path remains, a group grows, a module-level cycle or
#576 adapter path appears, or an import starts loading data eagerly.
Also revert on changed public names, signatures, record identity,
catalogue or identity provenance, recipe, acceptance or warnings.
Distinguish expected source-derived fingerprint changes from changes
to input data. Verify export seals and regenerate the API reference
if a defining module moves. Tighten allowances only after proving a
reduction in a separate implementation PR.

## Other deferred groups

- **Mix interface.** `mix_cli.py:980` launches the TUI on demand.
  `mix_tui.py:22` imports interview functions and line 510 loads
  result handlers. At `mix_results.py:35` those handlers import
  screen helpers from the TUI. Keep this within
  adapters. Extract screen helpers if a second renderer needs them.
  Exercise `test_mix_tui` and the #576 guards.
- **Equilibrium.** `mixed_equilibrium.py:14-15` imports result types.
  `fertilizer_equilibrium.py:467,479` and `trace_equilibrium.py:136`
  defer the shared solve or views. Keep one solver. Consider a
  neutral record module if another solver needs these types without
  the views. Check `test_fertilizer_equilibrium` and
  `test_trace_equilibrium` for unchanged results.
- **Evidence.** `ph_evidence.py:14` imports stock record checks.
  `stock_evidence.py:306` loads pH fingerprint and batch checks on
  demand. Keep the existing validation order. Extract shared record
  checks if a third evidence type needs them. Replay
  `test_stock_evidence` and `test_batch_ph_evidence`.

These triggers preserve [ADR 0002](adr/0002-small-single-entry-modules-stay-separate.md).
A small interface alone does not justify folding a module into a caller.
