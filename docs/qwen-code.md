# Preparing Qwen Code for supervised development

Already using Qwen Code? Keep your setup and ask Codex for a
[read-only readiness assessment](../README.md#check-readiness).
You can do this before choosing a project. If you are new to Qwen Code,
choose a trusted installation method from the
[official quickstart](https://qwenlm.github.io/qwen-code-docs/en/users/quickstart/).
Set up an approved model and provider in Qwen Code when you want to delegate.
[Provider examples](providers.md) are optional.

## Required for delegation

Handoff runs on Linux with Python 3.10+ or macOS with Python 3.13+.
Check [host prerequisites](installation.md), including the Python bindings,
Git and local directory locking. The native client has its own installation
requirements. Use a trusted executable and absolute PATH entries outside
the checkout. Handoff needs no particular hardware or model family.

The [runner](../skill/scripts/run.py) uses one
[headless invocation](https://qwenlm.github.io/qwen-code-docs/en/users/features/headless/)
per worker attempt from the checkout root. Check the selected launcher for these interfaces.

| Interface | What the runner needs |
| --- | --- |
| `--model`, `-p` and text on stdin | Select the requested model and deliver the assignment |
| `--output-format stream-json --include-partial-messages` | Receive startup, progress, tool and completion events |
| `--json-schema` | Receive a final `structured_result` with a status and summary |
| `--max-wall-time` | Pass remaining seconds when the operator sets an explicit `--limit` |

Check package metadata and version-matched option definitions first.
Even `--help` and `--version` can involve launcher code, environment files or
caches. Leave unknown behavior unverified during read-only checks.

**Version evidence.** Earlier disposable trials ran Qwen Code 0.30.6 with
scripted loopback responses. Offline inspection of 0.32.0 confirmed the
option definitions and tool handling in the installed code. Neither establishes live
compatibility with your selected model, provider or checkout.

## Choose a suitable model and provider

Confirm where your prompts, source and tool results may go before sharing
them. Check the intended account, endpoint and exact model ID for this
assignment. See [selection rules](cli.md#selection-rules). A configured ID
or model listing cannot establish authentication, availability or reliable
tool calls. A development trial should exercise native tools and the final
[structured output](https://qwenlm.github.io/qwen-code-docs/en/users/features/structured-output/)
with the selected combination.

**Recommended.** Match the context window to what the endpoint serves.
Leave room for project instructions, tool results and generation. Keep
briefs focused. A context window alone tells you little about output limits.

**Optional.** Some models expose reasoning effort, a thinking token budget
or both. Effort expresses intensity. A token budget requests a token
allocation. They are not interchangeable. Support, interpretation and
interaction with sampling settings vary by model, provider and client
implementation. Check the relevant
[provider documentation](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/)
before tuning. Handoff requires no reasoning setting.

## Review native access

Qwen Code owns tools, permissions, hooks and approval modes. An interactive
session may offer confirmation where a headless run cannot. In 0.32.0,
headless text input can require explicit shell authorization even in Auto
mode. Streaming **output** leaves that input mode unchanged. Editing a file
and creating one can also require different permissions.

Review the intended checkout and its commands before deciding whether to
trust it. [Folder trust](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/trusted-folders/)
can affect which workspace settings load. A permissive
[approval mode](https://qwenlm.github.io/qwen-code-docs/en/users/features/approval-mode/)
cannot establish that your exact formatter or QA command will work.
On refusal, stop and [review the affected action](diagnostics.md#permission-reports)
with the operator. Preserve denials and sandbox boundaries. Avoid broad
grants, alternate tools or a different checkout to get past a refusal.

## Keep instructions focused

In Qwen Code 0.32.0 the default context filenames include `QWEN.md` and `AGENTS.md`.
Custom [context settings](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/settings/)
such as `context.fileName` can change discovery.

- Keep shared conventions in the team's existing guide, such as
  `AGENTS.md`. Add project `QWEN.md` only for distinct guidance.
- A global `QWEN.md` (normally `~/.qwen/QWEN.md`) is optional. Adapt the
  [example](../examples/QWEN.md.example) selectively. For personal project guidance,
  check support for `.qwen/QWEN.local.md` and ensure it stays private.
- Keep the current scope and acceptance criteria in the brief. Codex
  maintains assignment continuity. Native
  [memory](https://qwenlm.github.io/qwen-code-docs/en/users/features/memory/),
  checkpoints and [hooks](https://qwenlm.github.io/qwen-code-docs/en/users/features/hooks/)
  can help recover context. Check for stale tasks, mandatory journals or
  conversational reports that conflict with the current assignment.
  Project hooks may require separate approval.

## Check the launcher and workspace

Ask before inspecting personal instructions or wrappers. Use narrowly
scoped, nonsecret evidence or redacted excerpts. Keep credentials,
environment files, memory stores and session histories private.

A shell alias may never reach the selected executable. Review authorized
wrapper behavior for changed arguments, injected instructions, redirected
stdin or extra stdout. A different `QWEN_HOME` can change native account
and settings discovery. Check temporary directory overrides separately.

Use authorized private scratch space. An existing `.qwen` directory grants
no permission to write artifacts. Handoff reserves `QWEN_WORK_DIR` for
private supervisor records. See [process environments](configuration.md#client-environment)
and [conflicting instructions](diagnostics.md#conflicting-native-instructions).

## Verify one small change

Put recurring developer checks in [verification](configuration.md#validation-compatibility)
or give the approved plan in the assignment. Avoid unconditional test
commands in general guidance. Qwen runs full QA after final edits on each
development part and attempt. It waits for the last tool result and sends
`structured_output` alone. The client can skip actions combined with that
report. Codex independently reviews the changes and evidence.

Choose a [disposable trial](prompts.md#disposable-compatibility-trial) or
[onboard your project](prompts.md#assess-an-existing-project).
Limit conclusions to the configuration and capabilities actually exercised.
After a material change, reassess what it affects. For example, a new
model may need a tool and completion check, while a new checkout needs
its own access review.
