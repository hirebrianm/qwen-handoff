"""Opt-in legacy Go compatibility helpers for the supervisor.

Standard library only. Recognizes the legacy gofmt formatter by basename,
validates its ``-s -w FILE...`` argv, translates the legacy QA plan keys and
owns the ``--go`` flag, the strict v1 profile boolean and prompt guidance
loading. Nothing here grants execution authority; the supervisor stays the
only runner and the generic paths carry no Go knowledge.
"""

from pathlib import Path

FIELD = "go"
GO_NAME = "gofmt"
GO_FLAGS = ("-s", "-w")


def is_gofmt(argv):
    """True when the command names gofmt by basename."""
    return bool(argv) and isinstance(argv[0], str) and Path(argv[0]).name == GO_NAME


def is_go_name(name):
    """True for the .go file names accepted by the legacy formatter path."""
    return Path(name).suffix == ".go"


def gofmt_files(argv):
    """Return the explicit files of a ``gofmt -s -w FILE...`` check argv.

    Raises ValueError with the established operator message for malformed
    argv. Nothing is executed and paths are verified by the caller.
    """
    if not is_gofmt(argv) or tuple(argv[1:3]) != GO_FLAGS or len(argv) < 4:
        raise ValueError("gofmt requires -s -w and explicit files")
    return list(argv[3:])


def gofmt_argv(plan):
    """Reconstruct only the legacy invocation in the supervisor-bound plan."""
    argv = [plan["gofmt"], *GO_FLAGS, *plan["files"]]
    gofmt_files(argv)
    return argv


def check_commands(commands, allow_edit):
    """Validate the order and scope before any worker or formatter starts."""
    targets = []
    for index, argv in enumerate(commands):
        if not is_gofmt(argv):
            continue
        if not any(not is_gofmt(c) for c in commands[index + 1 :]):
            raise ValueError("gofmt must precede full validation")
        files = gofmt_files(argv)
        if allow_edit and set(files) - set(allow_edit):
            raise ValueError("formatting paths must be in edit scope")
        targets.extend(files)
    return targets


def qa_fields(commands):
    """Translate approved vectors into the existing developer plan schema."""
    formats = [c for c in commands if is_gofmt(c)]
    if len({c[0] for c in formats}) > 1:
        raise ValueError("Use one executable per validation tool")
    return {
        "gofmt": formats[0][0] if formats else None,
        "files": [f for c in formats for f in gofmt_files(c)],
    }


def register_flags(parser):
    """Register the opt-in ``--go`` guidance flag on ``parser``."""
    parser.add_argument("--go", action="store_true", help="include Go guidance in every assignment")


def apply_profile(args, profile):
    args.go = args.go or profile.get(FIELD, False)


def project_fields(fields):
    if FIELD not in fields:
        return {}
    if not isinstance(fields[FIELD], bool):
        raise ValueError("must be a boolean")
    return {FIELD: fields[FIELD]}


def guidance(args):
    if not getattr(args, FIELD, False):
        return ""
    guide = Path(__file__).resolve().parents[1] / "references" / "go.md"
    return "\n" + guide.read_text(encoding="utf-8") + "\n"


def format_note(plan):
    return "assigned gofmt then " if plan["files"] else ""
