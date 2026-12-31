# From discussion to delivery

Suppose an export returns only the first page of records. You want every
record exactly once. Adapt this workflow for a feature that needs design
and review. Your assistant helps compare options and checks the result.
You choose the design, authorize work and control delivery.

For a [small bug fix](prompts.md#small-bug-fix), agree on how to reproduce it
and what should happen. Authorize Qwen Code to fix it, add a regression
test and run the full project checks. Review the diff and evidence together.
Skip a separate design record or roadmap unless the team requires one.

```mermaid
flowchart TD
  A[Discuss and investigate] --> B[Record decision and milestone]
  B -->|Owner authorizes| C[Implement]
  C --> D[Developer QA]
  D -->|In-scope failure| C
  D -->|Evidence| E[Independent review]
  E -->|Focused correction| C
  E -->|Accept| F[Authorized local commit]
  F --> G[Owner review and publication]
  G --> H[Hosted CI and merge]
  H --> I[Verify main and sync]
```

Start with [project onboarding](onboarding.md#onboard-an-existing-project).
These prompts continue in the same conversation after agreeing on access.
[Activate the skill](prompts.md#activate-the-skill) for delegated work.
Stop on a refusal, blocker, cancellation or hard limit.

## Investigate before choosing a design

```text
Discuss exporting all pages. Inspect the existing export
client, tests and service contract in this checkout. How do
other callers detect the end? Compare reusing the existing
iterator with a new pagination loop. Identify unknowns and
failure cases. No writes, commands against the service or
worker inference.
```

Check the answer against the actual contract. If a separate worker
investigation is useful, agree on provider, scope and cost and authorize
the [investigation](prompts.md#first-investigation) explicitly. Native
tools remain available even when you ask for findings only.

The service returns a cursor, a token for fetching the next
page. Only an absent cursor signals the end. Short pages can have
successors. The existing iterator follows cursors and surfaces errors. Reusing it keeps the stop rule in one place.
A second loop would need its own tests and could drift. Confirm the
iterator preserves order and doesn't silently drop errors before deciding.

## Record the decision

```text
Draft a decision for our architecture guide and a milestone
for our existing roadmap. Explain the contract, alternatives
and trade-offs. Show me the proposed text only. No
implementation or delegation.
```

After review, authorize saving just the agreed text.

```text
Save the approved decision in our architecture guide and M1
in the existing roadmap. Link them. Show the diff and stop.
No implementation, worker launch, commit or publication.
```

For example, **reuse the cursor iterator** to preserve server order and a single
termination rule. Defer reconnect support until the resume contract is
known. Record open questions alongside the decision.

```markdown
### M1 — Export every page

- Goal: export every record once, in server order, for a stable dataset.
- Scope: use the existing iterator and output format. Exclude reconnects,
  parallel fetching and service changes.
- Accept: empty input produces no rows. A single page stays unchanged.
  Pages [A], [B, C], [D] yield A, B, C, D. Follow each returned cursor
  even on a short page. Stop at the absent cursor without an extra fetch.
  A second-page error must surface as failure.
- Verify: add a failing fixture for the lost page, check cursor calls
  and exact output, then run make qa after final edits. No live service.
- Stop: pause on a contract conflict or missing evidence. After acceptance,
  stop for owner review before publication.
```

A plan can span sessions. Keep the agreed behavior, scope, status and
remaining decisions in the team's usual tracker. Keep private execution
details and interrupted work in [checkpoints](../skill/references/codex-waiting.md#assignment-checkpoint).
A checked box records a decision. Neither document authorizes a launch.

## Authorize and supervise

Confirm the [baseline and first assignment](onboarding.md#begin-supervised-work),
including provider, model, data, checks, budgets and Git authority.
Replace the sample branch and QA plan with your own. Resolve any existing
branch or pending work first.

```text
Delegate M1 only. I authorize creating feat/export-pages
from the reviewed baseline, worker inference and development
under our agreed limits. Use the approved verification plan.
Include the short page and error regressions. Review the
complete result independently. Stop after acceptance or on a
blocker. No commits or publication yet.
```

The supervisor briefs you and delegates one independently verifiable
behavior at a time. Qwen Code implements, fixes in-scope failures and runs
full quality assurance (QA) after final edits on each development part and attempt. Handoff
monitors execution and relays evidence. **Ready means awaiting review.**

Compare the full diff, new files and actual check results with M1.
A row-count check can pass while an export loses a record.

| Output | Records | Count |
| --- | --- | --- |
| Expected | `A, B, C, D` | 4 |
| Defective | `A, B, B, D` | 4 |

### Focused correction

Independent review should check which records arrived, in which order
and which cursors were fetched. Here B appears twice and C is missing.
Confirm the gap before requesting a focused correction within authority.

```text
I authorize one correction within the agreed scope and
inference budget. Keep M1 and the existing fixtures. Assert
the exact output and cursor sequence. Demonstrate that
replacing C with a second B fails. Correct any
implementation defect, keep the error case and repeat full
QA. Review against every original criterion before
accepting.
```

Recheck affected behavior and evidence. Compare each milestone with
its acceptance cases. Preview the milestone update with verified results and
remaining gaps. Once approved, record it in the team tracker. If project
documentation needs changes, include them in the authorized development
scope and repeat required checks after the last edit.

[One combined QA and build](validation.md#one-final-session-check)
can address integration risks after several accepted items when approved.
Avoid duplicating the same build. See [scheduling and recovery](prompts.md#continue-supervised-work)
for backlog work, deadlines and interruptions.

## Deliver under owner control

Review the proposed files and commit message. Send this only if you approve.

```text
After independent acceptance, stage only the reviewed M1
changes. Check the staged diff and whitespace. Make one
local commit. Report the branch, commit, checks, gaps and
remaining work. Stop for my review. Give me verified
publication commands. Do not push, merge or delete.
```

**Ready to publish?** Ask for guidance after reviewing the local commit.
You keep control of the remote repository.

```text
Walk me through shipping this change one step at a time. Ask
before local or remote access. Confirm the reviewed commit,
branch and destination with me. Explain how I can publish
the branch and open a review. Wait for my result.

Help me verify the required checks on that exact commit
before I merge. After I merge, verify the resulting main
commit, its checks and branch ancestry before suggesting how
I can sync safely and clean up locally. Keep remote
branches. Stop on uncertainty or unreviewed changes. Do not
push, merge, delete branches or change my checkout.
```

The following is an **owner-run example** for `origin`, `main` and a
fast-forward merge. Adapt it to your repository policy. Check the remote,
branch, clean status and exact accepted commit before publishing.

```sh
git status --short --branch
git remote get-url origin
git log -1 --oneline feat/export-pages
git rev-parse feat/export-pages
```

If these match your review, publish the branch.

```sh
git push -u origin feat/export-pages
```

Open a review on your host. Check required continuous integration (CI)
jobs for the exact revision. Resolve failures and review any new changes.
Merge through the approved process only after review and passing checks.
Fetch the result, then verify the pipeline for the **exact main commit**.

```sh
git fetch origin
git rev-parse origin/main
git merge-base --is-ancestor feat/export-pages origin/main
```

The last command must exit zero. A squash or rebase can break ancestry.
Stop on divergence, missing CI, unpublished work or a dirty checkout.
After confirming ancestry and green CI, synchronize and optionally remove
only the completed local branch.

```sh
git switch main &&
git merge --ff-only origin/main &&
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" &&
git branch -d feat/export-pages
```

Keep the branch if safe deletion fails. Never force cleanup. Remote
branches remain unless the owner separately chooses to remove them.
