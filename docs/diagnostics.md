# Portable preflight

Run the doctor in a trusted Git checkout. Use the trusted skill location.

```sh
python3 -I -B /path/to/skill/scripts/doctor.py --profile example
python3 -I -B /path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

The doctor checks that the running Python exposes `waitid` with `WNOWAIT`
and terminal child codes, `killpg` and `fwalk`. Check the
[platform requirements](installation.md) if a binding is missing. Use the same
interpreter for preflight and launch. Read-only Git queries check checkout identity and HEAD.
Doctor also checks
retired routing fields, model selection, launcher and any configured
validation executables. It identifies the active source of verification
without checking programs mentioned only in text.
It never invokes the client or validation commands.
A missing plan produces a warning. Missing prerequisites, invalid external
configuration or identity mismatches produce a nonzero exit.

If a profile fails, verify its version, private permissions and current
[checkout identity](onboarding.md). A profile owns its launcher. Omit
`--launcher` when selecting a profile. Resolve paths outside the project
and check execute permissions. A successful preflight cannot establish
the safety of commands, tool permissions or effective workspace settings.

Before unattended work, use the first approved small change in the actual
checkout to confirm native editing, creation if needed, formatting and full
QA under the intended profile. Check the tool results and diff. An investigation
alone cannot demonstrate write access. On refusal, check the effective
client rules, current account, path syntax and tool names. Editing an
existing file and creating one can require different permissions. Confirm
the cause before retrying. Preserve explicit denials and obtain approval
for any permission change.

## Conflicting native instructions

If a worker resumes an old task or follows obsolete preferences, compare
the supplied assignment with the global `QWEN.md`, project instructions,
managed memories and context recovery hooks active under the selected
launcher. Check custom launch wrappers for injected instructions and
[temporary directory overrides](configuration.md#client-environment).
Qwen Code owns instruction discovery and permissions. Handoff does not
parse, override or migrate native guidance.

Preserve the original configuration. With approval, narrow the conflicting
rule at its source. For example, limit mandatory assignment logs and
conversational reports to interactive work. Codex maintains continuity and
private records during supervision. Workers can recover native context
and use authorized evidence, then send `structured_output` alone after the
last tool result. Preserve unrelated memory, hooks and checkpointing settings.

Use authorized temporary space. An existing `.qwen` directory grants no
artifact permissions. Keep worker scratch separate from the private batch
identified by `QWEN_WORK_DIR`.

For self-review, distinguish relevant read-only Git inspection such as
`git diff` from changes to Git state. Respect native permissions and task
scope. Leave staging, commits, stash or pop, restores, resets, branch
and worktree changes, history edits and publication to explicitly
authorized operators.

## Host cannot create private batch storage

Doctor checks existing paths without testing future writes. If launch fails
while creating the private batch directory, check the reported path,
ownership, free space and the host sandbox's write access to
[`artifact_root`](configuration.md). A host restriction can occur before
Qwen starts. Confirm that no worker is active and no partial work needs
recovery. If the sandbox was the cause, use the host's approved execution
or access request for that same launch, checkout and private storage.
Preserve permissions and never move records into the project to bypass
the restriction. A native Qwen refusal follows the separate procedure below.

## Permission reports

Qwen decides access. The runner reports the first recognized refusal per
attempt with a `permission` event, also recorded in private status. Codex
must surface it immediately. The runner stops the batch, preserves edits
and reports `attention`. The early alert omits change counts and paths
because the worker may still be exiting. Check the final record for
`changed_count` and up to 100 paths. If `audit_incomplete` is true, inspect
the checkout directly. A later success cannot override a recognized
denial. Wait for the operator to resolve the issue before resuming.
A failed test or lint error remains ordinary developer feedback.

The runner recognizes common Qwen Code 0.30.6 error messages and checks
native `permission_denials` at completion. A missing core tool can have
zero, one or several registry suggestions. A failed shell request can
report that plan mode blocked a write, lacked an approval surface or
rejected a stale approval. The runner never grants access or changes mode.
The brief also asks Qwen to
use a blocked result starting with `Permission blocked: TOOL`.
A ready summary describing a permission test is insufficient. Structured
denials and failed native refusal messages take precedence, including
from children. An explicit agent tool policy refusal or a tool unavailable
on the CodeModeOnly surface triggers an alert. A wrapper and a different
resolved tool can leave the affected tool unknown.
The default permission hook denial and the explicit
notice that a newly registered PreToolUse hook prevented execution
trigger an immediate alert. A hook can also return custom text. The
client may make another request before it reports the denial at completion.
Relay the affected action, item and `next_step` as soon as recognized. These channels may differ across clients and
languages. A missing event cannot prove the absence of a refusal. The
client may report a problem only at completion. With no active host,
consult the private records. The runner cannot open a chat itself.

Conflicting identities produce a redacted alert with an unknown tool.
A malformed request by itself does not establish a refusal. Check for
a separate native denial before treating the handoff as a protocol error.

The same alert channel reports `tool unavailable` when a failed core
tool request matches the client's registry lookup error or a built-in
reports that it is disabled. The runner checks the start of the failed
result across text blocks, skipping leading whitespace. A missing tool
and an explicit denial can produce different messages. Report the tool
and impact without inferring the cause. Preserve edits, stop and review
the native setup with the operator. Do not substitute another tool.

For example, a useful operator message is
`feature/example | #4 | Qwen needs confirmation for make qa. Edits retained. QA pending.`
Include the tool, reported mode, known safe target and effect on QA.
Check the launcher, native rules and host permissions with the operator.
Do not expose private arguments, change permissions or retry a refusal.

## Exercise the client

Use a trusted disposable project with your intended Qwen Code configuration.
For explicit deadlines confirm headless `--max-wall-time` support.
Confirm the model route, native read and edit operations, a deliberate QA
failure, a successful fix and structured output with fresh developer QA.
Check a real permission denial. The [tutorial](tutorial.md) gives a small
example. Host sandbox approvals and client permissions remain separate.

## Diagnosis by symptom

| Symptom | Action |
| --- | --- |
| Checkout mismatch | Verify the absolute path, branch and profile identity. Reassess the intended checkout. Never create a temporary worktree to bypass a configuration issue. |
| Existing ancestor environment | Verify which provider and settings Qwen itself loads with a harmless probe. Keep shared files intact. |
| Private routing retired | Stop and review [migration](configuration.md#native-permissions-and-migration) before selecting a native configuration. |
| Combined completion and action | Qwen can skip the action. Inspect retained edits before an authorized recovery. Require the report in its own turn. |
| Unexpected verification plan | Check doctor, remove redundant legacy entries when migrating and review instructions in both guidance fields. |
| Worker claims success | Inspect actual evidence and project safeguards. A report alone cannot prove execution. |
| Unexpected QA executable | Compare the approved absolute command with `command -v make` on the launch PATH. Use the command supplied in the brief. |
| QA command denied | Check the native permission for the exact foreground command. Review the project before granting any additional access. |
| Missing or stale QA | Check actual execution after edits against the approved plan. Repeat QA after any correction. |
| Repeated formatting failure | Inspect the bytes, especially the final newline. Use the project's formatter on affected files, review changes and rerun QA. Stop a repeated loop. |
| Successful QA but no structured completion | Preserve the changes. Verify client support for streamed JSON, partial messages and structured output. Request a focused recovery. |
| Missing or frequent updates | Use `--item` and [group related events](../skill/SKILL.md#report-useful-progress). Keep routine phases private. |
| Batch deadline | Inspect retained edits and incomplete checks. Native retries can consume the full budget. Review the remaining time before launching a correction. |

## Operator recovery

Stop the worker and verify cleanup. Preserve the current files separately.
Compare the baseline and result with `git status --short`, `git diff` and
`git diff --cached`. Inspect new files separately. Reconcile changes
against an independent backup. Git cannot recover uncommitted changes
it never recorded. Avoid automatic resets. Repeat validation after
corrections. See [safeguards](safeguards.md).

For older edit journals, retain the original evidence and use only the
matching verified recovery tool to preview changes. Compare against an
independent backup before authorizing restoration. The current runner
does not read or update those journals.
