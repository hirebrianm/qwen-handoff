"""Exercise the real runner in a disposable project with a synthetic client."""
import fcntl
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

import run


WORKER = """
import json
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
Path("worker.json").write_text(json.dumps(args))
Path("prompt").write_text(sys.stdin.read())
Path("example.py").write_text("value = 2\\n")
status = Path("scenario").read_text()
if status == "branch":
    subprocess.run(["git", "switch", "-q", "-c", "unexpected"], check=True)
if status == "head":
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-qm", "unexpected"], check=True)
if status == "stop":
    import time
    config = json.loads(args[args.index("--mcp-config") + 1])["mcpServers"]["scoped"]
    log = Path(config["args"][-2])
    log.with_name("STOP").touch()
    time.sleep(4)
if status == "qa":
    config = json.loads(args[args.index("--mcp-config") + 1])["mcpServers"]["scoped"]
    request = dict(id=1, method="tools/call", params=dict(name="make_qa", arguments={}))
    response = subprocess.check_output([config["command"], *config["args"]],
                                       input=json.dumps(request) + "\\n", text=True)
    if json.loads(response)["result"]["isError"]:
        sys.exit(2)
report = dict(status="blocked" if status == "blocked" else "ready", summary="  synthetic  edit  ")
if status == "incomplete":
    del report["summary"]
print(json.dumps(dict(type="result", subtype="success", is_error=False,
                      terminal_reason="completed", structured_result=report)))
"""


class RunnerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "Code" / "example project"
        self.repo.mkdir(parents=True)
        self.parent = self.home / ".qwen/artifacts" / self.repo.name / "assignments"
        self.brief = self.home / "brief"
        self.brief.write_text("Update the value in example.py.")
        self.skill = self.home / "relocated skill"
        shutil.copytree(Path(run.__file__).resolve().parents[1], self.skill)
        tools = self.home / "bin"
        tools.mkdir()
        for name in ("git", "make", "gofmt", "rg"):
            (tools / name).symlink_to(Path(shutil.which(name)).absolute())
        self.env = dict(HOME=str(self.home), PATH=str(tools), TMPDIR=str(self.home),
                        GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="")
        client = tools / "qwen-project"
        client.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable)
                          + " -I -B -c " + shlex.quote(WORKER) + ' "$@"\n')
        client.chmod(0o700)
        self.edit = self.repo / "example.py"
        self.edit.write_text("value = 1\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "example.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "fixture")
        self.edit.write_text("existing work\n")
        self.model = ["--model", "synthetic"]
        self.check = ["--final-check", "git diff --check"]

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def invoke(self, *args, scenario="ready", code=0):
        (self.repo / "scenario").write_text(scenario)
        sub = self.repo / "nested"
        sub.mkdir(exist_ok=True)
        process = subprocess.run(
            [sys.executable, "-B", self.skill / "scripts/run.py", self.brief, *args],
            cwd=sub, env=self.env, text=True, capture_output=True, timeout=8)
        self.assertEqual(process.returncode, code, process.stderr + process.stdout)
        if not process.stdout:
            return process.stderr
        return json.loads(process.stdout.splitlines()[-1])

    def test_offline_environment(self):
        self.assertIsNone(shutil.which("qwen"))
        self.assertIsNone(shutil.which("qwen-project"))
        self.assertEqual(Path.home(), Path(tempfile.gettempdir()))
        self.assertEqual(Path(run.__file__).resolve().parent,
                         Path(__file__).resolve().parents[1] / "skill/scripts")

    def test_generic_handoff_from_nested_directory(self):
        event = self.invoke(*self.model, *self.check, "--unit", "value")
        self.assertEqual(event["event"], "review")
        self.assertTrue(event["qa_passed"])
        self.assertEqual(event["summary"], "synthetic edit")
        self.assertEqual(event["unit"], "value")
        folder = Path(event["dir"])
        self.assertEqual(folder.parent, self.parent)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        prompt = (self.repo / "prompt").read_text()
        self.assertEqual(prompt, (folder / "assignment-1-1.md").read_text())
        self.assertIn(self.brief.read_text(), prompt)
        self.assertIn("git diff --check", prompt)
        self.assertNotRegex(
            prompt.replace(str(self.home), ""),
            r"(?i)\bgo\b|gofmt|go/types|receiver semantics|unloaded imports|"
            r"assignment certainty|report-wide|complexity|make_qa|100K|150K")
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "synthetic")
        self.assertIn("stream-json", args)
        self.assertIn("--include-partial-messages", args)
        self.assertIn("run_shell_command", [args[i+1] for i, a in enumerate(args) if a == "--exclude-tools"])
        self.assertCountEqual([args[i+1] for i, a in enumerate(args) if a == "--allowed-tools"],
                              ["read_file", "edit", "write_file", "mcp__scoped__search"])

    def test_go_is_explicit_and_does_not_authorize_formatting(self):
        self.invoke(*self.model, "--go", *self.check)
        prompt = (self.repo / "prompt").read_text()
        self.assertIn((self.skill / "references/go.md").read_text(), prompt)
        self.assertNotIn("mcp__scoped__make_qa", (self.repo / "worker.json").read_text())
        self.assertFalse(list(self.repo.glob("*.go")))

    def test_make_qa_runs_twice_without_assuming_go(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> checks\n")
        event = self.invoke(*self.model, "--final-check", "make qa", scenario="qa")
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(event["checks_passed"], 1)
        self.assertEqual((self.repo / "checks").read_text().splitlines(), ["tested"] * 2)
        prompt = (self.repo / "prompt").read_text()
        self.assertIn("mcp__scoped__make_qa", prompt)
        self.assertNotRegex(prompt.replace(str(self.home), ""), r"(?i)\bgo\b|gofmt|\bvet\b")

    def test_inspect_first_retains_edits_without_qa(self):
        event = self.invoke(*self.model, "--inspect-first", code=1)
        self.assertEqual(event["event"], "attention")
        self.assertIn("unverified", event["reason"])
        self.assertFalse(event.get("qa_passed"))
        self.assertEqual(self.edit.read_text(), "value = 2\n")
        self.assertNotIn("mcp__scoped__make_qa", (self.repo / "worker.json").read_text())

    def test_missing_model_or_qa_refused_before_launch(self):
        for args in (self.check, ["--model", " ", *self.check], self.model,
                     [*self.model, "--inspect-first", *self.check]):
            with self.subTest(args=args):
                self.assertIn("error:", self.invoke(*args, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertEqual(self.edit.read_text(), "existing work\n")

    def test_lock_excludes_another_writer(self):
        self.parent.mkdir(parents=True)
        with (self.parent / ".handoff.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn("another handoff", self.invoke(*self.model, *self.check, code=1))
        self.assertFalse((self.repo / "worker.json").exists())

    def test_attention_preserves_partial_edits_and_skips_repair(self):
        for scenario, reason in [("blocked", "developer blocked"), ("incomplete", "incomplete"),
                                 ("stop", "stop requested"), ("branch", "HEAD or branch"),
                                 ("head", "HEAD or branch")]:
            with self.subTest(scenario=scenario):
                self.edit.write_text("existing work\n")
                event = self.invoke(*self.model, *self.check, scenario=scenario, code=1)
                self.assertEqual(event["event"], "attention")
                self.assertIn(reason, event["reason"])
                self.assertFalse(event.get("qa_passed"))
                self.assertEqual(event["repairs"], 0)
                self.assertEqual(event["checks_passed"], 0)
                self.assertEqual(self.edit.read_text(), "value = 2\n")
