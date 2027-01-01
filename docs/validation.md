# Project validation

## Running an approved plan

Agree on full validation, formatting and any separate lint before starting.
Review the tools, scripts, hooks and transitive dependencies. For a named
profile set [verification](configuration.md#validation-compatibility) in
the private user or project file. A project block replaces the common
block. For standalone work put the plan in the assignment. Neither path
requires duplicating worker commands in supervisor checks.

1. Qwen runs each configured developer command directly from the checkout
   root in its own foreground tool call. Add no wrappers, filters, pipes
   or chained commands. Wait for completion, inspect the outcome and fix
   failures within scope. Repeat the plan after
   the last change, including in each correction, repair and recovery.
   Quick checks cannot replace full QA. Report a missing plan as a blocker.
   Continue while fixes advance the assignment within scope and time.
   Preserve work and report blocked if required checks are skipped,
   unavailable, cancelled or still failing without a viable way forward.
   Avoid repeating ineffective approaches.
2. Wait for the last tool result. Call `structured_output` alone in a
   separate turn. When known, begin the summary with
   `QA: N passed, N failed, N interrupted.` Count each invocation of the
   configured full QA command this attempt once. Packages, tests and
   internal stages are separate quantities. A successful `make qa`
   covering 18 packages is one pass. A failure followed by a successful
   rerun gives `QA: 1 passed, 1 failed, 0 interrupted.` If counts are unknown,
   explain the gap. Skip readiness preambles and routine narration.
   Give material changes, findings, limitations, outstanding work and
   required evidence locations. On permission refusal stop immediately
   and put the required refusal prefix first.
   Only an intact leading count line in a sanitized Qwen summary supplies
   automatic claims. A space and opening parenthesis after “interrupted”
   also delimit the counts. Other summaries remain reviewable, subject to
   redaction and truncation. The completion schema is unchanged.
3. The supervisor inspects the complete diff and actual evidence and decides
   whether to accept or request a correction.

## What the runner can establish

Handoff coordinates processes, delivers Qwen's report and reports
recognized refusals. It does not certify developer QA. A worker can
claim success without running anything. A ready report can reach
`review` even then. Tool request counts, shell output and workspace
snapshots do not establish which bytes were tested or which checks ran.
See [outcomes](cli.md#outcomes).

With [native measurements](cli.md#native-measurements) the runner recognizes
the existing direct foreground `make qa` or `gmake qa` convention at the
checkout root, including simple absolute executables. It tracks executions,
successful and failed results, cancellations and ambiguous calls separately.
Require matching terminal status and stream result for success or failure.
Count only applicable calls under the approved plan. The tool outcome
cannot certify individual recipes, final file coverage or unchanged commands
through hooks. Review these independently. Other plans remain reportable
through worker claims and authorized project evidence.

Pipelines, wrappers, background
work and compound commands can hide the actual outcome. Never infer a
pass from the outer exit or erase an established pass because a later
command failed. Retain separately established outcomes. Leave unresolved
calls ambiguous. Avoid counting a worker claim and its matching execution
twice. Keep independent supervisor checks separate.

The private pass field `native.qa_ambiguity` records only fixed counts
for ambiguous Make observations. Each contributes to the first applicable
category below.

| Category | Evidence gap |
| --- | --- |
| `context` | Cannot establish foreground execution at the checkout root |
| `command` | Make QA text appears outside a recognized direct invocation |
| `unmatched_tool` | Missing or unusable matching native tool record |
| `unclear_result` | Missing, repeated or invalid stream result |
| `conflict` | A single valid stream result contradicts native success or failure |

Only the last two categories also count as executed. A matched native
cancellation remains an interruption even without a stream result.
An unreadable sidecar supplies no breakdown. Missing request timing alone
can leave partial QA evidence even when inference counts are unavailable.
These categories cannot establish the cause of a gap or a check's outcome.

If a worker reports 200 passes and one direct `make qa` succeeded, show
one observed pass. Check whether the worker counted tests, packages or
stages. [Count differences](cli.md#native-measurements) flag attempts for
review, even when discrepancies cancel across attempts. A difference alone
neither invalidates verified QA nor establishes misconduct. Other plans
and partial observations require separate evidence.

Qwen Code 0.30.6 can skip a tool requested alongside a completion report.
The client can split one turn into multiple assistant messages when
the output changes from a tool to text and back. The runner checks
complete main requests together between `message_start` and `message_stop`.
Either order triggers attention, even if a later report is valid. Without
the opening frame only calls within a single message can be grouped
reliably. Text, previews and ordinary multi-tool messages do not trigger this rule.
A native refusal takes precedence. No automatic repair, extra commands or
later parts follow. Inspect retained work before a fresh authorized attempt.

## Optional project safeguards

Check effective flags and failure propagation in the project. Handoff
does not police inherited Make flags. A dry run can print the same
output as a real run. Even a zero exit can hide an ignored failure.

Both [example Makefiles](../examples/README.md) include this optional
GNU Make check before any recipes. It inspects the compact flag word
at parse time for an explicit `qa` goal, skipping long options and
assignments. Try `make qa` and confirm the actual checks run. Then try
`MAKEFLAGS=-n make qa` and `MAKEFLAGS=-i make qa` in a disposable copy.
Both should stop with a diagnostic before running a recipe.

```makefile
ifneq ($(filter qa,$(MAKECMDGOALS)),)
qa_flags := $(firstword $(MAKEFLAGS))
ifeq ($(filter --%,$(qa_flags)),)
ifeq ($(findstring =,$(qa_flags)),)
ifneq ($(strip $(foreach f,n i t q,$(findstring $(f),$(qa_flags)))),)
$(error qa requires real execution and failure propagation)
endif
endif
endif
endif
```

A recipe-only check can itself be skipped. This example targets GNU Make
3.81 and 4.x. Review included makefiles, variable overrides, `.IGNORE`,
recipe prefixes, wrappers and transitive checks separately. A project can
still skip tests or hide failures. No generic guard proves their execution.

## One final session check

An assignment, correction and recovery can each launch a separate runner.
Reserve session-wide QA and build for the combined result. For example,
run an approved `make qa` once for an integration risk the individual checks
missed. Run the approved build target separately if QA doesn't already
build the same result. Keep all required and explicitly requested checks.
Follow the skill's
[review guidance](../skill/SKILL.md#review-or-correct) for optional checks
and [scheduling limits](../skill/SKILL.md#schedule-assignments).
Report failures and revalidate any subsequent corrections. Include authorized
checks requested during the assignment in [session time](../skill/SKILL.md#finish-the-session).
An item acceptance can precede final checks. Report unresolved work at a stop.

## Attempts and extra commands

For development an existing exact `make qa` or `gmake qa` entry in
either list takes priority over verification text. The runner resolves
one approved executable, puts the command in each attempt's brief once
and removes it from both supervisor lists. Choose one executable if more
than one is installed. No other target or wrapper gains that ownership.

- `checks` run after each ready part. Append `final_checks` on the last
  part of each invocation. Deduplicate normalized argument lists in order.
  Supervisor-only multi-part profiles require a per-part check. A plan
  in standalone briefs can have final extras. Verification text alone
  works across parts with both lists empty.
- Other listed commands, including fast targets and lint, are separate
  supervisor runs. Existing supervisor-only plans suppress inherited
  worker instructions. Explicit project verification can coexist with
  extras. Avoid duplicating the same work in both places. The runner
  cannot detect duplicates in prose or inside wrappers.
- Verbose supervisor output [limits retained evidence](safeguards.md#native-access-and-validation).
  Confirm the command exit and address consequential gaps independently.
- The first failed supervisor check skips later commands. An eligible
  failure can start a bounded correction. Each repair repeats the
  verification instructions and applicable extra checks. See
  [repair limits](safeguards.md) and [environments](configuration.md#client-environment).
- Investigation and inspection omit worker verification. An explicitly
  validated investigation runs the approved lists as supervisor commands,
  including any full Make entry, without automatic repair.

## Fast feedback and write boundaries

Put optional quick feedback in the approved plan. Check that required
separate lint runs before full QA where the project requires it.
Keep supervisor commands free of development writes. Changes across
a supervisor command stop the batch.

The supervisor compares tracked files, new files visible under project
ignore rules and declared inputs. The snapshot disables the global Git
excludes file. Tracked files remain in scope even when ignored.
For Make entries in the command lists it detects changes to root Make entry points and simple literal
includes. Include discovery reads regular, nonsymlinked
files of at most 1 MiB and recognizes simple relative paths. Dynamic includes, external tools and ignored inputs
need separate review. List extra checkout-relative dependencies in `protect`.
Text alone cannot discover Make dependencies. Preserve relied-on files
with `protect`, including entry points and literal includes.
For planned changes to validation itself use `--inspect-first`, review the
actual changes and reapprove QA. Avoid concurrent writers.
