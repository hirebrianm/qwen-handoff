"""Run isolated regression partitions with optional subprocess coverage."""

import atexit
import json
import os
import subprocess
import sys
import venv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def trace():
    """Loaded only by the disposable venv. Measure exact shipped scripts and their copies."""
    import coverage

    config = json.loads(Path(__file__).with_name("sources.json").read_text())
    source = Path(config["root"])
    scratch = Path(config["scratch"])
    script = Path(sys.argv[0]).resolve()
    scripts = source / "skill/scripts"
    if script == source / "tests/offline.py":
        include = [str(scripts / "*.py"), str(source / "install.py")]
        role = "suite"
    elif (
        script.name == "install.py"
        and script.is_file()
        and script.read_bytes() == (source / "install.py").read_bytes()
    ):
        include = [str(script)]
        role = script.name
    elif script.parent.name == "scripts" and script.name in config["modules"] and script.is_file():
        if script.read_bytes() != (scripts / script.name).read_bytes():
            return
        include = [str(script.parent / "*.py")]
        role = script.name
    else:
        return
    tracer = coverage.Coverage(
        config_file=False,
        data_file=str(scratch / "events"),
        data_suffix=True,
        branch=True,
        include=include,
        context=role,
    )
    tracer.start()

    @atexit.register
    def finish():
        tracer.stop()
        tracer.save()


def interpreter(root, scratch):
    import coverage

    env = scratch / "instrumented"
    venv.EnvBuilder(symlinks=True, with_pip=False).create(env)
    (site,) = (env / "lib").glob("python*/site-packages")
    (site / "coverage").symlink_to(Path(coverage.__file__).parent)
    (site / "measure_qa.py").write_bytes(Path(__file__).read_bytes())
    (site / "sources.json").write_text(
        json.dumps(
            {
                "root": str(root),
                "scratch": str(scratch),
                "modules": [p.name for p in (root / "skill/scripts").glob("*.py")],
            }
        )
    )
    (site / "measure.pth").write_text(
        "import sys; sys.argv and sys.argv[0].endswith('.py') and 'measure_qa' not in sys.modules and __import__('measure_qa').trace()\n"
    )
    return env / "bin/python"


def report(root, scratch):
    import coverage

    scripts = root / "skill/scripts"
    targets = [root / "install.py", *sorted(scripts.glob("*.py"))]
    mapping = {p.name: str(p) for p in targets}
    cov = coverage.Coverage(config_file=False, branch=True, data_file=str(scratch / "combined"))
    data = cov.get_data()
    contexts = set()
    files = list(scratch.glob("events.*"))
    for file in files:
        part = coverage.CoverageData(basename=str(file))
        part.read()
        contexts.update(part.measured_contexts())
        data.update(part, map_path=lambda name: mapping[Path(name).name])
    required = {"suite", "assess.py", "doctor.py", "install.py", "run.py", "scoped_search.py"}
    if required - contexts:
        sys.exit(f"Missing subprocess evidence for {sorted(required - contexts)}")
    print(f"Combined {len(files)} processes. Measured entry points {sorted(contexts)}")
    cov.report(morfs=list(map(str, targets)), show_missing=True)


def main(scratch, *, covered):
    root = Path.cwd()
    python = interpreter(root, scratch) if covered else sys.executable
    # Use the measured wider split on larger Macs. A container can report
    # its host CPU count even when a runner has a much smaller quota.
    count = 8 if sys.platform == "darwin" and (os.cpu_count() or 0) >= 8 else 4

    def run(index):
        file = scratch / f"shard-{index}.json"
        proc = subprocess.run(  # noqa: S603 - fixed argv and isolated interpreter
            [python, "-I", "-B", "tests/offline.py", "--shard", str(index), str(count), "--manifest", file],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        sys.stdout.buffer.write(proc.stdout)
        sys.stdout.flush()
        if (
            proc.returncode
            or b"Error processing line" in proc.stdout
            or b"Exception ignored in atexit" in proc.stdout
        ):
            sys.exit(f"Regression shard {index} failed")
        return json.loads(file.read_text())

    with ThreadPoolExecutor(count) as pool:
        results = list(pool.map(run, range(1, count + 1)))
    ids = results[0]["all"]
    if not ids or len(ids) != len(set(ids)):
        sys.exit("Invalid test inventory")
    for start, result in enumerate(results):
        if (
            result["all"] != ids
            or result["selected"] != ids[start::count]
            or result["ran"] != len(result["selected"])
        ):
            sys.exit("Disagreement between discovered and executed tests")
    print(f"Ran {len(ids)} distinct tests once across {count} isolated processes")
    if covered:
        report(root, scratch)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in {"test", "test-coverage"}:
        sys.exit("Expected a scratch directory and test or test-coverage")
    main(Path(sys.argv[1]), covered=sys.argv[2] == "test-coverage")
