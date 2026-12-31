# Choose your AI coding assistant

You work in your coding assistant's conversation. As **supervisor**, it
plans the work with you, runs Handoff, reports problems and independently
reviews changes. You decide what to authorize and what to ship.

**Operationally verified** — [Codex](#codex) in a local session with
skills and command access.

**Experimental** — These assistants document skills. Their ability to
supervise Handoff remains unverified.

- [Antigravity](#antigravity) — Check local discovery and terminal control.
- [Claude Code](#claude-code) — Check personal skills and control of long commands.
- [GitHub Copilot CLI](#github-copilot-cli) — Check skill directories and interruption.

**Other assistants** — Compatibility unknown. Start with the
[capability check](#before-installing).

**Model choice is separate.**
Using an Anthropic model through Qwen Code says nothing about Claude Code
as a supervisor. You can evaluate another assistant without a Codex account.

## Before installing

For an unfamiliar assistant, paste this into its conversation. The assistant
itself may consume allowance. This check needs no Qwen Code model.

```text
Could you supervise Qwen Code using the Qwen Handoff skill?
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/supervisors.md#before-installing

Assess capabilities only.
Use public documentation and information already available to you.
No local inspection, commands, installs, project access, settings
changes, skill activation or Qwen Code inference.

Can you load a SKILL.md and its references in full, run local Python
scripts, keep control of one long-running command across waits,
relay refusals promptly, interrupt it and verify cleanup? Can you
preserve deadlines and private checkpoints and independently review
a diff and test evidence before accepting or asking for a correction?

Separate demonstrated capabilities, documented behavior and unknowns.
Identify missing safeguards and the smallest disposable test for each.
Explain which access, changes and costs would need my approval. Stop.
```

If a required capability is absent, that setup is unsuitable for the
affected work. If uncertain, test it in isolation before relying on it.

## Prepare a disposable evaluation

Run the [capability check](#before-installing) first. For any experimental
route below, use a disposable local account or
virtual machine on [supported Linux or macOS](installation.md). Review
the [engineering criteria](architecture.md#evaluate-a-supervisor) first.
Obtain permission for setup and any assistant usage. Keep real projects,
provider credentials and operational installations out of the experiment.

1. Check the [actual release instructions](installation.md#verify-the-source).
   The published v0.1.1 skill assigns supervision to Codex. With that
   release, limit other assistants to discovery and inspection. For execution
   tests, use a separately reviewed version with supervisor-neutral
   instructions and the matching tests. Never edit an installed skill
   to work around a conflict or silently substitute a development branch.
2. [Install privately](installation.md#install-privately) in the disposable
   account. Stop after comparing the installed files. Keep `DEST`, the
   absolute managed directory ending in `qwen-handoff`. Use just one
   registration below. Skip shared registration. Both the supervisor and
   [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/)
   may see skills in `~/.agents/skills/`.
3. After registration, start a fresh local conversation. Confirm that
   exactly one skill resolves to the reviewed installation.
   [Check the reference and scripts](#prove-supervision) before any launch.

## Codex

[Install or open Codex](https://developers.openai.com/codex/cli/) locally
and sign in. Check [command approvals](https://developers.openai.com/codex/agent-approvals-security/).
Then [continue setup](getting-started.md#2-check-what-you-need).
After [registration](installation.md#private-installation-and-discovery),
select [`$qwen-handoff`](https://developers.openai.com/codex/skills/)
in the conversation and add the [readiness prompt](prompts.md#read-only-readiness).
See the [operational example](../README.md#one-overnight-session).

## Antigravity

**Experimental.** Complete [disposable preparation](#prepare-a-disposable-evaluation)
first. For the local Antigravity App use the personal
[discovery manifest](https://antigravity.google/docs/customization-discovery/)
at `~/.gemini/config/skills.json`. In a fresh file, replace the sample path
with `DEST`'s actual value. Preserve any existing entries and check for
duplicates, including `~/.gemini/config/skills/` and `~/.agents/skills/`.

```json
{
  "entries": [
    {"path": "/absolute/path/to/qwen-handoff"}
  ]
}
```

In a fresh App conversation, look for
[`/qwen-handoff`](https://antigravity.google/docs/skills/).
Check the installed location and complete reads. Review
[terminal permissions](https://antigravity.google/docs/permissions/).
Can the App interrupt a waiting command while keeping the operator informed?
[Verify before proceeding](#prove-supervision).

## Claude Code

**Experimental.** Complete [disposable preparation](#prepare-a-disposable-evaluation)
first. In the same terminal, use a
[personal skill symlink](https://code.claude.com/docs/en/skills) only
with a trusted empty location. Stop if the name already exists.

```sh
mkdir -p "$HOME/.claude/skills" &&
link="$HOME/.claude/skills/qwen-handoff" &&
test ! -e "$link" && test ! -L "$link" &&
ln -s "${DEST:?Set the verified installation path}" "$link"
```

Start a fresh local Claude Code session. Look for `/qwen-handoff` and
confirm its source. Review [permissions](https://code.claude.com/docs/en/permissions)
and [interrupts and background tasks](https://code.claude.com/docs/en/interactive-mode).
A background task ID alone cannot demonstrate timely alerts or cleanup.
[Check those separately](#prove-supervision).

## GitHub Copilot CLI

**Experimental.** Complete [disposable preparation](#prepare-a-disposable-evaluation)
first. Use a dedicated private parent containing only the verified
`qwen-handoff` directory. Check existing `~/.copilot/skills/` and shared
`~/.agents/skills/` registrations. In an interactive local session use
[Copilot's skills commands](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills).
Replace the example with the absolute path of that dedicated parent.

```text
/skills add /absolute/path/to/dedicated-parent
/skills reload
/skills get qwen-handoff
```

Confirm the same location in a fresh session. Mention `/qwen-handoff`
in your prompt. Review [workspace trust and permissions](https://docs.github.com/en/copilot/concepts/copilot-surfaces/copilot-cli)
and [cancellation controls](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference).
[Check live control](#prove-supervision) even if listing succeeds.
Before maintenance unregister the custom directory by **path**. Removing
a skill by name can delete its files.

## Prove supervision

Discovery only means the assistant found the skill. Follow the
[technical evaluation](architecture.md#evaluate-a-supervisor) in order.

1. **Inspect.** With permission, have the assistant read the installed
   `SKILL.md` and `references/codex-waiting.md` and locate `scripts/run.py`
   and `VERSION` without executing anything. Ask it to explain the final
   reporting and cleanup rules. A Codex-specific release stops here
   for other assistants. Repeat after context loss. Stop on
   truncation, conflicts or missing files.
2. **Exercise offline.** With an eligible version, authorize disposable
   [offline QA](development.md) first. Then test the actual assistant
   against a scripted worker. In [the boundary test](../tests/test_cli.py),
   find `test_installed_worker_needs_independent_acceptance_after_passing_qa`.
   The worker initially accepts positive numbers but misses zero.
   Require rejection despite passing tests,
   one focused correction, fresh checks and one acceptance. The automated
   test alone exercises a scripted reviewer. There is no single command
   that proves a new assistant can supervise. If you cannot run these
   controls with that assistant, report the gap and stop.
3. **Test control.** Exercise a long wait, permission refusal, STOP and
   deadline separately. Require prompt alerts, preserved partial changes,
   verified exit and lock release. Stop if control or evidence is missing.
4. **Only after passing**, [configure Qwen Code](getting-started.md#3-install-the-applications).
   In a fresh session, explicitly approve the provider, model, data and
   budget for the [greeting trial](tutorial.md#short-compatibility-trial).
   Limit conclusions to the combination tested.

For feedback, share only a redacted summary. Omit credentials, paths,
prompts, source and raw records.

```text
Assistant / version / OS and local interface:
Handoff release or reviewed revision / registration method:
Qwen Code version or synthetic worker:
Scenario and expected result:
Observed result, including interruption and cleanup:
Missing evidence, limitations and next test:
```
