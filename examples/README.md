# Synthetic examples

All CSV values were fixed for software verification. They are not observed research
data, and no outcome-guided sampling or significance search is performed.

- two-groups.csv: independent two-group Welch demonstration, including a 15-digit token.
- replacement.csv: fewer rows, tests stale-row removal and recalculation.
- three-groups.csv: ordinary one-way ANOVA with Tukey template.
- xy.csv: two curves, single Y per X.

Use the README command for two groups. For the other inputs select --analysis
anova-tukey or --graph xy-line. Axis limits and annotation spacing are inherited from
the template; inspect and adjust them for the final figure size.

To replace data, inspect the generated project and create a spec following
references/workflows.md. Use actual saved IDs or indices rather than guessed titles;
Prism localizes result-page titles. Relative paths are resolved from the spec folder.
