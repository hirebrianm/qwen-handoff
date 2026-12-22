# Architecture and compatibility

## Baseline

The original supervisor relied on an external wrapper for project routing.
The portable runner keeps the foreground batch, scoped tools and independent
review model. It adds a direct launcher, external profiles and a read-only
onboarding path. Offline regressions exercise synthetic clients. A working
older integration does not establish live compatibility for this build.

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
| [scoped_search.py](../skill/scripts/scoped_search.py) | Stdio MCP server for scoped searches and optional developer QA |
| [validation.py](../skill/scripts/validation.py), [workspace.py](../skill/scripts/workspace.py) and [receipts.py](../skill/scripts/receipts.py) | Command budgets, snapshots and per-attempt QA evidence |
| [go_compat.py](../skill/scripts/go_compat.py) | Legacy Go guidance, profile validation and explicit gofmt plan translation |
| [Go](../skill/references/go.md) and [Codex waiting](../skill/references/codex-waiting.md) | Optional prompt text and foreground waiting instructions |

See the [migration notes](configuration.md#legacy-go-compatibility-migration)
for existing Go profiles. Installation and offline QA require neither Go nor
Node.js. Only the optional real-formatter integration test needs `gofmt`.

[Installation](installation.md) copies the contents of the runtime allowlist
under the destination. The runner starts the adjacent tool server with its
own interpreter in isolated mode with bytecode writing disabled. References
resolve relative to the runner. The installer, docs and [offline test
harness](../tests/offline.py) stay in the source checkout.

## One batch

1. The operator reviews the [assessment](onboarding.md) and explicitly
   approves a private [profile](configuration.md) or a direct [CLI
   plan](cli.md). No checkout file can select a trusted profile.
2. The runner checks Git identity, takes a nonblocking directory lock and
   enters the checkout root. It resolves the plan, captures the initial
   workspace and creates a private batch directory under
   `QWEN_WORK_DIR/assignments/`. A second lock covers artifact routing.
3. Each part starts a fresh client with a private brief on stdin. Each
   attempt has a distinct log and, where enabled, a short-lived developer
   QA plan. Only approved Make operations are offered. The fast tool
   issues a distinct signed event and cannot satisfy full evidence.
   Optional progress fields stay in private reporting. The client starts the MCP server. General shell tools are
   excluded. The host must verify effective permissions.
4. The supervisor checks completion and required [evidence](validation.md),
   runs per-part checks and runs combined checks on the last part.
   Eligible failures can trigger a bounded correction in a fresh context.
   A verified handoff still needs independent review. See
   [safeguards and recovery](safeguards.md).

## Launch and storage

The default launcher is `qwen` on a trusted PATH. A configured absolute
executable or wrapper must accept the same argv and honor the canonical
working directory, per-checkout `QWEN_WORK_DIR` and per-batch `TMPDIR`,
`TMP` and `TEMP`. Client settings and most environment variables remain
available. The portable launcher drops inherited Git overrides and
`BASH_ENV` and `ENV`. Validation has a separate, narrower environment.

Only `--legacy-launcher` requests the old `qwen-project` wrapper and relies
on it to set the worker environment. That route can select `.qwen/work`
inside the checkout or derive paths from the checkout location under
`~/.qwen/artifacts/`. It lacks portable storage checks. Use it only after
independently verifying the wrapper, permissions and routing.

Each `batch-*` directory holds atomically replaced `status.json`, optional
`STOP`, assignment Markdown, per-attempt `pass-*.json`, worker stderr, check
logs and any search timeout or QA receipt files. An interruption can leave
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
