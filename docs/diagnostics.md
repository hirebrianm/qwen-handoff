# Portable preflight

Run the doctor in a trusted Git checkout. Use the trusted skill location.

```sh
python3 -I -B /path/to/skill/scripts/doctor.py --profile example
python3 -I -B /path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

The doctor uses read-only Git queries. It checks the checkout identity,
HEAD, ripgrep availability, model selection, launcher and any configured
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

Check the tool list in the client's initialization event. For Qwen Code
0.30.6, expect `read_file`, `edit`, `write_file`, `structured_output` and
`mcp__scoped__search`, plus `mcp__scoped__make_qa` only for approved Make QA.
Add only `mcp__scoped__make_qa_fast` when both targets are approved in
order. Doctor checks the pairing in profiles without running Make. The
runner compares any advertised `system/init` tools array to the exact
expected names including structured output. Missing, extra, duplicated
or malformed entries stop the pass. Fast plans also require this array
before assistant activity or completion. Existing plans tolerate clients
that omit the field. Verify discovery manually before relying on any client.
A reported inventory cannot enforce isolation.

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
