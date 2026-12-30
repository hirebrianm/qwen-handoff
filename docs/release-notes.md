# Qwen Handoff v0.1.1

Qwen Handoff lets Codex delegate implementation and project checks to
Qwen Code, then review the changes independently. This release helps
you choose where to spend inference time and see what happened across
a complete assignment.

## What's new

- **Adaptive reasoning.** You approve a model and effort levels. Codex
  selects the lowest suitable level based on complexity, uncertainty and
  available evidence. A concurrency fix might warrant `high`, followed by
  `low` for a verified documentation correction. Codex can reassess separate
  corrections and recoveries as the work changes. This may save local
  inference time. Updates and reports show the request, which a client or
  provider can ignore. [Setup for private development](configuration.md#optional-reasoning-effort)
  requires a project profile and compatible Qwen Code settings.
- **Continuity and review.** Corrections carry forward verified findings
  and acceptance criteria. The structured completion rule survives context
  compaction. Codex checks the diff and QA evidence before accepting work.
- **Clearer reporting.** See each assignment's outcome, correction time
  and weighted session totals. Where available, reports include reasoning
  share, throughput, request coverage, context peaks and compactions.
- **Long-running work.** Workspace scans stream large files. By default,
  Handoff checks silent workers at 10 and 20 minutes and again before
  stopping at 30 minutes (previously 20). Verified completions can reset
  inactivity. The independent four-hour default batch deadline still applies.

## Get started or upgrade

[Install with Codex](../README.md#install-with-codex) or follow the
[manual guide](installation.md). You can [check readiness](../README.md#check-readiness)
without a project or profile. Before sharing code, review the model,
permissions and hooks. Try the [disposable two-file exercise](tutorial.md)
with a configured, tool-capable client.

Upgrading from v0.1.0? Stop workers and preserve your backup. Use the
[new installer for upgrade and rollback](installation.md#upgrading-from-v010).
Existing version 2 profiles still work. Check that [Qwen Code](qwen-code.md)
supports `--append-system-prompt` and structured output. Missing or
invalid tool submissions still leave the assignment incomplete.

## Evidence and limits

Handoff automatically reads [existing Qwen Code 0.32.0 measurements](cli.md#native-measurements)
for the launched worker. After cleanup it can transiently decode protected
session checkpoints for compaction metadata. It discards conversation content.
Other clients or gaps in usage can leave partial results. Reported reasoning
counts can include native estimates. A stop leaves partial edits for review.

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).
