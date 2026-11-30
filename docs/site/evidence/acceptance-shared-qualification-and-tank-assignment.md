# Acceptance record: one solubility qualification, and tanks beyond two

This page records how two fixes were accepted: the shared solubility qualification
([#307](https://github.com/rafatahmed/Flahax/issues/307)) and the effective tank assignment
([#308](https://github.com/rafatahmed/Flahax/issues/308)). Both were closed with "fixed in code,
acceptance open". This is the acceptance
([#391](https://github.com/rafatahmed/Flahax/issues/391)).

It is a record of computational checks. It is not laboratory or field validation of any
nutrient solution.

## What was changed, and where it was merged

| | |
|---|---|
| Pull request | [#306](https://github.com/rafatahmed/Flahax/pull/306) |
| Merge commit | `66b060a` (this commit kept its ID through the November 2026 rewrite; see the [history map](history-map.md)) |
| Merged | 2026-11-25 |
| CI on that pull request | 29 of 29 checks passed, including the documentation build |
| Re-checked on | `main` at `c91b0d2`, 2026-11-30 |

## What was accepted

| Point | What it means | Tests that prove it |
|---|---|---|
| Shared solubility qualification | The batch report and the stock-planning API qualify a solubility value with one function. A value is `verified` only when it exists, the tank temperature lies in its recorded range, and its concentration basis is stated. | `tests/test_shared_qualification.py` (9 tests), `tests/test_stock_solubility.py` (14), `tests/test_stock_temperature_qualification.py` (7) |
| Effective tank assignment | The result lists every tank the separation rules need, not a fixed A and B. Each dosed product is in exactly one tank, and the glossary says "more than two". | `tests/test_effective_tank_assignment.py` (4), `tests/test_tank_layout.py` (10) |
| Equipment held fixed | The search never adds a tank. A recipe that needs three tanks keeps its quantities and names the unmet requirement; analyze mode keeps the quantities and reports the mismatch. | `tests/test_equipment_acceptance.py` (6) |

All 50 tests passed on `main` at `c91b0d2`, each module run alone. The run logs are local and
are not tracked in the repository.

The two paths are compared directly by `ReportAndApiAgreeTests` in
`tests/test_shared_qualification.py`: same products and conditions through the report path and
through `plan_stocks`, with identical qualification fields at a covered and an uncovered
temperature, and with a limit that states no basis kept unverified in the API.

## Checked by hand on a real batch

**Both paths, same conditions.** Two products with a recorded solubility of 100 g/L at 20 °C,
once at a 20 °C tank and once at a 40 °C tank, through the report path and the stock-planning
API:

| Tank temperature | Result in both paths |
|---|---|
| 20 °C | `verified` for calcium nitrate and phosphate; only `mixture` listed as unverified; basis stated as g product per litre of solution |
| 40 °C | not `verified`; `temperature` and `mixture` listed as unverified; basis unchanged |

For each product and temperature the qualification fields were identical in the two paths.

**A third tank on the packaged tomato formula.** Calcium nitrate and Mn EDTA were declared
separate with a rule file, then the batch was planned on 10,000 L of reverse-osmosis water at 1:100:

```powershell
flahax batch --formula "Tomato (Howard Resh)" --water ro --volume 10000 --ratio 100 --ph 5.8 --acid "HNO3:0.65:1.39:Nitric acid 65%" --rules rules.json --available-tanks 3
```

| Tanks declared | Result |
|---|---|
| 3 | Three tanks A, B and C are required and listed. A holds calcium nitrate with ten other products, B holds Mn EDTA and potassium sulfate, C holds potassium monobasic phosphate and magnesium sulfate. Every product is in exactly one tank. The recipe is `ready`; the preparation is `not_verified` (`solubility_not_checked`). |
| 2 | The same three tanks and the same quantities are kept. The preparation is `does_not_fit` with `too_many_tanks` named, and the recipe is not blocked. |

The rule file (`rules.json`) holds one record that separates the two products:

```json
[{"schemaVersion": "0.1", "id": "separate-calcium-manganese", "source": "hand check",
  "revision": "1", "recordedAt": "2026-11-30T00:00:00Z",
  "productIds": ["cmbpfudif00lkq8z99slfmci3", "cmbpfudhw00l6q8z9wj92mk5s"],
  "constraint": "separate", "reason": "keep calcium nitrate and Mn EDTA apart",
  "temperatureMinC": 0, "temperatureMaxC": 50}]
```

## What this does not show

- No physical measurement: the checks use the stored solubility table and the model, not a
  prepared solution.
- The directive and contract rows that the original issues cite (D4 to D7, Q19 to Q23) are not
  tracked in this repository. The points above are taken from the text of
  [#307](https://github.com/rafatahmed/Flahax/issues/307) and
  [#308](https://github.com/rafatahmed/Flahax/issues/308).
- The tests pin behaviour at `c91b0d2`. Later changes are covered only by the tests that run on
  every pull request.
