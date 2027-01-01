# Adoption questions and troubleshooting

[Ask for help in chat](diagnostics.md#ask-for-help-in-chat) ·
[Browse prompts](prompts.md) · [Look up a symptom](diagnostics.md#start-with-the-symptom)

## Choosing a workflow

**I installed Qwen Code. Why do I need a model?** The client runs tools.
A language model decides which actions to request. You can use a compatible
local or hosted provider, including a non-Qwen model. Give Handoff the
[selected model ID](providers.md), even if the client already has a default.
For missing models, failed login or desktop differences start with
[model troubleshooting](diagnostics.md#model-and-login-problems).

**Do I need a GPU?** No dedicated GPU is needed to use a hosted provider.
For local inference check the model's memory, context and hardware needs.

**Can another AI supervise?** Only Codex has been operationally verified.
Skill discovery alone is insufficient. [Choose an assistant](supervisors.md) and start with the capability check.

**Can different projects use different models?** Yes. Each profile can
override the model and trusted launcher. Qwen owns provider selection. Check the effective model,
tool support and permissions for each route.

**What leaves my machine?** A remote inference provider can receive
instructions, supplied context, code, tool results and diagnostics.
Local routing for Qwen does not control the supervisor, client telemetry or network
access by trusted project programs. In v0.1.2 the
[weekly GitHub check](safeguards.md#release-lookup-privacy) is also
enabled by default. You can [turn it off](configuration.md#automatic-release-checks).

**Why haven't I seen an update notice?** Older installations need an
[upgrade](prompts.md#upgrade-with-approval) to v0.1.2 or later for notices.
Automatic checks run only when preparing authorized development. A failed attempt
also starts the seven-day wait. If allowed, ask your assistant to
[check now](prompts.md#check-or-upgrade-handoff) or [diagnose it offline](diagnostics.md#release-notices).

**Do I need a specific language, Make or AGENTS.md?** No. [Review your project in chat](onboarding.md#onboard-an-existing-project)
and reuse the tools and instructions you already have. A project can have
a complete [verification workflow without Make](../examples/README.md#without-make)
even when passive assessment suggests no commands.

**What can Qwen access?** Native tools run in the checkout with
[client permissions](configuration.md#client-environment). Briefs cannot enforce file
boundaries. Use a separate environment for sensitive work.

**Can Qwen overwrite my work?** Yes. Review the baseline and keep
[independent backups](diagnostics.md#operator-recovery) before delegating. Read the whole
diff and inspect new files even after passing QA.

**Who verifies the work?** Qwen runs the approved verification plan and fixes
in-scope failures. Handoff delivers the worker's report and runs only
explicit supervisor checks. Review actual project evidence independently.
The supervisor reviews the diff and may run a
single final QA and build for the session. See [validation](validation.md).

**Will an investigation prevent writes?** No. It asks Qwen for findings
under its native permissions. Use passive assessment for initial discovery.
If a tool is refused, review the [operator alert](diagnostics.md#permission-reports)
before resuming.

**Can I use several projects?** Keep private state separate. If you use
profiles, bind each to its own checkout. Use one writer per checkout.
Coordinate shared model capacity and budgets outside the supervisor.

**What does supervision leave to me?** You choose trusted programs,
providers, native permissions and acceptance criteria. This is a cooperative workflow
with process and evidence checks. It cannot sandbox hostile code, guarantee
semantic correctness or substitute for backups.

**Why request corrections after passing QA?** Tests may omit a requirement,
run against earlier files or miss a boundary case. Compare the full change
and actual evidence with the [milestone](workflow.md#record-the-decision).

**How do I interrupt or resume?** [Stop now or request a checkpoint](prompts.md#stop-and-resume).
Partial edits remain. Reconcile the checkout and give fresh authorization.

**Who handles Git?** The owner approves local changes to Git state.
The supervisor can make explicitly authorized local commits. Keep pushes,
merges and cleanup under [owner control](workflow.md#deliver-under-owner-control).

## Cost and speed

**How do I control expenditure?** Set provider limits, agree on scope and
a hard deadline, and compare total effort through acceptance. The supervisor's
allowance and worker API charges are separate. A time limit cannot cap
a bill. [Adaptive reasoning](../README.md#adaptive-reasoning) requests an
approved effort level. It cannot enforce a token budget. Where available,
[expenditure diagnostics](cli.md#expenditure-diagnostics) help identify
large generations and compare correction costs in tokens and time.
Older installations may lack these diagnostics.

**When do I get a report?** Expect a [briefing](../skill/SKILL.md#report-useful-progress)
and separate [assignment outcomes](../skill/SKILL.md#report-assignment-outcomes)
even for a single item. In this Codex example the second item needs recovery.

🟡 `PREPARING  ` `11:54 PM` `#0/2` `fix/pagination`

Example Project · Preserve records across pages and reconnects

| Setting | Selection |
| --- | --- |
| Model | `example-large` · Local |
| Start | `abc1233` · Clean · Weekly 21% remaining |
| Developer QA | `make qa` |

| Item | Assignment | Effort |
| --- | --- | --- |
| #1 | Include the last record | Low · Localized boundary fix |
| #2 | Resume after reconnect | High · State spans requests |

Verify full and partial pages and no gaps or repeats after reconnect.
Commit both fixes together, then stop.

🟢 `STARTING   ` `11:54 PM` `#1/2` `low  ` `fix/pagination`

Fix pagination on the final page.

✅ `ACCEPTED   ` `11:58 PM` `#1/2` `low  ` `fix/pagination`

Confirmed the final page includes its last record.

03:20 Qwen · Edit 00:45† · 1,200 tokens · 25.0% reasoning\
8.0 generation TPS · 6.0 effective TPS\
Peak context 24,000\
12 inference requests · 12 succeeded · 0 failed (0.0%) · 00:00 (0.0% of Qwen)\
14 tool requests · 300 thought tokens\
1 confirmed QA pass · First pass · 0 corrections · 0 recoveries

† Recorded edit candidate. Earlier shell activity leaves ordering unconfirmed.

🟢 `STARTING   ` `11:58 PM` `#2/2` `high ` `fix/pagination`

Resume at the next unseen record.

🟠 `RECOVERING ` `12:00 AM` `#2/2` `low  ` `fix/pagination`

The connection dropped before handoff. Only verification remains. Keep the patch unchanged.

✅ `ACCEPTED   ` `12:05 AM` `#2/2` `low  ` `fix/pagination`

Verified reconnects without gaps or repeats. Recovery supplied the missing
handoff with the reviewed patch unchanged. Requested high initially, then
low for verification alone. The initial result omitted reasoning.

| Attempt | Time / Edit | Tokens / Think | Result |
| --- | --: | --: | --- |
| Initial | 02:00 / 00:33 | 500 / Unavailable | Interrupted |
| Recovery | 04:40 / None | 1,500 / 60.0% | Accepted |
| **Totals** | **06:40** | **2,000 / 60.0%‡** | |

10.0 generation TPS · 5.0 effective TPS · Partial generation 1,500 tokens / 150 s\
Peak context ≥80,000 · 1 confirmed automatic compaction · Partial coverage\
Estimated 80,000 → 20,000 · Saved 60,000 (75.0%)\
20 observed inference requests · 19 succeeded · 1 failed (5.0%)\
17 measured · 2 successes missing usage · 00:24 combined\
Failed requests 00:30 / 06:40 Qwen (7.5%) · Partial\
25 tool requests · 900 thought tokens‡\
1 confirmed QA pass · 0 corrections · 1 recovery · First pass\
‡ Partial Think covers 900 thoughts / 1,500 matched tokens.
Only the recovery supplied generation windows and a compaction checkpoint.

After the combined commit and final checkout review, Codex sends the
[session report](../skill/SKILL.md#finish-the-session) separately.

## Example Project · Development complete

**Elapsed 00:12:00 · Qwen 00:10:00 (83.3%) · First-pass acceptance 2/2 (100.0%)**\
**Weekly 21% → 20% · Consumed 1 pp · Batch 2/2 · 2 accepted this session · 1 commit · Clean**

March 3, 2026, 11:54 PM – March 4, 2026, 12:06 AM UTC

Verified both fixes against the regression cases. Recovery preserved the
reviewed implementation. Item 2 requested high initially and low for
verification.

| Item | Effort | Time | Tokens / Think | Result |
| --- | --- | --: | --: | --- |
| #1 Pagination | low | 03:20 | 1,200 / 25.0% | Accepted |
| #2 Reconnect | Mixed | 06:40 | 2,000 / 60.0%‡ | Accepted |
| **Totals** | | **10:00** | **3,200 / 44.4%‡** | **2/2** |

| Measure | Result |
| --- | --: |
| Outside Qwen | 02:00 |
| Generation TPS | 9.0 · Partial 2,700 tokens / 300 s |
| Effective TPS | 5.3 |
| Inference requests | 32 observed · 1 retry notice |
| Request outcomes | 31 succeeded · 1 failed (3.1%) |
| Successful request usage | 29 measured · 2 missing · 00:24 combined |
| Failed requests | 00:30 / 10:00 Qwen (5.0%) · Partial |
| Mean time to first content | 1.2 s · 29 responses, partial |
| Peak context | ≥80,000 |
| Automatic compactions | 1 confirmed · Partial coverage |
| Estimated reduction | 80,000 → 20,000 · 60,000 (75.0%) |
| Launches | 3 |
| Corrections | 0 · 00:00 (0.0%) |
| Recoveries | 1 |
| Edit by attempt | #1 00:45† · #2 00:33, None |
| Tool requests | 39 |
| ‡ Partial Think | #2 900 thoughts / 1,500 matched tokens · Total 1,200 thoughts / 2,700 matched tokens |
| Developer QA | 2 confirmed passes |

† Recorded edit candidate with unconfirmed ordering.

Native-reported thoughts may include estimates. The interruption limits
request coverage. The checkpoint confirms the event. Its before and after
token counts and the resulting reduction are estimates. The supervisor
verified both reported QA passes against the plan. Each pass counts once.

`fix/pagination` at `abc1234` · No outstanding work.

Weekly reset March 6, 2026 at 9 AM UTC. Concurrent account activity may contribute.

## Reading the example

A few missing measurements can span much of a run. For example, if one of
100 successful requests lacks usage and took 90 seconds during 10 minutes
of Qwen execution, the report can show **99 measured · 1 missing · 01:30
(15.0% of Qwen time)**. The percentage needs reliable timing and classification
across all attempts. The request could have been productive.

**Where do the numbers come from?** Effort is the request. Think
is the reported thought share of generated output, which already includes
those tokens. The example combines 300 and 900 thoughts over 1,200 and
1,500 matched generated tokens. If the matched denominator is unknown,
the percentage is unavailable. Neither measure proves provider behavior.
The example uses 150 seconds of matched generation windows per item.
Divide 2,700 matched tokens by their sum for generation TPS and 3,200 by 600 worker
seconds for effective TPS. Time measures worker execution. Edit runs from the first inference request
to the first successful assigned change. A marked time such as `00:45†`
identifies a candidate with unconfirmed ordering. `Unavailable` means
no reliable candidate, `None` confirms no edit and `N/A` means inapplicable.
A tool request alone cannot show whether an edit or QA ran. Zero requires evidence.
`Default` means no requested effort. A client can report output without
reasoning even with explicit effort. See [usage evidence](cli.md#usage-evidence).

**When diagnostics are requested.** Routine reports omit optional gaps.
For example, the following details complete item 2's compaction report.

| Measure | Result |
| --- | --- |
| Successful compactions | 1 confirmed, partial · Recorded automatic checkpoint |
| Failed compactions | Unavailable · No failure event |
| Estimated reduction | 80,000 → 20,000 · 60,000 (75.0%) |
| Compaction time and share | Unavailable · No matched start and end |

**Other compaction outcomes.** These two alternative lines require
independent, authorized confirmation beyond the ordinary 0.32.0 stream.
Never substitute an inference error for a failed compaction.

- Peak context 84,000 · 1 failed compaction · Reduction N/A
- Peak context 24,000 · 0 compactions

**What changes on resume?** Reserve `#0` for preparing a new plan.
Resume [standalone investigations](../skill/references/codex-waiting.md#investigation-findings)
as `RESEARCH`. Supporting investigation keeps the development item's number.
For example, a three-item batch might resume like this.

🟢 `RESUMED    ` `09:15 AM` `#3/3` `fix/pagination`

Pagination and reconnect fixes accepted. The retained timeout patch
still needs `make qa` and independent review. Stop after item 3.

On acceptance show `#3/3` before the summary. The session opening
reports one acceptance and only this session's elapsed and worker time.
The batch includes all three items and their earlier attempts.

**What counts as first-pass acceptance?** If Qwen fixes a failing test
within the initial attempt and the supervisor accepts that work, it counts.
Verified unchanged recovery retains credit. Corrective implementation
or substantive supervisor repair loses it. Unknown history leaves the
rate unavailable. Older reports excluded every recovery. If final review finds a missed requirement,
reopen the original item and count it once when accepted. New authorized
scope gets a new item. Supporting research, inspection and unfinished
items stay out of the first-pass denominator. The table counts accepted
development items over all undertaken, including unfinished ones. With
one corrected acceptance and one blocked item, those results are `0/1`
first-pass and `1/2` accepted overall.

**How much worker time went to corrections?** The
[session summary](../skill/references/codex-waiting.md#session-performance) shows correction
time as a share of total Qwen time. For example, 20 minutes of corrections
in 60 minutes of worker execution gives `00:20:00 (33.3% of Qwen)`.
This covers the whole correction launch, including Qwen's verification.
Time outside Qwen can include planning, review and waiting. It cannot
measure supervisor inference.

**What if the session stops early?** Missing structured completion leaves
the item unresolved. Existing [attempt records](cli.md) and authorized
metadata can still support individual measurements. This example has no
recorded effort, incomplete token coverage and no reliable edit timing.

```markdown
## Example Project · Interrupted

**Elapsed 00:12:00 · Qwen 00:10:00 (83.3%) · First-pass acceptance N/A**\
**Codex usage unavailable · Batch 0/1 · 0 accepted this session · 0 commits · Uncommitted edits**

March 4, 2026 · 9:00 AM – 9:12 AM UTC

⚠️ `INTERRUPTED` `09:12 AM` `#1` `Default` `fix/pagination`

The worker stopped before handoff. The patch awaits QA and independent review.

10:00 Qwen · Partial 800 tokens · Partial 4 tool requests · 1 launch\
Outside Qwen 02:00 · 0 corrections (00:00, 0.0%) · 0 recoveries

Only the first response has usage. Thought counts, edit timing and QA runs
are unavailable. Tool requests cover only the stream before truncation.

`fix/pagination` at `abc1234` · Review retained changes before resuming item 1.
The host offers no allowance readings.
```

**How do I read the Codex allowance report?** The [skill](../skill/references/codex-waiting.md#supervisor-usage)
shows remaining allowance. In the first example the host reported 79% used
then 80% used. Readings retain their precision, so 79.25% used becomes
20.75% remaining. “No visible change” can hide small changes. Complex
comparisons get a table. For example, a confirmed reset and a missed
reading each prevent subtraction even if the balance fell.

| Window | Start remaining | End remaining | Consumption |
| --- | --: | --: | --- |
| Five hours | 21% | 19% | Reset |
| Weekly | 20.75% | Unavailable | Unavailable |

**When should I split a change?** A last-page fix can ship before a
separate reconnect fix if each works independently. Keep a cursor format
change with the reader compatibility it requires. Reuse existing fixtures
and exercise the boundary directly before expanding the test harness.
A missed case in the original scope stays with that item.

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
and compactions. Keep required checks. A passing suite can still miss
a boundary case. Use [independent review](../skill/SKILL.md#review-or-correct)
to group related fixes. Give Qwen the verified facts and regression cases
without replaying transcripts.

For a blocked assignment see [diagnostics](diagnostics.md#diagnosis-by-symptom).
