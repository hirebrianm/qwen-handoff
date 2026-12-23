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
