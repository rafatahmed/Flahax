# Run a batch with `flahax mix`

For an agronomist-prepared Sonneveld profile, follow
[Review a Sonneveld batch](sonneveld-walkthrough.md). The five-step interview
below is the standard tank workflow.

## On this page

- [The five-step interview](#the-five-step-interview)
- [Review a Sonneveld batch](#review-a-sonneveld-batch)
- [Resizing, stopping and reopening](#resizing-stopping-and-reopening)

## The five-step interview

`flahax mix` asks for the same five things in order and remembers your answers,
so the next batch is one command:

1. **Specification**: tank A, tank B and reagent container sizes, the injection
   ratio, the temperature, and whether you fill the tanks full (several
   irrigations) or make just enough for one irrigation.
2. **Water analysis**: RO water, a saved analysis, or a new one typed from the
   lab report in its own units (mg/L, meq/L or mmol/L; NO3 and SO4 as printed).
   Enter means *not measured*, `0` a measured zero, and `<0.02` below detection,
   as the lab prints it. The charge balance is shown at once. For a saved or new
   analysis it then asks the share of this water in the irrigation, in % (the
   rest is RO water). Every time it asks the maximum concentrations in the final
   solution, in mg/L, typed like `Na=69 Cl=106`; Enter means none. If a result
   says a nutrient "has no declared maximum", this is where you declare one.
3. **Crop formula**: a packaged formula, a saved one, a packaged one changed
   value by value, or a new one typed in mg/L (nitrogen as NO3-N and NH4-N).
4. **Fertilizers available**: the catalogue, a saved store, or ticking what you
   have. A product you add is either a **chemical** (MKP, calcium nitrate) with
   the label on your bag, or a **compound** (an NPK 20-20-20 + TE) typed from its
   data sheet: the nitrogen forms, P2O5, K2O, the micronutrients and the
   chelating agent. FlahaX retains the label assay for nutrient accounting and
   reports how it differs from the declared chemical identity. Supported
   chemical contributions enter the pH model, and the result records any
   remaining composition or model qualifications. Review these notes when
   interpreting the reagent plan.
5. **pH reagents and target**: choose the catalogue, a saved reagent list, or
   tick the acids and bases you actually have. Saved acid certificates also
   appear in that selection. You can add a custom supported reagent with its
   declared assay, physical form, liquid density and known water content.
   Save the list, then enter the target pH. Only those reagents are considered,
   and only in the required direction. An empty list stays empty; if correction
   is needed, the report explains the missing reagent.

```bash
flahax mix                          # first time: answers the five steps
flahax mix sessions/tomato-ro       # next time: no questions
flahax mix sessions                 # list the saved sessions
```

Your answers are saved in `~/.flahax` (the `.flahax` folder in your home folder), or in the
folder named by `FLAHAX_HOME` when it is set. The sheets go to a new folder,
`flahax-mix-<session>`, in the folder where you run the command. If that folder
already exists, a number is added (`-2`, `-3`). `--output DIR` names another
folder that does not exist yet. The last line says where the files went. The
output choice (grower, agronomist or full report) is saved with the session, so
a replay gives the same output. For another output of the same batch, answer
the five steps again.

Sessions created before reagent availability was recorded need explicit review:

```bash
flahax mix sessions/tomato-ro --review-reagents
```

Select the available acids and bases and save under a new session name. The old
session is preserved; its other answers are retained and recalculated. Existing
acid certificates remain available. Changed referenced inputs or model sources
still require review before accepting a recalculated result.
The reagent-only review does not clear an existing stale-input or changed-model
warning. Review those inputs through a new interview or the documented full
session migration first.

In a terminal window (Windows Terminal, the Windows console, or a Linux or macOS
terminal of at least 80 x 24) `flahax mix` opens full screen. The arrow keys
move, Enter chooses, typing narrows a long list such as the crop formulas, Space
ticks the fertilizers you have (while a filter is typed, Tab ticks instead; tick
at least one), and Esc asks before quitting. The steps go
forward only. In a wide window your answers so far stay on the left. When the
batch is calculated the result opens on **Tanks** (tank A, tank B and the pH reagent
with what to weigh); Tab shows **Nutrients** (the agronomist table and
the pH path) and **Notes** (every review note once). A blocked batch opens on
Notes with the reason. The sheets are written before the result appears, the
same as in the line-by-line mode. `flahax mix --plain` keeps the line-by-line
questions, which are also used automatically when the output is not a terminal
(a script, a pipe or an editor's output panel).

At the end choose who the result is for. **Grower**: the batch sheet with a short
table of what the solution will contain, tank A and tank B (prepared litres and
grams to weigh, with tick boxes), the pH reagent (reagent container) and the
checks after mixing. **Agronomist**: the same tank cards with the full nutrient
table (target, from water, required, achieved, final, difference) in place of the
short one, plus the limits, the pH path and every note. **Full report**: the
agronomist sheet plus the complete report, `report.html`. Every choice writes
`batch-sheet.html` and `summary.json`. Use the calculated tank assignments: calcium and
micronutrients in tank A, phosphates and magnesium sulfate in tank B. If a third tank is
needed, the sheet names the pair and the rule, and capacity never waives an
incompatibility. A blocked
result shows diagnostic quantities without preparation instructions. Missing or
condition-limited solubility evidence remains qualified in the result.

## Review a Sonneveld batch

The [complete profile walkthrough](sonneveld-walkthrough.md) includes a
downloadable input, current screen captures and the review/adoption steps.
Use the [format reference](../reference/file-formats.md#sonneveld-import-profile)
when preparing a custom profile.

Run `flahax mix --sonneveld-batch profile.json --output results` to review a
prepared Sonneveld profile. The wizard shows the dated root-zone sample, guide
values, feed adjustments and calculated finished targets. Enter the grower
name and reason to approve that preview, then choose the verified preparation
after calculation. The saved session keeps the imported inputs, preview approval
and selected calculation identity. Replay it with `flahax mix sessions/NAME`.

The profile is a JSON object with `title`, `sonneveld` (the batch target-design
object with root-zone feedback), `final_volume_litres`, `target_ph`, `water`
(elemental mg/L), `equilibrium`, `salts`, `alternative_products`,
`maximum_concentrations`, `ph_adjustment`, and `volumetric_stocks`.
The chemistry and preparation objects use the fertilizer workflow's formats.
Stock carrier is included in the finished volume. The result screen and printed
sheet show the rounded dry doses, separate stock volumes and pH reagent.

Dry checklist amounts below 0.001 g are displayed as diagnostic quantities.
The actual scale or stock delivery precision must be qualified before preparation.

## Resizing, stopping and reopening

The full-screen view redraws when the window size changes. Esc or Q on the results
asks before leaving; Ctrl+C also leaves the result screen. Sheets already written
remain available. During the interview, stopping before all answers are complete
saves nothing. After answers have been saved, a calculation error does not turn the
saved session into an accepted result.

The terminal attempts to restore its cursor, normal screen and console mode on
exit, including input disconnection and output errors. If a console cannot support
full-screen mode, use `flahax mix --plain`. A closed terminal cannot display cleanup
output; reopen a terminal if the host window itself has disconnected.

Saved-session replay uses the same calculation and result identity as plain mode.
Changed saved inputs/model sources are rejected for review, and changed result
content is rejected before display. Review and explicitly migrate stale sessions
as described in the developer guide; no terminal action grants result acceptance.
