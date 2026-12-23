# Your first supervised change

Follow [source verification](installation.md#verify-the-source) for the project tar.
Alternatively clone the public mirror at
[hirebrianm/qwen-handoff](https://github.com/hirebrianm/qwen-handoff)
and verify the commit. Change into the directory containing `install.py`.
Use a fresh account or disposable environment and one shell. You run setup
and authorize the scope. Codex can run the
supervisor commands in steps 8, 9 and 11 on your behalf. Review native permissions for the project
before delegation. Run each assignment once. Stop at unexpected errors.

## 1. Check prerequisites

Use macOS or Linux with Python 3.11+ for this exercise (runtime minimum
3.10), Git, Make, Codex and a compatible Qwen Code installation.
Check the [platform requirements](installation.md). From the source root
start with new paths. Keep tool directories outside the project.

```sh
umask 077
SOURCE=$(pwd -P)
python3 --version
git --version
make --version
python3 -m venv "$HOME/.venvs/greeting-qa"
"$HOME/.venvs/greeting-qa/bin/python" -m pip install ruff==0.17.8
export PATH="$HOME/.venvs/greeting-qa/bin:$PATH"
ruff --version
```

## 2. Install privately

Run the preview first and check the destination. Only `--apply` makes
changes. Use an unused, real private parent. Leave existing shared skills directories
alone. See [maintenance](installation.md) if the name is already in use.

```sh
mkdir -m 700 "$HOME/handoff-tools"
DEST="$HOME/handoff-tools/qwen-handoff"
python3 -I -B install.py --version
python3 -I -B install.py install --dest "$DEST"
python3 -I -B install.py install --dest "$DEST" --apply
python3 -I -B install.py status --dest "$DEST"
S="$DEST/scripts"
```

## 3. Configure a provider

Follow [provider setup](providers.md) to install the client and select
a local service or authorized hosted route. Check `command -v qwen`.
Use the same model in the client and profile.
Initialize the external configuration first. This tutorial assumes a
fresh account. Stop if the files already contain your own configuration.

```sh
cd "$HOME"
CFG="$HOME/.config/qwen-handoff"
python3 -I -B "$S/config.py" --init
python3 -I -B "$S/config.py" --init --apply
command -v qwen
```

If Qwen Code is already configured, keep its normal home. Set `MODEL_ID`
to the exact served model identifier. For a private route instead, save
the [routing object](providers.md) as `$CFG/routing.json` with mode 0600
and set `PRIVATE_ROUTE=1`. Review the
[private import requirements](configuration.md#client-isolation) first.
For example, run `MODEL_ID=local-code` for the normal setup if that is your
actual served model. The following block checks the initial file
before writing and never reads a routing file in normal mode.

```sh
export MODEL_ID="${MODEL_ID:-}"
export PRIVATE_ROUTE="${PRIVATE_ROUTE:-0}"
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
if os.environ["PRIVATE_ROUTE"] == "1":
    route = cfg / "routing.json"
    settings.update(client_settings=str(route), model=json.loads(route.read_text())["model"]["name"])
elif os.environ["PRIVATE_ROUTE"] == "0" and os.environ.get("MODEL_ID"):
    settings["model"] = os.environ["MODEL_ID"]
else:
    raise SystemExit("Set MODEL_ID for normal mode or PRIVATE_ROUTE=1 for private routing")
user.write_text(json.dumps(settings, indent=2))
PY
```

## 4. Verify discovery

Check for a previous registration first. If none exists, create one
[Codex user skill link](https://developers.openai.com/codex/skills/).
Use a trusted user-owned discovery directory. Avoid duplicate registrations
including older `~/.codex/skills` entries. Skip linking when installing
directly under an already private supported skills directory.

```sh
mkdir -p "$HOME/.agents/skills"
LINK="$HOME/.agents/skills/qwen-handoff"
test ! -e "$LINK" && test ! -L "$LINK" && ln -s "$DEST" "$LINK"
cmp "$LINK/SKILL.md" "$DEST/SKILL.md"
```

Open a new Codex conversation, restarting the app if needed. Ask
“Locate $qwen-handoff, confirm one installation and show its VERSION.
Do not run a worker.” Verify the resolved location. Start Codex with
the same trusted tools on PATH and access to private state and the endpoint.

## 5. Prepare and assess the example

Review the [example](../examples/README.md) first. Give this disposable
project a local Git identity for the initial commit only.

```sh
PROJECT="$HOME/greeting-lab"
mkdir "$PROJECT" && cp -R "$SOURCE/examples/python/." "$PROJECT/"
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
import json, pathlib, shutil
cfg = pathlib.Path.home() / ".config/qwen-handoff"
profile = json.loads((cfg / "lab-report.json").read_text())["profile"]
make = shutil.which("make")
if not make or not pathlib.Path(make).is_absolute():
    raise SystemExit("Review the absolute path to make first")
profile.update(checks=[[make, "qa"]], final_checks=[],
               guidance="Keep greet public and preserve punctuation.")
with (cfg / "projects/lab.json").open("x") as f:
    json.dump(profile, f, indent=2)
PY
cd "$PROJECT"
python3 -I -B "$S/doctor.py" --profile lab
make qa
```

Doctor checks prerequisites without launching the model. Confirm the
[native permissions](configuration.md#client-isolation) for editing and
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
python3 -I -B "$S/run.py" "$CFG/read.md" --profile lab --investigate --unit inspect --item 1 --total 2 --limit 180
```

Expect `review` with no QA claim. Confirm the
answer against the function and check `git status --short`. Stop on any
unexpected tool. Omit search entirely for this exercise.

## 9. Write the regression first

Authorize only the test edit. The new test should fail.
This is a scope instruction. The worker must still attempt full QA.
These [runner options](cli.md#options) name one behavior (`--unit`),
keep its item and total through correction, disable automatic repairs for
the failing exercise and bound each launch in seconds. A new
`--kind correction` pass gets fresh context. The operator must carry forward any
overall deadline.

```sh
printf '%s\n' 'In the test change only Hello to Welcome. Run full QA. Report blocked if source still says Hello.' > "$CFG/test.md"
rc=0
python3 -I -B "$S/run.py" "$CFG/test.md" --profile lab --unit greeting --item 2 --total 2 \
  --repairs 0 --limit 240 || rc=$?
printf 'Expected exit 1 for a blocked test. Received %s\n' "$rc"
```

## 10. Inspect the failure

Expect `attention`. Verify the retained test with `git diff`. Check the
worker's QA failure for a mismatch between `Hello, Sam!` and `Welcome, Sam!`.
The nonzero exit is intentional. Continue only with this exact failing
test and unchanged implementation. Investigate any unrelated failure.

## 11. Delegate the correction

```sh
printf '%s\n' 'Test now expects Welcome, Sam! Actual result is Hello, Sam! Preserve the test.' > "$CFG/facts.md"
printf '%s\n' 'In greeting.py change only Hello to Welcome with native edit. Do not add lines. Run full QA.' > "$CFG/fix.md"
python3 -I -B "$S/run.py" "$CFG/fix.md" --profile lab --unit greeting --item 2 --total 2 \
  --kind correction --context-file "$CFG/facts.md" --limit 240
```

## 12. Check the evidence

Expect `review`, `qa_passed=true`, a successful native developer QA
result and no second QA invocation. Inspect the private pass record for
`developer_qa_passed`. A fast pass cannot substitute.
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
