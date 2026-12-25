# Adoption questions and troubleshooting

## Choosing a workflow

**Do I need a server or GPU?** A separate server is optional. A capable
workstation may run a model locally. GPU acceleration, memory needs and
practical speed depend on the model, context and runtime. The supervisor
requires neither a GPU nor a dedicated inference host.

**Can I use hosted Qwen?** See [providers](providers.md) for an unverified
hosted recipe and a local option. Verify compatibility and data policies.

**Can different projects use different models?** Yes. Each profile can
override the model and trusted launcher. Qwen owns provider selection. Check the effective model,
tool support and permissions for each route.

**What leaves my machine?** A remote inference provider can receive
instructions, supplied context, code, tool results and diagnostics.
Local routing for Qwen does not control Codex, client telemetry or network
access by trusted project programs. Review each separately.

**Do I need a particular language, Make or new tooling?** No consumer
language is required. Keep your existing checks. Use approved verification instructions for [non-Make projects](../examples/README.md#without-make).
A repeatable Make interface gives developers, workers and CI the same
entry points and supports native developer QA.

**What can Qwen access?** Native tools run in the checkout with
[client permissions](configuration.md#client-environment). Briefs cannot enforce file
boundaries. Use a separate environment for sensitive work.

**Can Qwen overwrite my work?** Yes. Review the baseline and keep
[independent backups](diagnostics.md) before delegating. Read the whole
diff and inspect new files even after passing QA.

**Who verifies the work?** Qwen runs the approved verification plan and fixes
in-scope failures. Handoff delivers the worker's report and runs only
explicit supervisor checks. Review actual project evidence independently.
Codex reviews the diff and may run a
single final QA and build for the session. See [validation](validation.md).

**Will an investigation prevent writes?** No. It asks Qwen for findings
under its native permissions. Use passive assessment for initial discovery.
If a tool is refused, review the [operator alert](diagnostics.md#permission-reports)
before resuming.

**Can I use several projects?** Keep distinct checkout-bound profiles and
private state. Use one writer per checkout. Coordinate shared model capacity
and budgets outside the supervisor.

**What does supervision leave to me?** You choose trusted programs,
providers, native permissions and acceptance criteria. This is a cooperative workflow
with process and evidence checks. It cannot sandbox hostile code, guarantee
semantic correctness or substitute for backups.

## Cost and speed

**When do I get a report?** Codex sends an [engineering report](../skill/SKILL.md#finish-the-session)
automatically at session end, including early stops while the host can
respond. Elapsed time includes planning and review. Qwen time sums recorded
worker attempts. Detailed evaluation of Handoff is opt-in.

**How do I read the Codex allowance report?** The [skill](../skill/SKILL.md#codex-allowance-reporting)
shows remaining allowance for each window with a reading at session start
or finish. With no readings, it omits the section. For example, if the host
shows 79% used at the start and 80% used at the end, the final report shows
the following table.

| Window | Start remaining | End remaining | Consumption |
| --- | --- | --- | --- |
| Weekly | 21% | 20% | 1 percentage point |

Concurrent activity on the account may contribute. Known next reset dates
and local times appear below the table. Readings retain their precision,
so 79.25% used becomes 20.75% remaining. “No visible change” can hide
small changes. A reset, possible reset or missing reading prevents a
consumption calculation for that window.

**How much will I save?** There is no guaranteed saving. Delegating
implementation can reduce premium-model work while increasing total time.
Measure a comparable task including planning, review, hardware or service
cost, retries, tool results and corrections. Compare provider usage reports
and applicable input, output and cached-token rates. Shared allowances
cannot reliably attribute consumption to a single assignment.

Model capability, available memory and context size influence the practical
workload. Large prompts cost processing time. Long generations depend on
output throughput. Local contention, hosted latency, repeated discovery,
large tool results and slow validations all add time. Check context usage
and compactions. Give a fresh correction a short list of verified facts,
exact gaps, symbols and regression cases. Avoid replaying transcripts.
Keep required checks. An early delivery can pass tests and still need
a correction to preserve a comment or handle an overlooked case.

For a blocked assignment see [diagnostics](diagnostics.md).
