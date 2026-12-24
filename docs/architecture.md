# How one assignment runs

```mermaid
sequenceDiagram
  participant C as Codex
  participant H as Handoff
  participant Q as Qwen Code
  participant P as Project
  C->>H: Brief, checkout, item and checks
  H->>Q: Launch with selected verification instructions
  loop Within the approved scope
    Q->>P: Edit, format and run project checks
    P-->>Q: Native diagnostics
    Q-->>H: Native events and refusals
    H-->>C: Item progress
    break Recognized permission refusal
      H-->>C: Alert immediately and stop the batch
    end
  end
  Q-->>H: Separate structured report
  H->>H: Check completion and files, run approved extras
  H-->>C: Worker report or attention
```

[Assessment](../skill/scripts/assess.py) reports visible project hints.
[Doctor](../skill/scripts/doctor.py) checks prerequisites without launching
Qwen. [Configuration](configuration.md) supplies the checkout identity,
launcher, model, guidance, verification and any supervisor commands.

[The runner](../skill/scripts/run.py) holds a checkout lock, starts one
foreground process group and monitors streamed JSON. Each repair gets
a fresh worker context. [Validation](validation.md) explains how Qwen handles QA.
Codex immediately relays native access issues to the operator and groups
routine updates. Codex reviews each item and can verify the combined result
at session end.

The diagram shows development with a worker plan. Qwen runs project
checks with or without Make. Handoff runs only approved separate commands.
An investigation requests findings under normal client permissions and
skips checks unless selected. A worker report can be inaccurate. Only the host can convey
progress to the operator, combine items and decide on session-wide checks.

Batch records live outside the repository. Keep them private. For
interrupted work see [diagnostics](diagnostics.md). For monitoring and
timeouts see [safeguards](safeguards.md).

## Design decisions

Qwen Handoff is a lightweight delegation and supervision tool. Contributors
and reviewers must evaluate each change against these principles. Keep
the runtime independent of language, project, provider and model.

Root [AGENTS.md](../AGENTS.md) is the single source of project instructions.
Codex reads it directly. Qwen Code 0.30.6 searches for both `QWEN.md` and
`AGENTS.md` by default in trusted projects. A custom `context.fileName`
can change discovery. Check that it includes `AGENTS.md` if instructions
are missing. Keep the guide outside the installed payload. Consumer
projects choose their own conventions.

### Give each decision one owner

Codex owns architecture, authorized assignments, independent review, Git
and acceptance. Qwen Code owns its environment, settings, tools, hooks,
permissions, approvals, provider behavior and retry policy. Handoff
coordinates workers, manages process lifecycles, checks checkout identity
and reports observable evidence.

Observe native behavior. Never reimplement client decision policy, override
a decision, substitute tools or enforce a second permission model.
Agree with the owner before changing responsibilities or restoring retired behavior.
Copying settings into a private client home or forcing an approval mode
could change the effective account, tool availability or permissions.
That is why private routing and simulated read-only modes were retired.
Investigation describes intent. Only the client and operating system can
enforce access. An observed refusal stops work even if its attribution
is uncertain.

### Deliver the approved plan once

Projects choose their development conventions and verification commands.
A private verification block or an assignment tells Qwen what to format,
lint, test and correct. Qwen runs full QA after the last edit of each
development part and attempt or reports a blocker. Changing the plan
should cost one text edit. Keeping it out of general guidance
also keeps checks out of investigation and inspection. The legacy full
Make entry selects the worker for compatibility. Other approved commands
are separate supervisor work. Give coherent assignments and group routine
updates to minimize Codex interaction. Repeating full QA routinely costs
time and can repeat side effects.

Shell text and tool requests cannot establish what ran on the final
files. A client can skip a sibling action when it accepts a report.
That explains the separate completion turn and the removal of command
credit, writer tracking, shell-output heuristics and generic Make flag
and target-order policies. The project can guard its recipes. Handoff
attributes the report to Qwen and records direct supervisor observations.
Codex checks the actual changes and evidence before accepting work.
Missing or conflicting evidence proves neither success nor failure.
A protocol violation can interrupt a pass while the underlying QA result
remains unknown.

### Spend supervision only where it changes a decision

A checkout lock prevents competing supervisors. Identity checks catch a
changed checkout. Snapshots expose retained edits and changes to approved
inputs. Use the same post-cleanup observation for the attempt and final
report, and identify unavailable evidence explicitly. Keep STOP and
refusal handling ahead of diagnostics. Optional retry evidence belongs
in the existing event loop with a short lifetime. Continuous scanning,
transcript replay and background services would add cost and expose
private data without proving correctness.

An interrupt during launch or termination must leave the lock in place until
bounded group signaling and reaping finish. Otherwise a surviving
descendant could write during the next assignment.

### Correlate retries by execution order

Only Qwen Code decides when to retry. A retry UUID identifies a notice.
The execution ID joins lifecycle and API records within telemetry.
Neither identifies the matching record on the other channel. Buffering
makes the order in which the runner reads those channels unreliable.

Both guards share an ordered window of main-worker notices and a single
parse of each observed telemetry snapshot. Keep only request metadata.
Filter identified child executions and auxiliary responses by execution ID
before pairing starts and endings. Compression can be marked
`timing_excluded` only on its last record. The client's
`permission_classifier` requests also supply no main-worker retry evidence.

An API error before the lifecycle ending can be silent. HTTP status
cannot prove a replay because provider retry directives are absent from
the log. Fresh output rules out a pre-stream replay or a restart owning
that notice. A replayed stream disconnect consumes one notice. A numbered
wait can have a plain restart. The client's failure category constrains
which notices can match. For sparse events without that category, 429
identifies throttling. It cannot establish whether a retry happened.

Track the possible notice positions in execution order. An outer abandonment
can have a plain restart. Escalation and nested retries each announce once.
Merge equivalent positions, retaining the shortest qualifying streak for
each guard. The first complete alignment bounds the result. Later executions
may expose a conflicting interpretation but cannot supply a missing hit.
Stop only if every complete alignment has two qualifying abandonments.
When records lag, recheck the same window on the existing polling schedule.

The parser uses linear space in the number of request records. For each
execution the matcher can visit up to a constant multiple of the number of
notices in the tool turn. The transport count saturates and only the last
two qualifying responses matter. There is no transcript or background task.

Use tool call IDs to match delivered results across the two streams.
Wait for the retry notification to identify calls discarded before
execution. Their synthetic error results have no corresponding tool log.

#### Why the connection count still matters

In Qwen Code 0.30.6 the main streaming call uses the seven-attempt default
of `retryWithBackoff`. Inner retries emit no ordinary stream notice.
The attempt number in the client's internal logging is absent from the
session lifecycle and API records used here. Stream JSON omits the
transport diagnostic, restart marker and escalation flag. Neither elapsed
time nor the order of file reads can recover them.

Consider a plain retry followed by two retries with fresh thinking
after a tool result. In both cases the log shows connection errors,
one stream cut and two completions meeting the usage threshold. The
[paired regression](../tests/test_retry_protocol.py) varies where the
connection loop ended.

| Observed connection errors | Native sequence consistent with the notices | Decision |
| --- | --- | --- |
| Six ordinary failures | The seventh call opened a stream. Its cut owns the plain notice. Both framed notices abandon distinct completions. | Stop on the pair |
| Seven ordinary failures | Exhaustion can own the plain notice. A partial stream cut can own the first framed notice. The last completion may be ahead of stdout. | Withhold the stop |

Allowing any connection failure to consume a plain notice loses the first
pair. Treating every failure as silent can stop productive work in the
second case. The bound admits another possible interpretation only when
the main request is identified and the failure is an ordinary transport
error. It never proves exhaustion, prescribes a retry, counts toward
either two-abandonment threshold or sets a delay.
Sparse records, payload recovery and persistent capacity waits have
different observable possibilities.

When changing supported clients, recheck the streaming call, inner limit,
event ordering and exposed fields against both cases. Remove this
version-specific constraint when native evidence distinguishes the
histories directly. Document any remaining ambiguity rather than tuning
the count to a provider or reconstructing hidden policy.

### Evaluate a proposed change

Every runtime mechanism has a maintenance cost. Identify a demonstrated
failure or concrete user need. Unsupported scenarios alone do not justify
complexity. Consider deletion, simplification, native capabilities,
configuration and clearer prompts before adding runtime work. For a new
mechanism, document who owns the decision, which observation supports
it, what happens when that observation is missing and the ongoing cost
across supported platforms.
Exercise a failing case and a successful control. Retain the original
failure case when replacing a safeguard. Reviewers must challenge
duplication, unnecessary restrictions and assumptions about native
behavior. Record significant decisions and genuine upstream limitations
here and apply the [release criteria](release.md#acceptance-criteria).
