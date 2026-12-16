# What you need before you start

Have these ready before you run `flahax mix`. With RO or desalinated water alone you need no lab report.

| You need | Where it comes from |
|---|---|
| A water analysis with its **measured pH** and **bicarbonate** (or alkalinity) | Your water laboratory. For RO or desalinated water alone, nothing: choose *RO water (no ions)* in `flahax mix` (`--water ro` in `flahax batch`). |
| A crop formula | One of the packaged formulas, or your own targets in mg/L. By default a result within 10 % of a positive target, either side, counts as meeting it; the five-step interview of `flahax mix` cannot change this range, `flahax batch --range-percent` can (see [scope and limits](../explanation/scope-and-limits.md)). |
| Your acid's strength and density, if the feed needs acid | The acid supplier's certificate of analysis |
| Any maximum concentrations you must respect (for example Na and Cl) | Your crop guidelines or advisor. Declare these explicitly: in step 2 of `flahax mix`, in mg/L in the final solution, typed like `Na=69 Cl=106` (`--limit Na=69` in `flahax batch`). Separately, the five-step interview of `flahax mix` and `flahax batch` assume two small amounts without a declared maximum: ammonium up to 10 % of the nitrogen target (at most 1.5 mmol/L) and sodium up to 5 mg/L. The sheet shows each as "Assumed" and neither changes the recipe. A Sonneveld batch (`flahax mix --sonneveld-batch`) assumes neither. `flahax batch` declines them with `--ammonium-allowance 0` and `--trace-sodium 0`; see [scope and limits](../explanation/scope-and-limits.md). |
| FlahaX installed | `python -m pip install flahax`, or `python -m pip install --upgrade flahax` if you have an older version (see [install](../start/install.md)) |

The lab report is entered as printed, in its own units; see [Run a batch](run-a-batch.md). For the file format used by `flahax batch`, see [A batch from files](../agronomist/batch-command.md).
