# Changelog

## Unreleased

- Label standalone investigations `RESEARCH` after preparation. Retain up to
  32 KiB of long, sanitized findings privately for independent review.
- Prepare regression cases with neighboring controls. Preserve verified
  behavior and rationale in focused corrections. Count each full QA run,
  including failed attempts before a successful rerun.
- Explain ambiguous Make QA observations in private attempt records and
  reports. Keep observed outcomes and worker claims separate.
- Offer to prepare a guided upgrade in chat when a manual check finds a
  newer stable release. Show the installer preview and wait for approval
  before installing. Weekly notices and terminal output stay unchanged.

## v0.1.2

- Separate the supervisor role from Codex-specific setup. Codex remains the
  only operationally verified supervisor. Qwen Code remains required.
- Flag conflicting worker and direct Make QA counts per attempt. Keep
  incomplete observations separate. Show combined correction and recovery
  expenditure alongside the separate costs when both occur.
- Narrow factual corrections to verified claims and controls. Preserve work
  and avoid repeated dispatch during a confirmed provider outage.
- Notify users once per newer stable release during authorized development
  setup. Check GitHub at most weekly by default. Allow manual checks and
  a user-only `check_for_updates` opt-out. Installer layout 11 adds the
  isolated helper and preserves rollback to layouts 1–10. No automatic upgrades.
- Guide new users from model selection and stable installation through a
  disposable assignment, project preparation and owner-controlled delivery.
- Add optional diagnostics for the largest measured generations, their
  share of output and expenditure by requested effort and launch type.
  Exclude replayed launches even when native measurements are unavailable.
- Show the share of worker time covered by requests missing usage when
  timing and outcomes permit. Withhold final timing shares for status-only
  snapshots. Reuse verified controls and narrow costly corrections.

## v0.1.1

- Add optional adaptive reasoning for an explicitly approved model and
  ordered effort levels. Show requested effort across assignments and
  reassess it when a separate follow-up changes the work.
- Guide first-time users through a read-only readiness check and a
  disposable two-file trial. Expand client setup and permission guidance.
- Carry acceptance criteria and verified findings through corrections,
  interruptions and resumed plans. Keep the completion rule in the native
  system prompt. Require direct developer QA and separate reported counts
  from observed outcomes.
- Show planned totals, per-assignment results and weighted session metrics.
  Reconcile available Qwen Code 0.32.0 measurements, qualify edit candidates
  and report missing usage, context peaks and successful compactions.
- Assess silence at 10, 20 and 30 minutes by default. Account for verified
  completions within the batch deadline. Prioritize resource-release requests
  and preserve partial work and measurements after cleanup.
- Stream workspace scans, bound supervisor logs and allow explicit check
  timeouts over one hour within the batch. Share the checkout lock with
  supervised processes.
- Require native `--append-system-prompt` support. Upgrade the installer
  inventory to layout 10 with rollback support for earlier layouts.

## v0.1.0

Initial stable release scope.

- Delegate a focused assignment from Codex to Qwen Code using native
  tools, permissions, hooks and the operator's model configuration.
- Assess Git projects without running project code. Use optional private
  profiles for checkout identity, conventions and editable verification.
- Leave formatting, lint, QA and corrections with Qwen. Return results and
  retained changes for independent Codex review.
- Coordinate one writer per checkout with deadlines, inactivity and
  repetition safeguards, refusal alerts, STOP and process cleanup.
- Plan around scheduling targets or explicit hard stops. Report engineering
  outcomes automatically with worker time, first-pass acceptance and
  remaining allowances. Identify unavailable measurements explicitly.
- Preview, install, verify, upgrade, roll back or remove a private skill.

See the [current release notes](docs/release-notes.md) for setup and limitations.
