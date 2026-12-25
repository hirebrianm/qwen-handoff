# Your first supervised change

Follow [source verification](installation.md#verify-the-source) and
change into the verified directory containing `install.py`.
Use a fresh account or disposable environment and one shell. You run setup
and authorize the scope. Codex can run the
supervisor commands in steps 8, 9 and 11 on your behalf. Review native
permissions before delegation. Run each assignment once and stop at
unexpected errors. Steps 8–11 require separate authorization for inference.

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

Follow [provider setup](providers.md) to install the client and select
a local service or authorized hosted route. Check `command -v qwen`.
Use the same model in the client and profile.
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
cp -R "$SOURCE/examples/python/." "$PROJECT/"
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
Doctor checks prerequisites without launching the model. Confirm the
[native permissions](configuration.md#client-environment) for editing and
the exact QA command before delegation. Stop on a permission refusal.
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

The brief requests an explanation. The client retains its normal permissions.
Use a disposable checkout for this exercise.

```sh
printf '%s\n' 'Read greeting.py once. Explain greet("Sam") without editing.' > "$CFG/read.md"
python3 -I -B "$S/run.py" "$CFG/read.md" --profile lab --investigate --unit inspect --item 1 --total 2
```

Expect `review` with no QA claim. Check the answer against the function
and inspect `git status --short`. Stop on unexpected edits or refusals.

## 9. Write the regression first

Authorize only the test edit. The new test should fail.
This is a scope instruction. The worker must still attempt full QA.
These [runner options](cli.md#options) name one behavior (`--unit`),
keep its item and total through correction, disable automatic repairs for
the failing exercise and use the default batch deadline. A new
`--kind correction` pass gets fresh context. The operator must carry forward any
overall deadline.

```sh
printf '%s\n' 'Edit only test_greeting.py. Change only Hello to Welcome. Leave the test failing and report blocked if a source edit would be required.' > "$CFG/test.md"
rc=0
python3 -I -B "$S/run.py" "$CFG/test.md" --profile lab --unit greeting --item 2 --total 2 \
  --repairs 0 || rc=$?
printf 'Expected exit 1 for a blocked test. Received %s\n' "$rc"
```

## 10. Inspect the failure

Expect `attention`. Verify the retained test with `git diff`. Check the
worker's QA failure for a mismatch between `Hello, Sam!` and `Welcome, Sam!`.
Use the worker evidence and [missing evidence procedure in step 12](#12-check-the-evidence).
Handoff's supervisor logs do not contain the worker's test output.
The nonzero exit is intentional. Continue only with this exact failing
test and unchanged implementation. Investigate any unrelated failure.

## 11. Delegate the correction

```sh
printf '%s\n' 'Test now expects Welcome, Sam! Actual result is Hello, Sam! Preserve the test.' > "$CFG/facts.md"
printf '%s\n' 'In greeting.py change only Hello to Welcome using native tools. Preserve punctuation and the final newline.' > "$CFG/fix.md"
python3 -I -B "$S/run.py" "$CFG/fix.md" --profile lab --unit greeting --item 2 --total 2 \
  --kind correction --context-file "$CFG/facts.md"
```

## 12. Check the evidence

Open the private batch directory named by `dir` in the correction's
`review` event. Expect `worker_reported_ready` in `pass-1-1.json` and
`summary_source=qwen` with `qa_evidence=none` in `status.json`. Qwen
reported success. Handoff did not observe the worker's checks or save
their output. Only separately approved supervisor checks produce
`check-*.log` files and recorded exits. This tutorial schedules none.

Look for lint and test output after the last edit in Qwen Code's session
history or project logs, if retained. Check the [Make safeguards](validation.md).
A summary or command request alone cannot prove execution. If the output
is unavailable, treat QA as unverified and hold acceptance. Preserve the
edits and seek the missing evidence or approval for a focused check.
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
required. For [removal or rollback](installation.md), stop all workers
first. Remove only your own verified discovery link on uninstall.
Profiles and batch evidence are separate private data.
