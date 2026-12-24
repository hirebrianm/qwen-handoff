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
| `quiet` | 600 seconds without progress. Inspect status and a short log tail |
| `long_turn` | Three warning intervals, normally 1,800 seconds since turn activity while still streaming. Assess useful progress |
| Inactivity | 1,200 seconds without progress. Stop and preserve edits |
| `long_batch` | 7,200 seconds since batch start. Assess health once, continue if healthy |
| Deadline | Optional positive `--limit` across preflight, parts, checks and retries, checked again before review |

The deadline is cooperative. Each brief uses a nonblocking open and must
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
  telemetry flush. The [retry evidence](../skill/scripts/retry_guard.py) is client-version dependent.
- **Repetition.** A run of 2,048 identical consecutive ASCII punctuation
  characters in eligible live main-session thinking deltas in one block stops
  the worker. Text output, replayed messages, tool arguments and child sessions
  do not qualify. The guard records counts only.

Both retry guards require distinct main-session notifications with a
nonblank UUID, retry reason, `preserveText=false` and a nonnegative
integer count of discarded calls. Reasoning-only retries require zero.
Qwen Code 0.30.6 can announce abandonment and restart separately with
different UUIDs. Its stream adapter emits neither the execution ID nor a
restart flag. Even an empty successful response can produce both notices
without an intervening message. The guards consume a following plain
notice as a possible restart only after matching the request outcome.
New output, discarded calls or explicit finish evidence distinguish a
new abandonment. A replayed stream disconnect has just one notice.

Two bare notices and two completions alone cannot distinguish two
abandonments from one abandonment, its restart and an early record for
the next request. This holds even if the file grows between notices.
The guards wait for further evidence. Two isolated single notices can
therefore go undetected. A completely absent execution leaves no way
to reconstruct its position from the other channel.

Failed requests break the streak. The following are the observable
patterns for Qwen Code 0.30.6 when another attempt follows. The API and
lifecycle records share an execution ID. A successful transport can
still be abandoned by the client.

| Path | Telemetry order | Retry notices |
| --- | --- | --- |
| Internal retry before opening a stream | API error, error ending | None |
| Exhausted connection reset replay | Same as internal retry | One plain |
| Rate limit before or during streaming | API error before or after error ending | Numbered, then plain restart |
| Stream cut, server replay or stalled tool arguments | Error ending then API error, or interrupted ending alone | One, possibly preserving partial output |
| Media reduction or reactive compaction | Failed request, possibly additional client work | One, sometimes after compression |
| Invalid or empty response in the outer loop | Success ending, API response | Abandonment, then plain restart |
| Output escalation and its nested invalid responses | Success ending, API response | One per retry |
| Output continuation and its nested retries | Success ending, API response | One preserving output |

Fallback, an explicit compression notice and preserved output interrupt qualifying evidence.
A cancellation or terminal error alone supplies no abandonment. Auxiliary
responses marked `timing_excluded` consume no notice and contribute no
API timing or retry evidence, even with the same model and prompt.
Unmarked auxiliary errors and incomplete records can prevent alignment.

When the start and API error identify the same main request, the guards
use Qwen Code 0.30.6's seven-attempt inner loop. Ordinary pre-stream
transport failures, including HTTP 408 and 409, are silent before
exhaustion. Persistent capacity
waits on 429 or 529 can reuse the last attempt. Payload recovery can
bypass this loop. A replay can own a bare notice but cannot own fresh output.
The guards keep possible notice positions and use numbered backoff,
stream failures and abandonment/restart pairs to narrow them. An ordinary
stream interruption still has its own retry immediately after backoff.
Ordinary notices omit both the internal retry budget and the escalation
flag. With sparse records several bare replays can look like silent failures followed
by an empty abandonment and restart. A single escalation can also look
like a replay. The guards prefer a complete abandonment and restart
within a sparse prefix. A plain restart can also represent a separate
nested response without streamed output. If another observed completion
fits that history and contradicts the qualifying streak, the guards
withhold the stop. An early completion alone cannot establish a pair.
A fresh frame where a restart would be required identifies single notices
for the rest of that run. Ambiguity can delay or suppress detection.
With missing or delayed telemetry a nested sequence can still look
identical to two ordinary abandonments. This is best-effort evidence.

For stream errors the guards use the client's default rate-limit codes
429, 503, 1302 and 1305 before considering a statusless rate-limit,
overload or service-unavailable classification. For example, a 529 can
be labelled overloaded and still trigger an ordinary replay. Private
extra codes and provider error details can be invisible to the runner.
If the cause is missing and a silent failure could also explain the
numbered backoff, the guards cannot confirm a match.

Preserved continuations break the streak. Both guards match
completions by position between the last break and the latest announced
attempt. Later completions can expose ambiguity but cannot substitute
for an announced abandonment. An unconfirmed tool
boundary suspends the decision until the two sources agree.

The guards wait for
main-worker tool records to cover delivered results, matching distinct
call IDs when available and counting records when IDs are absent.
A failed tool result alone cannot distinguish a real failure from a
call discarded before execution. A retry discloses discarded calls.
New model output after a result starts a fresh turn. A tool-only message can carry the adapter's
`tool_use` label even when the call never ran. Match its IDs and failed
results to the discard count before carrying a streak forward. Explicit
conflicting provider finish reasons still veto the stop.

Request lifecycles marked as subagent work cannot confirm a stop.
One new response cannot confirm two new retries. The runner pairs
successful lifecycle endings with API responses by execution, model
and prompt. When a request start is available, its identity must agree
with the ending. A known successful ending with a missing API record
reserves its position and breaks the streak. An unmatched start followed
by a new start leaves the order uncertain until a tool boundary restores
alignment. Boolean values cannot supply numeric counts.
The second retry can still be confirmed
when the two responses arrive in separate writes during backoff. A
new thinking stream ends the pending reasoning decision. Visible work
or completion breaks the streak. Without timely matching evidence the
independent idle and deadline checks still apply.

For optional metadata, the runner uses explicit `QWEN_RUNTIME_DIR`,
then `QWEN_HOME`, then `~/.qwen`, with the current checkout's client
project name and session UUID. The project name replaces each non-ASCII-alphanumeric
UTF-16 code unit with a hyphen, so an emoji such as 📁 contributes two.
The runner never searches other projects or reads
client settings to guess paths. Native bootstrap or version differences
can hide evidence. `api_telemetry=unavailable` means no usable API metrics.
There is no built-in model cap. Only explicit limit reasons, telemetry
limits or a verified exact-model operator cap support this detection.
Populated conflicting finish or stop reasons veto it.

Missing telemetry can disable completion-based evidence. Missing live thinking
deltas disable repetition detection. The runner keeps operational counts locally,
without exporting metrics. Client logs, prompts and check output can still be
sensitive. Keep raw evidence private and separate QA from independent acceptance.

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
