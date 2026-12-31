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
The runner passes its locked root descriptor to the launcher and separate
checks. On abrupt runner death a surviving holder keeps cooperating writers
out until the last copy closes. A launcher may close inherited descriptors
or pass one on. An escaped descendant, a lost runner, SIGKILL or host failure
can leave cleanup or evidence incomplete. No stale file needs deletion.
Follow [operator recovery](diagnostics.md#operator-recovery). Never signal
a stale PID from an old status file.

## Release lookup privacy

**Unreleased.** Before first use you can
[disable automatic checks](configuration.md#automatic-release-checks).
When permitted, the helper makes one anonymous HTTPS GET to
`https://api.github.com/repos/hirebrianm/qwen-handoff/releases/latest`.
GitHub sees normal connection details such as your IP address and request
time, the public Handoff repository path and a generic `qwen-handoff`
User-Agent. No installed version, user identifier, credentials, private
paths, project data, model settings or measurements are sent.

The lookup uses certificate and hostname verification, a 64 KiB response
limit, a two-second socket timeout and a four-second process timeout.
No redirects or retries. Skip when direct access is restricted. The
helper declines detected HTTP, HTTPS, SOCKS or all-protocol proxies.
No background service, downloads of release assets or automatic upgrades.

The private `~/.local/state/qwen-handoff/updates/state.json` records
only the last automatic attempt time and highest release reported.
It is shared across projects and installations in that home, independently
of assignment storage settings. Keep it outside repositories on a local
filesystem supporting directory locks. Seven elapsed days use the system
clock. A future timestamp defers checks until seven days past that time.
Unsafe, busy or malformed state suppresses automatic contact. Missing
state starts fresh, so deleting it can repeat a lookup and notice.

## Liveness and evidence

| Event | Default trigger and action |
| --- | --- |
| `quiet` | 600 seconds without recognized activity. Assess the last useful event and private status as needed |
| `long_turn` | Three warning intervals, normally 1,800 seconds since turn activity while still streaming. Assess useful progress |
| `inactivity` | Reassess silent inference halfway between warning and stop, normally 1,200 seconds |
| Inactivity | 1,800 seconds without recognized activity, even during silent developer QA. Stop and preserve edits |
| `long_batch` | 7,200 seconds since batch start. Assess health once, continue if healthy |
| Deadline | 14,400 seconds across preflight, parts, checks and automatic repairs. Stop even if productive |

Every batch has a cooperative deadline, checked again before review.
The default preserves the native time budget. Reserve `--limit` for a
hard deadline or batch maximum set by the owner. It replaces the default and
also passes the remaining whole seconds as `--max-wall-time`, overriding
the native setting. Keep any stricter budget when choosing this value.
With less than one second left the runner refuses to start a worker.
No activity resets the deadline.

Each brief must be a regular file within 1 MiB. The runner uses a nonblocking
open to avoid hanging on a pipe. Git identity queries have a ten-second cap
reduced to remaining time. Reserve time for cleanup. Before batch creation interrupt the foreground
supervisor directly. During a batch, scans check STOP between operations,
including while waiting for Git and reading large files. After STOP or
interruption, a final best-effort audit gets up to two seconds of remaining
time after cleanup. On STOP, [measurements](cli.md#native-measurements)
share that budget. Check `audit_incomplete` and reconcile retained edits.
Filesystem calls, process creation and cleanup can delay exit.

Assistant, user and result events reset both turn and activity clocks.
Stream events `content_block_start`, `content_block_delta` and `message_stop`
also reset activity. Retry chatter and worker stderr alone do not.
Supervisor check output resets activity but never extends the separate
per-check timeout (120 seconds by default). That timeout does not apply
to developer QA inside the worker. `quiet` and `long_turn` share one warning
per process. Native assessments can report subsequent decisions.
The batch warning is separate.

During prolonged headless silence, the runner takes bounded snapshots of
the [measurement sidecar](cli.md#native-measurements) at the warning,
midpoint and immediately before an idle stop. It credits the latest new
attributable success with positive generated output from its completion
time. Once per uninterrupted headless silence a success without a response
record can also move the activity clock. Only ordinary headless activity
restores that allowance. An extension moves the final assessment to the
revised idle deadline. It never resets turn age or the batch deadline.

An open request proves no progress. Zero output, failures, cancellations,
replays, clock inconsistencies and unsafe evidence earn no extension.
A successful drain with missing usage can still be empty. Review
convergence separately. Silent processing inside one long request can
still reach the limit. No telemetry is needed for normal streaming.
Periodic status refreshes and host yields require no routine intervention.
Use [existing evidence](../skill/references/codex-waiting.md#assess-worker-health)
to assess convergence. Streaming can continue without progress toward a
solution. Conversely, useful investigation may precede the first edit.

- **Repetition.** A run of 2,048 identical consecutive ASCII punctuation
  characters in eligible live main-session thinking deltas in one block stops
  the worker. Text output, replayed messages, tool arguments and child sessions
  do not qualify. The guard records counts only.

Qwen Code manages internal retries. Handoff counts explicit restart notices
and reconciles [worker measurements](cli.md#native-measurements) after
cleanup. Only the runner may extract authorized checkpoint metadata.
Never predict retry exhaustion.
[Provider prompt progress](qwen-code.md#large-prompts-and-streaming)
can refresh a native watchdog without reaching Handoff.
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
Each scan streams Git names and hashes regular files in 64 KiB chunks.
Memory scales with paths and fingerprints. Scans reread selected content
and share the batch deadline. No repository byte, entry or scan-time quota
applies. A silent Git listing can hit `--idle`. After its pipe closes Git
has up to ten seconds to exit, within the remaining budget. Listing errors,
unsafe inputs, detected races, resource failures or incomplete reads preclude
a successful scan. An operating system under severe memory pressure can kill
a process before it reports. Concurrent or transient changes can still escape observation.

Separately, literal Make includes can multiply pending references. Discovery
limits that expansion to 50,000 references including entry points, 256 MiB
of input and 15 seconds within the batch. Exhaustion stops launch for review.

The runner checks for changed validation inputs at observation points.
Investigation without validation still observes explicit `protect` files,
including ignored inputs, without freezing their contents.
It cannot intercept what a native command does while executing.

Separate supervisor checks default to 120 seconds each within the batch.
A verbose check keeps running. Its private log retains up to 1 MiB with a
truncation marker and, on normal drain, the final diagnostic. Review
`truncated_logs` for missing evidence. The runner keeps observing output
for inactivity and checks the exit and workspace as usual.
The native client handles its own shell output and timeouts. Client stderr
can still grow on disk. Account for storage when relevant.
An eligible extra check failure can trigger one repair by default, with
up to 6,000 diagnostic bytes marked untrusted. Signals and exits 126 and
127 skip repair. Set `--repairs 0` to disable it. See the
[validation sequence](validation.md) and [recovery steps](diagnostics.md).
