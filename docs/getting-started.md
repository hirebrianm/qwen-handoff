# Getting Started

Use your AI coding assistant to supervise one small change in a disposable
project. You choose what it may do. Qwen Code makes the edits and runs
the tests. Your assistant reviews both.

[I need help](diagnostics.md#ask-for-help-in-chat) · [Find my model ID](prompts.md#find-my-model-id) ·
[Try one change](#6-try-one-change)

## Guided setup

Open a conversation in your **AI coding assistant**. No skill is needed yet.
[Need an assistant?](#3-install-the-applications) If you already sent the
README prompt, continue that chat. Otherwise paste this message.

```text
Guide me through setting up the Qwen Handoff skill.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/getting-started.md

Check my assistant's compatibility first.
If unverified, guide me through the capability check
and stop before installation.

Ask what I have. Help me install Qwen Code if needed,
connect one model and find its ID. Explain costs.
Guide me through private sign-in. Never read secrets.

Ask before local access, commands or changes.
Use the latest stable release and its own instructions.
https://github.com/hirebrianm/qwen-handoff/releases/latest

Explain any update checks and how to opt out.
Preview the install. Wait for approval.

Check each step with me. Give me a read-only readiness
request for a fresh chat.
No Qwen Code model requests.
```

Your assistant can run approved commands if it has local access. If it
cannot open the guide, share the relevant instructions. **Sign in privately**
in the provider's app or browser. Never paste a key or settings file in chat.

**Already partway through?** Skip any steps you’ve completed.

- **Set up** · [Qwen Code](#3-install-the-applications) · [Model](providers.md#connect-in-chat) ·
  [Handoff in Codex](installation.md#guided-installation-with-codex)
- **Try it** · [Check readiness](prompts.md#read-only-readiness) ·
  [Run the greeting trial](prompts.md#disposable-compatibility-trial) ·
  [Prepare your project](#7-start-your-project)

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

**No coding assistant yet?** [Install Codex and sign in privately](https://developers.openai.com/codex/cli/).
Open a local conversation and [start guided setup](#guided-setup).
[Using another assistant?](supervisors.md#before-installing) Check it first.

**Already in chat?** Ask your assistant to check your tools.

```text
Help me install Qwen Code for use with Qwen Handoff.
Ask about my system first. Use the official quickstart.
https://qwenlm.github.io/qwen-code-docs/en/users/quickstart/

Ask before local access or commands.
Check prerequisites outside projects.
Explain what's missing. Wait for approval to install.
Verify the launcher path. Keep existing tools and settings.
No login or model requests.
```

Next, [connect a model in chat](providers.md#connect-in-chat).

**Manual setup.** In a terminal outside any project, check existing tools first.

```sh
git --version
python3 --version
command -v qwen
```

- Missing or old tools? Install [Git](https://git-scm.com/downloads/)
  and [Python](https://www.python.org/downloads/). Verify the
  [required operating system features](installation.md#manual-prerequisites) with the same Python.
- **Codex users** can use the command-line interface (CLI) or an app with local skills.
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

[Let your assistant guide you](providers.md#connect-in-chat) or follow these steps.

Installing Qwen Code gives you the application. Before sending a task,
choose [where the model runs](providers.md#choose-one-route) and review
cost and privacy. If your model is already configured, keep that setup.

1. **Terminal.** If Qwen Code is closed, run `qwen` once in a private,
   empty directory. Otherwise use the open session.
2. **Inside Qwen Code.** Use `/auth` for a new login or provider, then
   `/model` to select a model. Already signed in? Go straight to `/model`.
   If you need manual settings, use the [provider examples](providers.md#configure-the-client).
3. **Confirm the selection.** Record the exact [model ID](prompts.md#find-my-model-id),
   such as `local-code` for the example server. Check the account and
   [destination](providers.md#check-the-effective-route) privately.
   [Empty list or failed login?](diagnostics.md#model-and-login-problems)

## 5. Install and check Handoff

**Before first use.** Builds with the unreleased update helper check GitHub
by default at most once a week during authorized development setup.
GitHub sees your IP address. No project or model details are sent.
[Opt out in chat](prompts.md#automatic-checks) before delegating.
Installation and readiness checks never trigger a lookup.

Use the [Codex installation prompt](installation.md#guided-installation-with-codex)
or [manual installer](installation.md#manual-prerequisites). In a disposable
evaluation, follow [your assistant's route](supervisors.md) and reuse the
verified installation. Follow the selected version's instructions.
The default branch may be ahead of the release.

Keep the [setup details](installation.md#keep-for-your-next-conversation)
for a fresh conversation. [Activate the skill](prompts.md#activate-the-skill)
with the [read-only readiness prompt](prompts.md#read-only-readiness).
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

The trial covers only its disposable checkout. Open a fresh conversation
for your project and choose a starting point.

- **[Existing Git project](onboarding.md#onboard-an-existing-project)** — Ask for a
  read-only review. Find out what to keep and what still needs verification.
- **[New project](onboarding.md#start-a-new-project)** — Discuss your idea and
  choose a first behavior and test before creating files.

[Agree on one change](onboarding.md#begin-supervised-work), then approve
delegation separately. Confirm actual access and review the result before
unattended work. [Follow a feature through delivery](workflow.md).
