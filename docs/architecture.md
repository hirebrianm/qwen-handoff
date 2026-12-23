# Architecture and compatibility

## Baseline

Codex plans the change and reviews every result. Qwen Code finds, reads
and edits source with native tools. Handoff checks the launch, coordinates
attempts and verifies evidence. The consumer supplies the quality gates.
File scope in a brief is an engineering instruction. Review native policy
and the checkout before launch.

## Development lifecycle

```mermaid
flowchart TD
  A[Developer and Codex agree on scope] --> B[Codex prepares private brief and validation plan]
  B --> C[Check identity and lock checkout]
  C --> D[Snapshot workspace and validation inputs]
  D --> E[Verify isolated client inventory]
  E --> F[Native Qwen discovery and file tools]
  F --> G{Investigation only?}
  G -->|Yes| H[Report findings and any approved checks]
  G -->|No| I{Make QA plan?}
  I -->|Yes| J[Worker requests full QA after edits]
  J -->|Fix within scope| F
  J --> K[Verify signed evidence and tree]
  K --> L[Supervisor runs approved checks]
  I -->|Other vectors| L
  L --> M{Evidence and preservation checks clear?}
  M -->|No| N[Stop for review or eligible bounded repair]
  M -->|Yes| O[Codex reviews entire change]
  N -->|Fresh authorized context| B
  O -->|Correction| B
  O -->|Accept| P[Report result to developer]
  H --> O
```

The diagram shows one part. Read-only runs omit editing tools and
require separate authorization for checks. Explicit inspection with edits stops
unverified. Startup checks gate acceptance of events. The trusted client
and validation executables run with host privileges. Review their behavior
before launch. A supervisor repair retains the same plan and deadline.
See [editing and recovery](editing.md) for stops after successful validation.

## Components

| Component | Responsibility |
| --- | --- |
| [SKILL.md](../skill/SKILL.md) and agent metadata | Operating policy, planning, supervision and acceptance |
| [assess.py](../skill/scripts/assess.py) and [doctor.py](../skill/scripts/doctor.py) | Passive project observations and read-only preflight |
| [config.py](../skill/scripts/config.py) | Opt-in initialization and strict external profile loading |
| [checkout.py](../skill/scripts/checkout.py) and [runtime.py](../skill/scripts/runtime.py) | Identity, locks, executable checks, storage and environment |
| [budget.py](../skill/scripts/budget.py) | Host helper for explicit local cutoffs and monotonic launch budgets |
| [run.py](../skill/scripts/run.py) | CLI, batch state, worker launch, streaming supervision and checks |
| [retry_guard.py](../skill/scripts/retry_guard.py) | Session lookup, request correlation, optional metrics and three stop detectors |
| [qa.py](../skill/scripts/qa.py) | Stdio MCP server for approved Make QA only |
| [validation.py](../skill/scripts/validation.py), [workspace.py](../skill/scripts/workspace.py) and [receipts.py](../skill/scripts/receipts.py) | Command budgets, snapshots and per-attempt QA evidence |
| [Codex waiting](../skill/references/codex-waiting.md) | Foreground waiting instructions |

See the [migration notes](configuration.md#legacy-go-compatibility-migration)
for existing profiles. Consumer languages and toolchains belong to each project.

[Installation](installation.md) copies the contents of the runtime allowlist
under the destination. The runner starts the adjacent tool server with its
own interpreter in isolated mode with bytecode writing disabled. The host reads
waiting guidance separately. The installer, docs and [offline test
harness](../tests/offline.py) stay in the source checkout.

## One batch

1. The operator reviews the [assessment](onboarding.md) and explicitly
   approves a private [profile](configuration.md) or a direct [CLI
   plan](cli.md). No checkout file can select a trusted profile.
2. The runner checks Git identity, takes a nonblocking directory lock and
   enters the checkout root. It resolves the plan, captures the initial
   [Git-selected workspace and plan inputs](validation.md) and creates a
   private batch directory under the checkout-specific `assignments/`
   directory. A second lock covers artifact routing.
3. Each part starts a fresh client with a private brief on stdin. Each
   attempt has a distinct log and, where enabled, a short-lived developer
   QA plan. Only approved Make operations are offered. The fast tool
   issues a distinct signed event and cannot satisfy full evidence.
   Optional progress fields stay in private reporting. For Make QA the client starts
   the MCP server. General shell tools are
   excluded. The host must verify effective permissions.
4. The supervisor checks completion and required [evidence](validation.md),
   runs per-part checks and runs combined checks on the last part.
   Eligible failures can trigger a bounded correction in a fresh context.
   A verified handoff still needs independent review. See
   [safeguards and recovery](safeguards.md).

## Launch and storage

The default launcher is `qwen` on a trusted PATH. A configured absolute
executable or wrapper must honor the [private environment](configuration.md#client-isolation)
and the verified checkout root as its working directory. Each invocation
uses a separate client home. Review project instructions and native
permissions before allowing access. Even the optional qwen-project
launcher uses the external artifact directory. Verify it preserves the
approved environment, arguments and working directory.

Each `batch-*` directory holds atomically replaced `status.json`, optional
`STOP`, assignment Markdown, per-attempt `pass-*.json`, worker stderr, check
logs and any QA receipt files. An interruption can leave
incomplete records. Protect the directory and verify the process state.

## Qwen Code contract

Compatibility derives from an existing Qwen Code 0.30.6 integration. Verify
all of the following for the actual client and model before use.

- The launcher forwards model, default approval mode, stdin prompt, JSON
  schema, `stream-json`, partial messages, MCP config, server and tool filters,
  and optional remaining wall time. Workspace trust and additional client
  settings may affect the effective tools. Confirm exclusions in practice.
- Newline-delimited events include system initialization, main-session IDs,
  assistant tool requests, partial blocks, retry metadata and a final result.
  Successful exit must accompany subtype `success`, `is_error=false`,
  `terminal_reason=completed` and a structured `ready` report with a nonblank
  summary. The requested schema also permits `blocked`, which stops review.
  Malformed or missing reports cannot establish success.
- Session discovery uses a UUID and the first matching
  `~/.qwen/projects/*/chats/<uuid>.jsonl` or `<uuid>.telemetry.json`.
  The former supplies context, tool and compaction counts. The latter supplies
  lifecycle and API evidence paired by session, prompt, model and execution ID.
  Optional fields or files can be absent. Missing evidence limits detection.
- The only implicit output cap is the historical Qwen Code 0.30.6
  `qwen4:35b` mapping to 32,768. The code keys this fallback by exact model
  string and cannot check client version. It never sets an inference limit.
  Reverify the mapping on upgrades. For other models, use explicit telemetry or a verified
  `--verified-output-limit` for the selected model. See [guard semantics](safeguards.md).
