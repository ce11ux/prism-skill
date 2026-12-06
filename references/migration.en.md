# Install, update and roll back

[简体中文](migration.md)

The installer previews changes with `--dry-run` and copies public skill files to
`~/.codex/skills/prism-skill` by default. It checks copied file hashes and saves an
installation receipt outside the skill-discovery folder. Choose an unused target;
an existing target or a source/target overlap is rejected.

To update an existing installation, locate its resolved path and check for local
edits. Back it up outside the skills folder, install the new version in its place,
then verify the installation. Start a new assistant chat to refresh discovery.
Keep the backup and receipt so the previous version can be restored.

When migrating from `prism-plot`, also check scripts that use its old absolute
path. The Python module names remain `prism_plot`, `prism_project` and so on. If
older scripts still need that path, keep a scripts-only forwarding directory or
link to the new scripts folder. Give the new skill one discoverable `SKILL.md`.

For rollback, finish the current task and confirm its workers have exited. Move
the new installation to a backup location and restore the previous folder. Check
the target of any compatibility link before moving the link itself. Verify files
against the installation receipt and refresh skill discovery.

To uninstall, confirm the folder against its receipt and move it out of skill
discovery. Prism, Python, user projects and exported figures stay in place.
