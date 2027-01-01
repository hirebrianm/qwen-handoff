"""Exercise the real runner in a disposable project with a synthetic client."""

import fcntl
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import accounting
import checkout
import run
import runtime
import test_repos

WORKER = """
import json
import os
from pathlib import Path
import subprocess
import sys

def event_line(event):
    return json.dumps(dict(session_id="main",**event))

args = sys.argv[1:]
effort = os.environ.get("QWEN_HANDOFF_REASONING_EFFORT")
if effort is not None:
    with (Path.cwd().parent / (Path.cwd().name + ".efforts")).open("a") as log:
        print(effort, file=log)
if Path("scenario").read_text() == "remove-binding":
    Path(".qwen/settings.json").write_text("{}")
assert Path.cwd()==Path(subprocess.check_output(["git","rev-parse","--show-toplevel"],text=True).strip())
assert not set(args).intersection({"--mcp-config","--exclude-tools","--allowed-tools","--core-tools",
                                   "--approval-mode","--yolo","-y","--sandbox","--permission-mode"})
names=["read_file","write_file","edit","run_shell_command","additional_client_tool"]
if Path("scenario").read_text() in ("analysis","findings","late","overlap","cancel","duplicate"):
    mode=Path("scenario").read_text()
    if mode=="overlap":
        import time
        repo=Path.cwd()
        (repo.parent/(repo.name+".home")).write_text(os.environ["QWEN_WORK_DIR"])
        until=time.monotonic()+6
        while len(list(repo.parent.glob("*.home")))<2:
            assert time.monotonic()<until
            time.sleep(0.02)
    if mode=="cancel":
        import time
        Path(os.environ["QWEN_WORK_DIR"]).joinpath("STOP").touch()
        time.sleep(5)
    if mode=="duplicate":
        print(event_line(dict(type="system",subtype="init",tools=names+["structured_output"])))

    print(event_line(dict(type="system",subtype="init",tools=names+["structured_output"])))
    if mode=="late":
        Path("stray").touch()
    summary="reviewed"
    if mode=="findings":
        summary="QA: 9 passed, 0 failed, 0 interrupted. " + "evidence "*250 + "PRIVATE TAIL"
        print(event_line(dict(type="assistant",message=dict(content=[
            dict(type="thinking",thinking="PRIVATE THOUGHT"),
            dict(type="tool_use",id="read",name="read_file",input=dict(file_path="PRIVATE ARGUMENT"))
        ]))))
    print(event_line(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",
                          result="PRIVATE RESPONSE",structured_result=dict(status="ready",summary=summary))))
    sys.exit(0)
if Path("scenario").read_text() not in ("native", "boundary"):
    Path("worker.json").write_text(json.dumps(args))
    Path("worker-env.json").write_text(json.dumps(
        {key: os.environ.get(key) for key in ("QWEN_WORK_DIR", "TMPDIR", "TMP", "TEMP",
                                              "HANDOFF_LAUNCHER","MAKEFLAGS")}))
    Path("prompt").write_text(sys.stdin.read())
    Path("example.py").write_text("value = 2\\n")
status = Path("scenario").read_text()
if status in ("denied", "denied-format"):
    print(event_line(dict(type="system",subtype="init")))
    command = "make qa" if status == "denied" else "make fmt"
    use = dict(type="tool_use", name="run_shell_command", id="id", input=dict(command=command))
    error = 'This "run_shell_command" invocation was denied by permission rules. Matching deny rule: private-rule'
    denial = dict(tool_name="run_shell_command",tool_use_id="id",tool_input={"command":"private-command"})
    result = dict(type="tool_result", tool_use_id="id",is_error=True,content=error)
    print(event_line(dict(type="assistant",message=dict(content=[use]))))
    print(event_line(dict(type="user",message=dict(content=[result]))))
    print(event_line(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",
          permission_denials=[denial],structured_result=dict(status="blocked",summary="Permission blocked for QA"))))
    sys.exit(0)
if status == "vanished":
    (Path.home()/"bin"/"probe").unlink()
if status == "branch":
    subprocess.run(["git", "switch", "-q", "-c", "unexpected"], check=True)
if status == "head":
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-qm", "unexpected"], check=True)
if status == "stop":
    Path(os.environ["QWEN_WORK_DIR"]).joinpath("STOP").touch()
    import time
    time.sleep(4)
def run_qa(target="qa", expected_failure=None):
    import uuid
    tid=uuid.uuid4().hex
    request=dict(type="tool_use",id=tid,name="run_shell_command",input=dict(command="make "+target))
    print(event_line(dict(type="assistant",message=dict(content=[request]))),flush=True)
    p=subprocess.run(["make",target],capture_output=True,text=True,timeout=10)
    if expected_failure:
        assert p.returncode and expected_failure in p.stdout+p.stderr
    result=dict(type="tool_result",tool_use_id=tid,is_error=bool(p.returncode),content="Exit Code: "+str(p.returncode))
    if status=="late-result":
        print(event_line(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",
                              structured_result=dict(status="ready",summary="premature"))))
    print(event_line(dict(type="user",message=dict(content=[result]))),flush=True)
    if status in ("late-result","no-handoff"):
        sys.exit(0)
    return p

if status == "missing-inventory":
    print(event_line(dict(type="system",subtype="init")))
else:
    print(event_line(dict(type="system",subtype="init",tools=names+["structured_output"],
                          cwd="/" if status=="bad-root" else str(Path.cwd()),
                          permission_mode="default")),flush=True)
if status=="outage":
    Path("retained.txt").write_text("partial work")
    print(event_line(dict(type="result",subtype="error",is_error=True,
                          terminal_reason="api_error",error="503 model loading")))
    sys.exit(1)
if status=="unavailable":
    use=dict(type="tool_use",id="e",name="edit",input={"file_path":"private-argument"})
    error='Tool "edit" not found in registry. Tools must use the exact names that are registered. Did you mean one of: "private-suggestion"?'
    answer=dict(type="tool_result",tool_use_id="e",is_error=True,content=error)
    print(event_line(dict(type="assistant",message=dict(content=[use]))))
    print(event_line(dict(type="user",message=dict(content=[answer]))))
    # Queue a subsequent QA success and ready report in the same stream.
    qa=dict(type="tool_use",id="q",name="run_shell_command",input={"command":"make qa"})
    print(event_line(dict(type="assistant",message=dict(content=[qa]))))
    print(event_line(dict(type="user",message=dict(content=[dict(answer,tool_use_id="q",is_error=False,content="ok")]))))
if status in ("not-started","prior-pass","prior-denial","retry-qa"):
    if status in ("prior-pass","prior-denial"):
        run_qa()
    denied=status=="prior-denial"
    name="read_file" if denied else "run_shell_command"
    use=dict(type="tool_use",id="next",name=name,input={} if denied else dict(command="make qa"))
    text='This "read_file" invocation was denied by permission rules.' if denied else "Command was cancelled by user before it could start."
    result=dict(type="tool_result",tool_use_id="next",is_error=denied,
                content=[dict(type="text",text=""),dict(type="text",text=text)])
    print(event_line(dict(type="assistant",message=dict(content=[use]))))
    print(event_line(dict(type="user",message=dict(content=[result]))))
    if status=="retry-qa":
        run_qa()
if status.startswith("combined"):
    if status=="combined-prior":
        run_qa()
    action=dict(type="tool_use",id="a",name="edit",input={"file_path":"never"})
    report=dict(type="tool_use",id="r",name="structured_output",input={})
    calls=[action,report] if status!="combined-first" else [report,action]
    print(event_line(dict(type="assistant",message=dict(content=calls))))
    if status=="combined-refusal":
        denial=dict(type="tool_result",tool_use_id="a",is_error=True,
                    content='This "edit" invocation was denied by permission rules')
        print(event_line(dict(type="user",message=dict(content=[denial]))))
if status == "boundary":
    comparison = ">=" if "Include zero" in sys.stdin.read() else ">"
    Path("example.py").write_text(f"def accepts(n): return n {comparison} 0" + chr(10))
    run_qa().check_returncode()
    report = dict(status="ready",summary="QA: 1 passed, 0 failed, 0 interrupted.")
    call = dict(type="tool_use",name="structured_output",id="finish",input=report)
    print(event_line(dict(type="assistant",message=dict(content=[call]))))
    print(event_line(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",
                          structured_result=report,usage=dict(output_tokens=100))))
    sys.exit(0)
if status == "native":
    def event(name):
        import uuid
        tid=uuid.uuid4().hex
        print(event_line(dict(type="assistant",message=dict(content=[dict(type="tool_use",name=name,id=tid)]))),flush=True)
        print(event_line(dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id=tid,is_error=False,content="ok")]))),flush=True)
    event("list_directory")
    assert Path("Makefile") in Path(".").iterdir()
    event("glob")
    assert Path("example.py") in Path(".").glob("*.py")
    event("grep_search")
    assert "correct-new-file" in Path("Makefile").read_text()
    event("write_file")
    p=Path("new.txt")
    p.write_text("draft")
    event("read_file")
    first=p.read_text()
    assert first=="draft"
    event("edit")
    p.write_text(first+"-first")
    run_qa(expected_failure="correct-new-file")
    event("edit")
    p.write_text("fixed")
    run_qa()
if status=="separate-lint":
    run_qa("lint")
    run_qa()
if status in ("qa","both","missing-inventory","late-result","no-handoff"):
    run_qa()
if status=="child-buffered":
    print(event_line(dict(type="assistant",parent_tool_use_id="child",message=dict(content=[dict(type="tool_use",id="child-edit",name="edit")]))),flush=True)
    Path("stray").touch()
if status == "infra":
    Path("Makefile").write_text(Path("Makefile").read_text() + "\\nextra:\\n\\t@echo hi\\n")
if status == "mk":
    Path("rules.mk").write_text("extra = 1\\n")
if status == "protect":
    Path("deploy.txt").write_text("tampered\\n")
report = dict(status="blocked" if status == "blocked" else "ready", summary="  synthetic  edit  ")
if status == "inaccurate":
    report["summary"]="All tests passed"
if status == "incomplete":
    del report["summary"]
print(event_line(dict(type="result", subtype="success", is_error=False,
                      terminal_reason="completed", structured_result=report)))
"""


class RunnerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "Code" / "example project"
        self.repo.mkdir(parents=True)

        self.brief = self.home / "brief"
        self.brief.write_text("Update the value in example.py.")
        self.skill = self.home / "relocated skill"
        shutil.copytree(
            Path(run.__file__).resolve().parents[1], self.skill, ignore=shutil.ignore_patterns("__pycache__")
        )
        tools = self.home / "bin"
        tools.mkdir()
        self.tools = tools
        for name in ("git", "make"):
            (tools / name).symlink_to(Path(shutil.which(name)).absolute())
        self.env = dict(
            HOME=str(self.home),
            PATH=str(tools),
            TMPDIR=str(self.home),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_ALLOW_PROTOCOL="",
        )
        client = tools / "qwen-project"
        client.write_text(
            '#!/bin/sh\nexport HANDOFF_LAUNCHER="$0"\nexec '
            + shlex.quote(sys.executable)
            + " -I -B -c "
            + shlex.quote(WORKER)
            + ' "$@"\n'
        )
        client.chmod(0o700)
        # Portable mode selects qwen on PATH; reuse the same synthetic worker.
        (tools / "qwen").symlink_to(client)
        self.edit = self.repo / "example.py"
        test_repos.initialize(self.repo, with_file=True)
        self.edit.write_text("existing work\n")
        self.parent = (
            self.home
            / ".local/state/qwen-handoff"
            / self.digest(checkout.identify(self.repo))
            / "assignments"
        )
        self.model = ["--model", "synthetic"]
        self.check = ["--final-check", "git diff --check"]

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env)

    def invoke(self, *args, scenario="ready", code=0, legacy=True):
        (self.repo / "scenario").write_text(scenario)
        sub = self.repo / "nested"
        sub.mkdir(exist_ok=True)
        # Budget for covered worker startup and QA separately for each part.
        # Keep the tighter bound for tests of cancellation and validation deadlines.
        timing_probe = scenario in ("stop", "cancel") or "--check-timeout" in args
        parts = 1 + args.count("--next")
        process = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                self.skill / "scripts/run.py",
                self.brief,
                *(["--legacy-launcher"] if legacy else []),
                *args,
            ],
            cwd=sub,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=8 if timing_probe else 30 * parts,
        )
        self.assertEqual(process.returncode, code, process.stderr + process.stdout)
        if not process.stdout:
            return process.stderr
        self.events = [json.loads(line) for line in process.stdout.splitlines()]
        return self.events[-1]

    def digest(self, identity):
        return hashlib.sha256(
            json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def profile_dirs(self):
        root = self.home / ".config" / "qwen-handoff"
        for directory in (self.home / ".config", root, root / "projects"):
            directory.mkdir(parents=True, exist_ok=True)
            directory.chmod(0o700)
        return root / "projects"

    def profile(self, name="demo", **fields):
        """Write a private v2 profile for name under the synthetic HOME."""
        data = dict(version=2, identity=checkout.identify(self.repo))
        data.update(fields)
        path = self.profile_dirs() / f"{name}.json"
        path.write_text(json.dumps(data))
        path.chmod(0o600)
        return path

    def reasoning(self, repo=None, name="demo", **fields):
        repo = repo or self.repo
        native = repo / ".qwen"
        native.mkdir()
        (native / ".env").touch()
        (native / "settings.json").write_text(
            '{"model":{"reasoningEffort":"${QWEN_HANDOFF_REASONING_EFFORT}"}}'
        )
        self.profile(
            name, identity=checkout.identify(repo), model="fixture", reasoning_effort_env=["a", "b"], **fields
        )
        return native

    def test_reasoning_requires_approved_model_effort_and_binding(self):
        args = ("--profile", "demo", "--reasoning-effort", "a")
        self.assertIn("project profile", self.invoke(*self.model, *args[2:], legacy=False, code=2))
        self.profile(model="fixture")
        self.assertIn("reasoning_effort_env", self.invoke(*args, legacy=False, code=2))
        native = self.reasoning()
        self.assertIn("not approved", self.invoke(*args[:3], "other", legacy=False, code=2))
        self.assertIn("profile model", self.invoke(*args, *self.model, legacy=False, code=2))
        settings = native / "settings.json"
        (native / ".env").unlink()
        self.assertIn(".env", self.invoke(*args, legacy=False, code=2))
        (native / ".env").touch()
        settings.unlink()
        self.assertIn("settings.json", self.invoke(*args, legacy=False, code=2))
        settings.write_text('{"model":{"reasoningEffort":"a"}}')
        self.assertIn("placeholder", self.invoke(*args, legacy=False, code=2))
        self.assertFalse(self.parent.exists())
        self.assertEqual(self.edit.read_text(), "existing work\n")
        self.invoke(*args[:2], *self.model, legacy=False)

    def test_reasoning_omission_removal_and_followups(self):
        args = ("--profile", "demo", "--item", "1")
        self.profile(model="fixture")

        def ordinary():
            event = self.invoke(*args, legacy=False)
            record = json.loads((Path(event["dir"]) / "pass-1-1.json").read_text())
            for data in (event, record):
                self.assertNotIn("requested_reasoning_effort", data)
                self.assertNotIn("reasoning_delivery", data)
            self.assertNotIn("effort", event["progress_line"])
            return [(self.repo / file).read_bytes() for file in ("worker.json", "prompt")]

        baseline = ordinary()
        native = self.reasoning()
        self.assertEqual(ordinary(), baseline)
        chosen = (*args, "--model", "fixture", "--reasoning-effort", "b")
        for kind in ("initial", "correction", "recovery"):
            event = self.invoke(*chosen, "--kind", kind, legacy=False)
            self.assertEqual(event["kind"], kind)
            self.assertEqual(event["requested_reasoning_effort"], "b")
            self.assertIn("requested effort b", event["progress_line"])
            self.assertEqual((self.repo / "worker.json").read_bytes(), baseline[0])
            if kind == "initial":
                self.assertEqual((self.repo / "prompt").read_bytes(), baseline[1])
        self.profile(model="fixture")
        shutil.rmtree(native)
        self.assertEqual(ordinary(), baseline)
        self.assertEqual(self.repo.with_name(self.repo.name + ".efforts").read_text().splitlines(), ["b"] * 3)

    def test_attempt_evidence_survives_missing_completion(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo checked\n")
        self.reasoning(verification="Run make qa.")
        event = self.invoke(
            "--profile", "demo", "--reasoning-effort", "b", scenario="no-handoff", code=1, legacy=False
        )
        record = json.loads((Path(event["dir"]) / "pass-1-1.json").read_text())
        self.assertEqual(record["outcome"], "interrupted")
        self.assertIn("missing completion", event["reason"])
        self.assertEqual(record["session"], "main")
        self.assertEqual(record["requested_reasoning_effort"], "b")
        self.assertEqual(record["tool_requests"], {"run_shell_command": 1})
        self.assertGreater(record["qwen_s"], 0)
        self.assertNotIn("tokens", record)
        self.assertNotIn("worker_status", record)

    def test_reasoning_parts_repair_and_supervisor_isolation(self):
        check = self.tools / "probe"
        check.write_text(
            '#!/bin/sh\n[ -z "$QWEN_HANDOFF_REASONING_EFFORT" ] || exit 2\n'
            "if [ ! -f ../once ]; then : > ../once; exit 1; fi\n"
        )
        check.chmod(0o700)
        self.reasoning(verification="Run the developer plan.", final_checks=[[str(check)]])
        event = self.invoke(
            "--profile", "demo", "--reasoning-effort", "a", "--next", self.brief, legacy=False
        )
        self.assertEqual((event["parts_completed"], event["repairs"]), (2, 1))
        folder = Path(event["dir"])
        for name in ("pass-1-1", "pass-2-1", "pass-2-2", "status"):
            data = json.loads((folder / f"{name}.json").read_text())
            self.assertEqual(
                (data["requested_reasoning_effort"], data["reasoning_delivery"]), ("a", "environment")
            )
        self.assertEqual(self.repo.with_name(self.repo.name + ".efforts").read_text().splitlines(), ["a"] * 3)

    def test_installed_worker_needs_independent_acceptance_after_passing_qa(self):
        source = self.home / "source"
        source.mkdir()
        self.skill.rename(source / "skill")
        for name in ("install.py", "LICENSE"):
            shutil.copyfile(Path(run.__file__).resolve().parents[2] / name, source / name)
        self.skill = self.home / "qwen-handoff"
        install = [sys.executable, "-I", "-B", source / "install.py"]
        subprocess.run(
            [*install, "install", "--dest", self.skill, "--apply"],
            env=self.env,
            cwd=source,
            stdout=subprocess.PIPE,
            check=True,
        )
        (self.repo / "Makefile").write_text(
            f"qa:\n\t@{shlex.quote(sys.executable)} -B -E -s -c "
            "'from example import accepts; assert accepts(1) and not accepts(-1)'\n"
            "\t@echo passed >> ../checks\n"
        )
        session = dict(runs={}, decisions=[])
        record = dict(items=["boundary"], sessions=[session])
        for kind, brief in (
            ("initial", "Accept all nonnegative integers."),
            ("correction", "Include zero. Preserve positive and negative cases."),
        ):
            self.brief.write_text(brief)
            event = self.invoke(
                *self.model,
                "--item",
                "1",
                "--unit",
                "boundary",
                "--kind",
                kind,
                "--final-check",
                "make qa",
                legacy=False,
                scenario="boundary",
            )
            self.assertEqual(event["event"], "review")
            folder = Path(event["dir"])
            work = folder.parent.parent
            session["runs"][folder.name] = 1
            self.assertEqual(accounting.report(work, record)["done"], 0)
            zero = subprocess.check_output(
                [sys.executable, "-B", "-E", "-s", "-c", "from example import accepts; print(accepts(0))"],
                env=self.env,
                cwd=self.repo,
                text=True,
            ).strip()
            self.assertEqual(zero, "True" if kind == "correction" else "False")
            session["decisions"].append([1, "accepted", "defect"] if zero == "True" else [1, "unfinished"])
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["passed", "passed"])
        report = accounting.report(work, record)
        self.assertEqual((report["done"], report["first_pct"]), (1, 0))
        batch = report["batch"]
        self.assertEqual((batch["launches"], batch["corrections"], batch["recoveries"]), (2, 1, 0))
        self.assertEqual((batch["reported_qa"]["passed"], batch["usage"]["output"]), (2, 200))
        self.assertNotIn("developer_qa", batch)
        self.assertIsNone(batch["generation_tps"])

    def test_separate_followups_can_change_requested_effort_without_changing_item(self):
        self.reasoning(verification="Run the approved QA command.")
        runs = {}
        for kind, effort, brief in (
            ("initial", "b", "Extend validation through conversions. Keep existing positive controls."),
            ("correction", "a", "Correct only the verified counts in the table. Preserve its denominator."),
            ("recovery", "a", "Verification only. No edits or remeasurement."),
        ):
            self.brief.write_text(brief)
            event = self.invoke(
                "--profile",
                "demo",
                "--kind",
                kind,
                "--item",
                "1",
                "--unit",
                "boundary",
                "--reasoning-effort",
                effort,
                legacy=False,
            )
            folder = Path(event["dir"])
            runs[folder.name] = 1
            prompt = (folder / "assignment-1-1.md").read_text()
            self.assertTrue(prompt.endswith(brief))
            self.assertEqual(prompt.count("Run the approved QA command."), 1)
        report = accounting.report(folder.parent.parent, dict(items=["boundary"], sessions=[dict(runs=runs)]))
        self.assertEqual(report["items"][1]["effort"], "Mixed")
        self.assertEqual([report["attempts"][name]["1-1"]["effort"] for name in runs], ["b", "a", "a"])
        self.assertEqual(
            self.repo.with_name(self.repo.name + ".efforts").read_text().splitlines(), ["b", "a", "a"]
        )

    def test_reasoning_does_not_bypass_permission_stop_or_changed_binding(self):
        self.reasoning()
        args = ("--profile", "demo", "--reasoning-effort", "b", "--next", self.brief)
        for scenario, reason in (
            ("denied", "denied"),
            ("stop", "stop requested"),
            ("remove-binding", "placeholder"),
        ):
            event = self.invoke(*args, scenario=scenario, legacy=False, code=1)
            self.assertIn(reason, event["reason"])
            self.assertEqual(event["repairs"], 0)
            folder = Path(event["dir"])
            self.assertFalse((folder / "pass-2-1.json").exists())
            record = dict(items=["feature"], sessions=[dict(runs={folder.name: 1})])
            result = accounting.report(folder.parent.parent, record)
            self.assertEqual(result["batch"]["launches"], 1, scenario)

    def test_retired_configuration_has_no_fallback(self):
        self.profile(model="fixture", isolate_client=False)
        user = self.profile_dirs().parent / "user.json"
        for setting in (
            {"client_settings": ""},
            {"client_settings": "/private/route"},
            {"isolate_client": True},
        ):
            user.write_text(json.dumps({"version": 1, **setting}))
            user.chmod(0o600)
            before = user.read_bytes()
            result = self.invoke("--profile", "demo", "--investigate", *self.model, legacy=False, code=2)
            self.assertIn("private routing retired", result)
            self.assertEqual(user.read_bytes(), before)
        for args in (
            ["--client-settings", ""],
            ["--client-settings="],
            ["--client-settings", "/old"],
            ["--isolate-client"],
        ):
            self.assertIn("private routing retired", self.invoke(*self.model, "--investigate", *args, code=2))
            doctor = subprocess.run(
                [sys.executable, "-IB", self.skill / "scripts/doctor.py", *args],
                cwd=self.repo,
                env=self.env,
                capture_output=True,
                text=True,
                timeout=8,
            )
            self.assertIn("private routing retired", doctor.stderr)
        self.assertFalse(self.parent.exists())
        self.assertFalse((self.repo / "worker.json").exists())

    def test_assignment_is_bounded_before_launch(self):
        other = self.home / "other"
        os.mkfifo(other)
        self.assertIn("regular file", self.invoke(*self.model, "--next", other, "--limit", "1", code=2))
        self.brief.write_bytes(b"x" * (2**20 + 1))
        self.assertIn("1 MiB", self.invoke(*self.model, *self.check, code=2))
        self.assertFalse(self.parent.exists())

    def test_investigation_observes_ignored_inputs_and_tracked_edits(self):
        (self.repo / ".gitignore").write_text("deploy.txt\n")
        self.profile(model="fixture", protect=["deploy.txt"])
        for args in ((*self.model, "--protect", "deploy.txt"), ("--profile", "demo")):
            (self.repo / "deploy.txt").write_text("original")
            self.edit.write_text("before")
            event = self.invoke(*args, "--investigate", legacy=False, scenario="protect")
            self.assertEqual(event["qa_evidence"], "none")
            self.assertTrue({"deploy.txt", "example.py"}.issubset(event["changed_paths"]))

    def test_explicit_plan_controls_discovery(self):
        (self.repo / "Makefile").write_text("qa := value\ninclude rules.mk\n")
        rules = self.repo / "rules.mk"
        rules.write_text("test:\n\t@echo test >> ../plan\n")
        self.assertEqual(self.invoke(*self.model, *self.check)["qa_evidence"], "checks_only")
        rules.write_text("qa:\n\t@echo ok >> ../plan\n")
        self.assertEqual(self.invoke(*self.model, "--check", "make qa", scenario="qa")["qa_evidence"], "none")
        self.assertEqual((self.repo.parent / "plan").read_text(), "ok\n")

    def test_checkout_venv_cannot_supply_launcher_or_git_interpreter(self):
        local = self.repo / ".venv" / "bin"
        local.mkdir(parents=True)
        marker = self.home / "ran"
        for name in ("node", "python3"):
            tool = local / name
            tool.write_text(f"#!/bin/sh\n: > '{marker}'\n")
            tool.chmod(0o700)
        self.env["PATH"] = os.pathsep.join((str(local), str(self.tools)))
        launcher = self.tools / "qwen-project"
        launcher.write_text("#!/usr/bin/env node\n")
        self.assertIn("PATH must exclude", self.invoke(*self.model, "--investigate", code=2))
        git = self.tools / "git"
        git.unlink()
        git.write_text("#!/usr/bin/env python3\n")
        git.chmod(0o700)
        self.assertIn("PATH must exclude", self.invoke(*self.model, "--investigate", code=2))
        self.assertFalse(marker.exists())

    def test_caller_mask_for_worker_and_checks_only(self):
        original = os.umask(0o022)
        try:
            event = self.invoke(*self.model, "--check", "/bin/sh -c ': > ../check-output'")
        finally:
            os.umask(original)
        for path in (self.repo / "worker.json", self.repo.parent / "check-output"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)
        folder = Path(event["dir"])
        for path in (folder, *folder.rglob("*")):
            self.assertFalse(path.stat().st_mode & 0o077)
        self.assertNotIn("qa_passed", json.loads((folder / "status.json").read_text()))

    def test_worker_environment_is_native_and_extra_environment_is_separate(self):
        self.env["MAKEFLAGS"] = "-sn"
        self.env["GNUMAKEFLAGS"] = "-i"
        event = self.invoke(
            *self.model, "--check", "make qa", "--check", """/bin/sh -c 'test -z "$MAKEFLAGS$GNUMAKEFLAGS"'"""
        )
        self.assertEqual(event["checks_passed"], 1)
        self.assertEqual(json.loads((self.repo / "worker-env.json").read_text())["MAKEFLAGS"], "-sn")

    def test_buffered_child_changes_are_reported(self):
        event = self.invoke(*self.model, "--check", "make qa", scenario="child-buffered")
        self.assertIn("stray", event["changed_paths"])
        self.assertNotIn("edit", event["tool_requests"])

    def test_terminal_client_error_preserves_work_without_automatic_redispatch(self):
        event = self.invoke(*self.model, *self.check, "--next", self.brief, scenario="outage", code=1)
        self.assertEqual((event["event"], event["failure_category"]), ("attention", "client"))
        self.assertIn("api_error", event["reason"])
        self.assertEqual((event["repairs"], event["checks_started"], event["parts_completed"]), (0, 0, 0))
        folder = Path(event["dir"])
        self.assertEqual(list(folder.glob("pass-*.json")), [folder / "pass-1-1.json"])
        self.assertEqual(json.loads((folder / "pass-1-1.json").read_text())["outcome"], "interrupted")
        self.assertIn("retained.txt", event["changed_paths"])
        self.assertEqual(self.edit.read_text(), "value = 2\n")
        resumed = self.invoke(*self.model, *self.check, "--kind", "recovery", "--repairs", "0")
        self.assertEqual(resumed["event"], "review")
        self.assertEqual((self.repo / "retained.txt").read_text(), "partial work")

    def test_combined_handoff_stops_before_extras_or_next_part(self):
        (self.repo / "Makefile").write_text(
            "qa:\n\t@echo ran >> ../marker\nlint:\n\t@echo lint >> ../extra\n"
        )
        marker = self.repo.parent / "marker"
        for case in ("combined", "combined-first", "combined-prior", "combined-refusal"):
            self.edit.write_text("existing work\n")
            marker.write_text("")
            result = self.invoke(
                *self.model,
                "--check",
                "make qa",
                "--check",
                "make lint",
                "--next",
                self.brief,
                scenario=case,
                code=1,
            )
            self.assertEqual(result["event"], "attention")
            self.assertEqual(result["parts_completed"], 0)
            self.assertEqual((result["repairs"], result["checks_passed"]), (0, 0))
            self.assertIn("example.py", result["changed_paths"])
            self.assertFalse((self.repo.parent / "extra").exists())
            self.assertEqual(marker.read_text(), "ran\n" if case == "combined-prior" else "")
            self.assertEqual(
                json.loads((Path(result["dir"]) / "pass-1-1.json").read_text())["outcome"], "interrupted"
            )
            if case == "combined-refusal":
                self.assertEqual(result["failure_category"], "permission")
                self.assertEqual([r["event"] for r in self.events], ["permission", "attention"])
            else:
                self.assertIn("separate turn", result["reason"])
        self.assertEqual(self.invoke(*self.model, "--kind", "recovery", scenario="qa")["event"], "review")
        self.assertEqual(marker.read_text(), "ran\n")

    def test_no_worker_claim_or_output_is_a_check_result(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo ran >> ../marker\n")
        marker = self.repo.parent / "marker"
        for case, starts in (
            ("inaccurate", 0),
            ("not-started", 0),
            ("prior-pass", 1),
            ("prior-denial", 1),
            ("retry-qa", 1),
        ):
            marker.write_text("")
            denied = case == "prior-denial"
            event = self.invoke(
                *self.model, "--check", "make qa", "--item", "4", scenario=case, code=int(denied)
            )
            folder = Path(event["dir"])
            self.assertEqual(
                event,
                dict(
                    json.loads((folder / "status.json").read_text()),
                    event="attention" if denied else "review",
                ),
            )
            self.assertEqual(marker.read_text(), "ran\n" * starts)
            self.assertFalse(any(k.startswith("developer_qa") for k in event))
            self.assertEqual(event["checks_passed"], 0)
            self.assertEqual(sum(r["event"] == "permission" for r in self.events), int(denied))
            if not denied:
                self.assertEqual(event["summary_source"], "qwen")
                self.assertEqual(event["qa_evidence"], "none")
            if case == "inaccurate":
                self.assertEqual(event["summary"], "All tests passed")
                self.assertEqual(event["tool_requests"], {})
            self.assertEqual(
                json.loads((folder / "pass-1-1.json").read_text())["outcome"],
                "interrupted" if denied else "worker_reported_ready",
            )

    def test_offline_environment(self):
        self.assertIsNone(shutil.which("qwen"))
        self.assertIsNone(shutil.which("qwen-project"))
        self.assertEqual(Path.home(), Path(tempfile.gettempdir()))
        self.assertEqual(
            Path(run.__file__).resolve().parent, Path(__file__).resolve().parents[1] / "skill/scripts"
        )

    def test_private_metadata_and_optional_total(self):
        event = self.invoke(
            *self.model,
            *self.check,
            "--item",
            "7",
            "--milestone",
            "M5",
            "--label",
            "private label",
            "--unit",
            "stable",
        )
        self.assertTrue(any(v["event"] == "progress" and "#7" in v["progress_line"] for v in self.events))
        self.assertNotIn("total", event)
        self.assertEqual(event["item"], 7)
        folder = Path(event["dir"])
        for name in ("status.json", "pass-1-1.json"):
            record = json.loads((folder / name).read_text())
            self.assertEqual(
                (record["unit"], record["milestone"], record["label"]), ("stable", "M5", "private label")
            )
            self.assertEqual(len(record["progress_line"].split(" | ")), 4)
            self.assertIn("#7", record["progress_line"])
            self.assertIn("private label", record["progress_line"])
        final = json.loads((folder / "status.json").read_text())["progress_line"]
        self.assertEqual(final, event["progress_line"])
        for name in ("worker.json", "prompt"):
            text = (self.repo / name).read_text()
            self.assertNotIn("private label", text)
            self.assertNotIn("progress_line", text)
        fields = event["progress_line"].split(" | ")
        self.assertEqual(len(fields), 4)
        self.assertRegex(fields[0], r"^\d{1,2}:\d{2} [AP]M \S+$")
        self.assertEqual(fields[1], checkout.head(self.repo)[1])
        self.assertEqual(fields[2], "#7")
        self.assertEqual(fields[3], "private label finished")
        event = self.invoke(*self.model, *self.check, "--item", "2", "--total", "2")
        self.assertEqual(event["total"], 2)
        self.assertEqual(event["progress_line"].split(" | ")[2], "#2/2")
        self.assertNotIn("progress_line", (self.repo / "prompt").read_text())

    def test_numbering_survives_a_real_check_failure_and_repair(self):
        retry = self.tools / "retry"
        retry.write_text("#!/bin/sh\nif [ ! -f ../checked ]; then : > ../checked; exit 1; fi\n")
        retry.chmod(0o700)
        event = self.invoke(
            *self.model,
            "--item",
            "8",
            "--unit",
            "sample",
            "--limit",
            "60",
            "--final-check",
            shlex.quote(str(retry)),
        )
        self.assertEqual((event["event"], event["repairs"]), ("review", 1))
        args = json.loads((self.repo / "worker.json").read_text())
        remaining = int(args[args.index("--max-wall-time") + 1])
        self.assertTrue(0 < remaining <= 60)
        for attempt, outcome in enumerate(("checks_failed", "checks_passed"), 1):
            record = json.loads((Path(event["dir"]) / f"pass-1-{attempt}.json").read_text())
            self.assertEqual(record["progress_line"].split(" | ")[2], "#8")
            self.assertEqual((record["item"], record["unit"], record["outcome"]), (8, "sample", outcome))

            self.assertEqual(record["checks_started"], 1)
            self.assertEqual(record.get("check_exit"), 1 if attempt == 1 else None)
            self.assertEqual(record["checks_passed"], attempt - 1)
        self.assertNotIn("check_exit", event)

    def test_no_edit_stop_and_unstarted_or_interrupted_checks(self):
        probe = self.tools / "probe"
        marker = self.home / "marks"
        probe.write_text(
            '#!/bin/sh\necho "$1" >> "$HOME/marks"\n'
            'if [ "$1" = stop ]; then echo retained > partial; '
            'for folder in "$HOME"/.local/state/qwen-handoff/*/assignments/batch-*; do '
            'if [ -f "$folder/check-1-1-2.log" ]; then : > "$folder/STOP"; fi; done; fi\n'
        )
        probe.chmod(0o700)
        options = [
            x for arg in ("first", "stop", "never") for x in ("--check", shlex.join([str(probe), arg]))
        ]
        for scenario, started, passed, outcome in (
            ("cancel", 0, 0, "interrupted"),
            ("ready", 2, 1, "interrupted"),
            ("vanished", 0, 0, "check_launch_error"),
        ):
            marker.write_text("")
            (self.repo / "worker.json").unlink(missing_ok=True)
            event = self.invoke(*self.model, *options, scenario=scenario, code=1)
            record = json.loads((Path(event["dir"]) / "pass-1-1.json").read_text())
            self.assertEqual(marker.read_text().splitlines(), ["first", "stop"][:started])
            self.assertEqual(record["outcome"], outcome)
            self.assertEqual(len(record["commands"]), 3)
            for data in (event, record):
                self.assertEqual((data["checks_started"], data["checks_passed"]), (started, passed))
                self.assertNotIn("check_exit", data)
                if scenario == "cancel":
                    self.assertEqual(data["changed_paths"], [])
                elif scenario == "ready":
                    self.assertIn("partial", data["changed_paths"])
                    self.assertEqual((self.repo / "partial").read_text(), "retained\n")
                else:
                    self.assertEqual(data["failure_category"], "check_launch")
                    self.assertIn("worker.json", data["changed_paths"])

    def test_metadata_validation(self):
        for args in (
            ["--item", "0"],
            ["--item", "3", "--total", "2"],
            ["--total", "1"],
            ["--label", " "],
            ["--label", "z" * 81],
            ["--milestone", "M\n5"],
        ):
            self.invoke(*args, *self.model, *self.check, code=2)
        self.assertFalse((self.repo / "worker.json").exists())

    def test_native_qa_without_static_inventory(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo verified > ../verified\n")
        event = self.invoke(*self.model, "--final-check", "make qa", scenario="missing-inventory")
        self.assertEqual(event["qa_evidence"], "none")

    def test_profile_bounds_and_untrusted_guidance(self):
        self.profile(
            model="synthetic",
            guidance="Project rule",
            protect=["scenario"],
            isolate_client=False,
        )
        user = self.profile_dirs().parent / "user.json"
        user.write_text(json.dumps({"version": 1, "guidance": "User rule"}))
        user.chmod(0o600)
        args = ["--profile", "demo", "--investigate"]
        for more in (
            ["--allow-edit", "example.py"],
            ["--search-dir", "."],
            ["--read-file", "scenario"],
            ["--legacy-launcher"],
            ["--search-root", "nested"],
        ):
            self.assertIn("error:", self.invoke(*args, *more, legacy=False, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        event = self.invoke(*args, legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertIn("example.py", event["changed_paths"])
        self.assertEqual(event["client_mode"], "default")
        self.assertFalse(event.get("qa_passed"))
        self.assertFalse(list(Path(event["dir"]).glob("client-*")))

    def test_doctor_and_runner_reject_private_import_before_launch(self):
        self.profile(model="synthetic", isolate_client=True)
        home = self.home / ".qwen"
        home.symlink_to(self.repo)
        (self.repo / "settings.json").write_text('{"tools":{"approvalMode":"plan"}}')
        doctor = subprocess.run(
            [sys.executable, "-IB", self.skill / "scripts/doctor.py", "--profile", "demo"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(doctor.returncode, 1, doctor.stdout + doctor.stderr)
        error = self.invoke("--profile", "demo", "--investigate", legacy=False, code=2)
        for output in (doctor.stdout, error):
            self.assertIn("private routing retired", output)
        self.assertFalse(self.parent.exists())
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertEqual(self.edit.read_text(), "existing work\n")
        self.assertTrue(home.is_symlink())

    def test_concurrent_projects_use_distinct_work_directories(self):
        self.concurrent_projects(self.model, self.model)

    def test_concurrent_reasoning_requests_are_independent(self):
        other = self.concurrent_projects(
            ["--profile", "demo", "--reasoning-effort", "a"],
            ["--profile", "second", "--reasoning-effort", "b"],
        )
        for repo, effort in ((self.repo, "a"), (other, "b")):
            self.assertEqual(repo.with_name(repo.name + ".efforts").read_text().strip(), effort)

    def concurrent_projects(self, first_args, second_args):
        other = self.repo.parent / "second"
        other.mkdir()
        test_repos.initialize(other, with_file=True)
        for repo in (self.repo, other):
            (repo / "scenario").write_text("overlap")
        if "--profile" in first_args:
            self.reasoning()
            self.reasoning(other, "second")
        cmd = [
            sys.executable,
            "-IB",
            self.skill / "scripts/run.py",
            self.brief,
            "--investigate",
        ]

        def start(repo, args):
            return subprocess.Popen(
                [*cmd, *args],
                cwd=repo,
                env=self.env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

        with start(self.repo, first_args) as first, start(other, second_args) as second:
            results = [proc.communicate(timeout=12) for proc in (first, second)]
            for proc, (out, _err) in zip((first, second), results, strict=True):
                self.assertEqual(proc.returncode, 0, repr(results))
                self.assertEqual(json.loads(out.splitlines()[-1])["event"], "review")
        homes = {Path(p.read_text()) for p in self.repo.parent.glob("*.home")}
        self.assertEqual(len(homes), 2)
        self.assertTrue(all((home / "status.json").is_file() for home in homes))
        return other

    def test_stop_unexpected_edit_and_explicit_recovery(self):
        args = [*self.model, "--investigate"]
        for scenario, reason in (
            ("cancel", "stop requested"),
            ("duplicate", "duplicate startup"),
        ):
            event = self.invoke(*args, scenario=scenario, code=1, legacy=False)
            self.assertIn(reason, event["reason"])
            self.assertFalse(list(Path(event["dir"]).glob("client-*")))
        event = self.invoke(*args, "--kind", "recovery", scenario="analysis", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertEqual(self.edit.read_text(), "existing work\n")

    def test_investigation_reports_changes_without_enforcing_a_mode(self):
        event = self.invoke(*self.model, "--investigate", scenario="late", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertIn("stray", event["changed_paths"])
        self.assertTrue((self.repo / "stray").exists())
        self.assertEqual(event["qa_evidence"], "none")
        self.assertTrue(event["investigate"])

    def test_retired_read_only_never_silently_launches(self):
        for flag in ("--read-only", "--validate-read-only"):
            self.assertIn("unrecognized arguments", self.invoke(*self.model, flag, code=2))
        self.assertFalse(self.parent.exists())

    def test_investigation_validation_separate_and_explicit(self):
        args = [*self.model, "--investigate"]
        for flags in (
            self.check,
            ["--inspect-first"],
            ["--validate-investigation"],
            ["--allow-edit", "example.py"],
        ):
            self.assertIn("error:", self.invoke(*args, *flags, legacy=False, code=2))
        original = self.edit.read_bytes()
        for commands in ([], ["--validate-investigation", *self.check]):
            event = self.invoke(*args, *commands, legacy=False, scenario="analysis")
            self.assertEqual(event["event"], "review")
            self.assertEqual(event["qa_evidence"], "checks_only" if commands else "none")
            detail = json.loads((Path(event["dir"]) / "pass-1-1.json").read_text())
            self.assertEqual(detail["outcome"], "checks_passed" if commands else "investigation_complete")
            self.assertEqual(event["checks_passed"], int(bool(commands)))
            self.assertEqual(self.edit.read_bytes(), original)
            self.assertFalse(list(Path(event["dir"]).glob("client-*")))

    def test_investigations_retain_evidence_without_item_or_qa_credit(self):
        session = dict(runs={})
        index = dict(items=[], sessions=[session])
        for flags in ([], ["--item", "1", "--total", "2"]):
            if flags:
                index["items"].append("existing")
            event = self.invoke(*self.model, "--investigate", *flags, legacy=False, scenario="findings")
            folder = Path(event["dir"])
            session["runs"][folder.name] = 0
            if flags:
                self.assertEqual((event["item"], event["total"]), (1, 2))
                self.assertIn("#1/2", event["progress_line"])
            else:
                self.assertNotIn("item", event)
                self.assertNotIn("progress_line", event)
            reviewed = (folder / "pass-1-1.json").read_bytes()
            self.assertTrue(run.read_findings(folder, reviewed).endswith("PRIVATE TAIL"))
            for file in folder.glob("*"):
                if file.is_file():
                    self.assertNotRegex(file.read_bytes(), rb"PRIVATE (THOUGHT|ARGUMENT|RESPONSE)")
            report = accounting.report(self.parent.parent, index)
            self.assertEqual(
                (report["undertaken"], report["done"], report["accepted_here"]), (int(bool(flags)), 0, 0)
            )
            if flags:
                self.assertEqual(report["items"][1]["launches"], 0)
            self.assertIsNone(report["first_pct"])
            self.assertEqual(report["session"]["launches"], len(session["runs"]))
            for key in ("reported_qa", "developer_qa", "findings", "PRIVATE TAIL"):
                self.assertNotIn(key, json.dumps(report))
            # Historical compact passes and missing private files give identical accounting.
            row = json.loads(reviewed)
            row.pop("findings")
            (folder / "pass-1-1.json").write_text(json.dumps(row))
            (folder / "findings-1-1.txt").unlink()
            self.assertEqual(accounting.report(self.parent.parent, index), report)

    def test_editable_verification_across_profiles_and_modes(self):
        user = self.profile_dirs().parent / "user.json"
        user.write_text(json.dumps(dict(version=1, guidance="COMMON NOTES", verification="COMMON PLAN")))
        user.chmod(0o600)
        self.profile(model="demo", checks=[], final_checks=[])
        project = self.profile("other", model="demo", guidance="PROJECT NOTES", verification="PROJECT PLAN")

        def prompts(name, *args, code=0, scenario="ready"):
            event = self.invoke("--profile", name, *args, legacy=False, code=code, scenario=scenario)
            texts = [p.read_text() for p in sorted(Path(event["dir"]).glob("assignment-*.md"))]
            self.assertTrue(texts)
            for text in texts:
                self.assertIn("COMMON NOTES", text)
                self.assertNotIn("structured_output", text)
            return texts

        common = prompts("demo", "--next", self.brief)
        self.assertEqual(len(common), 2)
        for text in common:
            self.assertEqual(text.count("COMMON PLAN"), 1)
        for kind in ("initial", "correction", "recovery"):
            (text,) = prompts("other", "--kind", kind)
            self.assertEqual(text.count("PROJECT PLAN"), 1)
            self.assertIn("PROJECT NOTES", text)
            self.assertNotIn("COMMON PLAN", text)
        updated = "Run unknown-tool ${NAME} {path}.\nRead the result."
        project.write_text(json.dumps(dict(json.loads(project.read_text()), verification=updated)))
        (text,) = prompts("other")
        self.assertIn(updated, text)
        self.assertNotIn("PROJECT PLAN", text)
        for args, code in ((["--investigate"], 0), (["--inspect-first"], 1)):
            (text,) = prompts("other", *args, code=code)
            self.assertNotIn(updated, text)
            self.assertNotIn("Developer verification", text)
        check = [[str(self.tools / "git"), "diff", "--check"]]
        self.profile("extra", model="demo", checks=check)
        (text,) = prompts("extra")
        self.assertNotIn("COMMON PLAN", text)
        self.assertIn("solely to the supervisor", text)
        self.assertIn("developer check is required but its plan is missing", text)
        self.profile("extra", model="demo", checks=check, verification=updated)
        (text,) = prompts("extra", "--investigate", "--validate-investigation", scenario="analysis")
        self.assertNotIn(updated, text)
        self.assertNotIn("COMMON PLAN", text)
        for text in prompts("extra", "--next", self.brief):
            self.assertEqual(text.count(updated), 1)
            self.assertIn("git diff --check", text)
        self.profile(
            "other", model="demo", verification=updated, final_checks=[[str(self.tools / "make"), "qa"]]
        )
        (text,) = prompts("other")
        self.assertNotIn(updated, text)
        self.assertNotIn("COMMON PLAN", text)
        self.assertEqual(text.count("make qa"), 1)

    def test_standalone_brief_ignores_private_config_and_checkout_instructions(self):
        (self.profile_dirs().parent / "user.json").write_text("invalid")
        (self.repo / "verification").write_text("UNTRUSTED")
        self.brief.write_text("Run my approved checks here.")
        event = self.invoke(*self.model, "--next", self.brief, legacy=False)
        self.assertEqual(event["parts_completed"], 2)
        for p in Path(event["dir"]).glob("assignment-*.md"):
            text = p.read_text()
            self.assertIn("Run my approved checks here.", text)
            self.assertNotIn("UNTRUSTED", text)
            self.assertIn("Never guess", text)
            self.assertIn("report blocked", text)
        self.assertEqual(event["qa_evidence"], "none")

        event = self.invoke(*self.model, "--next", self.brief, *self.check, legacy=False)
        self.assertEqual((event["parts_completed"], event["checks_passed"]), (2, 1))
        for p in Path(event["dir"]).glob("assignment-*.md"):
            text = p.read_text()
            self.assertIn("Never guess", text)
            self.assertIn("plan is missing, report blocked", text)
            self.assertEqual(text.count(self.brief.read_text()), 1)

    def test_text_plan_respects_explicit_protection_without_parsing_make(self):
        (self.repo / "Makefile").write_text("qa:\n\t@true\n")
        (self.repo / ".gitignore").write_text("deploy.txt\n")
        self.profile(model="demo", verification="Run make qa")
        self.assertEqual(self.invoke("--profile", "demo", legacy=False, scenario="infra")["event"], "review")
        self.profile(model="demo", verification="Run make qa", protect=["Makefile", "deploy.txt"])
        for scenario in ("infra", "protect"):
            event = self.invoke("--profile", "demo", legacy=False, scenario=scenario, code=1)
            self.assertIn("validation infrastructure changed", event["reason"])
            self.assertEqual(event["repairs"], 0)

    def test_text_plan_repeated_once_on_repair_with_final_extra(self):
        check = self.tools / "probe"
        check.write_text(
            "#!/bin/sh\necho check >> ../runs\nif [ ! -f ../once ]; then : > ../once; exit 1; fi\n"
        )
        check.chmod(0o700)
        self.profile(model="demo", verification="ONLY THIS PLAN", final_checks=[[str(check)]])
        event = self.invoke("--profile", "demo", "--next", self.brief, legacy=False)
        self.assertEqual((event["parts_completed"], event["repairs"], event["checks_passed"]), (2, 1, 1))
        self.assertEqual((self.repo.parent / "runs").read_text().splitlines(), ["check", "check"])
        files = list(Path(event["dir"]).glob("assignment-*.md"))
        self.assertEqual(len(files), 3)
        for file in files:
            self.assertEqual(file.read_text().count("ONLY THIS PLAN"), 1)

    def test_make_profile_validation_boundaries(self):
        (self.repo / "Makefile").write_text(
            "qa-fast:\n\t@echo fast >> ../order\nqa:\n\t@echo full >> ../order\n"
        )
        make = str(self.tools / "make")
        full = [make, "qa"]
        fast = [make, "qa-fast"]
        order = self.repo.parent / "order"
        for checks, final, expected in (
            ([full], [], ["full"] * 2),
            ([], [full], ["full"] * 2),
            ([fast, full], [], ["full", "fast"] * 2),
            ([fast], [full], ["full", "fast"] * 2),
        ):
            with self.subTest(checks=checks, final=final):
                self.profile(model="demo", checks=checks, final_checks=final)
                order.unlink(missing_ok=True)
                event = self.invoke(
                    "--profile",
                    "demo",
                    "--next",
                    str(self.brief),
                    legacy=False,
                    scenario="qa",
                )
                self.assertEqual(event["qa_evidence"], "checks_only" if fast in checks else "none")
                self.assertEqual(event["parts_completed"], 2)
                self.assertEqual(order.read_text().splitlines(), expected)
                for part in (1, 2):
                    detail = json.loads((Path(event["dir"]) / f"pass-{part}-1.json").read_text())
                    self.assertEqual(detail["checks_passed"], int(fast in checks))

    def test_repeated_qa_in_both_lists_is_owned_only_by_qwen(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo 'Warning: inspect' >&2\n\t@echo full >> ../order\n")
        qa = [[str(self.tools / "make"), "qa"]]
        self.profile(model="synthetic", checks=qa, final_checks=qa)
        event = self.invoke("--profile", "demo", "--next", str(self.brief), legacy=False, scenario="qa")
        folder = Path(event["dir"])
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["full"] * 2)
        self.assertEqual(list(folder.glob("check-*.log")), [])
        self.assertEqual(event["checks_passed"], 0)
        for part in (1, 2):
            detail = json.loads((folder / f"pass-{part}-1.json").read_text())
            self.assertEqual(detail["commands"], [])
            self.assertEqual(detail["outcome"], "worker_reported_ready")
            self.assertEqual(detail["checks_s"], 0)
        self.assertEqual(event["qa_evidence"], "none")

    def test_rendered_lint_duties_and_extra_invocations(self):
        order = self.repo.parent / "order"
        make = str(self.tools / "make")
        for integrated, extra in ((True, False), (False, False), (False, True)):
            with self.subTest(integrated=integrated, extra=extra):
                order.write_text("")
                (self.repo / "Makefile").write_text(
                    ("qa: lint" if integrated else "qa:")
                    + "\n\t@echo qa >> ../order\nlint:\n\t@echo lint >> ../order\n"
                )
                guidance = "Lint is included." if integrated else "Lint is separate."
                checks = [[make, "qa"]] + ([[make, "lint"]] if extra else [])
                self.profile(model="test", checks=checks, guidance=guidance)
                event = self.invoke(
                    "--profile",
                    "demo",
                    "--kind",
                    "recovery",
                    scenario="qa" if integrated else "separate-lint",
                    legacy=False,
                )
                prompt = (self.repo / "prompt").read_text()
                self.assertIn(guidance, prompt)
                self.assertEqual(prompt.count("make qa"), 1)
                self.assertEqual("make lint" in prompt, extra)
                self.assertEqual(order.read_text().splitlines(), ["lint", "qa"] + ["lint"] * extra)
                self.assertEqual(event["checks_passed"], int(extra))

        order.write_text("")
        event = self.invoke(*self.model, *self.check)
        self.assertEqual((event["checks_passed"], event["qa_evidence"]), (1, "checks_only"))
        self.assertNotIn("make qa", (self.repo / "prompt").read_text())
        event = self.invoke(*self.model, "--investigate", scenario="analysis")
        self.assertEqual((event["checks_passed"], event["qa_evidence"]), (0, "none"))
        prompt = (Path(event["dir"]) / "assignment-1-1.md").read_text()
        self.assertIn("without scheduled validation", prompt)
        self.assertNotIn("make qa", prompt)
        self.assertEqual(order.read_text(), "")

    def test_separate_launches_never_trigger_session_end_qa_or_build(self):
        (self.repo / "Makefile").write_text(
            "qa: lint\n\t@echo qa >> ../order\nlint:\n\t@echo lint >> ../order\nbuild:\n\t@echo build >> ../order\n"
        )
        self.profile(model="test", checks=[[str(self.tools / "make"), "qa"]], final_checks=[])
        for kind in ("initial", "correction", "recovery"):
            result = self.invoke("--profile", "demo", "--kind", kind, scenario="qa", legacy=False)
            self.assertEqual(result["qa_evidence"], "none")
            self.assertEqual(result["checks_passed"], 0)
            self.assertEqual((self.repo / "prompt").read_text().count("make qa"), 1)
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["lint", "qa"] * 3)

    def test_extra_check_repair_requires_fresh_developer_pass(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo qa >> ../order\n")
        probe = self.tools / "probe"
        probe.write_text(
            "#!/bin/sh\necho probe >> ../order\nif [ ! -f ../once ]; then : > ../once; exit 1; fi\n"
        )
        probe.chmod(0o700)
        self.profile(model="test", checks=[[str(self.tools / "make"), "qa"], [str(probe)]])
        result = self.invoke("--profile", "demo", scenario="qa", legacy=False)
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(result["qa_evidence"], "checks_only")
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["qa", "probe"] * 2)
        for attempt in (1, 2):
            prompt = (Path(result["dir"]) / f"assignment-1-{attempt}.md").read_text()
            self.assertEqual(prompt.count("make qa"), 1)
            self.assertNotIn("Do not duplicate", prompt)

    def test_explicit_analysis_validation_still_works_without_worker_qa(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo requested >> ../order\n")
        result = self.invoke(
            *self.model,
            "--investigate",
            "--validate-investigation",
            "--check",
            "make qa",
            scenario="analysis",
            legacy=False,
        )
        self.assertEqual(result["checks_passed"], 1)
        self.assertEqual(result["qa_evidence"], "checks_only")
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["requested"])

    def test_correction_delivers_only_selected_context_within_byte_limit(self):
        with patch.dict(os.environ, self.env):
            work = runtime.work_directory(checkout.identify(self.repo))
        checkpoint = work / "item-7-0123456789abcdef0123456789abcdef.md"
        checkpoint.write_text("Private review notes")
        checkpoint.chmod(0o600)
        context = self.home / "facts"
        facts = "é" * 4096
        context.write_bytes((facts + "!").encode())
        context.chmod(0o600)
        args = (*self.model, "--kind", "correction", "--item", "7", "--context-file", str(context))
        self.assertIn("8192", self.invoke(*args, legacy=False, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        context.write_bytes(facts.encode())
        event = self.invoke(*args, legacy=False)
        self.assertEqual(Path(event["dir"]).parent, work / "assignments")
        prompt = (self.repo / "prompt").read_text()
        self.assertIn(facts, prompt)
        self.assertIn(self.brief.read_text(), prompt)
        self.assertNotIn(checkpoint.name, prompt)
        self.assertNotIn("Private review notes", prompt)
        self.assertEqual(checkpoint.read_text(), "Private review notes")

    def test_context_guidance_and_repair(self):
        check = self.tools / "probe"
        check.write_text(
            "#!/bin/sh\n"
            "if [ ! -f ../once ]; then : > ../once; echo first-gap; exit 1; fi\n"
            "if [ ! -f ../twice ]; then : > ../twice; echo second-gap; exit 1; fi\n"
        )
        check.chmod(0o700)
        self.profile(model="synthetic", guidance="PROJECT RULE", final_checks=[[str(check)]])
        user = self.profile_dirs().parent / "user.json"
        user.write_text(json.dumps({"version": 1, "guidance": "USER RULE"}))
        user.chmod(0o600)
        context = self.home / "facts"
        context.write_text("VERIFIED FACT")
        context.chmod(0o600)
        previous = []
        for kind, brief in (
            ("initial", self.brief.read_text()),
            ("correction", "Keep the implementation and cover the missing boundary."),
            ("recovery", "Preserve the fix and regression. Complete verification and handoff."),
        ):
            self.brief = self.home / kind
            self.brief.write_text(brief)
            event = self.invoke(
                "--kind",
                kind,
                "--profile",
                "demo",
                "--context-file",
                str(context),
                "--repairs",
                "2" if kind == "initial" else "0",
                legacy=False,
            )
            self.assertEqual(event["qa_evidence"], "checks_only")
            records = list(Path(event["dir"]).glob("assignment-*.md"))
            self.assertEqual(len(records), 3 if kind == "initial" else 1)
            for record in records:
                prompt = record.read_text()
                sequence = [
                    "Use native Qwen Code",
                    "USER RULE",
                    "PROJECT RULE",
                    "VERIFIED FACT",
                    brief,
                ]
                offsets = [prompt.index(s) for s in sequence]
                self.assertEqual(offsets, sorted(offsets))
                self.assertNotIn(str(context), prompt)
                for obsolete in previous:
                    self.assertNotIn(obsolete, prompt)
            previous.append(brief)
            if kind == "initial":
                self.assertEqual(event["repairs"], 2)
                folder = Path(event["dir"])
                self.assertIn("first-gap", (folder / "assignment-1-2.md").read_text())
                last = (folder / "assignment-1-3.md").read_text()
                self.assertIn("second-gap", last)
                self.assertNotIn("first-gap", last)
                self.assertEqual(last.count("rationale"), 1)
                self.assertEqual(last.count(run.VERIFY), 1)
        self.assertIn(
            "outside",
            self.invoke("--profile", "demo", "--context-file", str(self.edit), legacy=False, code=2),
        )

    def test_retired_grants_and_profile_migration(self):
        for opt in (
            "--read-file",
            "--allow-edit",
            "--allow-replace",
            "--search-root",
            "--search-dir",
            "--legacy-tools",
            "--isolate-client",
            "--allow-broad-search",
        ):
            with self.subTest(opt=opt):
                self.assertIn(
                    "private routing retired" if opt == "--isolate-client" else "unrecognized arguments",
                    self.invoke(*self.model, *self.check, opt, legacy=False, code=2),
                )
        for fields in (dict(version=1), dict(read_files=[]), dict(search_dirs=["src"])):
            old = self.profile(model="demo", **fields)
            before = old.read_bytes()
            self.assertIn("native", self.invoke("--profile", "demo", legacy=False, code=2))
            self.assertEqual(old.read_bytes(), before)
        self.assertFalse((self.repo / "worker.json").exists())

    def test_permission_alert_immediate_once_with_blocked_qa(self):
        (self.repo / "Makefile").write_text("qa:\n\t@exit 0\n")
        event = self.invoke(*self.model, "--check", "make qa", "--item", "6", scenario="denied", code=1)
        alerts = [r for r in self.events if r["event"] == "permission"]
        self.assertEqual(len(alerts), 1)
        notice = alerts[0]
        self.assertIn("#6", notice["progress_line"])
        self.assertEqual(notice["permission_issue"]["tool"], "run_shell_command")
        self.assertNotIn("permission_during_qa", notice)
        self.assertNotIn("changed_paths", notice)
        self.assertNotIn("changed_count", notice)
        self.assertIn("changed_paths", event)
        self.assertEqual(event["event"], "attention")
        self.assertEqual(event["failure_category"], "permission")
        self.assertEqual(event["permission_issue"], notice["permission_issue"])
        self.assertEqual(event["repairs"], 0)
        self.assertEqual(event["checks_passed"], 0)
        self.assertFalse(event.get("qa_passed"))
        self.assertNotRegex(json.dumps(self.events), "private-rule|private-command")
        self.assertIn("Permission blocked", (self.repo / "prompt").read_text())

    def test_unavailable_edit_stops_before_later_qa(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo ok >> ../marker\n")
        args = [*self.model, "--check", "make qa"]
        event = self.invoke(*args, "--next", self.brief, scenario="unavailable", code=1)
        self.assertEqual([e["event"] for e in self.events], ["permission", "attention"])
        self.assertEqual(event["permission_issue"], {"tool": "edit", "reason": "tool unavailable"})
        self.assertNotRegex(json.dumps(self.events), "private-argument|private-suggestion|access denied")
        self.assertEqual((event["parts_completed"], event["repairs"]), (0, 0))
        self.assertIn("example.py", event["changed_paths"])
        self.assertEqual(self.edit.read_text(), "value = 2\n")
        self.assertFalse((self.repo.parent / "marker").exists())
        self.assertEqual(self.invoke(*args, scenario="qa")["event"], "review")
        self.assertEqual((self.repo.parent / "marker").read_text(), "ok\n")

    def test_denied_format_is_not_qa_and_stops_remaining_parts(self):
        (self.repo / "Makefile").write_text("qa:\n\t@exit 0\n")
        event = self.invoke(
            *self.model, "--check", "make qa", "--next", self.brief, scenario="denied-format", code=1
        )
        self.assertEqual(event["failure_category"], "permission")
        self.assertEqual((event["part"], event["repairs"], event["parts_completed"]), (1, 0, 0))
        self.assertNotIn("permission_during_qa", event)
        self.assertIn("example.py", event["changed_paths"])

    def test_batch_always_has_a_finite_budget(self):
        for value in ("0", "-1"):
            self.assertIn("positive limit", self.invoke(*self.model, "--limit", value, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        self.invoke(*self.model, *self.check)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertNotIn("--max-wall-time", args)
        with (
            patch.object(sys, "argv", ["run.py", str(self.brief), *self.model]),
            patch.object(os, "umask"),
            patch.object(run.time, "monotonic", return_value=1000),
            patch.object(checkout, "identify", side_effect=run.Stop("preflight")) as identify,
            self.assertRaisesRegex(run.Stop, "preflight"),
        ):
            run.main()
        self.assertEqual(identify.call_args.kwargs["deadline"], 1000 + 14400)

    def test_implementation_leaves_approval_to_client(self):
        self.invoke(*self.model, *self.check)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertFalse(set(args) & {"--approval-mode", "--yolo", "-y", "--allowed-tools"})

    def test_generic_handoff_from_nested_directory(self):
        event = self.invoke(*self.model, *self.check, "--unit", "value")
        self.assertEqual(event["event"], "review")
        self.assertEqual(event["qa_evidence"], "checks_only")
        self.assertEqual(event["summary"], "synthetic edit")
        self.assertEqual(event["unit"], "value")
        folder = Path(event["dir"])
        self.assertEqual(folder.parent, self.parent)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        prompt = (self.repo / "prompt").read_text()
        self.assertEqual(prompt, (folder / "assignment-1-1.md").read_text())
        self.assertNotIn(str(folder), prompt)
        self.assertIn(self.brief.read_text(), prompt)
        self.assertIn("git diff --check", prompt)
        self.assertNotRegex(
            prompt.replace(str(self.home), ""),
            r"(?i)\bgo\b|gofmt|go/types|receiver semantics|unloaded imports|"
            r"assignment certainty|report-wide|complexity|make_qa|100K|150K",
        )
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "synthetic")
        self.assertIn("stream-json", args)
        self.assertIn("--include-partial-messages", args)
        self.assertFalse(set(args) & {"--mcp-config", "--allowed-tools", "--exclude-tools"})

    def test_retired_flag_cannot_authorize_formatting(self):
        self.assertIn("unrecognized arguments: --go", self.invoke(*self.model, "--go", *self.check, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertFalse(list(self.repo.glob("*.go")))

    def test_old_profile_preserved_before_explicit_migration(self):
        check = [[str(self.tools / "git"), "diff", "--check"]]
        for retired in (
            {"go": True},
            {"go": False},
            {"version": 1, "checks": [["/tools/gofmt", "-s", "-w", "main.go"]]},
        ):
            old = self.profile(model="demo", final_checks=check, **retired)
            before = old.read_bytes()
            self.assertIn("error:", self.invoke("--profile", "demo", legacy=False, code=2))
            self.assertEqual(old.read_bytes(), before)
            self.assertFalse((self.repo / "worker.json").exists())
        self.profile(name="new", model="demo", guidance="Use the project guide.", final_checks=check)
        self.assertEqual(self.invoke("--profile", "new", legacy=False)["event"], "review")
        self.assertEqual(old.read_bytes(), before)

    def test_fast_is_an_independent_extra(self):
        (self.repo / "Makefile").write_text(
            "qa-fast:\n\t@echo fast >> ../checks\nqa:\n\t@echo full >> ../checks\n"
        )
        for checks, scenario in (
            (["--check", "make qa-fast"], "ready"),
            (["--check", "make qa-fast", "--final-check", "make qa"], "qa"),
            (["--final-check", "make qa-fast", "--check", "make qa"], "qa"),
        ):
            result = self.invoke(*self.model, *checks, scenario=scenario)
            self.assertEqual((result["checks_passed"], result["qa_evidence"]), (1, "checks_only"))
        self.assertEqual(
            (self.repo.parent / "checks").read_text().splitlines(), ["fast", "full", "fast", "full", "fast"]
        )
        event = self.invoke(
            *self.model,
            "--check",
            "make qa",
            "--final-check",
            "/usr/bin/false",
            "--repairs",
            "0",
            scenario="qa",
            code=1,
        )
        self.assertEqual(event["event"], "attention")

    def test_make_qa_runs_once_without_assuming_go(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        event = self.invoke(*self.model, "--final-check", "make qa", scenario="qa")
        self.assertEqual(event["checks_passed"], 0)
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["tested"])
        prompt = (self.repo / "prompt").read_text()
        self.assertIn("run_shell_command", prompt)
        self.assertNotRegex(prompt.replace(str(self.home), ""), r"(?i)\bgo\b|gofmt|\bvet\b")

    def test_mode_specific_instructions_reach_stdin(self):
        self.profile(
            model="test",
            guidance="Retain names",
            verification="Run approved tests",
            checks=[[str(self.tools / "make"), "qa"]],
        )
        facts = self.home / "facts"
        facts.write_text("Observed mismatch")
        facts.chmod(0o600)
        for kind in ("initial", "correction", "recovery"):
            for flags, code in ((["--inspect-first"], 1), (["--investigate"], 0), ([], 0)):
                with self.subTest(kind=kind, flags=flags):
                    event = self.invoke(
                        "--profile",
                        "demo",
                        "--kind",
                        kind,
                        "--context-file",
                        str(facts),
                        *flags,
                        legacy=False,
                        code=code,
                    )
                    env = json.loads((self.repo / "worker-env.json").read_text())
                    self.assertEqual(env["QWEN_WORK_DIR"], event["dir"])
                    self.assertEqual(env["TMPDIR"], self.env["TMPDIR"])
                    args = json.loads((self.repo / "worker.json").read_text())
                    self.assertEqual(args.count("--append-system-prompt"), 1)
                    contract = args[args.index("--append-system-prompt") + 1]
                    self.assertEqual(contract, run.COMPLETION)
                    self.assertEqual(contract.count("structured_output"), 1)
                    self.assertIn("separate turn", contract)
                    self.assertNotIn("--system-prompt", args)
                    self.assertEqual(args[-2], "-p")
                    self.assertEqual(args[-1], "Perform the stdin assignment. Finish via structured_output.")
                    self.assertEqual(json.loads(args[args.index("--json-schema") + 1]), run.SCHEMA)
                    prompt = (self.repo / "prompt").read_text()
                    self.assertNotIn("structured_output", prompt)
                    for marker in ("updates.py", "check_for_updates", "api.github.com"):
                        self.assertNotIn(marker, prompt + contract)
                    self.assertFalse((self.home / runtime.DEFAULT_BASE / "updates").exists())
                    self.assertNotIn(event["dir"], prompt)
                    for section in (run.COMMON, "Retain names", "Observed mismatch", self.brief.read_text()):
                        self.assertEqual(prompt.count(section), 1)
                    self.assertIn("\nAssignment\n" + self.brief.read_text(), prompt)
                    for marker in (
                        "QWEN_WORK_DIR",
                        "Permission blocked: TOOL",
                        "Git mutations",
                        "After compaction",
                    ):
                        self.assertEqual(prompt.count(marker), 1)
                    self.assertNotIn("Run approved tests", prompt)
                    self.assertNotIn("Codex", prompt)
                    for section in (
                        run.EDITS,
                        run.VERIFY,
                        "Developer verification",
                        "foreground",
                        "checkout root",
                        "make qa",
                        "QA: N passed, N failed, N interrupted.",
                        "invocation",
                        "failed run followed by a pass",
                        "one premise at a time",
                        "comments and diagnostics",
                    ):
                        self.assertEqual(prompt.count(section), int(not flags))
                    for marker in ("remaining gap", "rationale"):
                        self.assertEqual(prompt.count(marker), int(not flags and kind != "initial"))
                    for marker in ("strongest finding", "1,980 characters", "counterexamples", "32 KiB"):
                        self.assertEqual(prompt.count(marker), int("--investigate" in flags))
                    if flags:
                        self.assertIn("separate approval" if code else "without scheduled validation", prompt)

    def test_inspect_first_retains_edits_without_qa(self):
        event = self.invoke(*self.model, "--inspect-first", code=1)
        self.assertEqual(event["event"], "attention")
        self.assertIn("unverified", event["reason"])
        self.assertFalse(event.get("qa_passed"))
        self.assertEqual(self.edit.read_text(), "value = 2\n")
        self.assertNotIn("run_shell_command", (self.repo / "worker.json").read_text())

    def test_missing_model_or_incompatible_inspection_refused_before_launch(self):
        for args in (
            self.check,
            ["--model", " ", *self.check],
            [*self.model, "--inspect-first", *self.check],
        ):
            with self.subTest(args=args):
                self.assertIn("error:", self.invoke(*args, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertEqual(self.edit.read_text(), "existing work\n")

    def test_attention_preserves_partial_edits_and_skips_repair(self):
        for scenario, reason in [
            ("blocked", "developer blocked"),
            ("incomplete", "incomplete"),
            ("stop", "stop requested"),
            ("branch", "HEAD or branch"),
            ("head", "HEAD or branch"),
        ]:
            with self.subTest(scenario=scenario):
                self.edit.write_text("existing work\n")
                event = self.invoke(*self.model, *self.check, "--item", "3", scenario=scenario, code=1)
                self.assertTrue(event["progress_line"].endswith(" | #3 | stopped"))
                self.assertEqual(event["event"], "attention")
                self.assertIn(reason, event["reason"])
                folder = Path(event["dir"])
                record = json.loads((folder / "pass-1-1.json").read_text())
                self.assertEqual(
                    event, dict(json.loads((folder / "status.json").read_text()), event="attention")
                )
                for key in ("changed_paths", "changed_count", "audit_incomplete", "checks_started"):
                    self.assertEqual(record.get(key), event.get(key))
                self.assertEqual(record["checks_started"], 0)
                self.assertEqual(
                    record["outcome"], "worker_reported_blocked" if scenario == "blocked" else "interrupted"
                )
                if scenario == "stop":
                    self.assertIn("example.py", event["changed_paths"])
                if scenario in ("head", "branch"):
                    self.assertTrue(event["audit_incomplete"])
                    self.assertNotIn("changed_paths", event)
                self.assertFalse(event.get("qa_passed"))
                self.assertEqual(event["repairs"], 0)
                self.assertEqual(event["checks_passed"], 0)
                self.assertEqual(self.edit.read_text(), "value = 2\n")

    def test_portable_accounting_follows_each_worker_without_configuration(self):
        client = self.tools / "qwen-project"
        worker = """
import json, re, uuid
from datetime import datetime, timezone
from pathlib import Path
sid = str(uuid.uuid4())
root = str(Path.cwd())
print(json.dumps(dict(type="system", subtype="init", session_id=sid, uuid=sid,
                      model="synthetic", cwd=root, qwen_code_version="0.32.0")))
now = datetime.now(timezone.utc)
event = {"event.name": "request_lifecycle", "phase": "started", "kind": "request", "v": 1,
         "startedAt": int(now.timestamp()*1000), "sessionId": sid, "executionId": str(uuid.uuid4()),
         "promptId": sid + "########0", "model": "synthetic"}
row = dict(type="system", subtype="ui_telemetry", version="0.32.0", sessionId=sid, cwd=root,
           timestamp=now.isoformat(), uuid=str(uuid.uuid4()), systemPayload=dict(uiEvent=event))
folder = Path.home()/".qwen"/"projects"/re.sub("[^a-zA-Z0-9]", "-", root)/"chats"
folder.mkdir(parents=True, exist_ok=True)
path = folder/(sid + ".telemetry.json")
path.write_text(json.dumps(row) + "\\n")
path.chmod(0o600)
print(json.dumps(dict(type="result", session_id=sid, subtype="success", is_error=False,
                      terminal_reason="completed", structured_result=dict(status="ready", summary="done"))))
"""
        client.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -I -B -c {shlex.quote(worker)}\n")
        event = self.invoke(*self.model, *self.check, "--next", self.brief, legacy=False)
        folder = Path(event["dir"])
        passes = [json.loads((folder / f"pass-{part}-1.json").read_bytes()) for part in (1, 2)]
        self.assertNotEqual(passes[0]["session"], passes[1]["session"])
        self.assertEqual([row["native"]["inference_requests"] for row in passes], [1, 1])
        self.assertTrue(all(row["native"]["partial"] for row in passes))

    def test_portable_default_artifacts_and_model(self):
        identity = checkout.identify(self.repo)
        self.profile(model="profile-model", final_checks=[[str(self.tools / "git"), "diff", "--check"]])
        event = self.invoke("--profile", "demo", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertEqual(event["qa_evidence"], "checks_only")
        work = self.home / ".local" / "state" / "qwen-handoff" / self.digest(identity)
        folder = Path(event["dir"])
        self.assertEqual(folder.parent, work / "assignments")
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual((work / "assignments").stat().st_mode & 0o777, 0o700)
        self.assertFalse((self.home / ".qwen").exists())
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "profile-model")
        env = json.loads((self.repo / "worker-env.json").read_text())
        self.assertEqual(env["HANDOFF_LAUNCHER"], str(self.tools / "qwen"))
        self.assertEqual(Path(env["QWEN_WORK_DIR"]), folder)
        self.assertEqual(Path(env["TMPDIR"]), self.home)
        prompt = (self.repo / "prompt").read_text()
        self.assertEqual(prompt, (folder / "assignment-1-1.md").read_text())
        self.assertIn(self.brief.read_text(), prompt)

    def test_portable_artifact_root_is_created_private(self):
        identity = checkout.identify(self.repo)
        root = self.home / "external artifacts"
        self.profile(
            model="profile-model",
            artifact_root=str(root),
            final_checks=[[str(self.tools / "git"), "diff", "--check"]],
        )
        event = self.invoke("--profile", "demo", legacy=False)
        self.assertEqual(event["event"], "review")
        work = root / self.digest(identity)
        self.assertEqual(Path(event["dir"]).parent, work / "assignments")
        self.assertEqual(root.stat().st_mode & 0o777, 0o700)
        self.assertEqual(work.stat().st_mode & 0o777, 0o700)
        env = json.loads((self.repo / "worker-env.json").read_text())
        self.assertEqual(Path(env["QWEN_WORK_DIR"]), Path(event["dir"]))
        self.assertFalse((self.home / ".local").exists())

    def test_portable_model_override_and_profile_guidance(self):
        self.profile(
            model="profile-model",
            guidance="Follow the demo guidance.",
            final_checks=[[str(self.tools / "git"), "diff", "--check"]],
        )
        self.invoke("--profile", "demo", legacy=False)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "profile-model")
        prompt = (self.repo / "prompt").read_text()
        self.assertIn("Follow the demo guidance.", prompt)
        self.assertFalse((self.skill / "references" / "go.md").exists())
        self.invoke("--profile", "demo", "--model", "cli-model", legacy=False)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "cli-model")

    def test_portable_profile_launcher_override(self):
        alt = self.home / "alt-bin"
        alt.mkdir()
        launcher = alt / "qwen-portal"
        launcher.symlink_to(self.tools / "qwen-project")
        self.profile(
            model="profile-model",
            launcher=str(launcher),
            final_checks=[[str(self.tools / "git"), "diff", "--check"]],
        )
        self.invoke("--profile", "demo", legacy=False)
        env = json.loads((self.repo / "worker-env.json").read_text())
        self.assertEqual(env["HANDOFF_LAUNCHER"], str(launcher))

    def test_portable_qa_profile_argv_reaches_worker_and_supervisor(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        self.profile(
            model="profile-model",
            checks=[[str(self.tools / "git"), "diff", "--check"]],
            final_checks=[[str(self.tools / "make"), "qa"], ["/bin/echo", "kept  exactly"]],
        )
        event = self.invoke("--profile", "demo", scenario="qa", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertEqual(event["checks_passed"], 2)
        self.assertFalse((self.skill / "scripts/__pycache__").exists())
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["tested"])
        folder = Path(event["dir"])
        self.assertEqual((folder / "check-1-1-2.log").read_text(), "kept  exactly\n")
        self.assertEqual((self.repo / "prompt").read_text().count("make qa"), 1)
        self.assertNotIn("--mcp-config", (self.repo / "worker.json").read_text())

    def test_checkout_on_path_refused_even_with_absolute_plan(self):
        self.profile(
            model="synthetic",
            launcher=str(self.tools / "qwen"),
            final_checks=[[str(self.tools / "git"), "diff", "--check"]],
        )
        alias = self.home / "alias"
        alias.symlink_to(self.repo)
        for entry in (self.repo, alias / "bin"):
            with self.subTest(entry=entry):
                self.env["PATH"] = os.pathsep.join(map(str, (self.tools, entry)))
                self.assertIn(
                    "PATH must exclude the checkout", self.invoke("--profile", "demo", legacy=False, code=2)
                )
        self.assertFalse((self.repo / "worker.json").exists())

    def test_portable_profile_owns_launcher_and_commands(self):
        self.profile(model="profile-model")
        for extra in (
            ["--launcher", str(self.tools / "qwen")],
            ["--check", "git status"],
            ["--final-check", "git status"],
            ["--legacy-launcher"],
        ):
            with self.subTest(extra=extra):
                self.assertIn(
                    "a profile owns launcher and validation commands",
                    self.invoke("--profile", "demo", *extra, code=2, legacy=False),
                )
        self.assertFalse((self.repo / "worker.json").exists())

    def test_portable_refuses_missing_model_and_executables(self):
        checks = [[str(self.tools / "git"), "diff", "--check"]]
        self.profile(final_checks=checks)
        self.assertIn("specify a nonempty --model", self.invoke("--profile", "demo", code=2, legacy=False))
        self.profile(model="profile-model", launcher=str(self.home / "missing launcher"), final_checks=checks)
        self.assertIn(
            "executable cannot be inspected", self.invoke("--profile", "demo", code=2, legacy=False)
        )
        self.profile(
            model="profile-model", checks=[[str(self.home / "missing tool"), "qa"]], final_checks=checks
        )
        self.assertIn(
            "executable cannot be inspected", self.invoke("--profile", "demo", code=2, legacy=False)
        )
        self.assertFalse((self.repo / "worker.json").exists())

    def test_portable_refuses_mismatched_identity_before_launch(self):
        stale = checkout.identify(self.repo)
        stale["ino"] += 1
        self.profile(
            name="stale",
            identity=stale,
            model="profile-model",
            final_checks=[[str(self.tools / "git"), "diff", "--check"]],
        )
        self.assertIn("identity does not match", self.invoke("--profile", "stale", code=2, legacy=False))
        self.assertFalse((self.repo / "worker.json").exists())

    def test_portable_root_lock_beats_alternate_profile_and_artifact_root(self):
        checks = [[str(self.tools / "git"), "diff", "--check"]]
        external = self.home / "external artifacts"
        self.profile(name="demo2", model="profile-model", artifact_root=str(external), final_checks=checks)
        fd = os.open(self.repo, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            self.assertIn("already locked", self.invoke("--profile", "demo2", code=2, legacy=False))
        finally:
            os.close(fd)
        self.assertFalse(external.exists())
        self.assertFalse((self.repo / "worker.json").exists())

    def test_portable_ignores_checkout_controlled_profile(self):
        self.profile_dirs()
        decoy = self.repo / ".config" / "qwen-handoff" / "projects"
        decoy.mkdir(parents=True)
        (decoy / "demo.json").write_text(
            json.dumps(
                dict(
                    version=1,
                    identity=checkout.identify(self.repo),
                    model="checkout-model",
                    final_checks=[[str(self.tools / "git"), "diff", "--check"]],
                )
            )
        )
        self.assertIn("project profile is missing", self.invoke("--profile", "demo", code=2, legacy=False))
        self.profile(model="home-model", final_checks=[[str(self.tools / "git"), "diff", "--check"]])
        self.invoke("--profile", "demo", legacy=False)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "home-model")

    def test_ancestor_dotenv_stays_in_place(self):
        client = self.home / ".qwen"
        client.mkdir()
        settings = client / ".env"
        settings.write_text("QWEN_SAMPLE=private")
        before = self.git("worktree", "list", "--porcelain")
        event = self.invoke(*self.model, *self.check, legacy=False)
        self.assertEqual(event["qa_evidence"], "checks_only")
        self.assertEqual(self.git("worktree", "list", "--porcelain"), before)
        self.assertEqual(settings.read_text(), "QWEN_SAMPLE=private")
        self.assertNotIn("QWEN_SAMPLE", (self.repo / "prompt").read_text())

    def test_infra_changes_block_checks_and_preserve_edits(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        with (self.repo / "Makefile").open("a") as make:
            make.write("-include rules.mk\n")
        (self.repo / ".gitignore").write_text("deploy.txt\nrules.mk\n")
        (self.repo / "deploy.txt").write_text("original\n")
        cases = [("infra", []), ("mk", []), ("protect", ["--protect", "deploy.txt"])]
        for scenario, extra in cases:
            with self.subTest(scenario=scenario):
                event = self.invoke(
                    *self.model, "--final-check", "make qa", *extra, scenario=scenario, code=1, legacy=False
                )
                self.assertEqual(event["event"], "attention")
                self.assertIn("validation infrastructure changed", event["reason"])
                self.assertEqual(event["checks_passed"], 0)
                self.assertEqual(event["repairs"], 0)
                self.assertFalse((self.repo.parent / "checks").exists())
                self.assertEqual(self.edit.read_text(), "value = 2\n")

    def test_unexpected_client_root_stops_before_acceptance(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../checks\n")
        for scenario, reason in (("bad-root", "client cwd"),):
            event = self.invoke(*self.model, "--check", "make qa", code=1, scenario=scenario)
            self.assertIn(reason, event["reason"])
            self.assertEqual(event["checks_passed"], 0)

    def test_ignored_build_output_does_not_block_investigation_or_full_qa(self):
        (self.repo / ".gitignore").write_text("build/\nMakefile\n")
        build = self.repo / "build"
        build.mkdir()
        with (build / "large").open("wb") as output:
            output.truncate(257 * 1024**2)
        (self.repo / "Makefile").write_text("qa:\n\t@echo result >> build/output\n")
        event = self.invoke(*self.model, "--investigate", scenario="analysis", legacy=False)
        self.assertEqual(event["changed_paths"], [])
        event = self.invoke(*self.model, "--check", "make qa", scenario="qa", legacy=False)
        self.assertEqual(event["qa_evidence"], "none")
        self.assertEqual(event["checks_passed"], 0)
        self.assertEqual((build / "output").read_text().splitlines(), ["result"])
        event = self.invoke(*self.model, "--check", "make qa", scenario="infra", legacy=False, code=1)
        self.assertIn("infrastructure changed", event["reason"])

    def test_native_cycle(self):
        (self.repo / "Makefile").write_text(
            "qa: lint\n\t@/usr/bin/grep -qx fixed new.txt || (echo correct-new-file; exit 1)\nlint:\n\t@echo lint >> ../checks\n"
        )
        before = self.edit.read_bytes()
        event = self.invoke(*self.model, "--item", "5", "--check", "make qa", scenario="native", legacy=False)
        updates = [e["progress_line"].split(" | ")[-1] for e in self.events]
        self.assertEqual(updates, ["qwen", "finished"])
        self.assertEqual(event["qa_evidence"], "none")
        self.assertEqual(event["changed_paths"], ["new.txt"])
        self.assertEqual(
            event["tool_requests"],
            {
                "list_directory": 1,
                "glob": 1,
                "grep_search": 1,
                "read_file": 1,
                "edit": 2,
                "write_file": 1,
                "run_shell_command": 2,
            },
        )
        self.assertEqual(event["checks_passed"], 0)
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["lint"] * 2)
        self.assertEqual(self.edit.read_bytes(), before)
        self.assertEqual((self.repo / "new.txt").read_bytes(), b"fixed")

    def test_qa_result_must_precede_completion(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../order\n")
        event = self.invoke(*self.model, "--check", "make qa", scenario="late-result", code=1)
        self.assertIn("ambiguous completion", event["reason"])
        self.assertFalse(event.get("qa_passed"))
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["full"])

    def test_verbose_checks_keep_bounded_evidence_and_real_exit(self):
        for code in (0, 1):
            with self.subTest(code=code):
                script = f"print('start' + 'x' * 1048576 + 'end'); raise SystemExit({code})"
                cmd = shlex.join([sys.executable, "-IB", "-c", script])
                event = self.invoke(*self.model, "--final-check", cmd, legacy=False, code=code)
                self.assertEqual(event["event"], "attention" if code else "review")
                self.assertEqual(event["checks_passed"], 1 - code)
                self.assertEqual(event["repairs"], code)
                folder = Path(event["dir"])
                for attempt in range(1, 2 + code):
                    name = f"check-1-{attempt}-1.log"
                    self.assertIn(name, event["truncated_logs"])
                    log = (folder / name).read_bytes()
                    self.assertEqual(len(log), 1 << 20)
                    self.assertTrue(log.startswith(b"start"))
                    self.assertIn(b"... truncated ...", log)
                    self.assertTrue(log.endswith(b"end\n"))
                if code:
                    self.assertIn("end\n", (folder / "assignment-1-2.md").read_text())

    def test_long_check_allowance_still_requires_positive_time(self):
        self.assertIn("positive", self.invoke(*self.model, "--check-timeout", "0", code=2))
        event = self.invoke(*self.model, *self.check, "--check-timeout", "3601", "--limit", "60")
        self.assertEqual(event["checks_passed"], 1)
        self.assertNotIn("truncated_logs", event)

    def test_noisy_check_hits_wall_clock_deadline(self):
        noisy = shlex.join(
            [
                sys.executable,
                "-c",
                "import time\nfor i in range(600):\n    print(i,flush=True)\n    time.sleep(0.05)",
            ]
        )
        event = self.invoke(*self.model, "--check-timeout", "1", "--final-check", noisy, code=1, legacy=False)
        self.assertEqual(event["event"], "attention")
        self.assertIn("independent validation deadline", event["reason"])
        self.assertIn("1\n", (Path(event["dir"]) / "check-1-1-1.log").read_text())
        self.assertEqual(event["checks_passed"], 0)
        self.assertEqual(event["repairs"], 0)
        self.assertEqual(self.edit.read_text(), "value = 2\n")


class ProgressLineTest(unittest.TestCase):
    """Deterministic rules of the pure local progress formatter."""

    BASELINE = ("0123456789abcdef0123", "main")

    def test_midnight_and_noon_use_twelve(self):
        for hour, period in ((0, "AM"), (12, "PM")):
            now = datetime(2026, 1, 1, hour, 0, tzinfo=timezone.utc)
            line = run.progress_line({"item": 1}, ("123", "main"), now)
            self.assertTrue(line.startswith(f"12:00 {period} UTC | main | #1 | "))

    def test_open_ended_item_without_total_or_label(self):
        state = {"item": 3}
        line = run.progress_line(state, self.BASELINE, datetime(2026, 12, 22, 9, 5, tzinfo=timezone.utc))
        self.assertEqual(line, "9:05 AM UTC | main | #3 | starting")
        self.assertEqual(state, {"item": 3})

    def test_plan_growth_keeps_item_identity(self):
        for total, label in ((None, "#3"), (5, "#3/5"), (6, "#3/6")):
            state = dict(item=3, total=total)
            line = run.progress_line(state, self.BASELINE, datetime(2026, 1, 1))
            self.assertEqual(line.split(" | ")[2], label)

    def test_detached_head_names_the_commit(self):
        state = {"item": 1, "total": 4, "phase": "qwen"}
        line = run.progress_line(state, ("0123456789abcdef0123", "HEAD"), datetime(2026, 12, 22, 9, 5))
        self.assertEqual(line.split(" | "), ["9:05 AM local", "detached-0123456789ab", "#1/4", "qwen"])

    def test_zone_and_activity_follow_the_supplied_timestamp(self):
        zone = timezone(timedelta(hours=5, minutes=30), "IST")
        state = {"item": 2, "label": "M5 rollout", "phase": "format"}
        line = run.progress_line(state, self.BASELINE, datetime(2026, 12, 22, 14, 35, tzinfo=zone))
        self.assertEqual(line.split(" | "), ["2:35 PM IST", "main", "#2", "M5 rollout format"])

    def test_stopped_phase_stays_distinct_from_finished(self):
        now = datetime(2026, 12, 22, 23, 59, tzinfo=timezone.utc)
        stopped = run.progress_line({"item": 5, "phase": "stopped"}, self.BASELINE, now)
        self.assertEqual(stopped.split(" | ")[3], "stopped")
        finished = run.progress_line({"item": 5, "phase": "finished"}, self.BASELINE, now)
        self.assertEqual(finished.split(" | ")[3], "finished")

    def test_bars_and_nonprintables_cannot_forge_columns(self):
        state = {"item": 4, "label": "a|b\u200bc", "phase": "check\u00001"}
        line = run.progress_line(state, ("abcdef012345", "fea|ture\tx"), datetime(2026, 12, 22, 8, 0))
        self.assertEqual(line.split(" | "), ["8:00 AM local", "fea ture x", "#4", "a b c check 1"])
        self.assertEqual(state["label"], "a|b\u200bc")
