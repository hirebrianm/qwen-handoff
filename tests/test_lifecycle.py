"""Process-group lifecycle: the session leader may exit early while descendants
hold the inherited pipe or have closed stdout. The group must still be signalled
and the direct child reaped, within bounded time. Descendant pids are recorded
by the scripts themselves and probed with kill(pid, 0); no ps or shell."""

import fcntl
import json
import os
import signal
import subprocess as sp
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import run
import test_repos


def wait_for_gone(pid, timeout=10):
    """Wait until pid no longer exists, allowing for a short reap delay."""
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            # Some CI containers have a PID 1 that does not reap orphans.
            status = Path(f"/proc/{pid}/stat")
            if status.exists() and status.read_text().rsplit(")", 1)[-1].split()[0] == "Z":
                return True
            os.kill(pid, 0)
        except (ProcessLookupError, FileNotFoundError):
            return True
        time.sleep(0.05)
    return False


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        patcher = patch.object(run, "identity", return_value=("head", "main"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.args = SimpleNamespace(
            deadline=time.monotonic() + 60, warn=60, idle=120, repairs=1, check_timeout=60
        )
        self.batch = run.Batch(self.args, self.folder)

    def supervise(self, script, log="check.log"):
        return self.batch.supervise([sys.executable, "-B", "-c", script], "check 1", self.folder / log)

    def test_ignored_sigchld_refuses_workers_and_checks_without_mutating_host(self):
        original = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
        try:
            with patch.object(run.sp, "Popen") as spawn:
                for inference in (False, True):
                    with self.subTest(inference=inference), self.assertRaisesRegex(run.Stop, "SIGCHLD"):
                        self.batch.supervise(["fixture"], "test", self.folder / "log", inference=inference)
                spawn.assert_not_called()
            self.assertEqual(signal.getsignal(signal.SIGCHLD), signal.SIG_IGN)
        finally:
            signal.signal(signal.SIGCHLD, original)

    def test_abrupt_runner_loss_cannot_unlock_a_surviving_writer(self):
        repo = self.folder / "repo"
        test_repos.initialize(repo, with_file=True)
        (repo / "example.py").write_text("owner")
        brief = self.folder / "brief"
        brief.write_text("fixture")
        launcher = self.folder / "worker"
        launcher.write_text(f"""#!{sys.executable}
import os, time
from pathlib import Path
Path("partial").write_text("edit")
Path("started").write_text(str(os.getpid()))
until = time.monotonic() + 15
while not Path("release").exists() and time.monotonic() < until:
    time.sleep(.02)
""")
        launcher.chmod(0o700)
        cmd = [sys.executable, "-IB", run.__file__, brief, "--model", "fixture", "--launcher", launcher]
        env = dict(os.environ, HOME=str(self.folder))
        with sp.Popen(cmd, cwd=repo, env=env) as runner:
            try:
                until = time.monotonic() + 8
                while time.monotonic() < until:
                    status = next(self.folder.rglob("status.json"), None)
                    if status and (repo / "started").exists():
                        record = json.loads(status.read_bytes())
                        if record.get("child_pid"):
                            break
                    time.sleep(0.02)
                else:
                    self.fail("worker launch evidence missing")
                worker = int((repo / "started").read_text())
                self.assertEqual((record["pid"], record["child_pid"]), (runner.pid, worker))
                runner.kill()
                runner.wait(timeout=5)
                for _ in range(2):
                    retry = sp.run(cmd, cwd=repo, env=env, capture_output=True, timeout=5)
                    self.assertIn(b"already locked", retry.stderr)
                self.assertFalse(list(status.parent.glob("pass-*.json")))
            finally:
                (repo / "release").touch()
        self.assertTrue(wait_for_gone(worker))
        with run.checkout.locked_checkout(repo):
            self.assertEqual((repo / "partial").read_text(), "edit")
            self.assertEqual((repo / "example.py").read_text(), "owner")

    def test_interrupt_as_spawn_returns_reaps_worker_before_unlock(self):
        repo = self.folder / "repo"
        test_repos.initialize(repo, with_file=True)
        spawn = sp.Popen
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGTERM, previous)
        children = []

        def interrupt(*args, **kwargs):
            children.append(spawn(*args, cwd=repo, **kwargs))
            os.kill(os.getpid(), signal.SIGTERM)
            return children[-1]

        script = """
from pathlib import Path
import time
for _ in range(300):
    if Path("release").exists():
        Path("late").touch()
        break
    time.sleep(.01)
"""
        with run.checkout.locked_checkout(repo):
            with patch.object(run.sp, "Popen", interrupt), self.assertRaises(KeyboardInterrupt):
                self.supervise(script)
            reaped = children[0].returncode is not None
        with run.checkout.locked_checkout(repo):
            (repo / "release").touch()
            children[0].wait(timeout=5)
            children[0].stdout.close()
            self.assertFalse((repo / "late").exists())
        self.assertTrue(reaped)
        self.assertIs(signal.getsignal(signal.SIGTERM), signal.default_int_handler)

    def test_interrupt_during_refusal_cleanup_keeps_lock_and_prevents_late_writes(self):
        repo = self.folder / "repo"
        test_repos.initialize(repo, with_file=True)
        launcher = self.folder / "fixture"
        launcher.write_text(
            f"#!{sys.executable}\n"
            + """
import json, os, signal, time
from pathlib import Path

home = Path.home()
if not os.fork():
    os.close(1)
    signal.signal(signal.SIGTERM, lambda *_: (home / 'term').touch())
    (home / 'child').write_text(str(os.getpid()))
    until = time.monotonic() + 8
    while time.monotonic() < until:
        if (home / 'release').exists():
            Path('late').touch()
            break
        time.sleep(.01)
    os._exit(0)
until = time.monotonic() + 4
while not (home / 'child').exists() and time.monotonic() < until:
    time.sleep(.01)
Path('example.py').write_text('partial')
print(json.dumps(dict(type='system', subtype='init', session_id='s')))
print(json.dumps(dict(type='result', session_id='s', permission_denials=[dict(tool_name='edit')])), flush=True)
time.sleep(8)
"""
        )
        launcher.chmod(0o700)
        brief = self.folder / "brief"
        brief.write_text("fixture")
        cmd = [sys.executable, "-IB", run.__file__, brief, "--model", "fixture", "--launcher", launcher]
        fd = os.open(repo, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        with sp.Popen(cmd, cwd=repo, env=dict(os.environ, HOME=str(self.folder)), stdout=sp.PIPE) as proc:
            until = time.monotonic() + 5
            while not (self.folder / "term").exists() and time.monotonic() < until:
                time.sleep(0.01)
            self.assertTrue((self.folder / "term").exists())
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                proc.send_signal(sig)
                time.sleep(0.03)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                released = True
            except BlockingIOError:
                released = False
            lines = proc.communicate(timeout=5)[0].splitlines()
        (self.folder / "release").touch()
        self.assertTrue(wait_for_gone(int((self.folder / "child").read_text())))
        self.assertFalse((repo / "late").exists())
        self.assertFalse(released)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertEqual(proc.returncode, 1)
        alert, final = map(json.loads, lines)
        self.assertEqual((alert["event"], final["event"]), ("permission", "attention"))
        self.assertIn("interrupt", final["reason"].lower())
        self.assertEqual(final.get("changed_paths"), ["example.py"], final)
        self.assertEqual((repo / "example.py").read_text(), "partial")

    def test_group_killed_when_leader_exits_with_pipe_holder(self):
        # The leader exits at once; its forked child keeps the inherited pipe
        # open for 10s. The supervisor must drain briefly, stop, and signal the
        # group even though the session leader is already a zombie.
        script = f"""
import os, signal, sys, time
sentinel = {str(self.folder / "sentinel")!r}
pidfile = {str(self.folder / "holder.pid")!r}
pid = os.fork()
if pid == 0:
    def term(signum, frame):
        open(sentinel, "w").write("terminated")
        os._exit(0)
    signal.signal(signal.SIGTERM, term)
    open(pidfile, "w").write(str(os.getpid()))
    print("holder-start", flush=True)
    time.sleep(10)
    os._exit(0)
print("leader-out", flush=True)
sys.exit(0)
"""
        with self.assertRaisesRegex(run.Stop, "stream still open"):
            self.supervise(script)
        log = (self.folder / "check.log").read_text()
        self.assertIn("holder-start", log, "held-pipe output was not captured")
        self.assertTrue(
            (self.folder / "sentinel").exists(), "holder never saw SIGTERM before the group was killed"
        )
        holder = int((self.folder / "holder.pid").read_text())
        self.assertTrue(wait_for_gone(holder), "pipe holder survived cleanup")

    def test_group_killed_when_lingering_child_closes_pipe(self):
        # A descendant closes stdout before lingering: the pipe reaches EOF
        # immediately, so supervise returns normally, yet the group member is
        # still alive and must be signalled during cleanup.
        script = f"""
import os, sys, time
pidfile = {str(self.folder / "lingering.pid")!r}
pid = os.fork()
if pid == 0:
    open(pidfile, "w").write(str(os.getpid()))
    os.close(1)
    os.close(2)
    time.sleep(30)
    os._exit(0)
time.sleep(.1)
sys.exit(0)
"""
        code, _ = self.supervise(script)
        self.assertEqual(code, 0)
        lingering = int((self.folder / "lingering.pid").read_text())
        self.assertTrue(wait_for_gone(lingering, timeout=5), "closed-pipe descendant survived cleanup")

    def test_stop_during_check_stops_group_and_raises(self):
        # STOP arrives while a check descendant keeps streaming the pipe.
        script = f"""
import os, sys, time
pidfile = {str(self.folder / "descendant.pid")!r}
pid = os.fork()
if pid == 0:
    open(pidfile, "w").write(str(os.getpid()))
    for _ in range(30):
        print("alive", flush=True)
        time.sleep(.1)
    os._exit(0)
print("check-start", flush=True)
sys.exit(0)
"""

        def touch():
            until = time.monotonic() + 2
            while time.monotonic() < until:
                try:
                    if (
                        "check-start" in (self.folder / "stop-check.log").read_text()
                        and (self.folder / "descendant.pid").read_text().isdigit()
                    ):
                        (self.folder / "STOP").touch()
                        return
                except FileNotFoundError:
                    pass
                time.sleep(0.01)

        thread = threading.Thread(target=touch, daemon=True)
        thread.start()
        with self.assertRaisesRegex(run.Stop, "stop requested"):
            self.supervise(script, log="stop-check.log")
        log = (self.folder / "stop-check.log").read_text()
        self.assertIn("check-start", log)
        descendant = int((self.folder / "descendant.pid").read_text())
        self.assertTrue(wait_for_gone(descendant, timeout=5), "check descendant survived STOP cleanup")

    def test_stop_present_before_spawn_avoids_spawn(self):
        (self.folder / "STOP").touch()
        sentinel = self.folder / "spawned"
        script = f"open({str(sentinel)!r}, 'w').write('spawned')"
        with self.assertRaisesRegex(run.Stop, "stop requested"):
            self.supervise(script)
        self.assertFalse(sentinel.exists(), "worker spawned despite STOP")

    def test_normal_exit_returns_promptly(self):
        started = time.monotonic()
        code, _ = self.supervise("import sys; print('done', flush=True)")
        self.assertEqual(code, 0)
        self.assertLess(
            time.monotonic() - started, 2.0, "normal exit paid a full group-signalling grace delay"
        )

    def test_exited_detects_real_child_without_reaping(self):
        # Pins the real os.waitid shape on this host: exit is detected, the
        # child stays waitable (WNOWAIT) and is reapable exactly once.
        proc = sp.Popen(
            [sys.executable, "-B", "-c", "pass"], start_new_session=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL
        )
        try:
            until = time.monotonic() + 5
            while time.monotonic() < until and not run._exited(proc):
                time.sleep(0.02)
            self.assertTrue(run._exited(proc), "child exit was not detected")
            reaped, status = os.waitpid(proc.pid, os.WNOHANG)
            proc.returncode = os.waitstatus_to_exitcode(status)
            self.assertEqual(reaped, proc.pid, "WNOWAIT reaped the child or it was alive")
        finally:
            try:
                os.waitpid(proc.pid, 0)
            except ChildProcessError:
                pass

    def test_cleanup_signals_group_after_leader_exited(self):
        calls = []

        def killpg(pid, sig):
            calls.append(sig)

        proc = MagicMock()
        proc.pid = 4242
        with (
            patch.object(run.os, "killpg", side_effect=killpg),
            patch.object(run, "_exited", return_value=True),
            patch.object(run, "LINGER_S", 0.05),
        ):
            run.cleanup(proc)
        self.assertEqual(calls[0], 0)
        self.assertIn(signal.SIGTERM, calls)
        self.assertGreater(calls.index(signal.SIGKILL), calls.index(signal.SIGTERM))
        proc.wait.assert_called_once_with(timeout=run.GRACE_S)

    def test_cleanup_skips_signals_when_group_already_gone(self):
        with (
            patch.object(run.os, "killpg", side_effect=ProcessLookupError) as killpg,
            patch.object(run, "_exited") as exited,
        ):
            proc = MagicMock()
            proc.pid = 4242
            run.cleanup(proc)
        self.assertEqual(killpg.call_args_list, [call(4242, 0)])
        exited.assert_not_called()
        proc.wait.assert_called_once_with(timeout=run.GRACE_S)

    def test_darwin_probe_can_report_permission_error_before_leader_is_waitable(self):
        for results in ([PermissionError()], [None, PermissionError(), PermissionError()]):
            proc = MagicMock(pid=4242)
            with (
                self.subTest(results=results),
                patch.object(run.sys, "platform", "darwin"),
                patch.object(run.os, "killpg", side_effect=results),
                patch.object(run, "_exited", return_value=False),
            ):
                run.cleanup(proc)
            proc.wait.assert_called_once_with(timeout=run.GRACE_S)

    def test_unresolved_cleanup_reports_failure_and_restores_handlers(self):
        signals = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
        before = list(map(signal.getsignal, signals))
        for denial, timeout in (
            ([None, PermissionError(), None], None),
            (ProcessLookupError(), sp.TimeoutExpired("fixture", 2)),
        ):
            proc = MagicMock(pid=4242)
            proc.wait.side_effect = timeout
            with (
                self.subTest(denial=denial),
                patch.object(run, "_exited", return_value=False),
                patch.object(run.os, "killpg", side_effect=denial),
                self.assertRaisesRegex(run.Stop, "cleanup incomplete"),
            ):
                run.cleanup(proc)
            proc.wait.assert_called_once_with(timeout=run.GRACE_S)
            self.assertEqual(list(map(signal.getsignal, signals)), before)

    def test_waitid_no_event_and_zero_si_pid_read_as_running(self):
        proc = SimpleNamespace(pid=12345)
        with patch.object(run.os, "waitid", return_value=None):
            self.assertFalse(run._exited(proc))
        with patch.object(run.os, "waitid", return_value=SimpleNamespace(si_pid=0)):
            self.assertFalse(run._exited(proc))
        with patch.object(run.os, "waitid", side_effect=ChildProcessError):
            with self.assertRaisesRegex(run.Stop, "lost ownership"):
                run._exited(proc)
        event = SimpleNamespace(si_pid=12345, si_code=os.CLD_EXITED)
        with patch.object(run.os, "waitid", return_value=event) as waitid:
            self.assertTrue(run._exited(proc))
        self.assertEqual(waitid.call_args, call(os.P_PID, 12345, os.WEXITED | os.WNOHANG | os.WNOWAIT))

    def test_only_terminal_child_events_count_as_exit(self):
        proc = SimpleNamespace(pid=12345)
        for code, terminal in (
            (os.CLD_STOPPED, False),
            (os.CLD_CONTINUED, False),
            (os.CLD_TRAPPED, False),
            (os.CLD_KILLED, True),
            (os.CLD_DUMPED, True),
        ):
            event = SimpleNamespace(si_pid=proc.pid, si_code=code)
            with self.subTest(code=code), patch.object(run.os, "waitid", return_value=event):
                self.assertEqual(run._exited(proc), terminal)

    def test_suspended_leader_remains_owned_until_resumed(self):
        proc = sp.Popen(
            [sys.executable, "-IBc", "import os, signal; os.kill(os.getpid(), signal.SIGSTOP)"],
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 5
            while True:
                info = os.waitid(os.P_PID, proc.pid, os.WSTOPPED | os.WNOWAIT | os.WNOHANG)
                if info and info.si_pid == proc.pid:
                    break
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            self.assertFalse(run._exited(proc))
            os.killpg(proc.pid, signal.SIGCONT)
            self.assertEqual(proc.wait(timeout=5), 0)
        finally:
            if proc.returncode is None:
                run.cleanup(proc)

    def test_reaped_pid_never_signalled(self):
        proc = MagicMock(pid=12345)
        with (
            patch.object(run.os, "waitid", side_effect=ChildProcessError),
            patch.object(run.os, "killpg") as signal_group,
            self.assertRaises(run.Stop),
        ):
            run.cleanup(proc)
        self.assertEqual(signal_group.call_args_list, [call(proc.pid, 0)])

    def test_mocked_handle_receives_no_signals(self):
        with patch.object(run.os, "killpg") as killpg, patch.object(run.os, "waitid") as waitid:
            run.cleanup(MagicMock())
        killpg.assert_not_called()
        waitid.assert_not_called()
