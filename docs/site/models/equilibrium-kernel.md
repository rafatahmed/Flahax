# First Internal Equilibrium Kernel

FlahaX now contains a deliberately narrow, dependency-free aqueous-equilibrium kernel: open-CO₂ calcite equilibrium at 25 °C using Davies activity coefficients. It was the first component of the stock-saturation and pH equilibrium model, verified against the checked-in PHREEQC Example 3 fixture.

## Supported system

```text
CO2(g) <-> CO2(aq)
CO2(aq) <-> H+ + HCO3-
HCO3- <-> H+ + CO3^2-
H2O <-> H+ + OH-
CaCO3(s) <-> Ca^2+ + CO3^2-
```

The kernel assumes:

- 25 °C only;
- a specified open CO₂ partial pressure;
- calcite at equilibrium;
- the Davies activity-coefficient equation; and
- no ion pairing, other solids, redox chemistry, or transport.

This is an explicit scope boundary. It must not be used to claim arbitrary fertilizer-solution compatibility or generic pH control.

## Equations

For every aqueous reaction:

```text
K_r = product_i(a_i ^ nu_i)
a_i = gamma_i * m_i
```

The Davies coefficient at 25 °C is:

```text
log10(gamma_i) = -0.509 * z_i^2 * (sqrt(I) / (1 + sqrt(I)) - 0.3I)
I = 1/2 * sum_i(m_i * z_i^2)
```

The solver iterates ionic strength and solves electroneutrality:

```text
2[Ca^2+] + [H+] - [HCO3-] - 2[CO3^2-] - [OH-] = 0
```

Calcite saturation is:

```text
SI_calcite = log10(a_Ca2+ * a_CO3^2-) - log10(K_calcite)
```

## Reference result

For PHREEQC Example 3, part A—25 °C, log PCO₂ = -2, calcite equilibrium—the checked-in reference has pH 7.306, ionic strength `4.954e-3 mol/kgw`, and calcite/CO₂ saturation indices 0.00/-2.00. FlahaX compares its internal kernel to the checked-in fixture within `1e-4` absolute tolerance. The official PHREEQC input and output are published in the [PHREEQC example repository](https://github.com/phreeqc-dev/phreeqc3/blob/master/examples/ex3), and the solver's activity/speciation framework is documented by the [USGS](https://doi.org/10.3133/tm6A43).

## API

```python
from flahax import solve_calcite_co2_equilibrium

result = solve_calcite_co2_equilibrium(log_pco2=-2.0)
print(result.ph, result.si_calcite)
```

## Calcium–sulfate increment

The next dependency-free kernel adds pure-water gypsum equilibrium at 25 °C. It retains the neutral calcium–sulfate pair because it changes the relationship between free ions (which determine saturation) and analytical totals (which a fertilizer label reports):

```text
Gypsum(s) <-> Ca2+ + SO4^2- + 2 H2O        log K = -4.58
Ca2+ + SO4^2- <-> CaSO4(aq)                log beta = 2.14
SI_phase = log10(a_Ca2+ * a_SO4^2-) - log10(K_phase)
```

[Constants and databases](#constants-and-databases) states where these values stand against `phreeqc.dat`. The solver uses Davies coefficients for the two free divalent ions, so `CaSO4(aq)` contributes to total dissolved calcium and sulfate but not ionic strength. PHREEQC Example 2 is the golden fixture, with gypsum at `SI = 0` and anhydrite at `SI = -0.22` at 25 °C.

This does **not** calculate solubility for arbitrary fertilizer stocks. It excludes HSO4-, magnesium, phosphate, nitrate, potassium, counter-ions, background alkalinity, other calcium sulfate complexes, and all non-gypsum solids. It is a traceable family increment; actual stock approval remains governed by the conservative planner until a full mixture fixture and species/phase coverage exist.

## API

```python
from flahax import solve_gypsum_equilibrium

result = solve_gypsum_equilibrium()
print(result.total_calcium_molal, result.si_gypsum)
```

## Constants and databases

`solve_calcite_co2_equilibrium` and `solve_gypsum_equilibrium` are reference solvers with their
own constants. The recipe and batch calculations do not call them. No single database revision
gives the whole set; compared on 2026-12-03:

| Constant at 25 °C (`log K`) | These solvers | PHREEQC 3.8.6 `phreeqc.dat` | [Upstream `phreeqc.dat` at `5c2475ca`](https://github.com/phreeqc-dev/phreeqc3/blob/5c2475cadd37ec1e1b7124a86bc33366597b9b6e/database/phreeqc.dat) |
| --- | --- | --- | --- |
| Calcite | -8.45 | -8.48 | -8.45 |
| CaSO4(aq) association | 2.14 | 2.25 | 2.14 |
| Gypsum | -4.58 | -4.58 | -4.55 |
| Anhydrite | -4.36 | -4.36 | -4.25 |

The values are the databases' `log_k` entries; where an entry also has an analytical expression,
PHREEQC evaluates that. The library's main fertilizer chemistry uses calcite -8.48 and CaSO4(aq)
2.25, so the package holds two values for each. `struvite_mixture` takes 2.14 from these solvers.

Run with PHREEQC 3.8.6 and its `phreeqc.dat`, the same two problems give:

| Result | These solvers and their fixtures | PHREEQC 3.8.6 |
| --- | --- | --- |
| Example 3A pH | 7.306 | 7.295 |
| Gypsum in pure water, total Ca (mmol/kgw) | 14.45 | 15.05 |
| Anhydrite saturation index there | -0.22 | -0.30 |

## Orthophosphate acid/base foundation

`orthophosphate_speciation(total_phosphate_molal, ph, ionic_strength)` is a fixed-input 25 °C species distribution for the four uncomplexed orthophosphate forms. Its reaction constants come directly from the official [PHREEQC `phreeqc.dat`](https://github.com/phreeqc-dev/phreeqc3/blob/master/database/phreeqc.dat). It preserves the phosphate mass balance while applying Davies activities.

It intentionally does not claim PHREEQC mixture equivalence yet. Calcium/magnesium complexation, solid phases, counter-ions, charge balance, and pH prediction are all excluded. The next kernel must add them together against a checked-in PHREEQC mixture fixture before it can make a production planning decision.
