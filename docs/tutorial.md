# Your first supervised change

## Short compatibility trial

[Prepare the trial in chat](prompts.md#disposable-compatibility-trial) ·
[Get help if it stops](diagnostics.md#ask-for-help-in-chat)

See the whole review cycle with two files. No Make, extra packages or
private profile required. A test that fails for the intended reason shows
it can detect the old behavior. A permission denial, missing test or
unrelated error cannot establish that.

1. **Baseline.** The original test passes for `Hello, Sam!`.
2. **Change the test.** Qwen Code changes only the expectation to `Welcome, Sam!`.
3. **See it fail.** One assertion fails. The worker reports blocked as planned.
4. **Check independently.** The supervisor verifies the test-only diff and reproduces that failure.
5. **Fix the greeting.** Qwen Code changes only the implementation.
6. **Verify.** The same test passes after the final edit.
7. **Review.** The supervisor confirms the pass, checks the evidence and reviews both changes.

**Expected Python output**, excerpted from separate runs in a disposable copy.

```text
test_greeting (test_greeting.GreetingTests.test_greeting) ... ok

AssertionError: 'Hello, Sam!' != 'Welcome, Sam!'
FAILED (failures=1)

test_greeting (test_greeting.GreetingTests.test_greeting) ... ok
```

**Try it in your coding assistant.** First [connect Qwen Code](providers.md#connect-in-chat)
and [install and check Handoff](getting-started.md#5-install-and-check-handoff).
Use a fresh conversation with the [nonsecret setup details](installation.md#keep-for-your-next-conversation)
and the two Python files from your verified source. Send the
[preparation prompt](prompts.md#disposable-compatibility-trial), then the
separate authorization only when ready for inference. Your assistant handles the terminal
steps below. If you are following along in chat, skip those steps.

After acceptance, [prepare your project](onboarding.md). This trial covers
edits to existing files only. It leaves creation and other checkouts untested.
The optional [engineering walkthrough](#comprehensive-engineering-walkthrough)
adds Make, lint and a profile.

### Authorization and timing for both paths

Agree on the launcher, model, provider, permitted data and one hard deadline.
Explicitly authorize inference, disposable setup, local baseline Git operations,
verification, temporary evidence, independent checks and cleanup. A disposable
checkout cannot isolate native hooks, account activity or external effects.
Preserve native settings and permissions.

Use one dedicated POSIX shell (such as `/bin/sh`). Before each launch set
its time variable to the remaining positive whole seconds, reserving time
for startup, review and cleanup. An explicit `--limit` overrides the
client's wall time. Respect stricter limits and
[skip launches that no longer fit](../skill/references/codex-waiting.md#resolve-and-preserve-the-deadline).
Relay refusals immediately. Stop on refusal, [STOP](cli.md#outcomes), deadline,
missing evidence or unexpected results. Confirm worker exit and lock release
after each launch. Preserve partial work and evidence privately on interruption.

### Prepare the two-file checkout

Set `SOURCE` (verified Handoff source) and `S` (installed scripts directory)
to canonical absolute paths. Set `PY` and `LAUNCHER` to the approved
absolute Python and Qwen Code executable paths. Set `MODEL_ID` to the selected
identifier. Start in an approved private scratch directory outside projects
and supervisor storage. Review the [implementation](../examples/python/greeting.py)
and [test](../examples/python/test_greeting.py) first. Stop on setup errors.

```sh
umask 077
TRIAL=$(mktemp -d "$(pwd -P)/greeting.XXXXXXXX") || exit 1
PROJECT="$TRIAL/project"
CFG="$TRIAL/briefs"
mkdir "$PROJECT" "$CFG" || exit 1
cp "$SOURCE/examples/python/greeting.py" "$SOURCE/examples/python/test_greeting.py" "$PROJECT/" || exit 1
git -C "$PROJECT" init
git -C "$PROJECT" add greeting.py test_greeting.py
git -C "$PROJECT" -c user.name=Example -c user.email=demo@example.invalid commit -m "Initial greeting"
"$PY" -I -B "$S/assess.py" "$PROJECT"
cd "$PROJECT" || exit 1
git status --short --branch
"$PY" -I -B "$S/doctor.py" --model "$MODEL_ID" --launcher "$LAUNCHER"
```

Check the assessed paths against `git rev-parse --show-toplevel` and
`git rev-parse --absolute-git-dir`. Verify the branch, HEAD and clean
two-file baseline. Doctor warns about missing configured verification
because each brief supplies the plan. Never put the Python command
in `--check`, which would schedule a
[supervisor check](validation.md#attempts-and-extra-commands).

The unittest command below is the complete developer verification plan
for this fixture. Run it from the checkout root. Require exit zero and
exactly one passing test, `GreetingTests.test_greeting`. Keep the final
`set --` arguments for both launches. Each brief gets the quoted command.

```sh
set -- "$PY" -I -B -m unittest discover -s . -p test_greeting.py -v
"$@" || exit 1
QA=$("$PY" -I -B -c 'import shlex, sys; print(shlex.join(sys.argv[1:]))' "$@") || exit 1
INPUTS="greeting.py test_greeting.py"
set -- --model "$MODEL_ID" --launcher "$LAUNCHER" --item 1 --total 1
```

### Prepare temporary evidence

The fixture saves no logs. Handoff consumes the client stream without
retaining tool output. Review [native access](qwen-code.md#review-native-access)
for the complete shell command, including its private sibling directory.
Run this setup once from the fixture root using the same shell. Stop if
the directory exists. Keep evidence outside the checkout and `QWEN_WORK_DIR`.

```sh
mkdir -m 700 ../greeting-evidence || exit 1
cat > "$CFG/output.md" <<END || exit 1
After the final edit, run the full approved verification below once in
the foreground from the checkout root. Read the result. Preserve the
temporary output for the supervisor. Report blocked on any capture failure.
(
  umask 077
  log=\$(mktemp ../greeting-evidence/qa.XXXXXXXX) || exit 125
  rc=0
  {
    pwd -P && cksum $INPUTS || exit 125
    $QA || rc=\$?
  } >"\$log" 2>&1 || exit 125
  cat "\$log" || exit 125
  printf 'Verification exit %s\\n' "\$rc" >>"\$log" || exit 125
  exit "\$rc"
)
END
```

Check the rendered plan before dispatch. The shell command must preserve
stdout and stderr together, record its actual exit and return it to Qwen.
Require a complete result and matching final exit line. A capture or
display error (exit 125 here) blocks the exercise.

### Launch 1 — demonstrate the regression

Allow at most two development launches, with automatic repairs disabled.
Keep the same item and unit. Have Qwen read both files and change only
the test expectation. The intentional failure is a planned negative control.

```sh
printf '%s\n' 'Read greeting.py and test_greeting.py. Change only Hello to Welcome in the test. Leave it failing and report blocked if fixing it requires a source edit.' > "$CFG/test.md" || exit 1
cat "$CFG/output.md" >> "$CFG/test.md" || exit 1
rc=0
"$PY" -I -B "$S/run.py" "$CFG/test.md" "$@" --unit greeting --repairs 0 \
  --limit "${TEST_SECONDS:?Set the remaining budget}" || rc=$?
printf 'Expected runner exit 1 for a blocked test. Received %s\n' "$rc"
```

Expect runner exit 1, `attention`, `worker_reported_blocked` and Qwen's
explanation. Require just the test substitution. Both worker and
independent verification must show exactly one failing test with the
same assertion mismatch (actual `Hello, Sam!`, expected `Welcome, Sam!`).
For direct unittest execution require exit 1. Empty discovery, import
errors, unrelated exceptions, refusals and missing evidence never qualify.

### Review each launch

Review the first launch now. Repeat these checks after the correction.
Check the read and edit results against the files. Mark any native tool
capability that lacks direct evidence unverified.

1. Require `structured_output` alone after the last tool result. A combined
   report stops the trial. In each final event's private `dir`, compare
   `assignment-1-1.md` with the plan. Check `pass-1-1.json` for the outcome
   and `status.json` for the final state. The summary is Qwen's claim.
   Request counts and client stderr cannot establish execution.
2. Inspect the complete checkout changes, including untracked files.
   Match the new private `../greeting-evidence/qa.*` to this launch. Compare
   its checkout path and checksums with the retained inputs. Check the
   actual output and exit. Worker-writable evidence corroborates execution
   but cannot certify its origin. If unclear, stop and seek authorized,
   redacted native tool results. Never browse session history.
3. Independently reproduce the behavior with the final command below.
   This verifies the retained behavior only. Missing worker evidence
   leaves verification unconfirmed and blocks acceptance.

```sh
git status --short
git diff --check HEAD
git diff HEAD
pwd -P
cksum $INPUTS
"$PY" -I -B -m unittest discover -s . -p test_greeting.py -v
```

### Launch 2 — correct the implementation

Proceed only after confirming the exact failure. Preserve the test,
carry forward the verified facts and recalculate the remaining budget.
`--protect` checks the retained test at the correction's review boundaries.

```sh
printf '%s\n' 'Test now expects Welcome, Sam! Actual result is Hello, Sam! Preserve the test.' > "$CFG/facts.md" || exit 1
printf '%s\n' 'Read both Python files. In greeting.py change only Hello to Welcome using native tools. Preserve punctuation and the final newline.' > "$CFG/fix.md" || exit 1
cat "$CFG/output.md" >> "$CFG/fix.md" || exit 1
"$PY" -I -B "$S/run.py" "$CFG/fix.md" "$@" --unit greeting --repairs 0 \
  --kind correction --context-file "$CFG/facts.md" --protect test_greeting.py \
  --limit "${FIX_SECONDS:?Recalculate the remaining budget}"
```

Expect runner exit 0, `review`, `worker_reported_ready` and
`summary_source=qwen`. Here `qa_evidence=none` means the runner scheduled
no supervisor checks. [Review this launch](#review-each-launch) using
fresh worker evidence after the last edit. Require one passing test and
exit zero for both worker and independent verification. Check for exactly
two literal substitutions overall, no duplicate statements and no unrelated
changes. The supervisor decides assignment acceptance. No further commit is required.

### Finish the trial

After review, remove only authorized disposable artifacts, including
temporary evidence. Keep private batch records separate. Report the trial
as its own [session](../skill/SKILL.md#finish-the-session), separate from
ordinary development statistics. An accepted greeting counts as one item
with a correction and no first-pass credit. Limit conclusions to the
configuration and capabilities exercised. Stop here for the short trial.

## Comprehensive engineering walkthrough

This separate walkthrough adds GNU Make, Ruff and a persistent profile.
Use a fresh account or disposable environment. Follow the
[shared authorization and timing rules](#authorization-and-timing-for-both-paths)
and [verify the source](installation.md#verify-the-source). Start in the
directory containing `install.py`. Run each assignment once.

### 1. Check prerequisites

Use Python 3.11+ on Linux or 3.13+ on macOS for this exercise.
You also need Git, GNU Make, a verified supervisor and compatible Qwen Code.
Check the [platform requirements](installation.md#manual-prerequisites). From the source root
start with new paths. Keep tool directories outside the project.

```sh
umask 077
SOURCE=$(pwd -P)
test ! -e "$HOME/.venvs/greeting-qa" && test ! -L "$HOME/.venvs/greeting-qa" || exit 1
python3 --version
git --version
make --version
python3 -m venv "$HOME/.venvs/greeting-qa"
"$HOME/.venvs/greeting-qa/bin/python" -m pip install ruff==0.17.8
export PATH="$HOME/.venvs/greeting-qa/bin:$PATH"
ruff --version
```

### 2. Install privately

Follow [Install privately](installation.md#install-privately) in this
same shell through the payload comparison. Keep `DEST` and set the
scripts path for the remaining steps.

```sh
S="$DEST/scripts"
```

### 3. Configure a provider

Follow [native setup](qwen-code.md) and choose an approved
[provider](providers.md) and model for this exercise. Check `command -v qwen`.
Initialize the external configuration first. This tutorial assumes a
fresh account. Stop if the files already contain your own configuration.

```sh
cd -P "$HOME"
CFG="$(pwd -P)/.config/qwen-handoff"
python3 -I -B "$S/config.py" --init
python3 -I -B "$S/config.py" --init --apply
command -v qwen
```

If Qwen Code is already configured, keep its normal home. Set `MODEL_ID`
to the exact model identifier after verifying account, endpoint, instructions,
hooks and permissions. For example, use `MODEL_ID=local-code` only if it
matches your server. The following block requires the initial user file.

```sh
export MODEL_ID="${MODEL_ID:-}"
python3 -I -B - <<'PY'
import json, os, pathlib, shutil
cfg = pathlib.Path.home() / ".config/qwen-handoff"
user = cfg / "user.json"
launcher = shutil.which("qwen")
if not launcher or not pathlib.Path(launcher).is_absolute():
    raise SystemExit("Review the absolute path to qwen first")
if json.loads(user.read_text()) != {"version": 1}:
    raise SystemExit("Keep existing settings and review them manually")
settings = dict(version=1, launcher=launcher)
if not os.environ.get("MODEL_ID"):
    raise SystemExit("Set MODEL_ID to the verified model")
settings["model"] = os.environ["MODEL_ID"]
user.write_text(json.dumps(settings, indent=2))
PY
```

### 4. Verify discovery

Follow [private installation and discovery](installation.md#private-installation-and-discovery)
using the same `DEST`. Confirm one enabled skill with the expected version.
Start the supervisor with the same trusted tools on PATH and access to private
state and the intended endpoint.

### 5. Prepare and assess the example

Review the [example](../examples/README.md) first. Give this disposable
project a local Git identity for the initial commit only.

```sh
PROJECT="$HOME/greeting-lab"
mkdir "$PROJECT" || exit 1
for file in Makefile greeting.py test_greeting.py; do
  cp "$SOURCE/examples/python/$file" "$PROJECT/" || exit 1
done
git -C "$PROJECT" init
git -C "$PROJECT" add Makefile greeting.py test_greeting.py
git -C "$PROJECT" -c user.name=Example -c user.email=demo@example.invalid commit -m "Initial example"
python3 -I -B "$S/assess.py" "$PROJECT" > "$CFG/lab-report.json"
cat "$CFG/lab-report.json"
```

Check the canonical paths against `git -C "$PROJECT" rev-parse --show-toplevel`
and `git -C "$PROJECT" rev-parse --absolute-git-dir`. Verify the worktree
and Git directory identities. Read the Makefile, source, tests and tool
dependencies. Passive hints do not authorize running any target.

### 6. Approve the profile

Only if you trust this code and the absolute Make program, create an
external profile. This requires Qwen to run full QA for each part, with
no extra final command. Do not reuse it after moving or replacing the checkout.

```sh
command -v make
python3 -I -B - <<'PY'
import json, pathlib, shlex, shutil
cfg = pathlib.Path.home() / ".config/qwen-handoff"
profile = json.loads((cfg / "lab-report.json").read_text())["profile"]
make = shutil.which("make")
if not make or not pathlib.Path(make).is_absolute():
    raise SystemExit("Review the absolute path to make first")
profile.update(verification=f"Run {shlex.quote(make)} qa at the checkout root. Use this command in place of QA_COMMAND.",
               protect=["Makefile"], checks=[], final_checks=[],
               guidance="Keep greet public and preserve punctuation.")
with (cfg / "projects/lab.json").open("x") as f:
    json.dump(profile, f, indent=2)
PY
cd "$PROJECT"
python3 -I -B "$S/doctor.py" --profile lab
make qa
```

Doctor should identify project verification. To change checks later,
edit only that private string. Review `protect` if dependencies change.
The next invocation reads the updated text without a rebuild.
Review [native access](qwen-code.md#review-native-access)
for the intended edits and QA command. The trial tests actual access. Stop on a permission refusal.
Review the mode and action with the operator. Expect lint and one passing
test in QA. For a moved checkout assess its new location, verify
identity and create a separate profile. See [common fixes](faq.md).

The example Makefile contains the checks directly. For a project that
calls a validation script, add its path to `protect` during review,
including ignored dependencies. See [validation integrity](validation.md).

### 7. Discuss first

Open this project in your coding assistant and [activate Handoff](prompts.md#activate-the-skill).
Ask “Use profile lab.
Discuss changing Hello to Welcome while keeping names and punctuation.
Propose a test first. No writes yet.” Decide how to verify the change.

### 8. Investigate the example

This optional launch requires separate inference authorization.
The brief requests an explanation. The client retains its normal permissions.
Use a disposable checkout for this exercise. This numbered example supports
item 1 of an existing two-item plan. For standalone research omit both
`--item` and `--total`.

```sh
printf '%s\n' 'Read greeting.py once. Explain greet("Sam") without editing.' > "$CFG/read.md"
python3 -I -B "$S/run.py" "$CFG/read.md" --profile lab --investigate --unit inspect --item 1 --total 2 \
  --limit "${READ_SECONDS:?Set the remaining budget}"
```

Expect `review` with no QA claim. Check the answer against the function
and inspect `git status --short`. Stop on unexpected edits or refusals.

### 9. Run the regression and correction with full QA

Stay in the fixture. Retain the shell arguments for both development
launches. The profile tells Qwen to replace `QA_COMMAND` with the exact
Make invocation.

```sh
PY=$(command -v python3) || exit 1
INPUTS="Makefile greeting.py test_greeting.py"
QA=QA_COMMAND
set -- --profile lab --item 2 --total 2
```

Continue at [Prepare temporary evidence](#prepare-temporary-evidence)
through [Finish the trial](#finish-the-trial). Check the
[Make safeguards](validation.md#optional-project-safeguards) and require
the build, formatting, lint and security checks before the test on both
launches. The captured exit belongs to Make. Expect a nonzero exit for
the assertion failure and zero after correction. The independent unittest
command checks the greeting directly.

For [removal or rollback](installation.md#upgrade-rollback-and-removal), stop all workers first.
Remove only your own verified discovery link on uninstall.
Profiles and batch evidence are separate private data.
