# Safeguards and trust boundaries

## Authority and preservation

User approval for delegation, resumption, extra roots and Git actions is an
operating rule enforced by the supervisor's operator. A CLI flag cannot prove
consent. Keep one writer per checkout. The runner takes a nonblocking advisory
lock on the checkout directory independent of profile or storage selection.
It compares identity, HEAD, branch and workspace snapshots before and after
normally returning supervised processes. It cannot detect a
transient switch, other writers ignoring the lock or all out-of-scope edits.

A stopped batch leaves working files in place. There is no rollback of worker
writes. Protect existing changes before delegation and inspect them afterwards.
Identify the exact active batch from its status, PID, project and phase. Create
an empty `STOP` in that batch only. The supervision loop checks for it during
worker and check execution. Verify termination before starting anything else.
Children start in a new session. The runner requires POSIX waitid with
WNOWAIT. It retains the leader PID until signaling finishes, including after
an early exit. It drains inherited pipes for up to two seconds after detecting
leader exit. Cleanup sends group TERM, waits up to two seconds (shortened to
half a second after leader exit), then escalates to KILL if necessary.
Descendants that escape the group or abrupt supervisor death still require
operator verification. Never signal a stale PID from an old status file.

## Liveness and evidence

| Event | Default trigger and action |
| --- | --- |
| `quiet` | 600 seconds without progress. Inspect status and a short log tail |
| `long_turn` | Three warning intervals, normally 1,800 seconds since turn activity while still streaming. Assess useful progress |
| Inactivity | 1,200 seconds without progress. Stop and preserve edits |
| `long_batch` | 7,200 seconds since batch start. Assess health once, continue if healthy |
| Deadline | Optional positive `--limit` across preflight, parts, checks and retries, checked again before review |

Assistant, user and result events, selected stream events and check output
advance the progress clock. Retry chatter and stderr alone do not. The two
per-process warnings share a single warning flag. The batch warning is separate.
Status is refreshed periodically. A host wait yield does not end the batch.

- **Reasoning only.** Two consecutive qualifying client retries after thinking
  require distinct successful same-prompt API completions with positive output
  entirely counted as thoughts. Visible work, tools and other disqualifying
  evidence break the sequence. Slow responses and duplicate notifications
  alone cannot trigger it.
- **Abandoned output limit.** Two non-preserving abandoned retries must match
  distinct successful completions for the same prompt. Explicit finish
  evidence takes priority over exact token counts. A conflicting reason vetoes
  the count fallback. Preserved continuations, delivered results and tool
  boundaries interrupt the sequence. Partial streams can overlap a delayed
  telemetry flush. The [client mapping](architecture.md) is version-sensitive.
- **Repetition.** A run of 2,048 identical consecutive ASCII punctuation
  characters in eligible live main-session thinking deltas in one block stops
  the worker. Text output, replayed messages, tool arguments and child sessions
  do not qualify. The guard records counts only.

Missing telemetry can disable completion-based evidence. Missing live thinking
deltas disable repetition detection. The runner keeps operational counts locally,
without exporting metrics. Client logs, prompts and check output can still be
sensitive. Keep raw evidence private and separate QA from independent acceptance.

## Search and tools

Worker tool selection allows reading, editing, writing and scoped MCP tools.
The runner excludes shell, native searches, delegation and worktree tools.
Scoped file tools check grants before returning data or writing, separately
from [directory search](configuration.md#rc1-migration-and-assignment-permissions).
Only explicit legacy mode retains native reads and default root search.
Verify client behavior independently. Prefer exact paths. Tracked mode uses Git's index. Files and text
use ripgrep without following symlinks, with filters for sensitive directories
and environment files. All three modes filter private components including
`.git`, `.qwen`, `.codex`, `.ssh`, `.gnupg`, `.aws`, `.agents`, `.local`, `.config`, `.netrc`, `.npmrc` and `.env*`. Searches
that encompass the current external work area are denied. Tracked mode
filters complete NUL-delimited names. Other sensitive filenames can still
appear. The search subprocess drops ambient Git and ripgrep overrides. Each
attempt has a 24,000-byte output budget and a 60-second timeout. Timeout events
are logged separately. One depth-one retry returns partial results or an error.
Never widen access as recovery.

## Validation, repairs and acceptance

The operator approves the executable, exact arguments, working directory,
environment and dependencies. A project-supplied Makefile, include, test or
interpreter can execute arbitrary code with the user's privileges. Review
transitive inputs and use OS isolation when appropriate. Inspect an unfamiliar
project with [passive assessment](onboarding.md). `--inspect-first` permits
edits and withholds checks. It always requires inspection and separate QA.

The [validation plan](validation.md) freezes known infrastructure and extra
`--protect` paths. The optional `--allow-edit` list detects changes outside
named paths during snapshot comparisons. Detection cannot prevent a write.
If infrastructure changes, preserve edits, review the changed dependencies
and authorize a fresh plan before executing checks.

Checks should leave the workspace unchanged. Path-scoped external
formatting defaults to supervisor-only. Explicit `--developer-format` also
applies it before developer full QA. Linked files, alternate spellings, hard links and
writes beyond declared targets block verification. Review the tool and
its inputs before permitting writes.

An approved
`make qa` enables the fixed developer tool. It accepts only an empty object,
runs any authorized developer formatter first and records per-attempt evidence. An approved
earlier `make qa-fast` adds one fixed read-only tool. Both share the same
eight requests, with the last reserved for full QA. Missing,
interrupted, failed, invalid or stale evidence blocks review. The supervisor
reruns the approved plan independently. Default execution budgets are 120
seconds per developer invocation or supervisor command and 1 MiB per command.
A developer timeout kills the direct subprocess. Descendants may survive
until the worker group is cleaned up. Only the OS can isolate a hostile
same-user process.

| Layer | Who decides and what is bounded |
| --- | --- |
| Client retry | Qwen Code controls retries within one worker. Guards stop pathological sequences without automatically resubmitting |
| Developer QA | Qwen can fix failures and repeat the fixed tool inside its assignment. Up to eight recorded invocations per attempt |
| Supervisor repair | A failed eligible check can return up to 6,000 diagnostic bytes, marked untrusted, for a fresh correction and full part recheck. Default one repair per part. Signals and exits 126 or 127 bypass repair |
| Recovery | Codex diagnoses the stopped pass and verifies saved work. Only within authorization, issue one fresh narrower assignment with the same unit, `--kind recovery --repairs 0` and required QA. Pause takes precedence |
| Independent review | Codex checks the entire result against requirements, requests specific corrections as needed and reruns QA. Only an authorized operator can accept and perform Git actions |

Implementation review requires `qa_passed=true`. Read-only investigation without
checks can end in `review` with `qa_passed=false`. `attention`, an abnormal exit or a
missing result requires investigation. Check diagnostics may contain secrets or
instructions. Never treat them as trusted directions.
