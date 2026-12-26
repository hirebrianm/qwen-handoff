# Your first supervised change

## Short compatibility trial

Already installed? Use the [two-launch prompt](prompts.md#disposable-compatibility-trial)
in a separate session. Agree on the launcher, model, provider, allowed
data, overall time limit, trial evidence and cleanup first. Explicitly
authorize inference, fixture creation, baseline Git operations, QA and
the [evidence plan](#trial-evidence-for-both-paths).
Only the fixture is in scope for source edits. A disposable checkout cannot
isolate native hooks, account activity, memory or other external effects.

1. Use the verified [Python fixture](../examples/python/Makefile) and
   existing approved tools from step 1. Skip installation, profile setup
   and the optional investigation. Set `SOURCE` to the verified source
   root and `S` to the installed scripts directory. With `umask 077`,
   use a fresh private directory outside other projects for `CFG` (trial
   files only). Use canonical absolute paths. Set `PROJECT` to a new sibling path. Run step 5 from
   outside the fixture, skipping its `PROJECT=` line.
2. From the fixture run
   `python3 -I -B "$S/doctor.py" --model ID --launcher PATH` and the
   approved baseline `make qa`. Expect one passing test. Doctor will
   warn about missing configured verification because the next step
   supplies the plan directly to the runner.
3. Stay in the fixture. Prepare [trial evidence](#trial-evidence-for-both-paths)
   once, then follow steps 9–13. In both launches replace `--profile lab` with
   `--model ID --launcher PATH --check 'make qa'` using the approved
   values and Make on PATH. This exact Make entry gives Qwen full QA
   on each attempt. Use `--item 1 --total 1` for the single exercise
   and retain `--unit greeting --repairs 0` across both launches.
   The test-only failure is a planned negative control. A different
   failure or absent evidence leaves the exercise incomplete.

Report the trial as its own session under normal reporting rules. For
example, accepting the corrected greeting counts as one accepted item
with a correction and no first-pass credit. Keep its results separate from
ordinary development metrics. The exercise tests existing-file edits.
It cannot establish access to a native file creation tool or trust and
permissions in another project.

## Timing and authorization for both paths

Agree on one hard deadline. Immediately before each launch set the
corresponding shell variable below to the positive whole seconds still
available, allowing for startup, cleanup and review. Follow the
[deadline guidance](../skill/references/codex-waiting.md#resolve-and-preserve-the-deadline).
Respect stricter limits. Skip a launch if insufficient time remains.
An explicit `--limit` overrides the client's wall time. Stop on refusal
or unexpected results. Confirm worker exit and lock release after each
launch. Keep partial work and evidence private on interruption.

For the full walkthrough, follow [source verification](installation.md#verify-the-source)
and start in the verified directory containing `install.py`. Use a fresh
account or disposable environment and one shell. Review and authorize
setup, project creation and local Git operations first. Inference needs
separate explicit approval. Run each assignment once.

## 1. Check prerequisites

Use Python 3.11+ on Linux or 3.13+ on macOS for this exercise.
You also need Git, GNU Make, Codex and a compatible Qwen Code installation.
Check the [platform requirements](installation.md). From the source root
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

## 2. Install privately

Follow [Install privately](installation.md#install-privately) in this
same shell through the payload comparison. Keep `DEST` and set the
scripts path for the remaining steps.

```sh
S="$DEST/scripts"
```

## 3. Configure a provider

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

## 4. Verify discovery

Follow [private installation and discovery](installation.md#private-installation-and-discovery)
using the same `DEST`. Confirm one enabled skill with the expected version.
Start Codex with the same trusted tools on PATH and access to private
state and the intended endpoint.

## 5. Prepare and assess the example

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

## 6. Approve the profile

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
profile.update(verification=f"Run {shlex.quote(make)} qa at the checkout root.",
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

## 7. Discuss first

Open this project in Codex. Ask “Use $qwen-handoff with profile lab.
Discuss changing Hello to Welcome while keeping names and punctuation.
Propose a test first. No writes yet.” Decide how to verify the change.

## 8. Investigate the example

This optional launch requires separate inference authorization.
The brief requests an explanation. The client retains its normal permissions.
Use a disposable checkout for this exercise.

```sh
printf '%s\n' 'Read greeting.py once. Explain greet("Sam") without editing.' > "$CFG/read.md"
python3 -I -B "$S/run.py" "$CFG/read.md" --profile lab --investigate --unit inspect --item 1 --total 2 \
  --limit "${READ_SECONDS:?Set the remaining budget}"
```

Expect `review` with no QA claim. Check the answer against the function
and inspect `git status --short`. Stop on unexpected edits or refusals.

## Trial evidence for both paths

The fixture writes QA results to stdout and stderr without saving logs.
Handoff reads the client stream without retaining tool output.
The final event names a private batch directory (`dir`) for each launch.
`assignment-1-1.md` shows the instructions, `pass-1-1.json` the outcome
and `status.json` the final state. The summary comes from Qwen. Request
counts cannot prove execution. `qwen-1-1.err` is client stderr. Neither
path schedules supervisor checks, so expect no `check-*.log`.

Before step 9, approve one independent unittest run per development launch.
Review native access for the whole shell command, including temporary
output outside the checkout. Authorize Codex to review and clean up that
output. Keep it separate from supervisor storage. Run this setup once
from the fixture root. Stop on an existing directory or any refusal.

```sh
mkdir -m 700 ../greeting-evidence || exit 1
cat > "$CFG/output.md" <<'END'
After the last edit use this foreground shell form for the assigned QA.
Replace QA_COMMAND with the exact approved Make invocation. Preserve the
temporary result for Codex. Report blocked on any capture failure.
(
  umask 077
  log=$(mktemp ../greeting-evidence/qa.XXXXXXXX) || exit 1
  rc=0
  {
    pwd -P && cksum Makefile greeting.py test_greeting.py || exit 1
    QA_COMMAND || rc=$?
    printf 'Make exit %s\n' "$rc"
  } >"$log" 2>&1 || exit 1
  cat "$log" || exit 1
  exit "$rc"
)
END
```

Alternatively, if the operator can supply redacted native tool results
showing the checkout, command, order after edits, output and exit for
each launch, skip this setup and both `cat` lines that append to briefs.
Do not browse session history.

After each development launch, review the diff and evidence before proceeding.
Require `structured_output` alone after the last tool result. A combined
report stops the trial.

1. Match the new `../greeting-evidence/qa.*` file to the attempt. Compare
   the recorded checkout path and checksums with `pwd -P` and
   `cksum Makefile greeting.py test_greeting.py` in the retained checkout.
   For operator-supplied results verify the same checkout and final edits.
   Check the [Make safeguards](validation.md) and Make exit. Verify the
   build, formatting, lint, security and test results.
2. Independently run `python3 -B -m unittest discover` in the reviewed
   fixture. This establishes the retained behavior only.

A worker-writable log corroborates the run but cannot certify its origin.
If execution after the last edit is unclear, stop, preserve the edits and
request direct tool evidence. Keep worker QA unverified and withhold
acceptance until resolved. A supervisor rerun cannot fill that gap.

## 9. Write the regression first

Limit project edits to the test for this launch. The new test should fail.
This is a scope instruction. The worker must still attempt full QA.
These [runner options](cli.md#options) name one behavior (`--unit`),
keep its item and total through correction, disable automatic repairs for
the failing exercise and pass the remaining time. A new
`--kind correction` pass gets fresh context. The operator must carry forward any
overall deadline.

```sh
printf '%s\n' 'Edit only test_greeting.py. Change only Hello to Welcome. Leave the test failing and report blocked if a source edit would be required.' > "$CFG/test.md"
cat "$CFG/output.md" >> "$CFG/test.md" || exit 1
rc=0
python3 -I -B "$S/run.py" "$CFG/test.md" --profile lab --unit greeting --item 2 --total 2 \
  --repairs 0 --limit "${TEST_SECONDS:?Set the remaining budget}" || rc=$?
printf 'Expected exit 1 for a blocked test. Received %s\n' "$rc"
```

## 10. Inspect the failure

Expect runner exit 1 and `attention`. Check `pass-1-1.json` in this
launch's `dir` for `worker_reported_blocked` and Qwen's explanation.
Check `git status --short` and `git diff` for just the test substitution.
Apply the [evidence checks](#trial-evidence-for-both-paths) now. Require
a nonzero Make exit with only the expected assertion failure and the same
mismatch in the independent test (`Hello, Sam!` versus `Welcome, Sam!`).
A refusal or unrelated failure does not qualify. Proceed only with the
failing test retained and the implementation unchanged.

## 11. Delegate the correction

```sh
printf '%s\n' 'Test now expects Welcome, Sam! Actual result is Hello, Sam! Preserve the test.' > "$CFG/facts.md"
printf '%s\n' 'In greeting.py change only Hello to Welcome using native tools. Preserve punctuation and the final newline.' > "$CFG/fix.md"
cat "$CFG/output.md" >> "$CFG/fix.md" || exit 1
python3 -I -B "$S/run.py" "$CFG/fix.md" --profile lab --unit greeting --item 2 --total 2 \
  --kind correction --context-file "$CFG/facts.md" --repairs 0 \
  --limit "${FIX_SECONDS:?Recalculate the remaining budget}"
```

## 12. Check the evidence

Expect runner exit 0 and `review` in a new batch. Check `pass-1-1.json`
for `worker_reported_ready` and `status.json` for `summary_source=qwen`
and `qa_evidence=none`. Review the diff below and repeat the
[evidence checks](#trial-evidence-for-both-paths) for the correction.
Require fresh full QA with Make exit zero and one passing test, then
one pass in the independent run.
If a worker damages unrelated work, stop and [review the original](diagnostics.md)
before launching another assignment.

## 13. Review and accept

```sh
git status --short
git diff --check
git diff -- greeting.py test_greeting.py
```

Expect two literal substitutions only. Check for duplicate statements,
which might pass these tests. Ask Codex to review behavior,
preservation and evidence, then decide whether to accept. No commit is
required. After review remove only authorized disposable artifacts,
including trial QA output.
For [removal or rollback](installation.md), stop all workers first.
Remove only your own verified discovery link on uninstall.
Profiles and batch evidence are separate private data.
