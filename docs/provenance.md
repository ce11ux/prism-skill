# Provenance

Inherited core and template approach: Achuan-2/prism-plot at
`81dc8f53fb15723a7794184b397d4aec7ddac437`.
Its [README](https://github.com/Achuan-2/prism-plot/blob/81dc8f53fb15723a7794184b397d4aec7ddac437/README.md#L243-L247)
explicitly declares MIT; absence of a standalone LICENSE does not negate that declaration.

Local work added saved-project operations, t-test modifiers, bar-points templates,
review tools, ownership/cleanup and regression tests. This release adds explicit
workflows, native CSV precision checks, safe migration and public documentation.
Template hashes are recorded in assets/*-profiles.json. Login metadata is removed.
Legacy PRISM demonstration files with extra info/layout pages are excluded; catalog
PZFX configurations are retained. Public examples use synthetic values only.

zygi/bio_tool_skills at `4a72accdd9119b0aaa96565e74fab7e861094cf0` informed conceptual
organization only. No prose, code or GraphPad XML schemas were copied.

Official references:

- [Scripting](https://www.graphpad.com/guides/prism/latest/user-guide/overview.htm)
- [Save/Open](https://www.graphpad.com/guides/prism/latest/user-guide/opening_and_saving_prism_files.htm)
- [Import](https://www.graphpad.com/guides/prism/latest/user-guide/importing_data.htm)
- [PZFX](https://www.graphpad.com/guides/prism/latest/user-guide/pzf_vs__pzfx_file_format.htm)

Use Save, not an invented SaveAs; Import uses documented positional arguments.
PZFX exposes input XML and opaque configuration, not readable numerical results.
PRISM JSON/CSV inspection is version-sensitive and cannot decode every binary link.
