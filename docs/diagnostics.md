# Portable preflight

Run the doctor in a trusted Git checkout. Use the trusted skill location.

```sh
python3 -I -B /path/to/skill/scripts/doctor.py --profile example
python3 -I -B /path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

The doctor uses read-only Git queries. It checks the checkout identity,
HEAD, explicit routing files, model selection, launcher and any configured
validation executables.
It never invokes the client or validation commands.
A missing plan produces a warning. Missing prerequisites, invalid external
configuration or identity mismatches produce a nonzero exit.

If a profile fails, verify its version, private permissions and current
[checkout identity](onboarding.md). A profile owns its launcher. Omit
`--launcher` when selecting a profile. Resolve paths outside the project
and check execute permissions. A successful preflight cannot establish
the safety of commands, tool permissions or effective workspace settings.

## Exercise the client

Use a trusted disposable project with your intended Qwen Code configuration.
Confirm the model route, native read and edit operations, a deliberate QA
failure, a successful fix and structured output with fresh developer QA.
Check a real permission denial. The [tutorial](tutorial.md) gives a small
example. Host sandbox approvals and client permissions remain separate.

## Diagnosis by symptom

| Symptom | Action |
| --- | --- |
| Checkout mismatch | Verify the absolute path, branch and profile identity. Reassess the intended checkout. Never create a temporary worktree to bypass a configuration issue. |
| Existing ancestor environment | Verify which provider and settings Qwen itself loads with a harmless probe. Keep shared files intact. |
| QA command denied | Check the native permission for the exact foreground command. Review the project before granting any additional access. |
| Missing or stale QA | Check that the command ran alone from the project root after edits. Check the native error flag and any reported exit code. Repeat QA after any correction. |
| Repeated formatting failure | Inspect the bytes, especially the final newline. Use the project's formatter on affected files, review changes and rerun QA. Stop a repeated loop. |
| Successful QA but no structured completion | Preserve the changes. Verify client support for streamed JSON, partial messages and structured output. Request a focused recovery. |
| No chat updates | Supply `--item`, stream events and have the host post each transition in chat. Do not wait on a whole backlog in one call. |
| Limited telemetry | Review the private pass record and any extra check logs. Missing client telemetry can disable retry detection. |

## Operator recovery

Stop the worker and verify cleanup. Preserve the current files separately.
Compare the baseline and result with `git status --short`, `git diff` and
`git diff --cached`. Inspect new files separately. Reconcile changes
against an independent backup. Git cannot recover uncommitted changes
it never recorded. Avoid automatic resets. Repeat validation after
corrections. See [safeguards](safeguards.md).

## Historical RC3 evidence

Keep any RC3 batch directories private and unchanged. For an old journal
use the matching retained RC3 scripts or extract the verified RC3 archive
privately and set `RC3` to its `skill` directory. Use the original checkout
and branch. From the checkout root preview the exact recorded file.

```sh
python3 -I -B "$RC3/scripts/edits.py" "$BATCH" "$FILE"
```

Only after comparing the preview, current work and a separate backup
may the owner explicitly authorize the same RC3 command with `--apply`.
Stop on conflicts. The current runner neither consumes nor updates RC3 journals.
