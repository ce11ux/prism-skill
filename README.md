# prism-skill

[中文](README_zh.md) · Unofficial GraphPad Prism automation skill for Windows.

Reuse native templates, inspect/edit saved projects, recalculate statistics in Prism,
and export editable projects with native figures. Python prepares and verifies data;
Prism performs statistics and rendering. No Prism software/license or research data
is bundled. No cloud service or paid API is required at runtime.

## Install

Requires Windows, Python 3.10+ and separately licensed GraphPad Prism. Native release
checks use Prism 10.6.0.890/OLE; other versions need validation. Optional dependencies:
`pip install openpyxl` for XLSX, `pip install pymupdf pillow` for PDF/PNG review.

```powershell
git clone https://github.com/lLINLINLINl/prism-skill.git
python prism-skill/scripts/install_skill.py --dry-run
python prism-skill/scripts/install_skill.py
```

Installs to `~/.codex/skills/prism-skill`; refuses existing targets. See
[migration/rollback](references/migration.md). Restart the assistant or start a new
chat to refresh discovery, then invoke `$prism-skill`. The skill is primarily Chinese.

## Use

Set `PRISM_EXE` or pass `--prism-exe`. `doctor` checks paths, not native capability.

```powershell
python scripts/prism_plot.py doctor
python scripts/prism_plot.py profiles
python scripts/prism_plot.py plot --input examples/two-groups.csv --analysis welch-t --style bar-points --backend ole --output output --title "Synthetic demonstration" --compact
python scripts/prism_project.py inspect --project your-project.prism --compact
```

Examples are fixed synthetic observations, not research evidence. Select statistical
design from the experiment, not desired significance. Review final native PNG/PDF.

See the [capability matrix](references/capabilities.md) and [workflow specs](references/workflows.md).
Finite templates cover t-tests, Mann–Whitney, Wilcoxon, three-group ANOVA/Tukey and
Column/XY graphs. Method modification is limited to three t-tests. New workflows add
explicit raw Column mappings, result/subpage selectors, exact native CSV verification,
declared fixed annotation updates and serial exports. General Grouped/Survival import
and universal detection of opaque annotation links are not implemented.

Sources are preserved; each run uses a separate folder. The runtime closes only its
own identified worker and stops if cleanup fails. Successful export remains
`exported_preview_pending`. Saved files do not include unsaved UI edits.

## Verify and contribute

```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
```

[Validation](docs/validation.md) distinguishes offline/native checks and limitations.
CI runs Windows offline tests, not licensed Prism. Report GitHub issues with versions,
sanitized inputs/specs and error/cleanup status. Review manifests for private paths.

MIT: [LICENSE](LICENSE), [NOTICE](NOTICE), [provenance](docs/provenance.md).
Derived from [Achuan-2/prism-plot](https://github.com/Achuan-2/prism-plot), whose README
declares MIT. zygi's skill informed conceptual review only; no code, prose or schemas
were copied. GraphPad/Prism trademarks belong to their owners; this project is unaffiliated.
