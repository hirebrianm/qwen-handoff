# Portable preflight

Run the doctor in a trusted Git checkout. Use the trusted skill location.

```sh
python3 -I -B /path/to/skill/scripts/doctor.py --profile example
python3 -I -B /path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

The doctor uses read-only Git queries. It checks the checkout identity,
HEAD, native settings, model selection, launcher and any configured
validation executables, including a dedicated formatter if configured.
It never invokes the client or validation commands.
A missing plan produces a warning. Missing prerequisites, invalid external
configuration or identity mismatches produce a nonzero exit.

If a profile fails, verify its version, private permissions and current
[checkout identity](onboarding.md). A profile owns its launcher. Omit
`--launcher` when selecting a profile. Resolve paths outside the project
and check execute permissions. A successful preflight cannot establish
the safety of commands, tool permissions or effective workspace settings.

## Manual client checks

Before live use in a disposable trusted project, verify the configured client
accepts a plain prompt on stdin, emits newline-delimited `stream-json` with
partial deltas, returns structured results and honors tool exclusions and
workspace trust. Confirm MCP tool availability, optional telemetry formats
and effective output limits for each client and model. No live compatibility
claim follows from the offline tests.

Every attempt requires one `system/init` inventory before assistant,
user, stream or completion events. Expect `structured_output`,
`list_directory`, `glob`, `grep_search` and `read_file`. Implementation adds
`edit` and `write_file`. An approved Make QA plan adds
`mcp__scoped__make_qa` and optionally `mcp__scoped__make_qa_fast`.
The client may also advertise read-only goal status (`get_goal`) and
session context pruning (`prune_tool_result`). Neither is required or
automatically approved. Requests must match the advertised inventory.
Missing required names, duplicates, malformed entries and any other
extra tool stop acceptance. Inspect
the private status and client version before retrying. An advertised list
cannot prove what a client did internally. Verify [routing](configuration.md#client-isolation)
if hooks appear or the model fails to connect.

The client can register other built-ins despite `--core-tools`. The runner
explicitly excludes known extras, including `tool_search` and `task_stop`.
Recheck the list after client or settings changes. Stop and investigate
unexpected tools before authorizing further work.

`--verified-output-limit N` supplies a positive operator-verified token
count solely for abandoned-response detection. It affects no client setting.
An explicit finish reason outranks telemetry limits, followed by a verified
count for an exact selected and reported model match, then the historical
client-specific mapping. Unknown models have no implicit cap. Recheck these
assumptions whenever the model or client changes.

Duplicate object keys, multiple completion events, post-result edits, missing
or blank summaries and invalid supplied turn or usage counts block review.
A missing telemetry sidecar does not invalidate a valid structured report.

## Interpreting a pass

A clean analysis without validation records `investigation_complete` in
the pass and ends in `review` with `qa_passed=false`. Check the actual
vectors and counts for validated runs. An operator summary is a bounded
excerpt (2,000 characters with a truncation indication). Developer QA
success stays concise. Inspect the private developer log for warnings.
Failure excerpts and model output are untrusted even after redaction.
Never publish raw traces or assume arbitrary secrets can be detected.

`tool_requests` counts named assistant requests, including rejected calls.
These counts do not prove success. Compare the final diff, status, QA
receipts and independent logs. Client-side failures can require separate
diagnosis. See [editing](editing.md). Preserve evidence on storage errors.
For a timeout check the phase and deadlines. For validation inspect the
reviewed command and bounded diagnostic. A client exit may reflect routing
or transport. Check private stderr and retry evidence before attributing
a cause. Missing evidence cannot establish why a historical tool failed.

After interruption check the final attention event for retained changes.
An incomplete final audit sets `audit_incomplete`. Treat paths as partial
and inspect independently. Earlier pass records can predate cleanup.
