# Getting Started

Your first goal is a small, observable change in a disposable Git project.
You can skip anything already working. Stuck at **model ID**?
[Find the exact value](providers.md) before you continue.

## Guided setup

Paste this into **Codex** if you'd like help. You can start before installing
the skill. If you prefer to do it yourself, start at [step 1](#1-understand-the-workflow).

```text
Guide me through https://github.com/hirebrianm/qwen-handoff
using docs/getting-started.md. Explain one step at a time.

Start with a read-only inventory of trusted programs and versions.
Tell me what's missing and what's optional. Ask whether I already
have model access. Help me choose a local or hosted provider,
understand costs and identify the exact model ID for Qwen Code
and Handoff. Guide me through private setup without seeing my key.

Use the documented stable installer and readiness check. Offer the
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

You decide what to build, where code may go and when to stop. Your AI
supervisor turns that decision into an assignment and reviews the result.
Qwen Handoff is the skill and local Python tooling that deliver the assignment,
monitor the worker and keep private records.

```mermaid
flowchart TD
  O[Project owner] <-->|Scope and decisions| S[AI supervisor]
  S <-->|Brief and evidence| H[Qwen Handoff]
  H <-->|Launch and events| Q[Qwen Code]
  Q <-->|Prompts and replies| M["Model via local or hosted provider"]
  Q <-->|Edits and checks| P["Project and tests"]
  P -->|Changes for review| S
```

Qwen Code is the development **client**. It asks a language **model** what
to do and uses its own tools to edit files and run the project's quality
assurance (QA) checks. The **provider** runs the model and returns its
answers. Generating those answers is called **inference**. Installing
the client is only the first step. You also need access to a model.

## 2. Check what you need

| When | What you need |
| --- | --- |
| Required on the host | Linux with CPython 3.10+ or macOS with CPython 3.13+, Git and local directory locking |
| Required for supervision | Codex with skills and local command access, plus Qwen Handoff |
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
command -v codex
command -v qwen
```

- Missing or old tools? Install [Git](https://git-scm.com/downloads/)
  and [Python](https://www.python.org/downloads/). Verify the
  [required operating system features](installation.md) with the same Python.
- Use [Codex CLI](https://developers.openai.com/codex/cli/) or a local
  Codex app with [skills](https://developers.openai.com/codex/skills/).
  Start `codex` or open the app and sign in. Expect a conversation where
  you can authorize local commands. App users can skip the `codex` path check.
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

In a terminal, start in a private, empty directory to keep project
files out of this first check. For example, in a fresh shell run the
following commands. If you already have settings, keep them.

```sh
scratch=$(mktemp -d) && cd "$scratch" && qwen
```

Use the [provider guide](providers.md) to choose **one** route, confirm the account
and destination, and record the exact model ID. If the model is missing or
authentication fails, [check the active settings](diagnostics.md#model-and-login-problems)
before continuing. A chat reply alone leaves tool access untested.

## 5. Install and check Handoff

Use the [installation prompt in Codex](../README.md#install-with-codex)
or [install manually](installation.md). Keep the verified release source
for the examples and maintenance. Follow that version's instructions for
commands and features. The default branch may be ahead of the release.

Open a **fresh Codex conversation** and paste the
[read-only readiness prompt](../README.md#check-readiness). Expect one
discovered skill, the matching version and verified files. If missing,
check [registration and duplicates](installation.md#private-installation-and-discovery)
and restart the host. Resolve blockers before launching. Project access
and provider behavior can still be [unverified](diagnostics.md#readiness-before-choosing-a-project).

## 6. Try one change

In a **separate Codex conversation**, review and paste the
[disposable trial prompt](prompts.md#disposable-compatibility-trial)
when ready to authorize inference. Give the verified source location,
launcher and model ID. Agree on a deadline. The trial creates its own
two-file checkout, runs passive assessment and uses Doctor to check local
prerequisites. It needs no extra packages or profile.

Expect **one pass → one deliberate failure → one pass**. Qwen changes the
test to expect `Welcome, Sam!`, reports the mismatch, then corrects the
code. Codex verifies both outcomes and the exact diff. The first blocked
report is intentional only for that mismatch. A denial, missing evidence
or a different failure stops the trial. Preserve the work and
[diagnose the cause](diagnostics.md#diagnosis-by-symptom) before any retry.

## 7. Start your project

Switch to the intended checkout in Codex. [Prepare the project](onboarding.md)
and use the [passive assessment prompt](prompts.md#assess-an-existing-project).
Agree on the baseline, checks and one testable change. No suggested checks?
[Supply your existing commands](../examples/README.md#without-make).
Authorize [one assignment](prompts.md#first-implementation) and review
the result before unattended work. The trial covers only its own
checkout. Follow the [worked example](workflow.md) through delivery.
