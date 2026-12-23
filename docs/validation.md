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
2. Handoff observes the command and matching tool result. It accepts the
   configured command. A bare `make qa` or `gmake qa` also counts when the
   name resolves to that executable on the launch PATH. When they differ,
   the brief requests the absolute command. Use the same PATH in the client
   and avoid shell overrides. Handoff requires a matching result
   with `is_error=false` before completion. Qwen Code 0.30.6 can send just
   the command output on success. When an exit code is present, the last
   code must be zero. Empty results and incomplete shell reports do not
   count. A second result for the successful call makes the evidence
   ambiguous. An edit, write or further shell call in the main stream
   invalidates the pass. The runner compares observed files again before review.
   Shell chains, background runs, missing results and fast checks
   never count. Native events are observations from a trusted client.
   They cannot prove what the model read or authenticate the executable.
3. A successful handoff records `developer_qa_passed` when no additional
   checks were requested. The supervisor does not invoke Make again.
   `checks_passed` counts extra supervisor commands only. A zero here
   is expected. Read the per-attempt record for developer attempts and failures.
4. Codex reviews the actual changes, test cases and warnings. Send any
   correction back to Qwen. Keep routine output out of chat.

## One final session check

An assignment, correction and recovery can each launch a separate runner.
Only Codex knows when the whole session is complete. If appropriate, it
can run `make qa` once and then `make build` once on the combined result.
Use the project's approved build target and respect the stop time.
Report failures and revalidate any subsequent corrections.

An exact `make qa` or `gmake qa` entry in either profile list requires
developer QA on every implementation attempt. Listing it twice does not
schedule another run. Other entries are separate supervisor commands.
`checks` applies per part and `final_checks` applies per invocation.
Keep session-end checks out of both lists. A custom wrapper is a separate
command even if it also invokes QA. For non-Make projects the supervisor
runs the approved argument lists. An investigation has no developer
QA requirement. Only explicitly requested investigation checks run. Review
reported changes. An investigation cannot certify an implementation.

## Fast feedback and write boundaries

Qwen can run `make qa-fast` while developing if the project offers it.
Mention optional quick checks in guidance. Listing a fast check explicitly
in the validation plan schedules an additional supervisor command. It must
precede full QA in the plan and use the same Make executable. That rule
checks the plan order only. During implementation the extra supervisor
command actually runs **after** Qwen has passed full QA. Omit it for the
normal workflow. A standalone lint command listed in the plan is also an
extra supervisor check. Put lint in the project's QA target when possible.
Keep writes out of supervisor checks.

The supervisor compares tracked files, new files visible under project
ignore rules and declared inputs. The snapshot disables the global Git
excludes file. Tracked files remain in scope even when ignored.
For Make plans it detects changes to root Make entry points and simple literal
includes. Include discovery reads regular, nonsymlinked
files of at most 1 MiB and recognizes simple relative paths. Dynamic includes, external tools and ignored inputs
need separate review. List extra checkout-relative dependencies in `protect`.
For planned changes to validation itself use `--inspect-first`, review the
actual changes and reapprove QA. Avoid concurrent writers.
