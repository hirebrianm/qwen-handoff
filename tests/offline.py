"""Run discovery with a disposable home, Git environment and tool path."""

import argparse
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

MAX_SHARDS = 8
DECIMAL = re.compile(r"[0-9]+")


def flatten(suite):
    """Yield every leaf test in discovery order, descending into nested suites."""
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def shard_number(raw):
    """Return a one-based decimal shard number, rejecting what int() would silently forgive."""
    if not DECIMAL.fullmatch(raw) or int(raw) < 1:
        raise ValueError(f"expected a positive decimal integer, got {raw!r}")
    return int(raw)


def partition(all_ids, index, count):
    """Return the ordered IDs a one-based round-robin shard selects from discovery order."""
    return [all_ids[position] for position in range(index - 1, len(all_ids), count)]


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration-go", action="store_true")
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--shard", nargs=2, metavar=("INDEX", "COUNT"))
    parser.add_argument("--manifest", metavar="FILE")
    args = parser.parse_args(argv)
    if args.manifest is not None and (not args.shard or not args.manifest):
        parser.error("--manifest is only valid together with --shard")
    shard = None
    if args.shard:
        if args.integration_go:
            parser.error("--shard cannot be combined with --integration-go")
        index, count = args.shard
        try:
            index, count = shard_number(index), shard_number(count)
        except ValueError as error:
            parser.error(str(error))
        if count > MAX_SHARDS:
            parser.error(f"--shard COUNT must be at most {MAX_SHARDS}, got {count}")
        if index > count:
            parser.error(f"--shard INDEX must be within 1..{count}, got {index}")
        shard = index, count
    return args, shard


def count_problems(all_ids, selected_ids, ran, expected_ids):
    """Report duplicate IDs and any disagreement between the counts a shard claims."""
    problems = []
    duplicates = [name for name, total in Counter(all_ids).items() if total > 1]
    if duplicates:
        problems.append(f"duplicate test IDs: {', '.join(duplicates)}")
    if len(selected_ids) != len(expected_ids):
        problems.append(f"selected {len(selected_ids)} tests, expected {len(expected_ids)}")
    elif selected_ids != expected_ids:
        problems.append("selected tests are not the round-robin slice of the discovered IDs")
    if ran != len(selected_ids):
        problems.append(f"ran {ran} tests, expected {len(selected_ids)}")
    return problems


def write_manifest(path, all_ids, selected_ids, ran):
    payload = json.dumps({"all": all_ids, "selected": selected_ids, "ran": ran})
    try:
        with path.open("x") as output:
            output.write(payload + "\n")
    except OSError as error:
        sys.exit(f"Cannot write the shard manifest {path}: {error}")


class TimedResult(unittest.TextTestResult):
    def startTest(self, test):
        self.started = time.monotonic()
        super().startTest(test)

    def stopTest(self, test):
        self.durations.append((time.monotonic() - self.started, test.id()))
        super().stopTest(test)

    def startTestRun(self):
        self.durations = []
        super().startTestRun()

    def stopTestRun(self):
        super().stopTestRun()
        for seconds, name in sorted(self.durations, reverse=True)[:15]:
            print(f"{seconds:7.3f}s  {name}")


def main():
    start = time.monotonic()
    args, shard = parse_args()
    manifest = Path(args.manifest).absolute() if args.manifest else None
    counts = Counter()
    if args.profile:

        def count(event, values):
            if event == "subprocess.Popen":
                counts[Path(values[0]).name] += 1

        sys.addaudithook(count)
    # Name the active test in CI even if the runner stops before the summary.
    verbosity = 2 if os.environ.get("CI") else 1
    tests = Path(__file__).resolve().parent
    sys.path.insert(0, str(tests.parent / "skill" / "scripts"))
    # A launcher can put TMPDIR inside protected client metadata. Keep
    # synthetic checkouts outside those paths without relaxing search rules.
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        base = Path(tmp).resolve()
        tools = base / "bin"
        tools.mkdir()
        names = ["git", "rg", "make"]
        if args.integration_go:
            names.append("gofmt")
        else:
            names.append("openssl")
            formatter = tools / "gofmt"
            script = """import sys
from pathlib import Path
if sys.argv[1:] != ["-s", "-w", "one.go"]:
    sys.exit("unexpected format arguments")
target = Path("one.go")
if target.read_text() != "package  demo\\n":
    sys.exit("invalid fixture input")
target.write_text("package demo\\n")
"""
            formatter.write_text(
                "#!/bin/sh\nexec " + shlex.join([sys.executable, "-I", "-B", "-c", script]) + ' "$@"\n'
            )
            formatter.chmod(0o700)
        for name in names:
            binary = shutil.which(name)
            if not binary:
                sys.exit(f"Offline tests require {name} on PATH")
            (tools / name).symlink_to(Path(binary).absolute())
        os.environ.clear()
        os.environ.update(
            HOME=str(base), PATH=str(tools), TMPDIR=str(base), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL=""
        )
        tempfile.tempdir = str(base)
        if args.integration_go:
            sys.path.insert(0, str(tests))
            suite = unittest.defaultTestLoader.loadTestsFromName(
                "test_scoped_search.DeveloperQATest.test_stdio_formats_only_declared_files_before_qa"
            )
        else:
            suite = unittest.defaultTestLoader.discover(str(tests))
        if not suite.countTestCases():
            sys.exit("No offline tests found")
        runnable = suite
        if shard:
            index, count = shard
            # Discovery order stays intact so every shard can describe the same partition.
            flat = list(flatten(suite))
            all_ids = [test.id() for test in flat]
            selected = flat[index - 1 :: count]
            if not selected:
                sys.exit(f"Shard {index} of {count} selects no offline tests")
            selected_ids = [test.id() for test in selected]
            expected_ids = partition(all_ids, index, count)
            runnable = unittest.TestSuite(selected)
        if args.profile:
            print(f"Isolation and discovery {time.monotonic() - start:.3f}s")
        result = unittest.TextTestRunner(
            verbosity=verbosity, resultclass=TimedResult if args.profile else None
        ).run(runnable)
        if shard:
            if not result.wasSuccessful():
                print(f"Shard {index} of {count} keeps no manifest because tests failed", file=sys.stderr)
            else:
                problems = count_problems(all_ids, selected_ids, result.testsRun, expected_ids)
                for problem in problems:
                    print(f"Shard {index} of {count} failed its manifest checks: {problem}", file=sys.stderr)
                if problems:
                    return True
                if manifest is not None:
                    write_manifest(manifest, all_ids, selected_ids, result.testsRun)
        if args.profile:
            print("Direct subprocesses", dict(counts))
        return not result.wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
