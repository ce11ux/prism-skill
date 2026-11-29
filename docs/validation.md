# Release validation — 0.1.0-beta.2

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
pre-existing process identity is covered offline and by prior local history, not
claimed as newly demonstrated with user windows in this release. The native CLI
backend and all other template combinations were not exhaustively rerun; historical
template version evidence remains in the catalogs.

Multi-table replacement is tested offline with two independently mapped tables; native
replacement was tested with one raw table. Fixed JSON annotation updating is offline
tested only and disabled by default behind experimental_fixed_annotations. Unknown
linkage blocks replacement. Linked annotations still require final visual review.
General Grouped/Survival input and arbitrary four-group comparison summaries remain
unsupported. These limits are reasons for a beta release, not hidden success claims.

The installer supports preview, refuses existing/overlapping targets and hashes copies.
Public CI runs only offline Windows tests. It does not install or activate Prism.

Reproduce offline checks from README. To test the native lifecycle on a generated
synthetic project, run scripts/native_smoke.py with --project, --prism-exe and --output.
It deliberately exercises failure paths; output contains local paths and is private
unless sanitized. Publication packages contain neither those logs nor credentials.
