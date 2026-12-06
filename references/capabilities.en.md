# Capabilities

[简体中文](capabilities.md) · [Validation](../docs/validation.md)

| Entry point | Available operations | Scope |
|---|---|---|
| `prism_plot` | CSV/TSV/JSON/XLSX to Column or single-Y XY graphs, editable project and native exports | Uses the listed templates and table layouts |
| Statistical templates | Welch with SEM/SD, ordinary/paired t, Mann–Whitney, Wilcoxon, three-group ANOVA/Tukey | `profiles` lists actual combinations; bar-points covers the three t-tests with SEM |
| `prism_analysis` | Change a two-column analysis to Welch, ordinary or paired t; native recalculation and summary | Other method changes use a configured native project |
| `prism_project` | Inspect, export, edit titles/colors/numeric axis limits and intervals; verify saved data/settings/results | Saved project state; fonts, line widths and graph types follow the template or native UI |
| `prism_workflow plan` | Check files, table labels/bindings, selected pages, executable and output location | Read-only, no native launch; pairs with `replace` or `export` |
| `prism_workflow replace` | Explicit raw single-Y Column mappings; retain IDs, rich titles and missing values; clear old rows | Exclusions, populated row titles, derived tables and Grouped import need a native import workflow |
| `export` and `batch` | Select exact graph/result pages, serial export with preflight | Batch stops at the first failed item |
| `resume` | Reuse verified preparation/recalculation/exports; retry staged file delivery | Checkpoint-enabled manifests; same inputs, scripts and runtime; confirmed worker exit |
| Fixed JSON annotations | Explicit object/P-value binding, retained comparison and correction family | Experimental, off by default; offline-tested adapter, native validation required per template |
| Precision | Exact Decimal comparison against native Column CSV; separate PZFX serialization report | XY uses strict PZFX verification |
| Platform | Native execution on Windows | Requires a separately licensed Prism installation |

Choose SD, SEM or confidence intervals for the purpose of the figure. The older plotting CLI keeps its SEM default for compatibility. Template availability, method modification, result summaries and native validation are recorded separately so you can choose the appropriate workflow.
