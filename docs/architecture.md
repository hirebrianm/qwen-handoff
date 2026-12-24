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

These decisions govern development and independent review of Qwen Handoff.
They create no conventions for projects that use it. Keep the shared
[contributor instructions](../AGENTS.md) at this repository's root,
outside the installed payload. A client can discover the same instructions
as a reviewer without another copy to maintain.

### Give each decision one owner

Codex owns scope, authorization, review, Git and acceptance. Qwen Code
owns its environment, tools, hooks and access decisions. Handoff owns the
foreground process, checkout checks and communication of observed events.
Copying settings into a private client home or forcing an approval mode
could change the effective account, tool availability or permissions.
That is why private routing and simulated read-only modes were retired.
Investigation describes intent. Only the client and operating system can
enforce access. An observed refusal stops work even if its attribution
is uncertain.

### Deliver the approved plan once

Projects choose their own tools. A private verification block or an
assignment tells Qwen what to format, lint, test and correct. Changing
the plan should cost one text edit. Keeping it out of general guidance
also keeps checks out of investigation and inspection. The legacy full
Make entry selects the worker for compatibility. Other approved commands
are separate supervisor work. Repeating full QA routinely costs time
and can repeat side effects.

Shell text and tool requests cannot establish what ran on the final
files. A client can skip a sibling action when it accepts a report.
That explains the separate completion turn and the removal of command
credit, writer tracking, shell-output heuristics and generic Make flag
and target-order policies. The project can guard its recipes. Handoff
attributes the report to Qwen and records direct supervisor observations.
Codex checks the actual changes and evidence before accepting work.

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
the log. Fresh output rules out both a silent request's ownership of
that notice and a restart. A streamed disconnect must consume a notice.
A numbered wait can have a plain restart. Use Qwen Code 0.30.6's seven
connection attempts only to allow an exhausted replay for an identified
ordinary transport failure. Sparse failures and payload recovery can also
explain plain notices. Recheck these observations on client upgrades.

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

### Evaluate a proposed change

Identify a specific failure or unmet user need. Compare removal, an
existing native capability, a private setting and clearer instructions
before adding runtime work. For a necessary new mechanism, document who
owns the decision, which observation supports it, what happens when that
observation is missing, and the ongoing cost across supported platforms.
Exercise a failing case and a successful control. Independent review
should revisit these tradeoffs if the client protocol changes. Retain
the original failure case when replacing a safeguard.
