# Changelog

## Unreleased

Add saved-project preflight (`plan`), verified checkpoints and `resume`. Native exports
are staged before delivery, so file-copy retries reuse the finished graphs. Compact
receipts include native-call counts and reused steps. Input, script and runtime
fingerprints are checked before reuse; each job has a process lock.

Rewrite the English and Chinese READMEs for first-time users, with native synthetic
before/after examples, complete working-directory steps and bilingual workflow and
capability guides. Add documentation command/link checks to Windows CI and shorten
the skill entry point while keeping the existing plotting/statistics commands.

## 0.1.0-beta.2

Fix Python 3.10 PDF/PNG review by replacing Python 3.11-only file_digest with
bounded streaming SHA-256. The first public CI run found this inherited issue;
the 3.13 job passed. Native Prism behavior and template assets are unchanged.

## 0.1.0-beta.1

First public prism-skill release, renamed from local prism-plot. Preserves finite
native templates and CLI module names. Adds explicit Column multi-table mapping,
native CSV precision checks, result/subpage selection, fixed annotation updating,
serial export, source/license attribution, safe installation and Windows offline CI.
