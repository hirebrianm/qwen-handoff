# Getting Started

Use your AI coding assistant to supervise one small change in a disposable
project. You choose what it may do. Qwen Code makes the edits and runs
the tests. Your assistant reviews both.

Already set up? [Choose an assistant](supervisors.md) · [Connect a model](#4-connect-one-model) ·
[Install Handoff](#5-install-and-check-handoff) · [Try it](#6-try-one-change)

## Guided setup

Paste this into **your coding assistant** if you'd like help. You can start before installing
the skill. To follow the steps yourself, start at [step 1](#1-understand-the-workflow).

```text
Guide me through https://github.com/hirebrianm/qwen-handoff
using docs/getting-started.md. Explain one step at a time.

Check docs/supervisors.md first. If my assistant is unverified,
start with the capability assessment and stop before installation.
Otherwise use an authorized read-only inventory of trusted tools.
Tell me what's missing and what's optional. Ask whether I already
have model access. Help me choose a local or hosted provider,
understand costs and identify the exact model ID for Qwen Code
and Handoff. Guide me through private setup without seeing my key.

Explain any automatic GitHub release checks and how to opt out
before first use. Use the documented stable installer and readiness check. Offer the
disposable greeting trial in a separate session. Then help me
assess my first project passively, review its checks and plan one
small change. Tell me what remains unverified at each step.

Ask first before inspecting personal settings, accessing a project,
running either client, installing, writing or changing Git state.
Never read secrets, environment files or history. Preserve existing
settings and permissions. No worker inference without my separate
approval of model, destination, data, scope and budget. No publishing.
```

## 1. Understand the workflow

Your coding assistant acts as the **supervisor**. A skill gives it
instructions for a particular job. Qwen Handoff adds local Python tools
that deliver assignments, monitor the worker and keep private records.

```mermaid
flowchart TD
  O[You] <-->|Decisions| S["Assistant as supervisor"]
  S <-->|Brief and evidence| H[Qwen Handoff]
  H <-->|Launch and progress| Q[Qwen Code]
  Q <-->|Prompts and replies| M["Local or hosted model"]
  Q <-->|Edits and checks| P[Your project]
```

Qwen Code is the development **client**. It asks a language **model** what
to do and uses its own tools to edit files and run the project's quality
assurance (QA) checks. The **provider** runs the model and returns its
answers. Generating those answers is called **inference**. Installing
the client is only the first step. You also need access to a model.

### Choose your assistant

**Codex** is the only operationally verified supervisor. For Antigravity,
Claude Code, GitHub Copilot CLI or another assistant, start with the
[disposable evaluation](supervisors.md#before-installing) instead of
installing Codex. Continue to live work only after proving the required
capabilities. [Model support](providers.md) is a separate question.

## 2. Check what you need

| When | What you need |
| --- | --- |
| Required on the host | Linux with CPython 3.10+ or macOS with CPython 3.13+, Git and local directory locking |
| Required for supervision | An assistant with skills and reliable local command control, plus Handoff |
| Required for delegation | Qwen Code, one compatible model and provider, approved access and a Git checkout with a commit |
| Recommended for real work | Backups, shared project instructions, repeatable checks and a plan |
| Optional | Make, a private profile, a formal roadmap, local model hardware and reasoning settings |

**Choose where to run the model.** A hosted account needs no dedicated
GPU. Check separate API access and rates even if you pay for a chat
subscription. Local inference can reuse a machine with enough memory
and compute for the model and its context. Budget for electricity and time.
The supervisor has its own usage limits. Retries and corrections can cost
more on either route. Confirm who may receive prompts, code and tool output.
Local inference still leaves supervisor, telemetry, hooks and project
network access to review.

## 3. Install the applications

In a **terminal** outside any project, check existing tools first.

```sh
git --version
python3 --version
command -v qwen
```

- Missing or old tools? Install [Git](https://git-scm.com/downloads/)
  and [Python](https://www.python.org/downloads/). Verify the
  [required operating system features](installation.md) with the same Python.
- **Codex users** can [install and sign in](https://developers.openai.com/codex/cli/)
  using the command-line interface (CLI) or an app with local skills.
  For the CLI, check `command -v codex` and run `codex` in a trusted
  directory. Expect a conversation with local command approvals.
- For a fresh Qwen Code installation, one [official option](https://qwenlm.github.io/qwen-code-docs/en/users/quickstart/)
  uses [Node.js 22+](https://nodejs.org/en/download) and npm in your user account.

```sh
node --version
npm install -g @qwen-code/qwen-code@latest
command -v qwen
```

Expect a trusted executable path. If missing, reopen the terminal and check
the installer's PATH instructions. Avoid aliases and project-local executables.
The latest client may differ from the [versions exercised here](qwen-code.md#required-for-delegation).

## 4. Connect one model

Installing Qwen Code gives you the application. Before sending a task,
choose [where the model runs](providers.md#choose-one-route) and review
cost and privacy. If your model is already configured, keep that setup.

1. **Terminal.** If Qwen Code is closed, run `qwen` once in a private,
   empty directory. Otherwise use the open session.
2. **Inside Qwen Code.** Use `/auth` for a new login or provider, then
   `/model` to select a model. Already signed in? Go straight to `/model`.
   If you need manual settings, use the [provider examples](providers.md).
3. **Confirm the selection.** Record the exact [model ID](providers.md),
   such as `local-code` for the example server. Check the account and
   [destination](providers.md#check-the-effective-route) privately.
   [Empty list or failed login?](diagnostics.md#model-and-login-problems)

## 5. Install and check Handoff

**Before first use.** The unreleased update helper can contact GitHub
once a week by default during authorized development setup. GitHub sees
your connection, including your IP address. No project or model details
are sent. [Opt out before starting](configuration.md#automatic-release-checks)
if you prefer. Installation and readiness checks never trigger a lookup.

Use the [Codex installation prompt](installation.md#guided-installation-with-codex)
or [manual installer](installation.md#verify-the-source). In a disposable
evaluation, follow [your assistant's route](supervisors.md) and reuse the
verified installation. Follow the selected version's instructions.
The default branch may be ahead of the release.

Keep the [setup details](installation.md#keep-for-your-next-conversation)
for a fresh conversation. Activate the skill and paste the
[read-only readiness prompt](prompts.md#read-only-readiness).
Expect one discovered skill, the matching version and verified files.
[Resolve blockers](diagnostics.md) before launching. This check cannot
establish live access.

## 6. Try one change

[Preview the greeting trial](tutorial.md#short-compatibility-trial).
In a separate assistant conversation, supply your setup details and use
the [preparation prompt](prompts.md#disposable-compatibility-trial).
Approve inference separately. Expect one pass, an independently confirmed
failure and a corrected pass. No profile or extra packages are required.

## 7. Start your project

Open your project in the assistant. [Prepare the project](onboarding.md)
and use the [passive assessment prompt](prompts.md#assess-an-existing-project).
Agree on the baseline, checks and one testable change. No suggested checks?
[Supply your existing commands](../examples/README.md#without-make).
Authorize [one assignment](prompts.md#first-implementation) and review
the result before unattended work. The trial covers only its own
checkout. Follow the [worked example](workflow.md) through delivery.
