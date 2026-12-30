(stock-and-irrigation-ec-planning)=
# EC methods and limitations

FlahaX offers three separate EC methods. Select a method by its input
requirements and scope; a result from one method does not validate another.

| Method | Inputs and scope | Evidence limit |
|---|---|---|
| Manufacturer screening (`flahax ec`) | Exact supported commercial products and water EC, pre-acid at 25 C; see [site inputs](site-planning.md) | Single-product brochure anchors with unvalidated mixture assumptions; no concentrated-stock prediction |
| Measured calibration (`plan_ec_delivery`) | Separate measured profiles for each stock tank and irrigation mixture, matched to recipe and source | Interpolation inside the supplied calibration domain; no extrapolation |
| Calculated irrigation EC (`calculate_irrigation_ec`, `calculate_ec_from_totals`) | Chemical composition and the declared equilibrium boundary; experimental Python API | Computational estimate with stated coverage limits; numerical agreement does not establish field accuracy |

For the new **no-new-measurements** manufacturer-anchor screening path and
interactive CLI, see [site planning](site-planning.md) and the
[source-sheet review](../evidence/source-sheet-review.md). The calibrated method below
is optional and separate; no measured profile is required by the new screening
command. Neither method invents concentrated-stock evidence.

`plan_ec_delivery` estimates EC25 independently for each concentrated stock
tank and the combined diluted irrigation mixture. It connects the existing
`StockPlan` to recipe-preserving injection volumes and, optionally, calibrated
pump runtimes. It never multiplies dilute EC by the concentration ratio, adds
A/B conductivities, or substitutes EC for nutrient balance.

## What a user supplies

At operation time the reading can be **water EC in mS/cm at 25 C**, or
**meter-equivalent TDS in ppm with the meter's configured conversion factor**.
The recipe, A/B assignment, concentration/injection ratio, final batch volume,
water-source identity and calibration records are configuration inputs—not
information recoverable from that single reading.

For a meter factor `f`, `EC(mS/cm) = TDS(ppm) / (1000*f)`.
Thus 250 ppm at factor 0.5 means 0.5 mS/cm. Do not silently assume a factor or
apply this identity to gravimetric TDS. See the
[manufacturer's EC/TDS explanation](https://knowledge.hannainst.com/en/knowledge/ec-tds-what-is-the-relationship-between-tds-and-ec).

Water EC alone **cannot** provide defensible universal EC predictions for
arbitrary concentrated fertilizers. Conductivity depends on ionic composition
and temperature ([USGS measurement guidance](https://pubs.usgs.gov/publication/tm9A6.3)).
The existing Davies equilibrium model is not extended into concentrated stock
conditions here. This increment is a bounded empirical calibration engine,
not a new first-principles conductivity or concentrated-electrolyte model.

## Calibration required once per supported recipe/source/protocol

Supply separate measured profiles for `tank:A`, `tank:B` (or actual tank IDs)
and `irrigation`. Each profile is a complete rectangular grid of **total EC**
over source-water EC and fertilizer strength. Strength 1 denotes the base
recipe's g/L in the final irrigation solution; a 100x stock is queried at
strength 100. The irrigation profile is queried at strength 1.

Interpolation is bilinear between adjacent measured grid nodes. A one-point
axis is usable only at that exact coordinate. No extrapolation is performed.
Curved/high-concentration behavior needs sufficiently dense measured points;
linear interpolation between measurements is not an assertion of universal
linearity. The profile's protocol must identify commercial grades/lots, water
source, preparation, temperature, meter calibration and any reagent additions.
The library checks supplied structure and identity, not whether measurements
were actually performed. No real measured EC calibration pack ships here.

Each profile contains:

| Field | Meaning |
|---|---|
| `schemaVersion` | String `"1"` |
| `id`, `source`, `revision`, `recordedAt`, `protocol` | Nonempty provenance; timestamp includes timezone |
| `channel` | `irrigation` or `tank:<id>` |
| `water_source_id` | Configured source/protocol identity; equal EC from a different source does not imply equal composition |
| `reference_temperature_c` | 25; this initial implementation also requires stocks prepared at 25 C |
| `recipe_key` | SHA-256 from `ec_recipe_key(stocks, channel, reagent_doses_g_per_l=...)` |
| `points` | Objects with `water_ec_ms_cm`, `strength`, `ec_ms_cm`; finite, nonnegative, unique complete grid |
| `validated_max_error_ms_cm` | Optional externally validated interpolation-error bound; omitted means unknown, not zero |

Recipe keys bind product identity/name, base dose and the shipped catalogue
assays. Separate acid/reagent doses, when present, are keyed by versioned
reagent-record ID and g/L of final mixture. They affect the irrigation key,
not the stock-tank keys. Calibration strength varies the fertilizer part;
separate reagent doses remain at their declared values. Changing those doses
requires matching new evidence. Omitting reagent doses means **pre-acid EC**,
not EC after an unaccounted acid addition.

## API and injection connection

Call template: supply the named records described on this page; this fragment is not a standalone example. For a complete synthetic repository example, run `python -m examples.ec_and_injection` from the checkout.

```text
from flahax import plan_ec_delivery

# `stocks` is returned by plan_stocks or workflow.stages['stocks'].value.
# The configured profiles are real measured records, not guessed constants.
# plan = plan_ec_delivery(
#     stocks, profiles=profiles, water_source_id='site-water-protocol-v1',
#     water_ec_ms_cm=0.5,
#     pump_calibrations={'A': pump_a, 'B': pump_b},
#     available_volumes={'A': available_a, 'B': available_b},
# )
```

For an executable, self-contained **synthetic** example:

```powershell
$env:PYTHONPATH = 'src'
python -m examples.ec_and_injection
```

The example declares 100 L final solution and 100x stocks. Each used tank
contributes 1 L, or 10 mL/L of final solution. A/B together contribute 2 L;
the ratio is **per channel**, not a 1 L combined injection. Injection volume
times each stock concentration recovers its original recipe mass. Separate
acid volume and final-volume make-up still need their own planning.

An optional pump calibration maps each stock channel to its flow, uncertainty,
valid dose range and recorded time. Existing pump guards check inventory,
channel identity, calibrated range and age. Runtime is volume divided by
calibrated flow. These are planning values, not commands sent to equipment.
This version does not automatically adjust injection to reach an EC setpoint:
doing so would change nutrient doses and require a new nutrient/pH assessment.

## Results and guardrails

`ECDeliveryPlan` contains:

- `water_ec_ms_cm`: normalized input.
- `predictions`: independent `ECPrediction` values by channel, with `estimated`,
  `needs_input` or `blocked` status; estimated EC, optional supplied error
  bound, profile ID/hash and diagnostic fields.
- `injections`: litres, final-litres/stock-litre ratio and mL/L per tank.
- `pump_commands`: optional bounded runtime plans; operator verification required.
- `audit`: model ID, recipe keys, original water reading/scale, source and reagent boundary.

Missing profiles return `needs_input` with no EC number. A mismatched or
out-of-range profile returns `blocked` for its own channel without deleting
valid results from other channels. Malformed common inputs or inconsistent
stock assignments raise `DeliveryError`. Recipe-based injection arithmetic can
still be reported when EC evidence is missing; that does not approve the recipe
or authorize EC-driven correction. Verify EC after preparation/dilution using
meters rated for the relevant stock and irrigation ranges.

(calculated-irrigation-ec-experimental-m2b)=
## Calculated irrigation EC (experimental)

Purpose: estimate the EC of an irrigation solution before mixing, and compare
it with a meter reading after mixing. This is **experimental (M2b)** and is exposed through the Python API and batch reporting, including the
`--ec` comparison described below. It is separate from the calibration-based
planner above.

The EC is the sum of species molal conductivities over one speciation
(McCleskey et al. 2012, Eq. 8), taken at 25 C. The computational envelope is
25 C and a speciated ionic strength I <= 0.1 mol/kgw (equality allowed);
outside it the result is `not_supported`. Units are recorded on every result as
`conductivity_units = "mS kg cm-1 mol-1 x mol/kgw"`; no density conversion is
applied.

| Status | Meaning |
|---|---|
| `estimated` | Every charged species above 1e-12 mol/kgw has a McCleskey coefficient, or a supplementary 25 C coefficient (H2PO4-, HPO4-2). `ec25_ms_cm` is the estimate and `ec25_range_ms_cm` is `(low, low)`. |
| `range` | Some charged species have no coefficient, material H2PO4- or HPO4-2 is beyond its fit ionic strength, or with a `supplied` pH the recorded ions leave charge unbalanced. `ec25_ms_cm` is `None`; `ec25_range_ms_cm` is `(low, high)`. |
| `not_supported` | The state cannot be solved: outside the envelope (temperature, ionic strength, non-closed carbon). `reason` says which; no EC is reported. |

**The range.** `low` is the sum over the species with a coefficient. `high`
is `low` plus `|z| x 80 x m` for each species without one (`LAMBDA_MAX_PER_CHARGE = 80.0`, the
assumed molar conductivity per charge), plus `|z| x limit x m` for each H2PO4- or HPO4-2 beyond
the fit ionic strength (`PHOSPHATE_LIMITING_PER_CHARGE`: 36 and 57 per charge, their
limiting conductivities), and for the charge a supplied pH leaves unbalanced
(`unrecorded_counterions_eq_per_kgw`). `ec25_ms_cm` is `low` only when `low == high`;
otherwise it is `None`. There is no midpoint in any output. `known_species_subtotal_ms_cm` is
`low`, `bounded` is true and `uncovered_bound_ms_cm` is `high - low`; the audit carries
`lambda_max_per_charge` and `uncovered_bound_ms_cm`.

The factor 80 is a configured missing-species assumption, not a demonstrated
physical upper bound for every species omitted by the current model. The current
coverage audit identifies 127 charged species without coefficients; H+ and OH-
have coefficients and are not in that set. The field name `bounded` describes
the calculation's construction, not a validated confidence interval. Real EC
is not guaranteed to lie between these endpoints. The scientific review in #161
dispositions this factor as an explicit model assumption, not a proven physical
bound. Species-specific coefficients require separate source, unit and domain
qualification before adoption; no coefficient is changed here.

**What sets the width of the range.** On the 13 packaged formulas (reverse-osmosis water,
10,000 L, 1:100, pH 5.8) the range is 2.6 to 6.0 % of its low end. Most of the width came from
phosphate, not from the species without a coefficient. Phosphate has a fitted coefficient, but
the recipes' ionic strength (0.0155 to 0.0324 mol/kg) is above the fit's limit (0.0140), so
H2PO4- and HPO4-2 are bounded. The bound was 80 per charge, the sulfate value, and under it they
set 77 to 88 % of the width; it is now their own limiting conductivity, an upper limit at any
ionic strength (CRC Handbook of Chemistry and Physics, "Ionic Conductivity and Diffusion at
Infinite Dilution"). That narrowed every packaged formula's range by 40 to 46 %; for the packaged
cucumber from 2.243 to 2.389 down to 2.243 to 2.325 mS/cm.

The rest stays bounded at 80 per charge, for a stated reason: ion pairs (MgH2PO4+, NH4SO4-, CaNO3+,
CaH2PO4+ and the like) and the EDTA complexes have no measured conductivity in any source the
model uses, and together they add 0.01 to 0.05 mS/cm to a range. A coefficient estimated without
a measurement would make the range look tighter than the evidence allows. The low end still counts
no phosphate at all, so a measured EC is expected nearer the high end of a range than the low one.
Narrowing the reported range requires independent evidence for mixtures in this interval.

These figures are computed from the formulas' totals recorded in
`tests/fixtures/conductivity/packaged_formula_totals.json`; rerun
`tests/capture_conductivity_totals.py` after a formula or the chemistry changes.

Assay charge residual: it is reported in `assay_charge_residual` (the percent over the
declared-form absolute equivalents for catalogue and plan inputs, over the speciated absolute
equivalents for raw totals) and never changes the status. A calculated pH carries the water's
residual charge into the solve, so there is no unrecorded counterion to bound in that mode.

`uncertainty_components` separates numerical, input and model uncertainty.
A None bound means unknown, not zero. Speciation residuals are retained in the audit but are
not an EC error certificate. Estimates still lack validated fertilizer-mixture accuracy.
Manufacturer screening marks its model as unvalidated additivity. Measured-profile
predictions identify any declared maximum error as belonging to that profile; it does not
include unpropagated assay/input uncertainty or certify a different recipe.

Temperature, carbon, ionic-strength domain and undisclosed blends give `not_supported`. The
historical 26-formula audit found all recipes at its calculated doses exceeded the stored
phosphate fit ceiling and returned `not_supported`; they now report a range. Five presets were
subsequently retired (#202); this historical count is not the current catalogue. Earlier
estimates and their reported interval widths relied on extrapolation and do not establish
applicability.

**Requested EC.** `flahax batch --ec 2.0` (or `summarize_batch(requested_ec_ms_cm=2.0)`)
compares a requested EC25 with the range and never enforces it: "compatible with the
estimated range; target attainment unverified", or "requested 2.00 mS/cm is 0.35 mS/cm from
the estimated range". Every result also carries the model note (the `qualifier`).

**Phosphate (M2b).** H2PO4- and HPO4-2 are covered at 25 C by coefficients
fitted to the measured KH2PO4 and K2HPO4 conductivities of Pethybridge,
Talbot and House (2006), Table III, through FlahaX speciation (lambda0 and A
fitted, B = 1.5; RMS 0.13 % over 22 points). The data reach I = 0.014 mol/kgw;
the exact stored maximum is enforced. Above it, material H2PO4- or HPO4-2
(molality greater than the existing 1e-12 reporting cutoff) is bounded like any uncovered
species, so the result is a `range`; the other species still contribute. The audit retains
`phosphate_fit_max_ionic_strength` and `supplementaryCoefficients`. PO4-3 and
minor phosphate pairs such as KHPO4- remain uncovered. They widen the range even within the
fit domain. The historical fitted coefficients are
unchanged; reproducing their fit does not validate complete-mixture conductance.
`compare_measured_ec` refuses unsupported predictions. A comparison of a fully
covered estimate reports a difference. A comparison of a range reports whether the
measurement lies inside it, with no predicted value or difference. Neither is
target attainment or an accuracy verdict.

Example (KH2PO4 at 1 g/kg water, calculated pH):

```python
from flahax import calculate_ec_from_totals

m = 1 / 136.09
result = calculate_ec_from_totals(
    {"K+": m, "PO4-3": m}, solution_id="kh2po4-1g", ph_mode="calculated", phase_policy="dissolved"
)
low, high = result.ec25_range_ms_cm
print(result.status, result.reason)
print(round(low, 4), round(high, 4))
print(result.ec25_ms_cm)
```

Output:

```text
range None
0.7383 0.7384
None
```

```python
from flahax import calculate_ec_from_totals

result = calculate_ec_from_totals(
    {"K+": 0.01, "Cl-": 0.01},
    solution_id="kcl-0.01",
    ph_mode="calculated",
    phase_policy="dissolved",
)
print(result.status, round(result.ec25_ms_cm, 4))  # estimated 1.4235
print(result.qualifier)
```

The 1.4235 mS/cm includes water's own H+ and OH-. Every result carries the
qualifier "Model: McCleskey et al. (2012); its reported accuracy (-0.7 ± 5 %) is for natural waters, not fertilizer solutions. Measure EC after mixing."
No measured accuracy is claimed. `compare_measured_ec` reports the difference
from an estimate, or membership of a range, for a measured EC25, without a
pass/fail verdict.

Accuracy evidence is planned from published 25 C KCl and single-salt tables plus
five bench readings on a Milwaukee MW802 meter; no accuracy is claimed until
those readings exist.

## Evidence boundary

`tests/test_conductivity.py` checks known bilinear results, independent tank and
combined EC, EC/TDS conversion, record identity, reagent changes, missing and
out-of-range calibration, temperature, dose conservation and pump guards.
`examples/ec_and_injection.py` deliberately uses fictional curved profiles to
exercise the algorithm. Passing these tests proves software behavior, **not**
physical EC accuracy for a commercial formulation. A site or manufacturer
calibration pack with hold-out validation is still required for that claim.

Dated development checks are preserved in the
[planning validation history](../evidence/planning-validation-history.md#conductivity-validation).
They record those runs only and do not establish current release validation.


### Reproducing the conductivity coefficients

Run `python -m unittest tests.test_irrigation_ec.CoefficientTests
 tests.test_irrigation_ec.PhosphateCoefficientTests tests.test_ec_fit_domain -v`
(on one line, with `PYTHONPATH=src;.` on Windows). The independent Table 1
transcription checks all 196 values (28 ions, seven coefficients each).
`python tools/fit_phosphate_conductivity.py` reproduces the 22-point weighted
phosphate fit without writing the coefficient file. Do not use `--write` merely
to run verification. `python tools/verify_conductivity.py` independently assembles
the fit using the second transcription and solves with 50-digit Decimal QR,
without the production normal equations. Both share FlahaX aqueous speciation;
this is independent numerical fitting, not an independent chemistry model.
The existing coefficient reproduction tolerance remains 1e-7 relative with a
1e-9 absolute floor. Reference data and fitted coefficients are unchanged.

### Experimental phosphate interpolation at 25 C

For sensitivity analysis, read `result.audit.get("phosphate_interpolation")`
or the same key under `ec.audit` in batch summary JSON. The nested
`ec25_range_ms_cm` is a separate scenario. Keep using the outer range for
meter comparisons, reports and decisions. The scenario underpredicts several
held-out sodium phosphate measurements. Its width describes the assumptions
below and cannot quantify prediction error.

Above the dilute fit, interpolate each eligible free ion from its fitted
conductivity at the ceiling to an effective interval derived from Andreas
Eiberweiser (2013), *Hydration and Ion Pairing of Aqueous Phosphate Solutions
as Observed by Dielectric Spectroscopy*, pp. 113-114. Only the first row of
each table falls within the activity model. No interpolated measurements
or concentrated-stock values enter the fit.

| Source | Salt | mol/L | Density (g/L) | S/m | Solved I (mol/kgw) | Effective interval (mS kg cm-1 mol-1) |
|---|---|---:|---:|---:|---:|---:|
| A.1 | KH2PO4 | 0.05008 | 1001.87 | 0.4588 | 0.050519 | 24.36 to 25.75 |
| A.2 | K2HPO4 | 0.02983 | 1001.55 | 0.6071 | 0.081335 | 82.26 to 98.82 |

For one litre, subtract solute mass (136.086 or 174.176 g/mol times mol/L)
from solution density before converting to kg water. Calculate closed-carbon
pH without phases. Multiply S/m by 10 for mS/cm. Allow ±0.5% on measured EC
(section 2.3.3) and subtract covered non-phosphate current. For the lower
endpoint also subtract the full allowance for the other free phosphate and
all missing ions. Divide both residuals by the dominant free ion's molality.
Run `python -c "from tools.fit_phosphate_conductivity import extension_anchors; print(extension_anchors())"`
with the checkout on the Python path to reproduce the constants.

Interpolate both endpoints linearly in `sqrt(I)/(1 + 1.5*sqrt(I))`.
Only replace the corresponding missing-ion allowance within that ion's
limit. Above the first anchor only HPO4-2 can qualify. The key is absent
when neither ion qualifies. The wide HPO4-2 interval includes uncertainty
about KHPO4- current. A rising upper endpoint does not establish an
increase in single-ion mobility. No extra equilibrium solve is needed.

**Held-out comparison.** Pethybridge et al. (2006), Table II, p. 387,
provides 22 sodium measurements excluded from calibration. Use the same
0.997047 kg water/L approximation as the dilute fit and half-formula units
for disodium phosphate. The 21 dilute results and one interpolated result
all fall below measured EC, by 0.57 to 1.98% at the upper endpoint. At
I = 0.014779 mol/kgw, interpolation gives 0.85702 to 0.88819 mS/cm against
0.89740 measured. The outer range still contains that measurement.
This comparison tests transfer to sodium using the same laboratory's
data. It leaves the packaged formulas' ionic-strength interval untested
by matched independent measurements.

**Independent potassium measurements.** [Muccitelli and DiAngelo (1994)](https://doi.org/10.1021/je00013a037),
Table 3, p. 132, report two K2HPO4 readings in the extension domain at
25 C. Both were withheld from fitting. Divide the reported conductivity
in microSiemens/cm by 1000. Divide full salt molarity by the dilute-fit
approximation of 0.997047 kg water/L, supply two K per phosphate and solve
for pH with closed carbon and no phases.

| Salt (mmol/L) | Solved I (mol/kgw) | Measured EC (mS/cm) | Experimental range (mS/cm) |
|---|---:|---:|---:|
| 5 | 0.014594 | 1.109 | 1.09049 to 1.11112 |
| 10 | 0.028648 | 2.080 | 2.09287 to 2.20800 |

The first reading falls inside the experimental interval. For the second,
the lower endpoint exceeds the reading by 0.62% of measured EC. Both
intervals overlap a ±1% band around the readings. This uses the smaller
end of the authors' 1–2% conductivity uncertainty estimate across the
study, not a sample-specific confidence interval. At 0.2% less salt,
the first upper endpoint falls to 1.10891 mS/cm, just below the reading.
The authors estimate concentration uncertainty at about ±0.2%. Both
nominal readings fall inside the primary range. Neither experiment
validates mixed fertilizer solutions or the separate KH2PO4 anchor.

**Independent disodium phosphate check.** The same Table 3 reports the
following Na2HPO4 measurements. Use the same full-formula basis with Na
in place of K. Both experimental upper endpoints fall below the readings
even after allowing 2% for conductivity measurement uncertainty.

| Salt (mmol/L) | Solved I (mol/kgw) | Measured EC (mS/cm) | Experimental range (mS/cm) | Primary range (mS/cm) |
|---|---:|---:|---:|---:|
| 5 | 0.014375 | 1.090 | 0.83463 to 0.86342 | 0.43532 to 0.99455 |
| 10 | 0.027967 | 1.821 | 1.56869 to 1.70696 | 0.81403 to 1.92037 |

At 5 mmol/L the reading even exceeds the primary range. For comparison,
Pethybridge Table II reports a half-formula concentration of 10.291 mmol/L
(5.1455 mmol/L salt) and molar conductivity of 87.202 S cm²/mol on that
basis. Their product divided by 1000 gives 0.89740 mS/cm, substantially
lower at a slightly higher concentration. The two studies cannot be
treated as interchangeable calibration data.

FlahaX assigns 6.53% and 10.54% of dissolved phosphate respectively to
NaHPO4- at the two Table 3 concentrations. The pair removes free sodium
and phosphate. Its current is unknown and receives the existing allowance
of 80 per charge. Even allocating that full allowance and maximizing the
other missing contributions, the 5 mmol/L reading would require an
effective HPO4-2 conductivity of 134.51, above the model's assumed
limiting value of 114. At 10 mmol/L the corresponding value is 102.85,
inside the primary allowance but above the interpolated interval.
These are conditional residuals, not measured ion conductivities.
The discrepancy is unresolved. Neither range guarantees measurement
coverage, and the sodium readings remain outside calibration.

### Domain checks

The phosphate ceiling applies to the total ionic strength of the solved mixture,
not its analytical phosphate concentration. The exact ceiling is read from
`supplementary.fit.max_ionic_strength`; equality is allowed and the next larger
floating-point value is rejected. The infinite-dilution coefficient at zero
remains available. Phosphate-free mixtures retain the existing chemistry domain,
25 C and closed-carbon requirements. The low-level Table 1 equation evaluator is
an algebraic utility; its values alone do not qualify a mixture prediction.

IUPAC KCl standards are withheld from the phosphate fit. Compare their molal
concentrations and conductivities at 25 C without refitting coefficients or
mistaking measurement uncertainty for model accuracy. An out-of-domain standard
must be rejected by the public prediction API. Unknown contributions remain explicitly partial under issue #161; these
coefficient checks establish neither a universal bound nor physical accuracy
on fertilizer mixtures.


### Correlated assay inputs and measurement follow-up

`calculate_irrigation_ec_band(..., joint_scenarios={name: materials, ...})`
accepts complete named material mappings for all dosed products. Supply jointly
consistent assay realizations from the same lot or source; the API preserves
those combinations instead of independently mixing nutrient extrema. Each
scenario is speciated afresh and retains its own domain and missing-species
failures. Its input uncertainty status is `joint_scenario_only`, with no bound.
The existing all-minimum/all-maximum results remain corner calculations, not
statistical bounds. Scenario extrema do not establish a confidence interval or
prove global extrema for this nonlinear model. No covariance or probability is
inferred from assay bands.

Grower JSON retains the entire EC result, including missing species, warnings,
reason, qualifier, audit and uncertainty components. Reports and batch sheets
carry the limitations and never display a partial subtotal as a total EC target.
For later measured validation, retain product lot/assay covariance, weighing and
water uncertainty, temperature compensation, calibrated meter uncertainty and
matched mixing/equilibration conditions. Keep repeatability, input sensitivity
and model discrepancy separate. That later physical stage does not block
mathematical contract completion.
