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

import checkout
import edits
import run
import test_repos

WORKER = """
import json
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
server=json.loads(args[args.index("--mcp-config")+1])["mcpServers"]["scoped"]
if "--access" in server["args"]:
    os.chdir(server["args"][server["args"].index("--access")+2] if "--plan-file" not in server["args"] else server["args"][server["args"].index("--plan-file")+3])
if Path("scenario").read_text() in ("analysis","late","overlap","cancel","duplicate"):
    mode=Path("scenario").read_text()
    home=Path(os.environ["QWEN_HOME"])
    assert home==Path.home()/".qwen" and home.is_dir()
    if mode=="overlap":
        import time
        repo=Path.cwd()
        (repo.parent/(repo.name+".home")).write_text(str(home))
        until=time.monotonic()+6
        while len(list(repo.parent.glob("*.home")))<2:
            assert time.monotonic()<until
            time.sleep(0.02)
    if mode=="cancel":
        import time
        home.parents[1].joinpath("STOP").touch()
        time.sleep(5)
    if mode=="duplicate":
        print(json.dumps(dict(type="system",subtype="init",tools=["structured_output","mcp__scoped__read"])))

    names=[args[i+1] for i,a in enumerate(args) if a=="--allowed-tools"]
    assert names==["mcp__scoped__read"]
    assert all(args[args.index(name)-1]=="--exclude-tools" for name in ("read_file","edit","write_file"))
    print(json.dumps(dict(type="system",subtype="init",tools=names+["structured_output"])))
    if mode=="late":
        print(json.dumps(dict(type="assistant",message=dict(content=[dict(type="tool_use",name="read_file")]))))
    print(json.dumps(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",structured_result=dict(status="ready",summary="reviewed"))))
    sys.exit(0)
grants=json.loads(server["args"][server["args"].index("--access")+1]) if "--access" in server["args"] else {}
if Path("scenario").read_text() in ("rewrite","denied","replacement","cumulative","format_only","format_qa"):
    pass
elif "prompt" in grants.get("edits",[]):
    request=dict(id=1,method="tools/call",params=dict(name="write",arguments=dict(operation="append",path="example.py",text="# fixture\\n")))
    response=subprocess.check_output([server["command"],*server["args"]],input=json.dumps(request)+"\\n",text=True)
    assert not json.loads(response)["result"]["isError"]
else:
    Path("worker.json").write_text(json.dumps(args))
    Path("worker-env.json").write_text(json.dumps(
        {key: os.environ.get(key) for key in ("QWEN_WORK_DIR", "TMPDIR", "TMP", "TEMP",
                                              "HANDOFF_LAUNCHER")}))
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
    log = Path(config["args"][config["args"].index("--plan-file")+4]) if "--plan-file" in config["args"] else Path(config["args"][-2])
    log.with_name("STOP").touch()
    time.sleep(4)
def run_qa(tool="make_qa"):
    config = json.loads(args[args.index("--mcp-config") + 1])["mcpServers"]["scoped"]
    request = dict(id=1, method="tools/call", params=dict(name=tool, arguments={}))
    response = subprocess.check_output([config["command"], *config["args"]],
                                       input=json.dumps(request) + "\\n", text=True)
    if json.loads(response)["result"]["isError"]:
        sys.exit(2)
    return Path(config["args"][config["args"].index("--plan-file")+4])


if status != "missing-inventory":
    names = [args[i+1] for i,value in enumerate(args) if value=="--allowed-tools"]
    print(json.dumps(dict(type="system",subtype="init",tools=names+["structured_output"])),flush=True)
if status in ("rewrite","denied","replacement","cumulative"):
    tasks=[dict(operation="replace",text="approved\\n")]
    if status=="cumulative":
        tasks=[dict(old="A"*48,text=""),dict(old="B"*48,text="")]
    for task in tasks:
        request=dict(id=1,method="tools/call",params=dict(name="write",arguments=dict(path="example.py",**task)))
        response=subprocess.check_output([server["command"],*server["args"]],input=json.dumps(request)+"\\n",text=True)
        result=json.loads(response)["result"]
        assert result["isError"]==(status=="denied")
    if status in ("rewrite","cumulative"):
        run_qa()
if status in ("fast","both"):
    run_qa("make_qa_fast")
if status in ("qa","both","format_qa"):
    run_qa()
if status == "stale":
    run_qa()
    Path("example.py").write_text("value = 3\\n")
if status == "tamper":
    receipt = run_qa().with_suffix(".qa")
    receipt.write_text(receipt.read_text().replace('"passed":true', '"passed":false'))
if status == "replace":
    receipt = run_qa().with_suffix(".qa")
    receipt.write_text("garbage\\n")
if status == "pending":
    run_qa().with_suffix(".qa").with_suffix(".pending").touch()
if status == "infra":
    Path("Makefile").write_text(Path("Makefile").read_text() + "\\nextra:\\n\\t@echo hi\\n")
if status == "mk":
    Path("rules.mk").write_text("extra = 1\\n")
if status == "protect":
    Path("deploy.txt").write_text("tampered\\n")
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
        shutil.copytree(
            Path(run.__file__).resolve().parents[1], self.skill, ignore=shutil.ignore_patterns("__pycache__")
        )
        tools = self.home / "bin"
        tools.mkdir()
        self.tools = tools
        for name in ("git", "make", "rg"):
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
        self.model = ["--model", "synthetic"]
        self.check = ["--final-check", "git diff --check"]

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def invoke(self, *args, scenario="ready", code=0, legacy=True, compat=True):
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
                *(
                    ["--legacy-tools"]
                    if compat
                    and not set(args).intersection(
                        {
                            "--allow-edit",
                            "--read-file",
                            "--read-only",
                            "--search-dir",
                            "--search-root",
                            "--isolate-client",
                        }
                    )
                    else []
                ),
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
        return json.loads(process.stdout.splitlines()[-1])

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
        """Write a private v1 profile for name under the synthetic HOME."""
        data = dict(version=1, identity=checkout.identify(self.repo))
        data.update(fields)
        path = self.profile_dirs() / f"{name}.json"
        path.write_text(json.dumps(data))
        path.chmod(0o600)
        return path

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
        self.assertRegex(fields[0], r"^\d{2}:\d{2} \S+$")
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
        for attempt, outcome in enumerate(("checks_failed", "checks_passed"), 1):
            record = json.loads((Path(event["dir"]) / f"pass-1-{attempt}.json").read_text())
            self.assertEqual(record["progress_line"].split(" | ")[2], "#8")
            self.assertEqual((record["item"], record["unit"], record["outcome"]), (8, "sample", outcome))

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

    def test_full_only_omitted_inventory_is_rejected(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../checks\n")
        event = self.invoke(*self.model, "--final-check", "make qa", code=1, scenario="missing-inventory")
        self.assertIn("requires startup tool inventory", event["reason"])
        self.assertFalse(event["inventory_verified"])
        self.assertFalse((self.repo.parent / "checks").exists())

    def test_profile_bounds_and_untrusted_guidance(self):
        self.profile(
            model="synthetic",
            guidance="Project rule",
            read_files=["example.py"],
            search_dirs=["nested"],
            protect=["scenario"],
            isolate_client=True,
        )
        user = self.profile_dirs().parent / "user.json"
        user.write_text(json.dumps({"version": 1, "guidance": "User rule"}))
        user.chmod(0o600)
        args = ["--profile", "demo", "--read-only"]
        for more in (
            ["--allow-edit", "example.py"],
            ["--search-dir", "."],
            ["--read-file", "scenario"],
            ["--legacy-launcher"],
            ["--search-root", "nested"],
        ):
            self.assertIn("error:", self.invoke(*args, *more, legacy=False, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        event = self.invoke(*args, legacy=False, code=1)
        self.assertIn("read-only workspace changed", event["reason"])
        self.assertFalse(event.get("qa_passed"))
        self.assertFalse(list(Path(event["dir"]).glob("client-*")))

    def test_concurrent_projects_use_distinct_isolated_homes(self):
        other = self.repo.parent / "second"
        other.mkdir()
        test_repos.initialize(other, with_file=True)
        for repo in (self.repo, other):
            (repo / "scenario").write_text("overlap")
        cmd = [
            sys.executable,
            "-IB",
            self.skill / "scripts/run.py",
            self.brief,
            *self.model,
            "--read-only",
            "--read-file",
            "scenario",
        ]

        def start(repo):
            return subprocess.Popen(
                cmd, cwd=repo, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
            )

        with start(self.repo) as first, start(other) as second:
            results = [proc.communicate(timeout=12) for proc in (first, second)]
            for proc, (out, _err) in zip((first, second), results, strict=True):
                self.assertEqual(proc.returncode, 0, repr(results))
                self.assertEqual(json.loads(out.splitlines()[-1])["event"], "review")
        homes = {Path(p.read_text()) for p in self.repo.parent.glob("*.home")}
        self.assertEqual(len(homes), 2)
        self.assertFalse(any(home.exists() for home in homes))

    def test_isolated_stop_unexpected_tool_and_explicit_recovery(self):
        args = [*self.model, "--read-only", "--read-file", "example.py"]
        for scenario, reason in (
            ("cancel", "stop requested"),
            ("late", "unexpected tool"),
            ("duplicate", "duplicate startup"),
        ):
            event = self.invoke(*args, scenario=scenario, code=1, legacy=False)
            self.assertIn(reason, event["reason"])
            self.assertFalse(list(Path(event["dir"]).glob("client-*")))
        event = self.invoke(*args, "--kind", "recovery", scenario="analysis", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertEqual(self.edit.read_text(), "existing work\n")

    def test_read_only_validation_separate_and_explicit(self):
        args = [*self.model, "--read-only", "--read-file", "example.py"]
        for flags in (
            self.check,
            ["--inspect-first"],
            ["--validate-read-only"],
            ["--allow-edit", "example.py"],
        ):
            self.assertIn("error:", self.invoke(*args, *flags, legacy=False, code=2))
        original = self.edit.read_bytes()
        for commands in ([], ["--validate-read-only", *self.check]):
            event = self.invoke(*args, *commands, legacy=False, scenario="analysis")
            self.assertEqual(event["event"], "review")
            self.assertTrue(event["inventory_verified"])
            self.assertEqual(event["qa_passed"], bool(commands))
            detail = json.loads((Path(event["dir"]) / "pass-1-1.json").read_text())
            self.assertEqual(detail["outcome"], "checks_passed" if commands else "investigation_complete")
            self.assertEqual(event["checks_passed"], int(bool(commands)))
            self.assertEqual(self.edit.read_bytes(), original)
            self.assertFalse(list(Path(event["dir"]).glob("client-*")))

    def test_make_profile_validation_boundaries(self):
        (self.repo / "Makefile").write_text(
            "qa-fast:\n\t@echo fast >> ../order\nqa:\n\t@echo full >> ../order\n"
        )
        make = str(self.tools / "make")
        full = [make, "qa"]
        fast = [make, "qa-fast"]
        order = self.repo.parent / "order"
        for checks, final, expected in (
            ([full], [], ["full"] * 4),
            ([fast, full], [], ["full", "fast", "full"] * 2),
            ([fast], [full], ["full", "fast", "full", "fast", "full"]),
        ):
            with self.subTest(checks=checks, final=final):
                self.profile(model="demo", checks=checks, final_checks=final)
                order.unlink(missing_ok=True)
                event = self.invoke(
                    "--profile",
                    "demo",
                    "--next",
                    str(self.brief),
                    "--allow-edit",
                    "prompt",
                    "--allow-edit",
                    "example.py",
                    legacy=False,
                    scenario="qa",
                )
                self.assertTrue(event["qa_passed"])
                self.assertEqual(event["passed"], 2)
                self.assertEqual(order.read_text().splitlines(), expected)
                for part in (1, 2):
                    detail = json.loads((Path(event["dir"]) / f"pass-{part}-1.json").read_text())
                    self.assertEqual(detail["developer_qa_runs"], 1)
                    self.assertEqual(detail["checks_passed"], len(checks) + (len(final) if part == 2 else 0))

    def test_profile_per_part_once_and_private_diagnostics(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo 'Warning: inspect' >&2\n\t@echo full >> ../order\n")
        qa = [[str(self.tools / "make"), "qa"]]
        self.profile(model="synthetic", checks=qa, final_checks=qa)
        event = self.invoke("--profile", "demo", "--next", str(self.brief), legacy=False, scenario="qa")
        folder = Path(event["dir"])
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["full"] * 4)
        logs = list(folder.glob("*.developer-1.log"))
        self.assertEqual(len(logs), 2)
        self.assertTrue(all("Warning: inspect" in log.read_text() for log in logs))
        self.assertTrue(event["qa_passed"])

    def test_context_guidance_and_repair(self):
        check = self.tools / "probe"
        check.write_text("#!/bin/sh\nif [ ! -f ../once ]; then : > ../once; echo gap; exit 1; fi\n")
        check.chmod(0o700)
        self.profile(model="synthetic", guidance="PROJECT RULE", final_checks=[[str(check)]])
        user = self.profile_dirs().parent / "user.json"
        user.write_text(json.dumps({"version": 1, "guidance": "USER RULE"}))
        user.chmod(0o600)
        context = self.home / "facts"
        context.write_text("VERIFIED FACT")
        context.chmod(0o600)
        for kind in ("initial", "correction", "recovery"):
            event = self.invoke(
                "--kind", kind, "--profile", "demo", "--context-file", str(context), legacy=False
            )
            self.assertTrue(event["qa_passed"])
            for record in Path(event["dir"]).glob("assignment-*.md"):
                prompt = record.read_text()
                sequence = [
                    "General shell access is disabled",
                    "USER RULE",
                    "PROJECT RULE",
                    "VERIFIED FACT",
                    self.brief.read_text(),
                ]
                offsets = [prompt.index(s) for s in sequence]
                self.assertEqual(offsets, sorted(offsets))
                self.assertNotIn(str(context), prompt)
            if kind == "initial":
                self.assertEqual(event["repairs"], 1)
                self.assertIn("gap", (Path(event["dir"]) / "assignment-1-2.md").read_text())
        self.assertIn(
            "outside",
            self.invoke("--profile", "demo", "--context-file", str(self.edit), legacy=False, code=2),
        )

    def test_native_tools_require_explicit_compatibility(self):
        err = self.invoke(*self.model, *self.check, code=2, legacy=False, compat=False)
        self.assertIn("native reads with --legacy-tools", err)
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertIn(
            "restricted",
            self.invoke(
                *self.model, *self.check, "--legacy-tools", "--read-file", "example.py", legacy=False, code=2
            ),
        )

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
        self.assertIn(
            "run_shell_command", [args[i + 1] for i, a in enumerate(args) if a == "--exclude-tools"]
        )
        self.assertCountEqual(
            [args[i + 1] for i, a in enumerate(args) if a == "--allowed-tools"],
            ["read_file", "mcp__scoped__search"],
        )

    def test_portable_excludes_implicit_client_tools(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        self.invoke(*self.model, "--final-check", "make qa", scenario="qa", legacy=False)
        args = json.loads((self.repo / "worker.json").read_text())
        excluded = {args[i + 1] for i, arg in enumerate(args) if arg == "--exclude-tools"}
        implicit = {
            "edit",
            "write_file",
            "get_goal",
            "update_goal",
            "tool_search",
            "report_findings",
            "record_artifact",
            "prune_tool_result",
            "list_agents",
            "task_stop",
        }
        self.assertFalse(implicit - excluded, implicit - excluded)
        allowed = {args[i + 1] for i, arg in enumerate(args) if arg == "--allowed-tools"}
        self.assertEqual(allowed, {"read_file", "mcp__scoped__search", "mcp__scoped__make_qa"})
        self.assertTrue(excluded.isdisjoint(allowed | {"structured_output"}))

    def test_retired_flag_cannot_authorize_formatting(self):
        self.assertIn("unrecognized arguments: --go", self.invoke(*self.model, "--go", *self.check, code=2))
        self.assertFalse((self.repo / "worker.json").exists())
        self.assertFalse(list(self.repo.glob("*.go")))

    def test_old_profile_preserved_before_explicit_migration(self):
        check = [[str(self.tools / "git"), "diff", "--check"]]
        for retired in ({"go": True}, {"go": False}, {"checks": [["/tools/gofmt", "-s", "-w", "main.go"]]}):
            old = self.profile(model="demo", final_checks=check, **retired)
            before = old.read_bytes()
            self.assertIn("error:", self.invoke("--profile", "demo", legacy=False, code=2))
            self.assertEqual(old.read_bytes(), before)
            self.assertFalse((self.repo / "worker.json").exists())
        self.profile(name="new", model="demo", guidance="Use the project guide.", final_checks=check)
        self.assertEqual(self.invoke("--profile", "new", legacy=False)["event"], "review")
        self.assertEqual(old.read_bytes(), before)

    def format_trial(self, body, *, developer=False, make=True, code=1):
        wrapper = self.tools / "approved-format"
        wrapper.write_text("#!/bin/sh\n" + body + "\n")
        wrapper.chmod(0o700)
        args = [*self.model, "--formatter", str(wrapper), "--format-file", "example.py"]
        for name in ("example.py", "prompt", "worker.json", "worker-env.json"):
            args.extend(["--allow-edit", name])
        if developer:
            args.append("--developer-format")
        if make:
            (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../order\n")
            args.extend(["--check", "make qa"])
        else:
            (self.repo / "Makefile").unlink(missing_ok=True)
            args.extend(self.check)
        return self.invoke(*args, legacy=False, scenario="format_qa" if make else "format_only", code=code)

    def test_supervisor_formatter_recovery_after_stale_developer_pass(self):
        self.edit.write_bytes(b"staged changes\n")
        self.git("add", "example.py")
        index = (self.repo / ".git/index").read_bytes()
        original = "unsaved π\r\nuser edit\r\n".encode()
        self.edit.write_bytes(original)
        self.edit.chmod(0o750)
        event = self.format_trial('echo formatted > "$1"')
        self.assertEqual(event["event"], "attention")
        self.assertIn("formatter changed developer evidence", event["reason"])
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(event["checks_passed"], 0)
        self.assertFalse(event.get("qa_passed"))
        batch = Path(event["dir"])
        self.assertEqual(edits.state(batch / "recovery", self.edit.name)[2], original)
        cmd = [sys.executable, "-IB", self.skill / "scripts/edits.py", batch, self.edit.name]
        self.assertIn(b"Would restore", subprocess.check_output(cmd, cwd=self.repo, env=self.env))
        self.assertEqual(self.edit.read_bytes(), b"formatted\n")
        subprocess.run([*cmd, "--apply"], cwd=self.repo, env=self.env, check=True, capture_output=True)
        self.assertEqual(self.edit.read_bytes(), original)
        self.assertEqual(self.edit.stat().st_mode & 0o777, 0o750)
        self.assertEqual((self.repo / ".git/index").read_bytes(), index)

    def test_formatter_recovery_never_overwrites_later_edits(self):
        event = self.format_trial('echo formatted > "$1"', developer=True, code=0)
        batch = Path(event["dir"])
        self.assertTrue(event["qa_passed"])
        self.assertIn("Would restore", edits.restore(self.repo, batch, self.edit.name))
        self.edit.write_bytes(b"later user work")
        for apply in (False, True):
            with self.assertRaises(edits.Refusal):
                edits.restore(self.repo, batch, self.edit.name, apply)
        self.assertEqual(self.edit.read_bytes(), b"later user work")

    def test_truncating_developer_formatter_cannot_pass_with_green_qa(self):
        event = self.format_trial(': > "$1"', developer=True)
        self.assertEqual(event["event"], "attention")
        self.assertTrue(event["destructive_review"])
        self.assertFalse(event.get("qa_passed"))
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(event["checks_passed"], 1)
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["full", "full"])
        self.assertEqual(self.edit.read_bytes(), b"")
        batch = Path(event["dir"])
        entry = edits.state(batch / "recovery", self.edit.name)[1]
        self.assertEqual(entry["loss_events"], 1)
        edits.restore(self.repo, batch, self.edit.name, True)
        self.assertEqual(self.edit.read_bytes(), b"existing work\n")

    def test_supervisor_truncation_rejected_with_or_without_make(self):
        for make in (False, True):
            with self.subTest(make=make):
                self.edit.write_bytes(b"x")
                event = self.format_trial(': > "$1"', make=make)
                self.assertTrue(event["destructive_review"])
                self.assertEqual(event["event"], "attention")
                self.assertEqual(event["checks_passed"], 0 if make else 1)
                self.assertFalse(event.get("qa_passed"))
                edits.restore(self.repo, Path(event["dir"]), self.edit.name, True)
                self.assertEqual(self.edit.read_bytes(), b"x")

    def test_failed_formatter_retains_verified_output_without_acceptance(self):
        for developer in (True, False):
            with self.subTest(developer=developer):
                event = self.format_trial(': > "$1"\nexit 8', developer=developer, make=developer)
                self.assertEqual(event["event"], "attention")
                self.assertFalse(event.get("qa_passed"))
                self.assertEqual(event["checks_passed"], 0)
                self.assertTrue(event["destructive_review"])
                self.assertFalse((self.repo.parent / "order").exists())
                self.assertEqual(self.edit.read_bytes(), b"")
                edits.restore(self.repo, Path(event["dir"]), self.edit.name, True)
                self.assertEqual(self.edit.read_bytes(), b"existing work\n")

    def test_interrupted_or_out_of_scope_formatters_cannot_adopt_changes(self):
        for developer in (True, False):
            for extra in ("kill -TERM $$", "echo unauthorized > prompt"):
                with self.subTest(developer=developer, extra=extra):
                    self.edit.write_bytes(b"retained")
                    (self.repo / "prompt").write_bytes(b"prior")
                    event = self.format_trial(
                        'echo modified > "$1"\n' + extra, developer=developer, make=developer
                    )
                    self.assertEqual(event["event"], "attention")
                    self.assertFalse(event.get("qa_passed"))
                    batch = Path(event["dir"])
                    self.assertEqual(edits.state(batch / "recovery", self.edit.name)[2], b"retained")
                    with self.assertRaises(edits.Refusal):
                        edits.restore(self.repo, batch, self.edit.name, True)
                    self.assertEqual(self.edit.read_bytes(), b"modified\n")

    def test_format_profile_enforces_scope_and_full_evidence(self):
        formatter = self.tools / "format-wrapper"
        formatter.write_text(
            '#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = example.py ] || exit 4\necho formatted > "$1"\necho fmt >> ../order\n'
        )
        formatter.chmod(0o700)
        (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../order\n")
        self.profile(model="demo", formatter=str(formatter), final_checks=[[str(self.tools / "make"), "qa"]])
        args = ["--profile", "demo"]
        self.assertIn("explicit format files", self.invoke(*args, legacy=False, code=2))
        args.extend(["--format-file", "example.py"])
        self.assertIn("explicit --allow-edit", self.invoke(*args, legacy=False, code=2))
        for path in ("example.py", "worker.json", "worker-env.json", "prompt"):
            args.extend(["--allow-edit", path])
        order = self.repo.parent / "order"
        event = self.invoke(*args, legacy=False, scenario="qa", code=1)
        self.assertIn("formatter changed developer evidence", event["reason"])
        self.assertEqual(order.read_text().splitlines(), ["full", "fmt"])
        order.unlink()
        event = self.invoke(*args, "--developer-format", legacy=False, scenario="qa")
        self.assertEqual(event["event"], "review")
        self.assertIn(
            "assigned formatter then make qa", (Path(event["dir"]) / "assignment-1-1.md").read_text()
        )
        self.assertEqual(order.read_text().splitlines(), ["fmt", "full", "fmt", "full"])

    def test_developer_format_requires_make_and_dedicated_executable(self):
        args = [*self.model, *self.check, "--developer-format"]
        self.assertIn("requires a formatter", self.invoke(*args, legacy=False, code=2))
        fmt = self.tools / "wrapper"
        fmt.symlink_to(self.tools / "git")
        args.extend(["--formatter", str(fmt), "--allow-edit", "example.py", "--format-file", "example.py"])
        self.assertIn("separate", self.invoke(*args, legacy=False, code=2))
        fmt.unlink()
        fmt.write_text("#!/bin/sh\nexit 99\n")
        fmt.chmod(0o700)
        self.assertIn("full make qa", self.invoke(*args, legacy=False, code=2))
        self.assertFalse((self.repo / "worker.json").exists())

    def test_fast_needs_later_full_and_independent_checks(self):
        (self.repo / "Makefile").write_text("qa-fast:\n\t@: > /dev/null\nqa:\n\t@echo tested >> ../checks\n")
        cmd = ["--check", "make qa-fast", "--final-check", "make qa"]
        self.assertIn(
            "later make qa",
            self.invoke(*self.model, "--final-check", "make qa-fast", "--check", "make qa", code=2),
        )
        missing = self.invoke(*self.model, *cmd, code=1, scenario="missing-inventory")
        self.assertIn("requires startup tool inventory", missing["reason"])
        event = self.invoke(*self.model, *cmd, scenario="fast", code=1)
        self.assertEqual(event["developer_qa_runs"], 0)
        self.assertEqual(event["checks_passed"], 0)
        self.assertFalse(event.get("qa_passed"))
        event = self.invoke(*self.model, *cmd, scenario="both", legacy=False)
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(
            {args[i + 1] for i, x in enumerate(args) if x == "--allowed-tools"},
            {
                "read_file",
                "mcp__scoped__search",
                "mcp__scoped__make_qa",
                "mcp__scoped__make_qa_fast",
            },
        )
        self.assertEqual(
            (event["developer_qa_fast_runs"], event["developer_qa_runs"], event["checks_passed"]), (1, 1, 2)
        )
        self.assertEqual(event["event"], "review")
        event = self.invoke(
            *self.model, *cmd, "--final-check", "/usr/bin/false", "--repairs", "0", scenario="both", code=1
        )
        self.assertEqual(event["event"], "attention")
        self.assertFalse(event.get("qa_passed"))

    def test_format_wrapper_only_receives_scoped_paths(self):
        formatter = self.tools / "fmt"
        formatter.write_text(
            '#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = "example.py" ] || exit 10\necho formatted > "$1"\n'
        )
        formatter.chmod(0o700)
        args = [*self.model, *self.check, "--formatter", str(formatter), "--format-file", "example.py"]
        self.assertIn("explicit --allow-edit", self.invoke(*args, legacy=False, code=2))
        for path in ("example.py", "worker.json", "worker-env.json", "prompt"):
            args.extend(["--allow-edit", path])
        self.assertEqual(self.invoke(*args, legacy=False)["event"], "review")
        self.assertEqual(self.edit.read_text(), "formatted\n")
        formatter.write_text("#!/bin/sh\necho bad > prompt\n")
        event = self.invoke(*args, legacy=False, code=1)
        self.assertIn("outside formatter scope", event["reason"])
        self.assertEqual(event["checks_passed"], 0)
        self.assertIn("separate", self.invoke(*self.model, "--final-check", "make fmt", code=2))

    def test_make_qa_runs_twice_without_assuming_go(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        event = self.invoke(*self.model, "--final-check", "make qa", scenario="qa")
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(event["checks_passed"], 1)
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["tested"] * 2)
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
        for args in (
            self.check,
            ["--model", " ", *self.check],
            self.model,
            [*self.model, "--inspect-first", *self.check],
        ):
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
                if scenario == "stop":
                    self.assertIn("example.py", event["changed_paths"])
                if scenario in ("head", "branch"):
                    self.assertTrue(event["audit_incomplete"])
                    self.assertNotIn("changed_paths", event)
                self.assertFalse(event.get("qa_passed"))
                self.assertEqual(event["repairs"], 0)
                self.assertEqual(event["checks_passed"], 0)
                self.assertEqual(self.edit.read_text(), "value = 2\n")

    def test_portable_default_artifacts_and_model(self):
        identity = checkout.identify(self.repo)
        self.profile(model="profile-model", final_checks=[[str(self.tools / "git"), "diff", "--check"]])
        event = self.invoke("--profile", "demo", legacy=False)
        self.assertEqual(event["event"], "review")
        self.assertTrue(event["qa_passed"])
        work = self.home / ".local" / "state" / "qwen-handoff" / self.digest(identity)
        folder = Path(event["dir"])
        self.assertEqual(folder.parent, work / "assignments")
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        for name in ("assignments", "tmp", "logs", "scripts", "evidence", "screenshots"):
            self.assertEqual((work / name).stat().st_mode & 0o777, 0o700)
        self.assertFalse((self.home / ".qwen").exists())
        args = json.loads((self.repo / "worker.json").read_text())
        self.assertEqual(args[args.index("--model") + 1], "profile-model")
        env = json.loads((self.repo / "worker-env.json").read_text())
        self.assertEqual(env["HANDOFF_LAUNCHER"], str(self.tools / "qwen"))
        self.assertEqual(env["QWEN_WORK_DIR"], str(work))
        self.assertEqual(env["TMPDIR"], str(folder / "tmp"))
        self.assertEqual(env["TMP"], str(folder / "tmp"))
        self.assertEqual(env["TEMP"], str(folder / "tmp"))
        self.assertEqual((folder / "tmp").stat().st_mode & 0o777, 0o700)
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
        self.assertEqual(env["QWEN_WORK_DIR"], str(work))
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
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(event["checks_passed"], 3)
        self.assertFalse((self.skill / "scripts/__pycache__").exists())
        self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["tested"] * 2)
        folder = Path(event["dir"])
        self.assertEqual((folder / "check-1-1-3.log").read_text(), "kept  exactly\n")
        self.assertIn("mcp__scoped__make_qa", (self.repo / "prompt").read_text())
        self.assertIn("mcp__scoped__make_qa", (self.repo / "worker.json").read_text())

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

    def test_receipt_failures_block_review(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        for scenario, reason in [
            ("stale", "stale after workspace changes"),
            ("tamper", "does not verify"),
            ("replace", "malformed receipt"),
            ("pending", "validation interrupted"),
        ]:
            with self.subTest(scenario=scenario):
                (self.repo.parent / "checks").unlink(missing_ok=True)
                event = self.invoke(
                    *self.model, "--final-check", "make qa", scenario=scenario, code=1, legacy=False
                )
                self.assertEqual(event["event"], "attention")
                self.assertIn("invalid developer evidence", event["reason"])
                self.assertIn(reason, event["reason"])
                self.assertEqual(event["checks_passed"], 0)
                self.assertEqual(event["repairs"], 0)
                self.assertEqual((self.repo.parent / "checks").read_text().splitlines(), ["tested"])
                self.assertEqual(
                    self.edit.read_text(), "value = 3\n" if scenario == "stale" else "value = 2\n"
                )

    def test_qa_plan_key_stays_out_of_argv_and_is_removed(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
        event = self.invoke(*self.model, "--final-check", "make qa", scenario="qa", code=0, legacy=False)
        self.assertEqual(event["developer_qa_runs"], 1)
        self.assertEqual(list(Path(event["dir"]).glob("*.plan")), [])
        self.assertNotIn("receipt_key", (self.repo / "worker.json").read_text())

    def test_infra_changes_block_checks_and_preserve_edits(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo tested >> ../checks\n")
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

    def test_allow_edit_exact_paths_scope_writes(self):
        allowed = [
            "--allow-edit",
            "example.py",
            "--allow-edit",
            "worker.json",
            "--allow-edit",
            "worker-env.json",
            "--allow-edit",
            "prompt",
            "--allow-edit",
            "scenario",
        ]
        event = self.invoke(*self.model, *self.check, "--allow-edit", "example.py", code=1, legacy=False)
        self.assertEqual(event["event"], "attention")
        self.assertIn("change outside assigned paths", event["reason"])
        self.assertEqual(event["checks_passed"], 0)
        self.assertEqual(self.edit.read_text(), "value = 2\n")
        event = self.invoke(
            *self.model, *self.check, *allowed, "--allow-edit", "example.py", code=0, legacy=False
        )
        self.assertEqual(event["event"], "review")
        self.assertTrue(event["qa_passed"])
        self.assertEqual(event["checks_passed"], 1)

    def test_destructive_even_with_authenticated_green_checks(self):
        (self.repo / "Makefile").write_text("qa:\n\t@echo full >> ../order\n")
        args = [*self.model, "--allow-edit", "example.py", "--final-check", "make qa"]
        for scenario, options in [
            ("rewrite", ["--allow-replace", "example.py"]),
            ("cumulative", ["--read-file", "example.py"]),
        ]:
            self.edit.write_text("A" * 48 + "B" * 48 + "C" * 48 + "\n")
            event = self.invoke(*args, *options, scenario=scenario, legacy=False, code=1)
            self.assertTrue(event["destructive_review"])
            self.assertEqual(event["event"], "attention")
            self.assertIn("rewrite", event["reason"])
            self.assertEqual(event["developer_qa_runs"], 1)
            self.assertEqual(event["checks_passed"], 1)
            self.assertFalse(event.get("qa_passed"))
        self.assertEqual((self.repo.parent / "order").read_text().splitlines(), ["full"] * 4)

    def test_replacement_requires_separate_grant_on_corrections(self):
        args = [*self.model, *self.check, "--allow-edit", "example.py"]
        for kind in ["initial", "correction", "recovery"]:
            event = self.invoke(*args, "--kind", kind, scenario="denied", legacy=False)
            self.assertEqual(event["tool_stats"]["failures"], {"permission": 1})
            self.assertEqual(self.edit.read_text(), "existing work\n")
        for more in [
            ["--allow-replace", "scenario"],
            ["--allow-replace", "example.py", "--next", str(self.brief), "--check", "git diff --check"],
        ]:
            self.assertIn("--allow-replace requires", self.invoke(*args, *more, legacy=False, code=2))
        ok = self.invoke(*args, "--allow-replace", "example.py", legacy=False, scenario="replacement")
        self.assertTrue(ok["qa_passed"])
        self.assertEqual(self.edit.read_bytes(), b"approved\n")
        self.assertIn("protected edit", self.invoke(*args, "--protect", "example.py", legacy=False, code=2))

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

    def test_open_ended_item_without_total_or_label(self):
        state = {"item": 3}
        line = run.progress_line(state, self.BASELINE, datetime(2026, 12, 22, 9, 5, tzinfo=timezone.utc))
        self.assertEqual(line, "09:05 UTC | main | #3 | starting")
        self.assertEqual(state, {"item": 3})

    def test_detached_head_names_the_commit(self):
        state = {"item": 1, "total": 4, "phase": "qwen"}
        line = run.progress_line(state, ("0123456789abcdef0123", "HEAD"), datetime(2026, 12, 22, 9, 5))
        self.assertEqual(line.split(" | "), ["09:05 local", "detached-0123456789ab", "#1/4", "qwen"])

    def test_zone_and_activity_follow_the_supplied_timestamp(self):
        zone = timezone(timedelta(hours=5, minutes=30), "IST")
        state = {"item": 2, "label": "M5 rollout", "phase": "format"}
        line = run.progress_line(state, self.BASELINE, datetime(2026, 12, 22, 14, 35, tzinfo=zone))
        self.assertEqual(line.split(" | "), ["14:35 IST", "main", "#2", "M5 rollout format"])

    def test_stopped_phase_stays_distinct_from_finished(self):
        now = datetime(2026, 12, 22, 23, 59, tzinfo=timezone.utc)
        stopped = run.progress_line({"item": 5, "phase": "stopped"}, self.BASELINE, now)
        self.assertEqual(stopped.split(" | ")[3], "stopped")
        finished = run.progress_line({"item": 5, "phase": "finished"}, self.BASELINE, now)
        self.assertEqual(finished.split(" | ")[3], "finished")

    def test_bars_and_nonprintables_cannot_forge_columns(self):
        state = {"item": 4, "label": "a|b\u200bc", "phase": "check\u00001"}
        line = run.progress_line(state, ("abcdef012345", "fea|ture\tx"), datetime(2026, 12, 22, 8, 0))
        self.assertEqual(line.split(" | "), ["08:00 local", "fea ture x", "#4", "a b c check 1"])
        self.assertEqual(state["label"], "a|b\u200bc")
