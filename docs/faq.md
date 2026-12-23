# Adoption questions and troubleshooting

## Choosing a workflow

**Do I need a server or GPU?** A separate server is optional. A capable
workstation may run a model locally. GPU acceleration, memory needs and
practical speed depend on the model, context and runtime. The supervisor
requires neither a GPU nor a dedicated inference host.

**Can I use hosted Qwen?** See [providers](providers.md) for an unverified
hosted recipe and a local option. Verify compatibility and data policies.

**Can different projects use different models?** Yes. Each profile can
override model and private routing defaults. Check the effective model,
tool support and inventory for each route.

**What leaves my machine?** A remote inference provider can receive
instructions, supplied context, code, tool results and diagnostics.
Local routing for Qwen does not control Codex, client telemetry or network
access by trusted project programs. Review each separately.

**Do I need a particular language, Make or new tooling?** No consumer
language is required. Keep your existing checks. Use approved command
vectors for [non-Make projects](../examples/README.md#without-make).
A repeatable Make interface gives developers, workers and CI the same
entry points and supports authenticated developer QA.

**Does Qwen have unrestricted access?** Scoped sessions offer exact reads,
searchable directories and exact edit grants separately. Search exposes
matching text. Keep secrets outside all grants. Client and program trust
remain necessary. Avoid legacy reads.

**Can Qwen overwrite my work?** An authorized edit can still be wrong.
Creation refuses existing files. Whole replacement needs a separate
grant. [Recovery](editing.md) retains working copies and large rewrites
can stop review. Read the entire diff even after passing QA.

**How is validation independent?** The supervisor verifies required Make
receipts against final workspace state and runs approved commands itself.
Check the plan for per-part coverage. Codex separately reviews correctness
and preservation. Both runs can share the same flawed test.

**Can I use several projects?** Keep distinct checkout-bound profiles and
private state. Use one writer per checkout. Coordinate shared model capacity
and budgets outside the supervisor.

**What does supervision leave to me?** You choose trusted programs,
providers, grants and acceptance criteria. This is a cooperative workflow
with process and evidence checks. It cannot sandbox hostile code, guarantee
semantic correctness or substitute for backups.

## Cost and speed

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
Keep required checks. Count first delivery, passing QA and independent
acceptance separately. An early delivery can pass tests and still need
a correction to preserve a comment or handle an overlooked case.

## Diagnosis by symptom

| Symptom | First safe action |
| --- | --- |
| Missing or duplicate skill | Resolve the discovery link to the managed directory. Check for another registration, then open a fresh conversation or restart Codex |
| Client missing or unexpected tools | Check absolute launcher, runtime PATH, client version and [inventory](diagnostics.md). Stop on any mismatch |
| Endpoint unreachable | Check service readiness, exact base path, DNS, TLS and sandbox network access. Never disable TLS verification |
| Wrong or missing model | Compare explicit model, project and user defaults with provider IDs and enabled account access |
| Shell works but isolated client fails | Check private routing, settings schema and credentials. Ambient shell keys and prior logins do not carry over |
| Private parent refused | Use a new real owner-only directory, 0700, and private 0600 files. Leave shared parent permissions unchanged |
| Desktop cannot create artifacts | Grant access to the specific private external location or choose an authorized private artifact root. Verify from the same launch environment |
| Identity mismatch, move or new worktree | Stop, run passive assessment again, compare actual paths and identities and approve a separate profile |
| Missing tools or targets | Run doctor, check PATH and inspect build definitions before explicitly provisioning tools |
| Manual QA passes only | Compare working directory, clean HOME, PATH, timeout, environment and generated files. Move caches and reports outside the worktree |
| Stale evidence | Inspect the last write, formatter and pending marker. Repeat full developer QA after final edits. Preserve pending evidence |
| Edit denied | Check exact spelling, directory, grants, ownership and protected inputs. Request narrower revised authority if necessary |
| Replacement rejected | Use one unique current anchor with read authority or append. Never simulate whole replacement with a series of deletions |
| Deadline reached | Preserve partial edits and private checkpoint. Obtain explicit resumption authority with a new budget |
| Silent worker | Check current status and progress timestamps. Request STOP and wait for cleanup. Review private logs before a fresh recovery |
| Lock after interruption | Check for surviving processes. Advisory locks release when descriptors close. A leftover filename alone proves nothing. Never unlink a live lock |
| Unintended changes | Stop and preview [per-file recovery](editing.md). Preserve later edits and resolve conflicts manually |
| Upgrade or rollback refused | Verify destination, staging and backup manifests. Keep unexpected data and consult [maintenance](installation.md) before retrying |

See [safeguards](safeguards.md) for guard stops and [CLI](cli.md) for
operator commands. Never paste private logs into an issue.
