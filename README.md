# prism-skill

English · [简体中文](README_zh.md)

[![Offline tests](https://github.com/ce11ux/prism-skill/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ce11ux/prism-skill/actions/workflows/tests.yml?query=branch%3Amain)

Reuse a Prism figure you like, add new data, and save a new figure you can keep editing. Describe the task in a Codex chat. Your assistant prepares the data and checks the files; GraphPad Prism runs the selected analysis and draws the graph.

| Original data | Replacement data |
|---|---|
| <img src="docs/images/native-example.png" width="260" alt="Native graph of the original synthetic observations"> | <img src="docs/images/native-replaced.png" width="260" alt="Same layout with replacement synthetic observations and recalculated ns annotation"> |

Fixed synthetic observations, exported directly from Prism. The layout is reused; the analysis and linked annotation update with the replacement data.

## Requirements

- Windows.
- Python 3.10 or newer, available as `python` in PowerShell.
- A working, licensed installation of GraphPad Prism. Native validation uses Prism 10.6.0.890.
- Codex with access to local files and local skills. The installation and chat steps below use Codex.

The scripts run locally; Prism is installed separately. Downloading the project with Git also requires Git to be installed.

## Install

Download and extract the [ZIP archive](https://github.com/ce11ux/prism-skill/archive/refs/heads/main.zip). Open PowerShell in the extracted folder containing `SKILL.md` and `scripts`, then run:

```powershell
python scripts/install_skill.py --dry-run
python scripts/install_skill.py
```

The first command previews the destination and file count; the second installs the skill. The default destination is `~/.codex/skills/prism-skill`, under your Windows user folder. For an existing installation, follow the [update and rollback guide](references/migration.en.md).

<details>
<summary>Download with Git</summary>

If Git is installed, you can run these commands in PowerShell, then use the two installation commands above:

```powershell
git clone https://github.com/ce11ux/prism-skill.git
cd prism-skill
```

</details>

<details>
<summary>Dependencies for Excel and PDF/PNG review</summary>

CSV, TSV and JSON input use Python's standard library. To read Excel files or review PDF/PNG exports, also install:

```powershell
python -m pip install openpyxl pymupdf pillow
```

</details>

## Make your first graph

After installation, start a new chat in Codex and enter:

> Use $prism-skill to plot and analyze the included two-group synthetic example. Export an editable project, PDF and PNG.

This uses data included with the skill, so you do not need your own files. The assistant will give you the output location. Open the PNG or PDF to check the graph and annotations.

## Everyday tasks

Add your data table or Prism project to the chat and invoke `$prism-skill` with your request. You can write in English or Chinese.

| Task | Example request |
|---|---|
| Plot a table | Make a graph from this measurement table. Confirm the experimental design, test and error bars with me first. |
| Reuse a figure | Replace the data in this Prism project with my new table. Keep the layout and colors, recalculate the existing analysis, and export a new project, PDF and PNG. |
| Adjust a saved graph | Change the Y-axis interval to 10. Keep the measurements and statistical analysis as they are. |
| Export several projects | Export the graphs and result pages I select from these projects, in the order I specify. |
| Continue an interrupted run from this workflow | Use this run record to continue the previous task. |

Explain what each group and each data point represents, and which groups you want to compare. Identify measurements from the same subject or experiment, including paired before-and-after observations. Agree on the test and error bars before running an analysis.

## Files you get

Depending on the task, outputs include:

| File | Purpose |
|---|---|
| Editable `.prism` project | Continue editing a new or replaced figure in Prism |
| PNG and PDF | Use the graph in a document or figure layout |
| Selected result tables and `results.json` | Check native results and analysis settings |

Each new run has its own output folder, and source projects are preserved. The runtime closes its own Prism worker and keeps your existing windows open.

## Advanced use

<details>
<summary>Run an example in PowerShell</summary>

From the downloaded or cloned repository folder, set the path to your Prism executable. Replace the path below with your own:

```powershell
$env:PRISM_EXE = "C:/Program Files/GraphPad/Prism 10/prism.exe"
python scripts/prism_plot.py doctor
python scripts/prism_plot.py profiles
python scripts/prism_plot.py plot --input examples/two-groups.csv --analysis welch-t --style bar-points --backend ole --output output --title "Synthetic example" --y-title "Response (a.u.)" --compact
```

`doctor` locates the executable; `profiles` lists available analysis and graph configurations. The last command plots the example and saves the results in a new folder under `output`.

</details>

<details>
<summary>Configure repeated tasks and continue a run</summary>

A job configuration (`job.json`) specifies the source project, new data and graphs to export. Your assistant can prepare it. The [workflow guide](references/workflows.en.md) includes a complete example.

Check the job before opening Prism, then run it:

```powershell
python scripts/prism_workflow.py plan --spec job.json --backend ole --compact
python scripts/prism_workflow.py replace --spec job.json --backend ole --output output --compact
```

The check resolves input tables, columns, graph selections and result pages. The run verifies the data stored in the native project and saves the inputs, outputs and completed steps in a run record (`manifest.json`).

If the run stops, use the manifest path printed by that run:

```powershell
python scripts/prism_workflow.py resume --manifest output/workflow-ID/manifest.json --compact
```

`_work/` holds files from completed steps and staged exports for recovery. Resume checks the original inputs, job configuration, relevant scripts, saved files and Prism runtime. With those unchanged, completed steps are reused. A file-copy retry can finish from staged exports without opening Prism again. Changed inputs or code start a new `replace` or `export` run.

The run record marks exports as `exported_preview_pending`: files have been generated and visual review is still pending.

</details>

## Available workflows

The [capability table](references/capabilities.en.md) lists inputs and operations: Column and single-Y XY data, saved-project edits, template reuse, selected result pages and serial export. Statistical templates include t-tests, Mann–Whitney, Wilcoxon and three-group ANOVA with Tukey comparisons.

Use an existing project for its established formatting and analysis. Font, line-width and annotation adjustments follow the verified template or the Prism interface. Mapping and annotation settings are in the workflow guide.

## Common questions

**What if the installer says the destination already exists?** It preserves the existing folder. Follow the [update and rollback guide](references/migration.en.md) to back up and update it.

**What if the skill is missing from my chat?** Check that `SKILL.md` exists under the current Windows user's `.codex/skills/prism-skill` folder. Start a new Codex chat and invoke `$prism-skill`.

**What if Prism cannot be found?** Give the assistant the full path to your local `prism.exe`. For manual commands, set `PRISM_EXE` as shown in the advanced example.

**What if my table's column labels differ from the template?** Check which groups correspond, then align the import table's column labels and order with the template. The replacement workflow checks both.

**What if Chinese paths appear incorrectly in Prism?** Ask the assistant to try GB18030 script encoding, or add `--script-encoding gb18030` to a manual command. The default is UTF-8 without a BOM; the native validation setup used a Chinese-localized Prism installation with GB18030 scripts.

**How do I report a problem?** In an [issue](https://github.com/ce11ux/prism-skill/issues), include versions, the command and the error message. Remove private paths and experiment data before sharing reports.

## Verify and contribute

```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
python scripts/check_docs.py
```

CI runs the Windows tests that work without Prism, including example-command parsing and local documentation links. [Validation notes](docs/validation.md) record tests performed with a licensed Prism installation and explain historical test statuses. Contributions are welcome with a small example and a check of the behavior being changed.

MIT: [LICENSE](LICENSE), [NOTICE](NOTICE), [provenance](docs/provenance.md). This unofficial project derives from [Achuan-2/prism-plot](https://github.com/Achuan-2/prism-plot). GraphPad and Prism trademarks belong to their owners; the project is independently maintained.
