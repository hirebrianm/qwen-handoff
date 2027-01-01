# Troubleshooting and preflight

[Look up a symptom](#start-with-the-symptom) · [Ask in chat](#ask-for-help-in-chat) ·
[Check a project](#project-preflight)

## Ask for help in chat

**Handoff missing or broken?** Paste this into your AI coding assistant.
You can ask before installing anything. Leave out keys, private addresses,
project code and personal paths.

```text
Help me troubleshoot Qwen Handoff, even if setup failed.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/diagnostics.md

Ask what I tried and help me redact any errors.
Check which advice applies to my version.
Explain one check at a time. Ask before local access or
commands. Never read secrets, settings, history or logs.

No changes, network probes or worker requests.
Suggest the smallest fix and wait for me.
```

For example, **“I installed Qwen Code, but the model list is empty.”**
Your assistant should ask where you plan to run the model before
suggesting a fix. [Choose a provider together](providers.md#connect-in-chat).

**Once you understand the fix**, you can keep going in the same chat.

```text
Show me exactly what the fix would change and how to undo
it. Wait for my approval. Apply only what we agree to, then
verify the result without starting a worker. If a private
sign-in or key is needed, guide me through it outside chat.
Stop if the fix requires wider access.
```

For installation problems, use the [repair prompt](prompts.md#repair-an-installation) instead.

[Check readiness](prompts.md#read-only-readiness) ·
[Diagnose missing notices](#release-notices)

## Start with the symptom

| Problem | First check |
| --- | --- |
| Installed Qwen Code but have no model | [Choose a provider](providers.md#choose-one-route), then use `/auth` in Qwen Code. |
| Unsure which ID to enter | Match [the provider entry](prompts.md#find-my-model-id) to the exact ID, including any prefix. |
| Empty list or model missing | Check the selected account, available models and [provider group](#model-and-login-problems). |
| Authentication fails | Verify the endpoint and key variable privately in the [launch environment](#model-and-login-problems). |
| Local connection refused | Check that the server is running and the port matches [its settings](providers.md#local-endpoint). |
| Server runs elsewhere | Use the [approved remote address](providers.md#private-endpoint). Localhost reaches your own computer. |
| Works only in a terminal | Compare launcher, native home and [desktop credentials](#model-and-login-problems). |
| Skill missing or installation incomplete | [Review the installation in chat](prompts.md#repair-an-installation) before reinstalling. |
| No release notice or lookup failed | [Check your version and network conditions](#release-notices). |
| Reference unreadable | Verify the target, file access and [complete reads](supervisors.md#prove-supervision). Stop if incomplete. |
| Chat works but delegation fails | Check [tools and structured completion](#model-and-login-problems). |
| No checks suggested | Normal without Make. [Review existing scripts and CI](onboarding.md#example-project-readiness-review) or [define one check](onboarding.md#start-with-one-repeatable-check). |
| Cannot edit or run tests | Stop. Review the [specific refusal](#permission-reports) with the owner. |
| Tests pass but behavior is wrong | Compare [actual and expected output](workflow.md#authorize-and-supervise) before requesting a fix. |
| Interrupted worker | [Confirm cleanup](#operator-recovery) and inspect retained changes before resuming. |
| Assistant lacks a safeguard | Stop the affected work and [record the gap](supervisors.md#prove-supervision). |

For runner outcomes and less common failures see [detailed symptoms](#diagnosis-by-symptom).

## Release notices

Release notices start with v0.1.2. Verify the installed helper against
the matching source. A [manual check](prompts.md#check-or-upgrade-handoff)
requires GitHub access and can record the result. To diagnose without
contacting GitHub, paste this instead.

```text
Why haven't I seen a Qwen Handoff release notice?
Ask before inspecting my installation or private state.
Use only verified local files and approved nonsecret details.

Check for scripts/updates.py. Explain how my preference,
session type, last attempt, previous notices, network policy
or a proxy could affect it. Suggest one next step.

No network access, credentials, settings dumps, changes
or worker requests.
```

A failed automatic attempt also starts the seven-day wait.
Silence does not establish that you're current. See
[how checks work](installation.md#keeping-qwen-handoff-up-to-date).

## Readiness before choosing a project

Use the [readiness prompt](prompts.md#read-only-readiness) on request.
Check [installation and discovery](installation.md#private-installation-and-discovery)
and [native client requirements](qwen-code.md#required-for-delegation)
separately. Check trusted local package metadata and option definitions
without launching the client. If the installer or source is unavailable,
identify the comparisons you could not make. Defer project checks until
you select a checkout.

This illustrative report assumes a v0.1.2 installation and a custom
launcher. Compare your own file count with the matching installer.

| Finding | Evidence |
| --- | --- |
| Verified | Installer status verified 17 files. All matched the reviewed source. One registration points to the skill. A fresh Codex session discovered version 0.1.2 there. |
| Verified | Git is available. Python 3.13 exposes the required bindings on macOS. The host supports local directory locking. |
| Verified | Qwen Code 0.32.0 package definitions include the required options. |
| Warning | The selected launcher is a wrapper. Its argument and stdin handling have not been reviewed. |
| Blocker | Delegation is blocked. The developer confirmed no model ID has been selected and the runner requires one. |
| Unverified | No project selected or live trial authorized. Provider access, workspace trust, editing, QA and structured completion remain untested. |

**Next step.** Choose an approved model and provider and review the
wrapper's relevant behavior before authorizing a [trial](prompts.md#disposable-compatibility-trial).

## Model and login problems

**The model is missing.** In Qwen Code check `/auth`, then `/model`.
Match the selected provider group to the array in
[settings](providers.md#configure-the-client). Check the exact ID, protocol
and base URL. Confirm the model is available to your account or served
locally. Restart after edits. A picker label can differ from the ID.

**Authentication fails.** Verify the domain, account, region and API
entitlement. Check that the named credential variable is available to the
intended process. For example, in a trusted shell with the OpenAI example,
`test -n "${OPENAI_API_KEY:-}" && echo present` prints only a presence
marker. Silence means unset or empty there. Presence cannot establish
validity. Never dump the environment or share the key.

**It works in my terminal only.** A desktop app may start without shell
exports or use another executable. Compare the approved launcher, PATH,
native home, credential availability and workspace trust from the actual
launch environment. Check for overrides in the checkout with the owner.
Restart the app with its approved credential source. Handoff starts the
client at the [checkout root](configuration.md#client-environment).
An interactive approval may be unavailable there.

**Chat works but the assignment stalls or fails.** Confirm streaming,
[tool and completion support](qwen-code.md#required-for-delegation) and,
for local models, the tool chat template. Check the actual outcome for a
[refusal](#permission-reports) or missing completion. Stop on a refusal.
Preserve partial edits. Resolve the specific issue before authorizing
a new [trial](prompts.md#disposable-compatibility-trial).

## Project preflight

**Doctor** checks whether Handoff is ready for this particular project.
After [assessing the checkout](onboarding.md#onboard-an-existing-project),
[activate Handoff](prompts.md#activate-the-skill) with this request.

```text
Help me run Qwen Handoff Doctor in the agreed checkout. Ask
before local access or commands. Use my chosen profile or
confirm the model ID and launcher with me. Explain warnings,
blockers and which checks will run. No secrets, writes,
project execution, client launches or inference.
```

Resolve blockers before [authorizing one change](prompts.md#first-implementation).
If Doctor warns about a missing plan, [agree on checks](prompts.md#configure-qwen-owned-verification)
and include them in your brief or profile.

**Manual check.** In the trusted Git checkout choose **one** command. Substitute your
installed scripts path and either a profile name or the exact model ID
and launcher path.

```sh
python3 -I -B /path/to/skill/scripts/doctor.py --profile example
python3 -I -B /path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

The doctor checks that the running Python exposes `waitid` with `WNOWAIT`
and terminal child codes, `killpg` and `fwalk`. Check the
[platform requirements](installation.md#manual-prerequisites) if a binding is missing. Use the same
interpreter for preflight and launch. Read-only Git queries check checkout identity and HEAD.
Doctor also checks
retired routing fields, a nonempty model ID, launcher resolution and any
configured validation executables. It identifies the active source of verification
without checking programs mentioned only in text.
It never invokes the client or validation commands.
A missing plan produces a warning. Missing prerequisites, invalid external
configuration or identity mismatches produce a nonzero exit.

For `reasoning unavailable`, check the [profile approval and native
binding](configuration.md#optional-reasoning-effort) with Doctor using
the intended model and `--reasoning-effort VALUE`. A required request
must stop on failure. Never substitute a different effort.

If a profile fails, verify its version, private permissions and current
[checkout identity](onboarding.md#from-report-to-trusted-profile). A profile owns its launcher. Omit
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
the brief with authorized guidance and [launcher behavior](qwen-code.md#check-the-launcher-and-workspace).
Ask the operator about relevant memory or recovery hooks. Use redacted
excerpts with permission. Avoid opening memory stores and session histories.

Preserve the original configuration. With approval, narrow the conflicting
rule at its source. For example, limit mandatory assignment logs and
conversational reports to interactive work. Preserve unrelated memory,
hooks and checkpointing settings.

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
attempt with a `permission` event, also recorded in private status. The supervisor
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

Use the [greeting trial](prompts.md#disposable-compatibility-trial) for
a bounded failure and correction. Host sandbox approvals and native
permissions are separate. An actual refusal requires immediate review.
Confirm [access in the intended checkout](#project-preflight) before
unattended work.

## Diagnosis by symptom

| Symptom | Action |
| --- | --- |
| Checkout mismatch | Verify the absolute path, branch and profile identity. Reassess the intended checkout. Never create a temporary worktree to bypass a configuration issue. |
| Existing ancestor environment | Verify which provider and settings Qwen itself loads using authorized nonsecret evidence. Get explicit approval before a live probe. Keep shared files intact. |
| Private routing retired | Stop and review [migration](configuration.md#native-permissions-and-migration) before selecting a native configuration. |
| Combined completion and action | Qwen can skip the action. Inspect retained edits before an authorized recovery. Require the report in its own turn. |
| Unexpected verification plan | Check doctor, remove redundant legacy entries when migrating and review instructions in both guidance fields. |
| Provider unavailable after client exit | Preserve work and confirm cleanup. A retry notice alone cannot establish an outage. If failures persist, report the blocker and wait for recovery evidence before another dispatch. Keep the approved route and deadline. |
| Worker claims success | Inspect actual evidence and project safeguards. A report alone cannot prove execution. |
| Worker QA count differs from observed runs | Compare the same attempt and approved plan. Count each direct invocation once and [review ambiguous evidence](validation.md#what-the-runner-can-establish). |
| Unexpected QA executable | Compare the approved absolute command with `command -v make` on the launch PATH. Use the command supplied in the brief. |
| QA command denied | Check the native permission for the exact foreground command. Review the project before granting any additional access. |
| Missing or stale QA | Check actual execution after edits against the approved plan. Repeat QA after any correction. |
| Repeated formatting failure | Inspect the bytes, especially the final newline. Use the project's formatter on affected files, review changes and rerun QA. Stop a repeated loop. |
| Successful QA but no structured completion | Preserve the changes. Verify client support for streamed JSON, partial messages and structured output. Request a focused recovery. |
| Missing or frequent worker progress reports | Use `--item`. Check host wait limits and update instructions. [Continue the same wait](../skill/references/codex-waiting.md) across yields. Keep routine phases private. |
| Missing token detail | Check [attempt usage](cli.md#usage-evidence), coverage and source. Default effort does not disable metrics. Leave absent reasoning unavailable. |
| Batch deadline | Inspect retained edits and incomplete checks. Native retries can consume the full budget. Review the remaining time before launching a correction. |

## Operator recovery

**Lost the conversation?** Before [resuming](prompts.md#stop-and-resume),
[activate the skill](prompts.md#activate-the-skill) and ask
“Help me recover an interrupted Qwen Handoff assignment.
Confirm my checkout and ask before accessing it or private records.
Check for active work, retained edits and unfinished checks. Report what
you can verify. Don’t stop processes, change files or restart work.”

Identify the runner and batch before requesting STOP. If the runner is
gone, STOP has no reader. A lock conflict can indicate a surviving worker
or another writer. Compare the exact status directory, `pid`, `child_pid`,
process start, checkout, session and group with authorized host evidence.
A PID or lock alone cannot identify a process. Never break the lock or
kill a possible match. Have the operator resolve uncertain ownership.

Verify cleanup and lock release. A stale status file does not hold a lock.
Preserve the current files separately. Reconcile the [batch index](../skill/references/codex-waiting.md#development-batch-accounting)
and attempts, including the last status if a pass is missing. Resume only
with authority and a safe checkout.
Compare the baseline and result with `git status --short`, `git diff` and
`git diff --cached`. Inspect new files separately. Reconcile changes
against an independent backup. Git cannot recover uncommitted changes
it never recorded. Avoid automatic resets. Repeat validation after
corrections. See [safeguards](safeguards.md).

For older edit journals, retain the original evidence and use only the
matching verified recovery tool to preview changes. Compare against an
independent backup before authorizing restoration. The current runner
does not read or update those journals.
