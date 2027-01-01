# CLI reference

Version 0.1.2. Run every entry point with `python3 -I -B` and an absolute
path so no bytecode is created in the tree. The runner is
`skill/scripts/run.py`. The helpers are `install.py` at the repository root
and `skill/scripts/config.py`, `assess.py` and `doctor.py` next to the
runner. In an installed copy, replace `skill/` with the installation
directory, for example `"$DEST/scripts/run.py"`.

For parallel `make test`, sequential `make test-profile` and covered QA,
see [development](development.md). The TLS fixtures use an `openssl` executable
on PATH and temporary certificates. They require no network connection.

## Release checks

With `DEST` set to your verified installation, run this
in a **terminal** when GitHub access is authorized.

```sh
python3 -I -B "$DEST/scripts/updates.py" manual
```

Manual mode ignores the automatic preference and interval. It reports
the installed version, latest visible stable version, comparison and
release link when available. “Current version” means equal numbers.
An installation ahead of stable gets no downgrade suggestion. A GitHub
404 means no published stable release is visible to this request.
Repository availability could also explain it. Other failures leave
the result undetermined. A successful manual check remembers the release
without resetting the weekly timer. If history is unavailable, the same
notice may appear later.

The helper is noninteractive. The [upgrade offer](prompts.md#example-upgrade-conversation)
coming in the next release happens in chat only. Terminal output stays the same.

The supervisor uses `automatic` only at [session preparation](../skill/SKILL.md#release-notices).
It prints a notice only for a newer, previously unannounced stable release.
Both modes return zero for a completed check, including an unavailable
lookup. Silence or exit status alone cannot establish currency. Neither
mode requires a project or launches Qwen Code. See [privacy](safeguards.md#release-lookup-privacy)
and [upgrade instructions](installation.md#keeping-qwen-handoff-up-to-date).

## Runner

```text
python3 -I -B /absolute/path/to/skill/scripts/run.py BRIEF.md [options]
```

The runner reads each nonempty assignment file, locks the checkout
and runs from the canonical Git root for the batch. An existing HEAD is required. The
runner never creates branches, commits or publishes. Stdout carries the
published batch events. Progress includes the private batch `dir`. Pass `--help` to inspect options without launching a
worker.

### Options

| Option | Default | Meaning |
| --- | --- | --- |
| `BRIEF` (positional) | required | Private regular UTF-8 assignment file, at most 1 MiB |
| `--next FILE` | none | Repeatable. Next related assignment in a fresh worker context. Give each part an approved plan |
| `--final-check CMD` | none | During development full Make QA belongs to Qwen. Other checks run after this invocation’s last part |
| `--inspect-first` | off | Single part without scheduled checks. Native access stays unchanged. Ends as unverified attention |
| `--investigate` | off | Request findings under native permissions. No developer QA claim |
| `--validate-investigation` | off | Enable explicitly approved supervisor checks for analysis |
| `--context-file FILE` | none | Private absolute UTF-8 facts file outside checkout, 1 to 8192 bytes |
| `--unit LABEL` | batch directory name | Short behavioral label shared by follow-up attempts |
| `--item N` | absent | Positive host plan number, preserved through repairs |
| `--total N` | absent | Known plan size, requires item and cannot be smaller |
| `--milestone TEXT`, `--label TEXT` | absent | Nonblank printable status values up to 80 characters each |
| `--kind KIND` | `initial` | One of `initial`, `correction`, `recovery` |
| `--profile NAME` | none | Named profile under `~/.config/qwen-handoff/projects/` |
| `--launcher PATH` | `qwen` on PATH | Absolute normalized trusted client executable outside the checkout |
| `--legacy-launcher` | off | Operator-reviewed qwen-project wrapper with external storage |
| `--model ID` | required | Qwen Code model identifier. Profiles without reasoning opt-in can inherit it from `user.json` |
| `--reasoning-effort VALUE` | omitted | Request an [approved effort](configuration.md#optional-reasoning-effort) for this batch |
| `--check CMD` | none | Repeatable. During development full Make QA belongs to Qwen. Other commands run as argument lists after each part |
| `--repairs N` | 1 | Supervisor check repairs per part, one of 0, 1 or 2 |
| `--protect PATH` | none | Repeatable. Observe a dependency, freeze it during validated work |
| `--check-timeout S` | 120 | Positive seconds per extra supervisor check, bounded by the batch |
| `--warn S` | 600 | Quiet warning threshold in seconds |
| `--idle S` | 1800 | Quiet stop in seconds, including Git listing silence |
| `--limit S` | 14400 | Positive total batch deadline in seconds |

Item, total, milestone and label are reporting metadata. They do not change
the worker's permissions or the time budget. Avoid sensitive text.
Qwen Code chooses its approval mode for every task. The runner does
not set tool grants, exclusions, approval mode or plan mode.
It supplies a fixed completion rule via Qwen Code's `--append-system-prompt`.
A fixed trailing `-p` reminder names `structured_output`. The brief, guidance
and verification plan stay on stdin.
Keep `--item` and `--unit` stable across corrections and recovery. For a
separately launched follow-up supply a [replacement brief](../skill/SKILL.md#review-or-correct)
as the positional assignment. `--kind` classifies the attempt and
`--context-file` adds facts. Neither replaces any part of the supplied brief.

`--limit` covers preflight after argument parsing, all parts, checks and
automatic repairs. The default leaves the client's time limit intact. An explicit
`--limit` also sends the remaining whole seconds via `--max-wall-time`,
overriding the client setting. Native retries can use the full budget.
The deadline is cooperative. See [timing limits](safeguards.md) and the
[worker and check environments](configuration.md#client-environment).
The host checks [scheduling targets](../skill/references/codex-waiting.md#schedule-the-next-assignment)
before dispatch. Passing a target as `--limit` would interrupt the active batch.

### Selection rules

- Quote each CLI check as a single string, for example `--check 'make lint'`.
  The runner splits arguments with `shlex` and resolves bare programs on
  PATH. It provides no shell expansion. Profile lists use absolute programs.
- A model is required. An explicit `--model` wins over the profile and then
  the `user.json` default. Without a profile, pass `--model` on the CLI.
- A profile with `reasoning_effort_env` must explicitly set `model`.
  When requesting `--reasoning-effort`, omit `--model` or match that ID.
  `run.py BRIEF.md --profile example --reasoning-effort low` requests the same
  value for all parts and automatic repairs. Preserve it on follow-ups
  unless the [remaining work changes character](../skill/SKILL.md#choose-reasoning-effort)
  and the owner permits a choice. Record each request independently.
- A profile owns launcher and validation commands. Omit CLI checks and
  launcher overrides when using it. Inspection withholds configured checks.
  The command line can override the model and add observed inputs.
  [Private routing is retired](configuration.md#native-permissions-and-migration).
  Even empty `--client-settings` or `client_settings` values are errors.
- Put the approved verification plan in a standalone assignment or set
  [private verification](configuration.md#validation-compatibility).
  No matching CLI command is needed. Project text replaces common text.
  Supervisor-only lists suppress common text. Exact `make qa` or `gmake qa`
  in either command list takes priority for Qwen on every development
  attempt. It never adds a supervisor rerun during development.
  Other entries schedule separate checks. See [validation](validation.md).
- `--inspect-first` and `--investigate` are mutually exclusive, single-brief
  modes. Inspection defers formatting and verification. Investigation
  requests findings. To run supervisor checks during investigation, supply
  both `--validate-investigation` and a nonempty approved command list.
  Neither mode restricts Qwen's tools.
  Review changes and require fresh developer QA for implementation work.
- Use trusted external executables. Keep `0 < warn < idle` and positive
  limits. [Review migration](configuration.md#native-permissions-and-migration)
  before upgrading an existing project.

### Outcomes

- `review` and exit 0 mean ready for independent review. The redacted
  `summary` has `summary_source=qwen`. Qwen may omit a required check or
  report success inaccurately. Inspect the diff and actual evidence.
- The runner keeps the first 1,980 characters and a truncation marker
  when a sanitized, whitespace-normalized summary exceeds 2,000 characters.
  For these long `--investigate` reports only, the private batch can also
  hold `findings-PART-ATTEMPT.txt` with line breaks preserved. The pass and
  status carry `findings.status` of `saved`, `truncated` at a UTF-8 boundary
  within 32 KiB, or `unavailable` on storage failure. A saved or shortened
  copy has a `findings.sha256` digest binding the bytes to the original
  directory, attempt, worker session, disposition, preview and delivery
  status. It cannot authenticate the author.
  [Review the private copy](../skill/references/codex-waiting.md#investigation-findings)
  against the exact pass bytes. Short reports and historical records lack
  this field. A shortened historical preview has no retrievable extension.
  Redaction is best effort. Keep these files private with the rest of the
  batch. A blocked result stays blocked.
- `parts_completed` counts finished parts. A development pass without
  extras records `worker_reported_ready`. An investigation without checks
  records `investigation_complete`. `checks_passed` as a pass outcome
  means the applicable supervisor commands returned zero. Its numeric
  field counts successful supervisor commands on that attempt only.
- Each pass lists planned supervisor `commands`. The last attempt's
  `checks_started` counts successful process launches and `checks_passed`
  counts confirmed successes. A nonzero `check_exit` records the observed
  return code, negative for a signal. Only a positive exit produces
  `checks_failed`. An executable launch error gives `check_launch_error`.
  A stop or signal interrupts the attempt. Unstarted commands have no result.
- When present, `truncated_logs` names supervisor logs shortened in this
  batch. The exit still counts. Verify any required evidence missing from
  retained output before acceptance.
- A recorded report has `worker_status` of `ready` or `blocked`. A recorded
  blocked report ends the pass as `worker_reported_blocked`. A permission
  alert takes precedence, even for a valid blocked summary beginning with
  `Permission blocked: TOOL`. The outcome is then `interrupted` and
  `worker_status` can be absent. If `audit_incomplete` is true, retained changes are
  unknown. Inspect the checkout directly.
- On `review`, `qa_evidence` is `checks_only` for supervisor checks or `none`
  without them. Neither confirms worker QA. `tool_requests` counts main
  requests, including calls that might never execute.
- Combining `structured_output` with another tool in the same main turn
  interrupts the handoff, even across assistant messages within the
  streamed turn. No extra checks, automatic repair
  or subsequent parts follow. Review retained edits before recovery.
- A `permission` event signals a native refusal, need for confirmation or
  recognized tool unavailability. Conflicting attribution gives `unknown`. A `tool unavailable` reason does not
  establish which setting or policy caused it.
  Relay it promptly, even without `--item`. The event includes `permission_issue`
  and may include `client_mode`. The batch stops
  without retry. Check the final `attention` record for retained changes.
  See [operator guidance](diagnostics.md#permission-reports).
- `attention` and a nonzero exit cover guard stops, timeouts, check failures,
  blocked reports, interruptions and inspection runs. Partial edits stay in
  the working tree.
- Argument errors exit through argparse with a usage message.
- The batch directory holds `status.json`, per-attempt `pass-*.json`, private
  findings when applicable, check logs and assignment records.
  Create an empty `STOP` file in the batch
  directory to request a stop. Confirm termination before resuming.

With `--item`, worker and check phases emit `progress` events. Status and events include
`progress_line` with the host's local timestamp and zone. The branch describes the verified launch identity,
or `detached-` plus the short commit. A branch change stops the batch.
The host supplies the positive number, optional total and optional activity
label. Reserve #0 for new plan preparation in chat. For standalone research
omit `--item` and `--total`. Show `RESEARCH` in chat from launch through
final review. Supporting research retains its development item's number.
The runner appends the phase to the label. Hosts can
[group routine events for chat](../skill/SKILL.md#report-useful-progress).
With an explicit selection the line includes the requested effort. Status
and pass records then include `requested_reasoning_effort` and
`reasoning_delivery` (`environment`). Neither verifies provider behavior.
The host sends the briefing and [individual acceptance updates](../skill/SKILL.md#report-assignment-outcomes).
A finished worker still requires independent acceptance. A stopped worker
needs review of its reason and retained edits.

The supervisor automatically sends a [session report](../skill/SKILL.md#finish-the-session)
when supervision ends, including on interruption when possible. A batch
can be just part of a session. Batch `elapsed_s` starts after preflight.
Session time includes preparation, final verification and repository review.
Each `pass-*.json` records attempt `duration_s` including supervisor checks.
When available, `qwen_s` measures worker supervision, including setup and
cleanup. Timing starts before process creation, so it cannot prove a launch
or isolate model inference. Sum `tool_requests` for observed main-session
requests. These counts and the native `session` identifier may survive a
missing handoff. `launched` records successful worker creation.
`qwen_started` is Unix time at the start of the measured interval.
`pid` names the runner and `child_pid` identifies the supervised group
leader at the last observation before cleanup. Neither proves liveness
or ownership after interruption. Completion `tokens` records `usage.total_tokens`, which
includes input. See [optional attempt evidence](../skill/references/codex-waiting.md#optional-attempt-evidence)
for generated output, thought counts and edit timing.

The first attempt of each part uses `--kind` (default `initial`). Automatic
repairs use `correction`. A fresh batch can therefore say `initial` for
an existing item. The host reconciles attempts with the brief and review
history, decides acceptance and records available supervisor usage.
See [session performance](../skill/references/codex-waiting.md#session-performance).

Live punctuation repetition reports `repetitive_generation`. Qwen Code
manages retries. See [safeguards](safeguards.md) for thresholds and
[diagnostics](diagnostics.md) for recovery.

### Usage evidence

Pass and status `usage` preserve numeric observations independently of
effort and structured success. The first main result takes precedence
per field over identified assistant messages and cumulative message
updates. Repeated IDs replace earlier counts. Child events and later
results add nothing. Conflicting completions still require review.
`source` describes result availability. `partial` lists fields relying
on stream subsets. Missing fields are unavailable. A bare adapter zero
for output without supporting usage is insufficient.

- `output` uses native `output_tokens`. Treat candidate output as reported,
  since inclusion of reasoning can vary. `reasoning` requires explicit
  `reasoning_tokens`, `output_tokens_details.reasoning_tokens`,
  `thoughts_token_count` or `thoughtsTokenCount`. Conflicting aliases
  cannot supply a count. Qwen Code can derive thoughts internally or
  initialize them to zero. Treat these as native-reported, with possible
  estimates. No supported record independently verifies provider counts.
- `matched_output` and `matched_reasoning` cover compatible pairs only.
  Nested reasoning is included in output. For a separate positive count,
  require input and total to establish inclusion or confirm an exclusive
  output before adding reasoning once. Never use input-inclusive totals
  as generated output. A result without reasoning cannot supply a
  denominator for another message's count.
- [Host accounting](../skill/references/codex-waiting.md#development-batch-accounting)
  aggregates linked records, preserving partial counts and unknowns.
  Older attempts may have only `tokens`. A missing result, legacy extraction
  gap and absent native field are distinct limitations.

### Native measurements

Each authorized launch automatically accounts for its own worker, including
corrections and recoveries. This covers existing, accessible measurement
metadata for that attempt only. It grants no access to other sessions and
changes no settings, collection, network access or permissions. Stream
usage and workspace audits remain independent of native availability.

For a matching standalone Qwen Code 0.32.0 initialization the runner
selects `projects/<sanitized-root>/chats/<session-uuid>.telemetry.json`
under the inherited absolute `QWEN_RUNTIME_DIR`, `QWEN_HOME` or default
`~/.qwen`, in that order. Require owned directories without group or
other write access, a private single-link regular file and no symlinks.
Use trusted local storage outside the checkout. Discard bodies and tool
arguments. During [exceptional silence](safeguards.md#liveness-and-evidence)
read only this sidecar. `--warn` and `--idle` set the advisory and final
limits with a reassessment halfway between them.

After cleanup only, the runner can also scan the same worker's sibling
`<session-uuid>.jsonl` for compression checkpoints. Candidate records can
contain compressed history, transiently decoded and discarded. Only
allowlisted operational fields survive. On macOS and Linux only this file
may have group or other read bits under an owner-only native directory.
Reject extended macOS ACLs on the checked path. Never search other files,
inspect environment files or retain raw records.

Each snapshot is bounded to 8 MiB, 16,384 records and 1 MiB per line.
At most 128 checkpoint details fit the reserved private pass budget.
The two cleanup reads share a cooperative half-second or a tenth of the
remaining batch time, whichever is shorter. STOP takes priority. After
confirmed cleanup the terminal audit goes first. On STOP only the sidecar
can use a tenth of the remaining audit grace within the deadline. Skip
extraction without confirmed cleanup. Inaccessible, changing, oversized
or inconsistent evidence leaves gaps. No polling, retries or new gates.

- Keep `usage` intact. Optional pass `native` contains summary measurements
  or `unavailable`. Match session, canonical root, version, attempt interval,
  main prompt and model. Count distinct request starts, including failed
  requests. Match successful ends and responses by execution ID. Exclude
  children and auxiliary timing. Never equate requests with provider retries.
- [Accounting](../skill/references/codex-waiting.md#development-batch-accounting)
  joins these summaries at report time. Prefer complete stream fields, fill
  gaps with native evidence and keep matched pairs together. Overlapping
  partial counts use the larger observed subtotal per field, never their sum.
  An interrupted stream remains partial even after reconciliation. Generation TPS
  divides matched output by summed positive `generation_ms` in seconds.
  This measures the first to last visible chunk at the client. Neither
  `duration_ms` nor elapsed time measures that window. Effective TPS divides
  applicable output by corresponding positive `qwen_s`. Each coverage record
  gives matched tokens, seconds, attempt count, population and partial status.
- For [QA](validation.md#what-the-runner-can-establish) and edits, correlate
  main stream requests and results with terminal native calls by call ID.
  Use scheduler start plus tool duration for completion. An edit candidate
  needs successful `edit` or `write_file`, positive native diff statistics
  and a retained target change in this attempt's audits. Successful cleanup
  and audit can establish a candidate even for interrupted work. Missing
  usage and auxiliary token exclusions do not invalidate an otherwise
  attributable first request. Gaps in request identity or timing still do.
  `edit.order_clear` distinguishes strictly later shell or unresolved actions
  from possible writes through candidate completion. Ties across targets
  require review. An absent flag supplies no ordering proof. Independently
  verify scope and effect. [Mark unresolved candidates with †](../skill/references/codex-waiting.md#optional-attempt-evidence).
- Accounting keeps native `developer_qa` separate from `reported_qa`.
  The latter sums explicit [worker counts](validation.md#running-an-approved-plan)
  once per linked attempt and gives reporting attempts and partial status.
  Missing claims remain unknown. Never sum the two sources.
  `qa_count_differences` counts attempts where an explicit claim differs
  from the same attempt's complete direct Make outcomes (passed, failed
  or interrupted). It requires a positive execution count and no ambiguous
  observations. Ambiguous or unreconciled outcomes mark direct counts
  partial. Status-only snapshots mark both sources partial and never
  establish a difference. The field is absent when no difference is established.
  Compare the plan and units before interpreting a difference. Neither a
  match nor a missing field certifies QA.
- Optional [`qa_ambiguity`](validation.md#what-the-runner-can-establish)
  counts explain `developer_qa.ambiguous` at each report level. Accounting
  includes them only for a positive total with a valid breakdown for every
  ambiguous attempt. If older records lack detail, check individual attempts.

### Expenditure diagnostics

The existing report exposes optional detail without rereading telemetry.

- `concentration.largest` lists up to five largest measured ordinary
  generations in tokens. `pct` is their share of `tokens` across `requests`
  in the same population, undefined for zero output. Pool the ranks across
  attempts, never average percentages. A generation window is unnecessary.
  Explicit auxiliary output is excluded. Gaps or missing ranks in older
  attempts limit coverage (`partial`). Without any ranks the field is absent.
- `equal_thoughts` counts ordinary responses where native thoughts equal
  output among `positive_pairs` with matched positive output. Native estimates
  can saturate at output. Equality proves neither provider behavior nor
  budget exhaustion.
- For mixed launches, `by_kind` (initial, correction, recovery) and
  `by_effort` (requested level or Default) each group the same launches.
  Each breakdown appears only when its groups differ. Use `output` and
  `qwen_s` with their respective `output_partial` and `time_partial` flags.
  These are reconciled worker totals, which can cover more than ranked
  responses. Never add the two breakdowns or treat execution as elapsed time.
- When both corrections and recoveries occur and all launches are classified,
  `followup` combines those two groups for comparison. It is already included
  in the totals. `qwen_s` and `time_pct` require complete, non-overlapping
  timing and use total worker seconds, including unsuccessful launch setup.
  `output` counts reported tokens for corrections and recoveries.
  `output_pct` is their share of all reported output. Label both as partial if
  `output_partial` is true. Missing numerators and shares with no positive
  denominator are unavailable. Recovery costs can include useful work.

### Context evidence

The same [report](../skill/references/codex-waiting.md#development-batch-accounting)
returns attempt, item, session and cumulative observations. Missing fields
remain unavailable. A partial count describes only the observed population.

- `peak_context` is the maximum consistent input-inclusive total on a
  matched primary response. Cache hits are already included. Neither
  headless output nor the 0.32.0 measurement file verifies served capacity.
  Handoff does not infer a window from model defaults or cumulative usage.
- `request_successes` and `request_failures` count distinct starts with
  corresponding success and error ends. A success needs no usage data.
  `failure_pct` divides errors by successes plus errors. Cancellations and
  interruptions count separately in `request_interruptions`. Unmatched or
  contradictory outcomes leave gaps. Never add API error notices.
- `measured_requests` counts successes with usable output including
  `auxiliary_measurements`, the explicitly timing-excluded subset.
  `auxiliary_tokens` gives their generated subtotal when available. Never
  add it to the client total. `missing_usage` counts successes without a
  response. Invalid measurements can leave unclassified successes.
  Check `coverage_partial`.
  `missing_usage_s` sums non-overlapping intervals inside each worker and
  requires compatible worker timing. When gaps exist, `missing_usage_pct`
  is 100 times that duration divided by the report's full `qwen_s`, including
  workers with no gaps and setup before an unsuccessful launch. It requires
  valid non-overlapping timing for every attempt, classified outcomes and
  every success measured or missing. Status snapshots supply subtotals only.
  This time already belongs to execution and establishes neither waste nor
  compaction.
- `failure_time` uses the union of confirmed error intervals per worker.
  Divide their summed seconds by the corresponding positive `worker_s`,
  including covered workers with zero errors. Exclude snapshots and
  missing or inconsistent worker timing. Its `failures` count gives the
  timed subset. Withhold combined timing for overlapping workers or
  when none of the known errors has reliable timing. An interrupted
  attempt can still supply partial counts and time. These intervals
  may include reusable work.
- `retry_notices` and `fallback_notices` count distinct main-session restart
  messages by UUID. A retry can follow transport failure, continuation or
  context recovery. Hidden SDK retries and context reconstruction cannot
  be counted from this evidence.
- `ttft` gives mean time from native dispatch to first visible content
  over matched responses, including possible queue and network delays.
  It cannot isolate prompt processing. Exclude `timing_excluded` responses
  from primary context, latency and native generation throughput.
- `compactions` combines successful `system/chat_compression` checkpoints
  with explicit `system/chat_compressed` tool recoveries, counting overlapping
  observations once. Ambiguous branches and rewinds invalidate checkpoint
  extraction. Attempt detail preserves trigger, timestamp and count estimation
  flags. Aggregate automatic and manual successes, sum matched before and
  after counts separately and report their signed difference and percentage
  of summed before counts. Mark estimates and partial coverage. No evidence
  means unknown. Never infer failures, duration or expenditure from this data.

## install.py

```text
python3 -I -B /absolute/path/to/install.py COMMAND --dest /absolute/.../qwen-handoff [--apply]
```

- Commands are `install`, `upgrade`, `rollback`, `uninstall` and `status`.
- `--dest` is required, absolute, symlink-free and must end in the exact
  leaf `qwen-handoff` inside an owned private parent directory.
- Preview is the default. `--apply` performs the mutation.
- `--version` prints the skill version and exits.
- Install and upgrade check Git and the Python bindings for process groups,
  non-reaping exit checks and filesystem traversal. Use Python 3.10+ on
  Linux or 3.13+ on macOS. See [installation](installation.md).

## config.py

```text
python3 -I -B /absolute/path/to/skill/scripts/config.py --init [--apply]
```

Prepares `~/.config/qwen-handoff/` outside any checkout. Preview is the
default and refuses unsafe existing state. `--apply` creates only the missing
pieces and never overwrites existing settings. Use `--help` for usage.
See [configuration](configuration.md).

## assess.py

```text
python3 -I -B /absolute/path/to/skill/scripts/assess.py [/absolute/path/to/project]
```

Prints a read-only report with the canonical identity, bounded indicators,
untrusted suggestions and risks. It takes only a directory argument and defaults to the current
working directory. Run it from outside the checkout. See
[onboarding](onboarding.md).

## doctor.py

```text
python3 -I -B /absolute/path/to/skill/scripts/doctor.py --profile NAME [--reasoning-effort VALUE]
python3 -I -B /absolute/path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

Read-only preflight for Python's POSIX prerequisites, checkout identity, HEAD, retired profile fields, model selection,
artifact directory safety, launcher and validation executables. Doctor checks
existing paths without creating directories or testing future writes.
It does not launch Qwen or verify
account, endpoint or effective permissions. A missing plan produces a warning.
Doctor explains development ownership without running or resolving prose.
Its [optional tuning note](qwen-code.md#optional-tuning-for-qwen-code-0320)
does not read provider settings or affect readiness.
For opted-in profiles it lists approved efforts in order when prerequisites
pass and warns otherwise. Supplying `--reasoning-effort` makes approval and
the local binding required for a successful preflight.
An investigation can explicitly schedule separate checks.
Missing prerequisites, invalid external configuration or identity mismatch
exit nonzero. A profile owns its launcher, so omit `--launcher` with
`--profile`. See [diagnostics](diagnostics.md).

## Troubleshooting common errors

| Message | Cause and response |
| --- | --- |
| `specify a nonempty --model or configure a model` | No model was supplied. Pass `--model` or set `model` in the selected profile or `user.json` |
| `a profile owns launcher and validation commands` | Drop `--launcher`, `--legacy-launcher`, `--check` or `--final-check` when using `--profile` |
| `checkout identity does not match the expected profile` | The profile identity is stale. Re-run the assessment after moving, replacing or switching worktrees |
| `checkout is already locked by another writer` | Another batch or writer owns the checkout. Wait for it or stop it, then retry |
| `private routing retired` | Stop and verify the native account, endpoint, hooks and access before [migration](configuration.md#native-permissions-and-migration) |
| `inspection must be a single part without execution` | `--inspect-first` takes no `--next`, `--check` or `--final-check` |
| `validation executable not found` | Resolve the tool to a trusted absolute path outside the checkout |
| Project version rejected | Review native access and use a v2 project profile with the assessed identity |
| `PATH must exclude the checkout and its subdirectories` | Use trusted external tools, including virtual environments outside the checkout |
| `qwen launcher not found on PATH` | Install a compatible client or pass `--launcher`. PATH entries must be absolute |
| `qwen-project is unavailable` | Legacy mode needs the external wrapper on PATH |
| `safe worker cleanup requires waitid with WNOWAIT` | The platform lacks required POSIX facilities |
| `check <n> exit <code>, see check-*.log` | A trusted check failed. Read the private log, fix in scope and rerun |
| `Qwen combined structured_output` | Inspect retained work and any skipped actions. Require a separate report turn on a fresh authorized attempt |
| `Git HEAD or branch changed during batch` | A concurrent writer acted. Preserve edits, review the tree and rerun |
| `stop requested` | A `STOP` file appeared. Confirm cleanup and retained edits |
| `unverified changes require inspection and project QA` | The expected ending of `--inspect-first`. Inspection and QA remain outstanding |
| Native tool or permission denied | Review the client policy and scope. Stop if authorization is insufficient |

Argument validation errors such as `empty check`, `empty assignment`,
`check timeout must be positive` and
`need 0 < warn < idle and a positive limit` exit with a usage
message. Correct the value and rerun.
