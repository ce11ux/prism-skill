# Saved-project workflows

[简体中文](workflows.md)

A JSON job file names the source project, replacement data and selected outputs. Check the job first, then run it. `plan` reads the files, resolves the selections and checks the executable path. It opens no Prism worker and creates no run folder.

```powershell
python scripts/prism_workflow.py plan --spec job.json --operation replace --backend ole --compact
python scripts/prism_workflow.py replace --spec job.json --output output --backend ole --compact
python scripts/prism_workflow.py resume --manifest output/workflow-ID/manifest.json --compact
```

`--compact` prints the status, export count, native calls made in this attempt and reused stages. The manifest holds the full record. Add `--report plan.json` to `plan` to save the resolved plan to a new file.

## Select tables and pages

Inspect a saved project with `prism_project.py inspect`. A selector contains exactly one of `id`, exact `title`, or one-based `index`. Duplicate titles need an ID or index. For native result subpages, the stored `idx` is zero-based; the job's `index` and Prism's `V` number start at one.

Paths in a job file are relative to that file. Save this example as `job.json`, then set its names and selectors to match your own project:

```json
{
  "project": "input.prism",
  "tables": [{"table": {"index": 1}, "input": "replacement.csv", "paired": false}],
  "graphs": [{"index": 1}],
  "results": [{"analysis": {"index": 1}, "page": {"index": 1}}],
  "experimental_unit": "synthetic independent observation",
  "annotations": [{"state": "linked"}]
}
```

Replacement covers raw, single-Y Column tables with the same column labels and order as the template. It retains table identities and rich titles, clears unused old rows and preserves missing values. A paired declaration checks matching rows. Tables with exclusions, populated row labels, derived inputs or other layouts need their own native import setup. Every raw input used by a selected output must be mapped explicitly.

Use `export` to retain a project's saved analysis and choose graphs or result pages. A batch file is an explicit list such as `["export-a.json", "export-b.json"]`:

```powershell
python scripts/prism_workflow.py export --spec export.json --output output --backend ole --compact
python scripts/prism_workflow.py batch --spec batch.json --output output --backend ole --compact
```

`results.json` stores the native inputs, parameters and results. Review the P value together with its comparison and correction family; choose a declared result path for annotations.

## Continue a run

Checkpoints cover preparation, native recalculation, annotations, native export and delivery. Exports are verified in `_work` before they are copied to the result folder. A delivery retry can reuse these files without opening Prism. When export fails after recalculation, resume can reuse the verified recalculated project.

Resume checks the source, data, job file, relevant scripts, Prism executable and execution options. It reuses unchanged checkpoints. After changing inputs or code, start a new `replace` or `export` job. Edited checkpoints are preserved and reported. Resume inherits the original executable, encoding and backend; you can increase `--timeout`.

The runtime record must confirm that the previous worker exited. Inspect its `runtime.json` if exit is unconfirmed. A process lock prevents two attempts from writing to the same job at once. Checkpoint-enabled manifests support resume; older manifests remain historical records. Batch export checks all specs before starting, runs sequentially and stops at the first failure. Resume a failed item using that item's manifest.

## Annotations

Declare the reviewed annotation state: `none`, `linked`, `fixed`, or `unknown`. A linked annotation is recalculated by Prism and checked in the final figure. An unknown state blocks data replacement until it is reviewed.

The fixed JSON adapter is experimental and disabled by default. For a separately validated template, set `experimental_fixed_annotations: true` and name the exact object and native P-value path:

```json
{
  "state": "fixed",
  "file": "graphs/GRAPH-ID/objects/OBJECT-ID.json",
  "text_key": "text",
  "analysis": {"id": "ANALYSIS-ID"},
  "p_pointer": "/content/welchTTestModel/welchTTest/pValue/value",
  "display": "p",
  "comparison": "Control vs Treatment",
  "correction_family": "single prespecified comparison"
}
```

Use object IDs and paths from the actual project. `display: "p"` writes a number; `stars` uses thresholds of 0.0001, 0.001, 0.01 and 0.05. Choose the adjusted P-value path when the comparison requires adjustment. Plain strings and a single rich-text style are supported; mixed formatting needs native review. The native check covers linked annotations changing to `ns`; the fixed adapter and multi-table mapping have separate evidence in [validation](../docs/validation.md).

For four groups, declare the comparisons and correction family first. An interaction analysis needs a design and native setup that test the interaction directly. Current import and result-summary coverage is listed in the [capability table](capabilities.en.md).
