# Architecture and compatibility

## Baseline

The original skill comprised seven files. The three runtime scripts contained
1,203 lines and the two test modules 797 lines. The remaining files were
`SKILL.md` and `agents/openai.yaml`. Only `scripts/run.py` was executable
(mode 0700, other files 0600). Git preserves the executable bit. The separate
Bash launcher was inspected and excluded. A private manifest recorded SHA-256
and modes before development. The unmodified copy passed 48 of 48 tests
offline on macOS with Python 3.15.3. No pre-existing failures were observed.

The initial commit separated tests, added an offline harness, removed private
consumer and host details, and replaced telemetry-like fixture values with
synthetic numbers and dates. The private snapshot retains the original guidance.
Subsequent changes removed personal time and context targets, required explicit
model selection and made Go guidance optional. The retry implementation is
unchanged. No live client or inference compatibility was tested in this milestone.

## Current components

| Component | Responsibility |
| --- | --- |
| [SKILL.md](../skill/SKILL.md) and agent metadata | Codex operating policy, authorization, planning, communication and acceptance |
| [run.py](../skill/scripts/run.py) | CLI, checkout identity, lock, batch records, worker argv, streaming supervision, checks and handoff |
| [retry_guard.py](../skill/scripts/retry_guard.py) | Session lookup, request correlation, optional metrics and three stop detectors |
| [scoped_search.py](../skill/scripts/scoped_search.py) | Private stdio MCP server for bounded search and optional fixed developer QA |
| [Go](../skill/references/go.md) and [Codex waiting](../skill/references/codex-waiting.md) | Opt-in prompt text and host-specific foreground waiting instructions |

The scripts live together. The runner starts the adjacent tool server with
its own Python interpreter in isolated mode. The Go reference resolves relative
to the runner. None of these paths depend on the consumer checkout layout.
The [offline harness](../tests/offline.py) removes inherited environment settings
before discovery, sets a temporary home and temp directory, disables system Git
config and Git transports, and exposes only selected tools. CLI tests add their
own synthetic launcher. This isolates the suite from normal client discovery.
Run tests only from a trusted checkout with trusted tools.

## CLI contract

Run `python3 -B skill/scripts/run.py --help` for syntax. The runner reads each
nonempty assignment file before changing to the canonical Git root. An
existing HEAD is required. It does not create branches, commit or publish.

| Input | Effect |
| --- | --- |
| `assignment`, repeatable `--next FILE` | One or more sequential fresh worker contexts in one checkout |
| `--model ID`, `--go` | Required model identifier and optional batch-wide Go instructions. No automatic language detection |
| `--unit LABEL`, `--kind` | Correlate attempts. Defaults to batch directory name and `initial`. Also accepts `correction` or `recovery` |
| `--check CMD`, `--final-check CMD` | Repeatable trusted argv strings parsed with shlex. Per-part checks precede final combined checks. Multiple parts require a per-part check |
| `--inspect-first` | Single part without checks, developer QA or successful review. Worker edits remain available |
| `--search-root DIR`, `--allow-broad-search DIR` | Repeatable explicit additional search grants, shared across attempts |
| `--repairs N` | Supervisor validation repairs per part, 0 through 2, default 1 |
| `--warn S`, `--idle S`, `--limit S` | Positive seconds, warning below idle. Defaults 600, 1200 and no total deadline |

A normal plan needs a final check or an exact `make qa` argv. A simple
line match for a `qa:` target in `Makefile` requires that argv. This heuristic
cannot understand every Make construct. A supervisor must inspect the real
project requirements. See [validation boundaries](safeguards.md).

## External launcher and storage

No toolkit configuration file is loaded. The runner uses the process home
(normally `HOME`), PATH and inherited environment. The inspected external
`qwen-project` launcher finds the Git root, or outside Git walks toward home
for a project `.qwen`. Only Git operation is relevant to the supervisor.
The launcher exports `QWEN_WORK_DIR`, redirects `TMPDIR`, `TMP` and `TEMP`
to its `tmp` child, creates work directories under umask 077, changes to the
root and calls `qwen` on PATH. It attempts terminal reset on interactive exit.

The runner computes its own work directory **before** launching that child.
Setting `QWEN_WORK_DIR` does not override it. For ordinary Git roots it follows
the legacy layout below, in order.

1. An existing project `.qwen/` selects `.qwen/work/` inside the checkout.
2. A project under `~/Code/` maps its relative path under `~/.qwen/artifacts/`.
3. Other projects map under `~/.qwen/artifacts/_external/` with the absolute
   root's leading slash removed.

Avoid broad roots. The launcher's special home case and exact `~/Code` edge
can differ from the runner. Changing layout or home can change the lock path.
The runner creates `assignments/.handoff.lock` and a private `batch-*` directory
under the selected work directory. Each batch holds an atomically replaced
`status.json`, optional `STOP`, assignment Markdown, per-attempt `pass-*.json`,
worker stderr, supervisor check logs and any search timeout or QA receipt files.
The files can contain paths, source, summaries and diagnostics. Protect the
whole directory even when it is ignored by Git.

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
  Reverify the mapping on upgrades. Other models require explicit limit
  evidence. See [guard semantics](safeguards.md).

## Proposed portability work

Keep generic supervision independent of trusted machine and project settings,
optional language guidance and validation, consumer-specific semantics, and
machine integration such as launcher paths, storage, notifications and time
preferences. Preserve the small Qwen-specific integration surface.

A future design could use versioned JSON at `~/.config/qwen-handoff/user.json`
and `~/.config/qwen-handoff/projects/example-go.json` or `example-python.json`.
These files are proposals only. A future onboarding flow should inspect a
repository read-only, identify conventions from guidance, manifests, Make and
CI, propose a canonical project identity and validation plan, obtain explicit
approval for executable steps and dependencies, store trusted settings outside
the repository and verify compatibility. Adding a project should require no
source changes. A later installer should deploy just the operational skill
with a verified rollback path.
