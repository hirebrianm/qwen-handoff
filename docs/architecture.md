# How one assignment runs

The supervisor is the AI coding assistant applying the [skill](../skill/SKILL.md).
Codex is the only operationally verified supervisor. Qwen Code remains the
sole development and QA client.

```mermaid
sequenceDiagram
  participant C as Supervisor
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
The supervisor immediately relays native access issues to the operator and groups
routine updates. It reviews each item and can verify the combined result
at session end.

The diagram shows development with a worker plan. Qwen runs project
checks with or without Make. Handoff runs only approved separate commands.
An investigation requests findings under normal client permissions and
skips checks unless selected. A worker report can be inaccurate. Only the host can convey
progress to the operator, combine items and decide on session-wide checks.

Batch records live outside the repository. Keep them private. For
interrupted work see [diagnostics](diagnostics.md). For monitoring and
timeouts see [safeguards](safeguards.md).

## Supervisor compatibility

For setup and a first capability check, [choose your assistant](supervisors.md).
One managed installation supplies the instructions and Python runtime.
The supervisor makes decisions and communicates with the operator. The
runtime has no host selector. Check [discovery](installation.md#private-installation-and-discovery)
separately from permission to launch a worker.

[Antigravity](https://antigravity.google/docs/skills/),
[Claude Code](https://code.claude.com/docs/en/skills) and
[GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
document skill support. All three await practical validation. Antigravity's
24,000-byte preloaded body and 800-line or 46,080-byte file reads inform
our offline size checks. Fitting a read proves neither retrieval nor compliance.

### Evaluate a supervisor

1. Use a disposable home, installation and checkout on a
   [supported system](installation.md). Confirm one trusted skill in a fresh
   session. Check precedence, sibling script access and reference retrieval
   before use and after context loss. Check that setup alone launches nothing.
2. Run [offline QA](development.md) first. Use the synthetic boundary case
   in [the runner tests](../tests/test_cli.py) as a control. Developer QA
   passes while omitting zero. Require independent rejection, a focused
   correction under the same item, fresh QA and one acceptance. A scripted
   reviewer exercises the runtime only. Repeat through the actual host with
   a synthetic client and explicit permission for any host inference.
3. Exercise a wait beyond a host yield, a refusal, STOP during work and a
   hard deadline. Require prompt notices, continued control of one process,
   verified group cleanup, lock release and private retained changes. Recover
   only with fresh authority. Check checkpoint identity, original deadlines
   across yields, requested effort, outcome notices and weighted totals.
   Confirm missing quota data stays unavailable. Block work that depends
   on an unobservable limit or any missing safeguard. Switching supervisors
   mid-session is outside scope.
4. Only with separate inference approval run the
   [disposable trial](tutorial.md#short-compatibility-trial) in a fresh session.
   Report host, version, OS, registration method, client version, scenarios,
   expected and observed outcomes, limitations and untested capabilities.
   Share no private paths, prompts, settings or raw records.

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

### Keep release awareness outside the worker

The supervisor already knows when a new development session starts,
which network actions are allowed and whether a deadline leaves room.
Only its [preparation instructions](../skill/SKILL.md#release-notices)
call the optional [helper](../skill/scripts/updates.py) automatically.
No runner, passive check or installer calls it. A direct CLI invocation
cannot determine host authority. Supervisors must skip restricted work.

Use GitHub's [latest published full release](https://docs.github.com/en/rest/releases/releases#get-the-latest-release).
GitHub uses release metadata and commit creation time. Its choice need
not be the largest numeric tag. Validate publication, repository and
stable tag locally. Compare numeric components and construct the link.
Never use remote descriptions as instructions. A short-lived isolated
Python process bounds DNS and the whole response because a socket
timeout alone cannot bound slow streaming.

Hold a separate nonblocking directory lock through the lookup. Atomically
record the attempt before contact and the highest announced version before
returning a notice. This favors avoiding duplicate requests and notices.
Interruption after recording can lose a notice. Only the host can confirm
delivery. [Manual checks](cli.md#release-checks) remain available.
Installer manifests establish local integrity. They cannot distinguish
private and released revisions with equal versions.

### Supervise with minimal interference

Help the supervisor delegate, preserve knowledge, observe results and recover
efficiently. Reuse existing authority, project conventions and applicable
evidence. Avoid routine approvals, per-project exceptions and repeated discovery.
Keep ordinary work lightweight and scale preparation and review to demonstrated risk.

Prefer an observation when the supervisor can decide safely. A large workload
or unusual event alone establishes no danger. Treat engineering failures as
opportunities for in-scope correction. Stop promptly where continuing could
violate authority, lose work, compromise process ownership or invalidate required
evidence. Preserve recoverable work and distinguish a known failure from a gap.

Keep permission, process completion, observed behavior, verification and independent
acceptance separate. Report material uncertainty without routine noise.
Absent explicit constraints, consumption and utilization inform judgment without
setting targets or stop conditions.

Choose the smallest cohesive implementation. Reuse abstractions, tests
and settled decisions. Reassess material growth against actual requirements
and explain necessary complexity. Keep consequential coverage. Size,
correction counts and engineering preferences alone never create gates.

### Give each decision one owner

The supervisor owns architecture, authorized assignments, independent review and
acceptance. In this repository, Codex handles authorized local Git work.
The owner handles merges, pushes, tagging and publication under the
[branch management policy](development.md#branch-management).

Qwen Code owns its environment, settings, tools, hooks,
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

### Temporary reasoning delivery

The supervisor chooses an [authorized effort](configuration.md#optional-reasoning-effort).
The selection holds for the whole invocation. On separate corrections
or recoveries the supervisor may reassess materially different remaining work
within the same authorization. The runner records the request and sets
one child environment variable.
Offline Qwen Code 0.32.0 trials confirmed transmission on a compatible route.
Native resolution can still change the value. Handoff cannot certify it.
Use this temporary mechanism only for private work with an operator-approved
project profile pending [Qwen Code issue #22667](https://github.com/QwenLM/qwen-code/issues/22667).
Once strict native forwarding is verified, retain the flag, selection guidance
and request evidence. Replace environment injection with the native argument,
retire the project binding checks and migrate approvals explicitly. Never
retry a rejected selection through a different mechanism.

### Numerical reasoning budgets (proposal)

Handoff selects requested effort only. A numerical thinking budget is a
separate control. Keep today's behavior as the default through these stages.

1. **Observe.** Use [expenditure diagnostics](cli.md#expenditure-diagnostics)
   to compare similar accepted assignments, including corrections and recoveries.
   A cluster of large responses cannot establish a budget limit.
2. **Verify native support.** Before delivery, independently check a supported
   per-invocation integer override, precedence, concurrent isolation, tool turns
   and compaction. Verify the provider and model honor it independently of
   effort. Never substitute maximum output or swap shared settings.
3. **Evaluate.** With authorization, repeat comparable work under controlled
   conditions. Compare total cost and time to independent acceptance while
   preserving correctness, QA and structured completion. Slower hardware
   alone does not justify reducing reasoning.
4. **Offer optional profiles.** Keep model-specific effort names and authorized
   numerical choices independent. Allow recommendation-only review without
   changing requests.
5. **Consider bounded adaptation.** Require operational evidence of benefit
   and separate opt-in before automatic selection. Stay within the operator's
   approved choices for that model. Retain recommendation-only evaluation.

**Stage 2 remains open.** Qwen Code 0.32.0 rejected `--thinking-budget` and
`--reasoning-effort` in headless trials. On a synthetic OpenAI-compatible
chat route, a fixed `generationConfig.extra_body.thinking_budget` reached
the wire as an integer. Two concurrent invocations sharing settings kept
their environment substitutions separate but sent **strings**. A tool
turn preserved the values. Automatic summarization disabled thinking and
omitted the fixed budget. The next main request carried the summary and
restored the integer for structured completion. Scripted responses test
serialization only.

There is no universal precedence. The generic route could send both effort
and budget. The [DashScope adapter](https://github.com/QwenLM/qwen-code/blob/v0.32.0/packages/core/src/core/openaiContentGenerator/provider/dashscope.ts)
resolves competing fields by model family and layer. On tiered models
an explicit effort beats a budget in the same layer. The
[request pipeline](https://github.com/QwenLM/qwen-code/blob/v0.32.0/packages/core/src/core/openaiContentGenerator/pipeline.ts)
can reduce a Qwen4 budget to leave room for the answer. A maximum output
limit alone did not select a thinking budget.

Require a supported, invocation-local integer option with explicit conflict
and unsupported-route errors, documented treatment of internal requests
and observable effective values after any clamping. Verify it across
tool use, compaction and completion before considering delivery. Keep
provider settings and server behavior outside Handoff.

### Deliver the approved plan once

The runner owns recurring safety, scope, completion and direct QA rules.
The supervisor supplies task-specific evidence and acceptance cases. Preserve the
provided brief and private guidance verbatim within existing input limits.
Rewriting free text to deduplicate it could remove an important exception.
Projects choose their development conventions and verification commands.
A private verification block or an assignment tells Qwen what to format,
lint, test and correct. Qwen runs full QA after the last edit of each
development part and attempt or reports a blocker. Changing the plan
should cost one text edit. Keeping it out of general guidance
also keeps checks out of investigation and inspection. The legacy full
Make entry selects the worker for compatibility. Other approved commands
are separate supervisor work. Give coherent assignments and group routine
updates to minimize interruptions. Repeating full QA routinely costs
time and can repeat side effects.

Compaction can omit delivery instructions from the summarized assignment.
Append only the fixed completion contract to the native system prompt,
scoped to finishing the task because [internal summarization](qwen-code.md#required-for-delegation)
can share that prompt. The trailing invocation reminds the worker of the tool
after the stdin assignment. Neither instruction ensures compliance. Native schema
validation remains mandatory even for JSON-shaped assistant text.

Shell text and tool requests cannot establish what ran on the final
files. A client can skip a sibling action when it accepts a report.
That explains the separate completion turn and the removal of command
credit, writer tracking, shell-output heuristics and generic Make flag
and target-order policies. The project can guard its recipes. Handoff
attributes the report to Qwen and records direct supervisor observations.
The supervisor checks the actual changes and evidence before accepting work.
Missing or conflicting evidence proves neither success nor failure.
A protocol violation can interrupt a pass while the underlying QA result
remains unknown.

### Deliver investigation findings privately

The compact preview alone discarded evidence beyond its cutoff. Keep
[long investigation findings](cli.md#outcomes) separate from status and
accounting. A 32 KiB UTF-8 prefix fits the existing 64 KiB private reader,
even when JSON escaping would expand the text. It also fits a single
46,080-byte read, though many short lines can require several ranges.
This bounds storage per long report without restricting worker execution.

Retain only the sanitized structured summary. Investigations also filter
quoted credentials, common home paths, private key blocks and control
characters. Redaction is incomplete. Keep the entire batch private.
Create the file exclusively with mode 0600 in the original private directory
and verify the write before recording its digest. Interruption can leave
an unreferenced file. Never reuse it. The reader requires the unchanged
private pass and original directory. A same-user writer could forge both
records. Review [untrusted claims](../skill/references/codex-waiting.md#investigation-findings)
independently. A failure to retain findings changes only the evidence
available for review.

### Preserve decisions across batches

A development batch spans one or more supervision sessions. Runner
invocations provide attempt evidence. The host gives each requested
deliverable one stable position and records its review decisions in a
[private batch index](../skill/references/codex-waiting.md#development-batch-accounting).
Preparation and routine review consume no positions. An explicit selection
preserves both progress counters on resume without coupling new work to
a checkout or branch. Missing history stays visible.

Keep contextual findings in the existing [item notes](../skill/references/codex-waiting.md#assignment-checkpoint).
The runner never auto-loads either checkpoint. The checkout lock serializes
cooperative updates. Comparing reviewed bytes detects intervening changes.
Neither a saved record nor a ready report conveys authority or acceptance.

### Report at assignment and session boundaries

The host chooses authorized [branch names](../skill/SKILL.md#name-a-development-branch),
records session boundaries, commits and review outcomes, and communicates
the [briefing and updates](../skill/SKILL.md#report-useful-progress).
Group routine events only. Each independent acceptance merits its own
message before the session summary, even for a single item.
[Accounting](../skill/scripts/accounting.py) derives session and cumulative
results from the same private attempts and decisions. It cannot verify
chat delivery or decide when engineering work is complete. Measure active
supervision from preparation through final verification and repository
reconciliation. Keep elapsed time and allowance observations session-local.
Report first-pass implementation quality separately from operational reliability.
Reuse comparable baseline evidence with its revision and environment. Expand optional verification only for
a material decision. Project checks and independent acceptance still apply.

Effort delivery and observation are independent. The Qwen Code JSON
adapter examined for this integration projects candidate counts to
`output_tokens` and aggregates them across models at completion. It can
initialize empty usage with zeros and omit thoughts even when internal
telemetry exists. Candidate counts may include reasoning or exclude it.
A client aggregate may include internal work. Do not promise provider
billing accuracy, main-agent isolation of that aggregate or complete
retry coverage. Preserve [matched evidence](cli.md#usage-evidence) and
unknowns. Avoid text estimates, additional requests and polling.
Keep notification and allowance preferences with the host.

Accounting belongs to the authorized launch. The [native adapter](../skill/scripts/native.py)
uses main worker initialization to select the exact [measurement files](cli.md#native-measurements).
Only the sidecar supplies live completion evidence, at exceptional
[inactivity boundaries](safeguards.md#liveness-and-evidence). A per-launch
switch would add a supervisor decision without improving attribution or
granting access. Only that worker's measurements are in scope. The private
pass remains authoritative. Reporting reuses it even if a late flush or
unsupported format left gaps. Never enable logging, retry a worker or
inspect other sources to fill them.

The standard 0.32.0 headless adapter only announces selected automatic
recoveries. A successful summarization request can still be rejected by
the client. Keep [context observations](cli.md#context-evidence) separate
from compaction outcomes. After cleanup the runner can transiently decode
that worker's successful compression checkpoints. Retain only operational
metadata. Rewinds or unsafe protection leave gaps. Checkpoints and notices
never update the live activity clock or predict retries.

Request lifecycle IDs bind generation windows to responses and errors to
their own intervals. Count overlapping failures once in worker time.
A failed request can leave reusable context. Its duration alone cannot
establish lost work.

The headless scheduler reports terminal tool calls with separate execution status and
timing. The log timestamp can follow a whole group of tools. A successful
shell tool can still hide an inner failure. Keep those observations separate
from project verification and acceptance. Never reconstruct command semantics
or infer assignment scope from a retained path.

### Spend supervision only where it changes a decision

An advisory checkout lock excludes cooperating supervisors. Identity checks catch a
changed checkout. Snapshots expose retained edits and changes to approved
inputs. Use the same post-cleanup observation for the attempt and final
report, and identify unavailable evidence explicitly. Keep STOP and
refusal handling ahead of diagnostics. Use the foreground stream for progress,
tool boundaries and structured results. Avoid general transcript inspection or a separate monitor.

Size alone is a poor proxy for resource pressure. Stream Git names and file
content. Keep path metadata and fingerprints for complete comparisons.
Use the shared deadline and stop on incomplete reads, unsafe traversal or
resource failure. Bound diagnostic storage separately from successful execution.
See [operational limits](safeguards.md#native-access-and-validation).

An interrupt during launch or termination must leave the lock in place until
bounded group signaling and reaping finish. Otherwise a surviving
descendant could write during the next assignment. Sharing the existing
lock descriptor with the supervised child also covers abrupt runner loss
while a copy survives. Use only the existing read-only checkout descriptor. A saved PID is diagnostic only. Automatic signaling
on resume would risk an unrelated process after PID reuse.

### Leave internal retries to Qwen Code

The owner retired predictive retry supervision. Reasoning-only and
output-limit termination depended on joining stream notices with
asynchronous client records. Compression, interrupted streams and
configurable backoff can produce similar notices for different reasons.
Matching them required assumptions about hidden client and provider
decisions. It could interrupt productive work or miss repeated failures,
and each client change increased maintenance cost.

Do not infer retry state from HTTP status, token counts, notification
sequences or assumed exhaustion thresholds. A native restart can separate
tool turns for completion checks. It says nothing about whether to stop.
Do not reintroduce predictive retry supervision without a future
owner-approved architectural decision demonstrating a compelling need
and reliable observable evidence.

Use the existing monotonic deadline for every batch. The four-hour
default gives a healthy worker time to continue after the two-hour
warning while bounding continuous activity. Enforce the default in the
supervisor so it cannot override a shorter client setting. An explicit
`--limit` also sets the native wall time for each launch. Preflight,
parts, approved checks and corrections share the time. Internal retries can consume it all. Separate launches
need a host-managed remaining budget. STOP, cancellation, refusal,
inactivity, observable punctuation repetition and checkout safeguards
remain independent of retry policy. See [safeguards](safeguards.md).

### Operational comparison baseline

For future comparable sessions retain this aggregate reference from the
M16–M23 retrospective. Of 16 assignments and 42 launches, one assignment
passed first review. The 23 corrections consumed 3:48:13 (40.5% of worker
execution) and 713,571 reported generated tokens. Twelve factual corrections
took 1:25:30. Nine corrections were second or later attempts at correction.
These subsets can overlap. Of 39 readiness summaries, 34 reached truncation.
Only 5 of 47 QA observations had direct confirmation.

Compare similar assignments through independent acceptance. Include initial
work, corrections and recoveries. Pair elapsed time and worker execution with
reported output, measurement gaps and the defects found in review. A shorter
first attempt can cost more overall if it needs another correction. Keep
unfinished work visible and separate changes in requirements from defects.
Use these observations to improve the next brief. They do not measure
savings or trigger a timeout, effort change or automatic retry.

### Evaluate a proposed change

Require a demonstrated need for runtime complexity. Document who owns
each new decision, the evidence supporting it and what happens when that
evidence is missing. Consider simplifying existing behavior first.

For a proposed mandatory restriction identify the concrete harm and evidence
that intervention is necessary. Compare existing protections, removal,
simpler native behavior and supervisor review. Choose the least disruptive
adequate response. Justify any threshold against realistic workloads.
Consider portability, large checkouts, unattended work, visible consequences,
recovery, configuration and ongoing maintenance. Apply this judgment in
ordinary design and review without a separate approval step.

Exercise a failing case and a successful control. Retain the original
failure case when replacing a safeguard. Reviewers must challenge
duplication, unnecessary restrictions and assumptions about native
behavior. Record significant decisions and genuine upstream limitations
here and apply the [release criteria](release.md#acceptance-criteria).
