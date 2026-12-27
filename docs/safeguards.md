# Safeguards and trust boundaries

## Authority and preservation

User approval for delegation, resumption and Git actions is an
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
Children start in a new session. The runner uses
[POSIX waitid with WNOWAIT](installation.md) to observe exits without
reaping. Only normal exit, signal death or a core dump counts as termination.
A suspended worker remains subject to STOP and deadlines.
Leave `SIGCHLD` at its default disposition. If the host ignores
it, the runner refuses to launch a worker or supervisor check because
automatic reaping can release the leader PID too early. The host must
leave reaping to the runner. It retains the PID until signaling finishes, including after
an early exit. It drains inherited pipes for up to two seconds after detecting
leader exit. Cleanup sends group TERM, waits up to two seconds (shortened to
half a second after leader exit), then escalates to KILL if necessary.
The runner records INT, TERM and HUP before launching a child and checks
for interruption as soon as launch returns and during supervision. It
holds the lock and defers further interruptions through cleanup,
including up to two more seconds to reap the leader. If cleanup is
incomplete, verify the group and retained edits before resuming.
Descendants that escape the group or abrupt supervisor death still require
operator verification. Never signal a stale PID from an old status file.

## Liveness and evidence

| Event | Default trigger and action |
| --- | --- |
| `quiet` | 600 seconds without progress. Assess the last useful event and private status as needed |
| `long_turn` | Three warning intervals, normally 1,800 seconds since turn activity while still streaming. Assess useful progress |
| Inactivity | 1,200 seconds without progress. Stop and preserve edits |
| `long_batch` | 7,200 seconds since batch start. Assess health once, continue if healthy |
| Deadline | 14,400 seconds across preflight, parts, checks and corrections. Set a positive `--limit` in seconds to override it |

Every batch has a cooperative deadline, checked again before review.
The default preserves the native time budget. An explicit `--limit`
also passes the remaining whole seconds as `--max-wall-time`, overriding
the native setting. Keep any stricter budget when choosing this value.
With less than one second left the runner refuses to start a worker.
No activity resets the deadline.

Each brief uses a nonblocking open and must
be a regular file within 1 MiB. Git queries have a ten-second cap reduced
to remaining time. Make discovery and snapshots have separate scan limits
bounded by the batch deadline. The runner rechecks before launching.
Before batch creation no STOP path exists. Interrupt the foreground
supervisor there. STOP is checked between operations and in the worker
loop. Filesystem calls, metadata reads, process creation and cleanup can
delay exit. Reserve time for cleanup and verify retained files.

Assistant, user and result events, selected stream events and check output
advance the progress clock. Retry chatter and stderr alone do not. The two
per-process warnings share a single warning flag. The batch warning is separate.
Periodic status refreshes and host yields require no routine intervention.
Use [existing evidence](../skill/references/codex-waiting.md#assess-worker-health)
to assess convergence. Streaming can continue without progress toward a
solution. Conversely, useful investigation may precede the first edit.

- **Repetition.** A run of 2,048 identical consecutive ASCII punctuation
  characters in eligible live main-session thinking deltas in one block stops
  the worker. Text output, replayed messages, tool arguments and child sessions
  do not qualify. The guard records counts only.

Qwen Code manages internal retries. Handoff does not read client session
files or try to infer when retries are exhausted.
A long silent wait can still hit the idle limit. Repeated streaming can
consume time and provider charges until the deadline. Preserve the
[remaining budget](../skill/references/codex-waiting.md#resolve-and-preserve-the-deadline)
across separately launched batches. Preserve edits and review before recovery.
The [architecture decision](architecture.md#leave-internal-retries-to-qwen-code)
requires future owner approval, compelling need and reliable observable
evidence before reintroducing predictive retry supervision.

Repetition detection requires live thinking deltas. The runner keeps
operational counts locally. Client logs, prompts and check output can
still be sensitive. Keep raw evidence private and separate QA from
independent acceptance.

## Native access and validation

Qwen Code and the operating system control file, tool and shell access.
A brief cannot enforce a filesystem boundary. Client hooks and project
commands may run with your privileges. Verify the actual settings, tools
and transitive dependencies before working with private code. Use
[passive assessment](onboarding.md) for an unfamiliar checkout.

Project changes are observed, never rolled back automatically. The snapshot
covers tracked and nonignored content plus selected validation inputs.
See [snapshot scope](validation.md#fast-feedback-and-write-boundaries) for
global ignore files and the limits of Make discovery.
The limits are 50,000 entries, 256 MiB and 15 seconds per scan.
The runner checks for changed validation inputs at observation points.
Investigation without validation still observes explicit `protect` files,
including ignored inputs, without freezing their contents.
It cannot intercept what a native command does while executing.

Explicit extra supervisor checks have a default 120-second timeout and a 1 MiB output
limit each. The native client handles its own shell output and timeouts.
An eligible extra check failure can trigger one repair by default, with
up to 6,000 diagnostic bytes marked untrusted. Signals and exits 126 and
127 skip repair. Set `--repairs 0` to disable it. See the
[validation sequence](validation.md) and [recovery steps](diagnostics.md).
