# Validation

## Reading GitHub test results / 查看 GitHub 测试结果

Each run keeps the result for its original commit. A failed historical run stays
red after a later fix passes. Use the README badge, which follows `main`, or the
run for the commit or release you are checking. CI covers offline tests; tests
performed with a licensed Prism installation are recorded separately below.

每次运行保留对应提交的结果，后续修复通过后，历史失败记录仍会显示红叉。
检查当前状态时，查看 README 中跟随 `main` 的徽章，或对应提交、发布版本的运行记录。
持续集成覆盖离线测试；使用已授权 Prism 完成的测试另列于下方。

## Workflow validation — 2026-12-06

Validated on Windows with Python 3.13 and GraphPad Prism 10.6.0.890/OLE. Native
commands used GB18030 scripts and fixed synthetic observations.

| Check | Result |
|---|---|
| Offline suite | 72 tests passed, including checkpoint recovery and documentation checks |
| Documentation | Eight bilingual entry/guide files; 32 local links and 29 example commands checked |
| Preflight | Resolved the source, raw Column mapping and result subpage before a native launch; created no run folder |
| Native replacement | Exact input retained; linked annotation updated from four stars to ns as P changed from 0.0000279355984307856 to 0.6668137396493008 |
| Delivery recovery | Simulated a locked destination after real native exports; resume delivered the staged files with zero native calls |
| Completed resume | Reused all five checkpoints with zero native calls |
| Native error recovery | Deliberate native Save failure cleaned up its worker; resume reused recalculation and made one export call |
| Source preservation | Original synthetic project and CSV hashes unchanged |
| Visual review | Native before/after PNG and replacement PDF inspected; the two recovered PDFs had identical text and rendered pixels |
| Worker lifecycle | Every native attempt, including the deliberate error, ended with clean, confirmed exit; no Computer Use was needed |

Input, spec, script or runtime changes require a new run. Edited checkpoints are
preserved and reported; an unconfirmed worker exit blocks resume. The Windows CI
matrix covers Python 3.10 and 3.13. Both jobs passed all 72 tests and the
documentation checks for commit `2e9b8bf`; see the
[CI run](https://github.com/ce11ux/prism-skill/actions/runs/47667552526).
The local suite above ran on 3.13. Both versions also passed for the last
published beta.2 release.

The public README images are native exports of `examples/two-groups.csv` and the
fixed `examples/replacement.csv`. Private runtime records remain outside the
repository. Capability scope is listed in [English](../references/capabilities.en.md)
and [Chinese](../references/capabilities.md).

## Release validation — 0.1.0-beta.2

Beta.2 fixes an inherited Python 3.10 review failure found by public CI in beta.1:
hashlib.file_digest requires Python 3.11. Streaming SHA-256 now preserves the
declared Python 3.10 support. Native behavior/templates are unchanged.

Verified 2026-11-29 on Windows, Python 3.13, GraphPad Prism 10.6.0.890, OLE backend.
Native scripts used GB18030 without BOM. All release inputs were synthetic.

| Check | Result |
|---|---|
| Offline regression | 58 tests passed (48 inherited baseline + 10 new behavior tests) |
| Skill metadata | skill-creator quick_validate passed with Python UTF-8 mode |
| Welch bar-points | Native project/PNG/PDF/statistics produced; exact raw CSV verified |
| Explicit replacement | Six rows replaced with four; old rows cleared; source unchanged; native P changed from 0.0000279355984307856 to 0.6668137396493008; linked label changed to ns |
| Cosmetic edit | Title/axis interval; 11 data/parameter/cache/binding invariants unchanged |
| Method modifier | Welch to paired t on synthetic paired rows; native result VALID and input preserved |
| ANOVA/Tukey | Three groups; native test and comparison exports, exact input verification |
| XY | Two curves; native PNG/PDF/project and strict PZFX verification |
| Serial export | Two explicit specs completed with separate outputs and clean process exit |
| Ambiguous/missing result selection | Rejected before any native launch (including localized-title mismatch) |
| Lifecycle | Success, save error, missing-marker timeout and KeyboardInterrupt all restored baseline; source unchanged; cleanup clean |
| Visual inspection | Replacement, ANOVA and XY PNG inspected; inherited layout may need task-specific axis/spacing changes |
| Privacy review | Public text and decoded PZFX configuration scanned; login metadata removed; no research projects or private run manifests included |

The native lifecycle baseline had no pre-existing Prism processes. Preservation of
pre-existing process identity is covered by offline checks and prior local history.
Native release checks used OLE; evidence for other template combinations remains
in the catalogs.

Multi-table replacement is tested offline with two independently mapped tables; native
replacement was tested with one raw table. Fixed JSON annotation updating is offline
tested only and disabled by default behind experimental_fixed_annotations. Unknown
linkage blocks replacement. Linked annotations still require final visual review.
General Grouped/Survival input and arbitrary four-group comparison summaries are
listed separately in the capability table.

The installer supports preview, refuses existing/overlapping targets and hashes copies.
Public CI runs only offline Windows tests. It does not install or activate Prism.

Reproduce offline checks from README. To test the native lifecycle on a generated
synthetic project, run scripts/native_smoke.py with --project, --prism-exe and --output.
It deliberately exercises failure paths; output contains local paths and is private
unless sanitized. Publication packages contain neither those logs nor credentials.
