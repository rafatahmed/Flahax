# Single-product solubility check

`flahax.stock_solubility.check_stock_solubility` compares the mass of each product per
litre of finished stock with a limit expressed per litre of solution.
It does not model mixed-stock solubility. Common-ion and other mixture effects need separate
evidence; a single-product comparison cannot approve a tank. Every row says so:
"single-product check; the mixed tank is not assessed".

## Where the value comes from

1. The product's catalogue `physicalProperties.waterSolubility` (supplied reference data:
   the EDTA chelates, Micro Combi Mix 1 and 2, potassium nitrate, and the ammonium and
   potassium monobasic phosphates).
2. For a product explicitly qualified as pure KH2PO4, the 25 °C reference below
   can supply a missing or inapplicable limit.
3. Otherwise the historical table of 20 products (principally CRC values, plus CALCINIT
   and urea).
4. Otherwise none, and the product is `not_checked`.

Match catalogue records by product ID. A unique name can identify a legacy
record without an ID. Conflicting IDs and ambiguous matches raise an error.
A water-based conversion requires the matching ID. Historical points are
looked up by product name.

## Read a result

| Status | Meaning |
| --- | --- |
| `ok` | The stock is at or below the value |
| `exceeds` | The stock is above the value; the preparation does not fit (the recipe is not blocked) |
| `not_checked` | No usable source value |
| `not_comparable` | A source value exists but cannot establish an applicable solution limit |

The row retains the recorded `limit_g_per_l`, `basis`, `source`,
`source_temperature_c` and `tank_temperature_c`. The numerical comparison
uses `qualification.solution_limit_g_per_l`. When that field is null, the
reference cannot establish that the stock is within or above a limit.
Both missing and incomparable limits require preparation review.

Read `status` and `qualification` together. An `ok` comparison can still leave
preparation `not_verified`. A known capacity or solubility violation takes precedence
and gives `does_not_fit`. These findings leave recipe doses unchanged.

- `temperature_matched` is true at the recorded temperature, false at a different
  temperature and null if the source temperature is unknown. The warning lists each
  affected product with its recorded temperature or says the source omitted it.
- A bare g/L value leaves the concentration basis unverified even at a matching
  temperature. The software keeps the recorded value without converting between
  litres of water and litres of solution.
- `verified` applies only to the single-product evidence. The `unverified` list
  always includes `mixture`, even for a fully documented single-product value.

When a table gives several temperatures, the point nearest the tank temperature is used
(the lower one on a tie). The table values are grams of product per litre of solution at
an assumed density of 1 g/mL, and the row says so.

## Convert a source basis

For a catalogue value in g product/L water, supply both
`solutionDensityGPerMl` and `waterDensityGPerMl` in
`physicalProperties.waterSolubility`. The first is the density of the
saturated solution of the recorded product grade. The second is the water
density. Both must be positive, in g/mL and applicable at the stated tank
temperature. Do not substitute bulk product density. A missing density or
a temperature mismatch leaves the conversion unverified.

For example, with illustrative densities of 1.04 and 1.00 g/mL,
100 g product/L water corresponds to 94.545 g product/L solution.
A stock of 98 g/L exceeds that converted limit. This example supplies
no measured density for any catalogue product.

`source_concentration_g_per_l` performs arithmetic with explicit supplied densities.
With solution density rho in g/mL and product/solute mass ratio R:

- mass percent w: `10 * rho * w * R`;
- g solute per 100 g water, x: `1000 * rho * x / (100 + x) * R`;
- g solute per L water, x: `1000 * rho * x / (1000 * rho_water + x) * R`;
- g solute per L final solution, x: `x * R`.

For hydrates, R must represent the product-to-source-solute molar mass ratio. Missing
density is rejected for water and mass bases, never replaced by 1. The stock check accepts
catalogue values in g/L only. Other units require separate conversion.

## Potassium dihydrogenphosphate in water at 25 °C

For Potassium Monobasic Phosphate, the report adds a separate calculation
under scientific qualifications. It asks how the same stock concentration
would compare with saturated **pure KH2PO4 in water**. The catalogue ID,
chemical identity and formula must match. The comparison appears only at
25 °C. A KH2PO4 value at another temperature cannot decide the comparison.

[IUPAC Solubility Data Series 31, p. 215](https://srdata.nist.gov/solubility/IUPAC/SDS-31/SDS-31.aspx)
reports a saturated solution density of 1.147 g/mL at 25 °C. Eysseltová
calculated the KH2PO4 mass percentage from the original data (footnote d).
One litre of this solution weighs 1147 g, of which 19.90% is KH2PO4.
The arithmetic gives **228.253 g/L of solution**. The extra digits retain
the calculation for comparison and do not imply measurement precision.

For example, 2.1 g/L at 100× gives a stock concentration of 210 g/L,
below this pure-salt reference. The supplier value remains 226 g/L of
**water** at 20 °C. Neither the 25 °C density nor the mass percentage
applies to that record. The commercial comparison stays `not_comparable`
unless its own evidence supports conversion or the product is explicitly
qualified for the pure-salt reference.

### Applying the pure-salt reference

Use this only when you have evidence that the product can be treated as
pure KH2PO4 for this comparison. The packaged catalogue makes no such
declaration. In the product JSON supplied with `--products`, keep the
existing supplier record. Add the following object under
`physicalProperties` with the actual product ID and supporting source.

```json
{
  "kh2po4Equivalence": {
    "productId": "example-reagent-lot",
    "pureKH2PO4": true,
    "source": "Example only. Replace with the applicable certificate reference."
  }
}
```

The parent product must have that exact `id`, `formula` equal to `KH2PO4`
and `identityId` equal to `idn-monopotassium-phosphate`. The software
validates the declaration and its binding. It cannot authenticate the
certificate. Omit the declaration for unknown grades. A name match,
an assay percentage or a grade label alone cannot qualify a product.

A comparable supplier value at the tank temperature takes precedence.
Otherwise, at 25 °C the qualified product uses the IUPAC limit and
retains the original supplier data in `qualification.catalogue_reference`.
For this single salt, 210 and 228.253 g/L are within the reference,
and 230 g/L exceeds it. An exceedance rejects an equipment assignment
and gives a preparation finding without changing the nutrient recipe.
A historical KH2PO4 point selected by name alone remains informational
because it cannot establish the product's saturated solution density.

The workflow passes its products to stock planning. With the standalone
`plan_stocks` API, pass the same records as `products=` alongside the
required `solubility_limits` iterable. An empty iterable is permitted.
The tightest comparable applicable limit is enforced, including explicit
limits. Unresolved explicit records still require review. A successful
single-product check never approves a mixture.

In `flahax batch`, set `--stock-temperature-c 25` for a tank at 25 °C.
The default remains 20 °C. This option sets the stock temperature for
all product checks, including equipment fitting. It does not change
the equilibrium calculation temperature.

Use `flahax.stock_solubility.kh2po4_reference(210, 25)` for the pure-salt
comparison alone. At any other temperature the function returns `None`.
The batch JSON carries the same result in the solubility row under
`qualification.pure_kh2po4`. Its `relation` is `below`, `equal` or `above`
using unrounded values. The nested solution limit is separate from the
product's `qualification.solution_limit_g_per_l`.

## Historical table

The shipped values are unchanged. The
[Yara CALCINIT product sheet](https://www.yara.com/siteassets/crop-nutrition/our-fertilizer-product-range/field-fertigation/yaratera-calcinit-product-sheet.pdf)
states 1200 g/L **water** at 20 °C; the table's 545.9 g/L **solution** value assumes a
solution density of 1 g/mL and a water density of 0.9982 g/mL, converted by its author, not
by this check. Commercial-grade
equivalence is not verified.

## Supply your own table

A custom record has `product`, `source` and `points` (temperature °C, g product per L of
solution). Pass it as `table=`, and catalogue records as `products=`. A supplied
`product_grades={name: grade}` is accepted and never selects a value.

## Evidence limit

An `ok` result means only that the implemented comparison passes. It does not
establish the density assumption, grade equivalence, temperature transfer or
mixture behavior. Those source and physical qualifications remain unresolved
where no supporting record is supplied. A nearest-temperature lookup is not
validation at the tank temperature. Historical converted values remain identifiable
as assumptions rather than new measurements.

The conversion assumes both density inputs describe the same reference
conditions. A numerical pass cannot establish whether a commercial grade
matches that reference or whether the preparation remains stable.
