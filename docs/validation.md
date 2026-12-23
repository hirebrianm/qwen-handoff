# Project validation

## Running an approved plan

Put lint, formatting checks and tests in a repeatable, noninteractive
`make qa`. Return nonzero on failure. Keep formatting fixes in a separate
project command. See the [example Makefiles](../examples/README.md).
Verify the project and transitive dependencies before running them.

```json
{
  "checks": [["/usr/bin/make", "qa"]],
  "final_checks": []
}
```

1. Qwen runs the approved full QA command from the checkout root using
   native `run_shell_command` in the foreground, by itself. It reads the
   client diagnostics, fixes failures and reruns QA after edits. Finish
   with structured output. This applies to every implementation, correction,
   recovery, repair and part.
2. Handoff matches the approved invocation and a result before completion.
   A bare `make qa` or `gmake qa` counts when the name resolves to the
   approved executable on the launch PATH. Otherwise use the absolute
   command in the brief. Shell chains and background requests never count.
   Keep PATH consistent and avoid shell overrides.
3. Codex reviews the actual diff, warnings, tests and project safeguards.
   Send corrections back to Qwen. A missing fresh command stops the batch.
   If success requires an unauthorized edit, preserve work and report blocked.

## What the runner can establish

`review` with `qa_evidence=command_only` means that the client reported
a successful foreground command after observed changes. **It does not
establish that checks ran.** The runner does not repeat the command or
accept the change. Check independent project evidence before acceptance.
A worker summary is a claim. Read [event fields](cli.md#outcomes) before
updating integrations. Never map an unknown result to success.

In a disposable project a phony `qa` recipe containing only `@./check`
ran a script that wrote an external marker and printed `./check`. A second
trial used `MAKEFLAGS=-n` from project `.env`. Qwen Code 0.30.6 reported
identical `./check` content with `is_error=false` both times. Only the
first created a marker. Native settings can also supply environment values
invisible to the supervisor. Run counts measure requests.

The runner refuses known dry-run, ignore-error, touch and question modes
in inherited `MAKEFLAGS` and `GNUMAKEFLAGS` for native QA. This conservative
check covers common compact and long spellings. Support varies by Make
version. It cannot reconstruct the effective flags, shell, executable,
included files or recipe behavior. Review those and any environment
overrides. An ignored error printed on stdout can also be ordinary test
data. Do not infer execution from output patterns.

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

### Stream and freshness limits

The runner requires a main init with a nonblank session ID. Main tool
events and completion must match it. Native QA needs a unique call ID
and matching result with `is_error=false`. Child work cannot certify the
parent. Child refusals still stop work. Observed edits, file or notebook
writes and shell requests invalidate pending and completed evidence.
An optional streamed tool start and its full assistant request describe
one call. A write starts at the first of those records. Only the complete
request can supply a QA command. Even a read preview must agree with
the complete request. Wait for all writes, including child
writes, to finish before starting QA. Closing a write later cannot make
an overlapping command count.

The outer `session_id` and `parent_tool_use_id` identify the origin.
An absent or null parent indicates the main session. A preview in
`event.content_block` and a request in `message.content` use `id` and
`name`. The result uses `tool_use_id`. Repeated origin fields in the
event, message or tool block must agree with the envelope. Redundant
call IDs and tool names in the tool block must agree with the request.
The message's own ID, event UUID, arguments and ordinary metadata are
separate from the call identity.

A writer's result must match the call ID, session and parent context and
carry a boolean `is_error`. A failed operation can finish a write. The
client can omit content for an empty response. When present, use text or
a nonempty list of text blocks. Empty output alone cannot certify QA.
Malformed tool envelopes, padded tool names, incomplete blocks, conflicting
origins, reused IDs, duplicate results and ambiguous completion require
attention. Inspect retained edits before a separately authorized recovery.
The runner ignores ordinary log noise and leaves forwarded text opaque.

The client can project success as plain stdout, including a literal
`Exit Code: 2`. Test counts such as `Cancelled: 0` followed by a pass
count can be ordinary stdout. A native error flag always means failure.
A verbose shell envelope needs a complete successful footer with no execution
error or signal. Some plain output is indistinguishable from a status
report. The runner conservatively rejects a bare `Cancelled` first line,
a standalone `Signal: SIGTERM` line, recognizable interruption reports
and conflicting or incomplete status fields. Quoted diagnostics and
summary counts alone do not establish an interruption. Numeric summaries
such as `Execution Error: 0 (0%)` can include units or other counts.
A command cancelled before execution can still have a request ID. The
client can project exactly the same text and error flag for a cancellation
and for a successful program printing the cancellation message. In that
case the runner withholds credit. Check the native result and project
evidence before deciding whether to authorize another attempt.
The supervisor compares the observed workspace again after the worker.
Stream buffering, unreported writes, unknown tools and transient changes
can evade observation. Trust the client and inspect the actual changes.

## One final session check

An assignment, correction and recovery can each launch a separate runner.
Only Codex knows when the whole session is complete. If appropriate, it
can run `make qa` once and then `make build` once on the combined result.
Use the project's approved build target and respect the stop time.
Report failures and revalidate any subsequent corrections.

## Attempts and extra commands

Exact `make qa` or `gmake qa` in either list belongs to Qwen on every
implementation attempt, even when listed twice. Choose one executable.
An explicit plan governs. A target name or variable assignment never
forces Make. With a non-Make plan the supervisor runs the approved
argument lists directly. A wrapper is a separate command even if it
internally repeats full QA. See the [environments](configuration.md#client-environment).

- `checks` run after each ready part. Append `final_checks` on the
  last part of **each invocation**. Identical normalized argument lists
  run once per attempt, keeping the first occurrence. A multi-part batch
  needs a check at every boundary.
- The first failure skips later commands. An eligible failure can start
  a fresh correction with diagnostics. Repeat full developer QA and the
  entire applicable list, including prior successes and any last-part
  checks. A blocked worker, terminal failure or stop can prevent them
  running at all. See [repair limits](safeguards.md).
- Investigation has no developer QA requirement. Only explicitly approved
  investigation checks run, in plan order without repair. Neither mode
  certifies acceptance.

## Fast feedback and write boundaries

Ask Qwen to run separate project lint first when outside full QA. It can
use `make qa-fast` while developing. If you explicitly list that fast
target, it needs full QA with the same executable anywhere in the
implementation plan and becomes an extra check **after** developer QA.
Omit it for the usual workflow. A separate lint entry adds a supervisor
command after QA. Qwen still runs any required separate lint before QA.
Keep supervisor checks free of development writes.

The supervisor compares tracked files, new files visible under project
ignore rules and declared inputs. The snapshot disables the global Git
excludes file. Tracked files remain in scope even when ignored.
For Make plans it detects changes to root Make entry points and simple literal
includes. Include discovery reads regular, nonsymlinked
files of at most 1 MiB and recognizes simple relative paths. Dynamic includes, external tools and ignored inputs
need separate review. List extra checkout-relative dependencies in `protect`.
For planned changes to validation itself use `--inspect-first`, review the
actual changes and reapprove QA. Avoid concurrent writers.
