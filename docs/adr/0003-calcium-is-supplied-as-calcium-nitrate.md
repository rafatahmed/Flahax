# The packaged catalogue supplies calcium only as nitrate salts

Date: 2026-11-28

The packaged catalogue (Flaha Agri Tech Analysis Ver 0.0) held one calcium product, Calcium Nitrate (ag grade); this decision adds Calmag, a calcium magnesium nitrate (CaO 16.7 %, MgO 6.0 %, total N 13.5 %). Both are nitrate salts. FlahaX formulates recipes from agronomic targets: it does not decide what may be mixed, so this is a scope decision about what the shipped recipes need. Recipes target calcium and nitrate together, and nitrate salts supply both from one product. None of the 13 shipped crop formulas targets chloride, so a chloride-bearing calcium product would have no role in them.

## Considered options

- **Ship calcium chloride beside the nitrate salts:** rejected for the packaged catalogue. It was shipped in 0.5.0 (#39) behind a consent gate and removed again in the 2026-10-29 catalogue; no recipe asks for chloride.
- **Calcium nitrate only:** the state through 0.7.1. Formulas that ask for more calcium than their nitrate target allows miss one of the two targets.
- **Add Calmag as a second nitrate-based source:** chosen. It adds calcium together with magnesium, so it helps recipes that need both and also carry nitrate.

## Consequences

- A formula that asks for more calcium than its nitrate target allows still misses one of the two targets, and FlahaX reports the miss. In the 0.7.1 benchmark (13 formulas, two waters, calcium nitrate only) the largest calcium shortfalls are Strawberry Drip Irrigation (200 mg/L target, 126 achieved with RO water) and Tomato Stage 3 (400 mg/L target, 278 achieved), and calcium has the largest RMS deviation of the macro nutrients (13.2 %).
- Calmag is also a nitrate source, so it does not remove the calcium and nitrate coupling by itself; its CaO to N ratio is lower than calcium nitrate's. Re-running with Calmag in the catalogue (2026-11-28) leaves Strawberry Drip Irrigation at 126.1 mg/L Ca and Tomato Stage 3 at 278.2 mg/L unchanged, because the solver still needs nitrate-free calcium to reach those targets; Pepper moves only from 194.0 to 193.6 mg/L. Calmag is added for recipes that need calcium and magnesium together, not to close the shortfalls.
- Adding a product changes the packaged catalogue (29 to 30 products), so the benchmark numbers above describe the catalogue before Calmag.
- Whether a user can supply their own second calcium product to the engine has not been checked since calcium chloride left the catalogue; check before documenting it.
