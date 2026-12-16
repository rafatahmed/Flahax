# Mix safely and check the result

FlahaX plans a batch; it does not dose anything, and its results are calculations to check. After you mix, measure.

## What to measure after mixing

1. **Measure pH and EC** of the final solution at the dripper or tank outlet,
   after it has mixed for a few minutes. Write both on the sheet.
2. **pH.** If it is off the target, adjust in small steps and measure again.
   Never add more pH reagent (acid or base) than the sheet plans in one go.
3. **EC.** Compare the measurement with the estimated EC and its stated range.
   If they differ substantially, check weighing, the product grade, water analysis
   and measurement conditions. Use individual nutrient analysis to verify the
   delivered nutrient concentrations.
4. **Concentrates.** Check each concentrate tank for undissolved product or
   cloudiness. Tank A must not be cloudy.
5. **Keep records.** Keep the sheet with its measured values. When the water
   source, the season or the product grade changes, run FlahaX again with a new
   analysis.

## When to call an agronomist

- The sheet is **blocked** and the reason is not one you can fix yourself.
- The sheet **requires review** and you cannot judge a reason, especially a
  precipitation note or the chemistry assumption.
- Your water analysis has a large charge-imbalance warning that you cannot
  explain, or your water breaks a limit even at a small share (the water share
  asked in step 2 of `flahax mix`).
- Targets are missed with the reason "conflicts with other targets" (the code
  `conflicting_targets` appears only in the agronomist report and `summary.json`): the search
  has not found a satisfactory fit. Review available products and constraints; this
  diagnosis does not prove that the formula is impossible.
- The measured pH or EC after mixing differs a lot from the sheet and you
  cannot find a weighing or product error.
- Plants show deficiency or toxicity symptoms, or the drainage EC or pH drifts
  from one irrigation to the next.
