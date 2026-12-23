"""Scoped file transactions and operator-only recovery. The Git index is never written."""

import argparse
import hashlib
import json
import os
import secrets
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkout
import workspace

LIMIT = 4 * 1024 * 1024
MAX_BATCH = 32 * 1024 * 1024
MAX_FILES = 128


class Refusal(ValueError):
    def __init__(self, category, message):
        self.category = category
        super().__init__(message)


def stale():
    raise Refusal("stale", "File changed. Stop for review and request a new assignment.")


@contextmanager
def pinned_parent(repo, name):
    """Resolve each actual entry without traversing a symlink or an alias."""
    if not name or any(p in ("", ".", "..") for p in name.split("/")):
        raise ValueError("Use an exact relative file")
    parent = os.open(repo, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in name.split("/")[:-1]:
            if part not in os.listdir(parent):
                stale()
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        yield parent
    finally:
        os.close(parent)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(info, data):
    return [info.st_dev, info.st_ino, info.st_mtime_ns, stat.S_IMODE(info.st_mode), digest(data)]


def inspect_file(parent, leaf):
    try:
        info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return None, None
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_uid != os.getuid()
        or info.st_mode & 0o7000
        or not info.st_mode & stat.S_IWUSR
        or leaf not in os.listdir(parent)
    ):
        raise Refusal(
            "permission", "Expected an owned writable regular file without aliases or special bits."
        )
    with os.fdopen(os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent), "rb") as f:
        if workspace._stamp(info) != workspace._stamp(os.fstat(f.fileno())):
            stale()
        data = f.read(LIMIT + 1)
        if workspace._stamp(info) != workspace._stamp(os.fstat(f.fileno())):
            stale()
    decode(data)
    return data, fingerprint(info, data)


def decode(data):
    if (
        len(data) > LIMIT
        or b"\0" in data
        or b"\r" in data.replace(b"\r\n", b"")
        or (b"\r\n" in data and b"\n" in data.replace(b"\r\n", b""))
    ):
        raise Refusal("unsupported", "Use UTF-8 up to 4 MiB with consistent LF or CRLF.")
    try:
        return data.decode("utf-8")
    except UnicodeError:
        raise Refusal("unsupported", "Expected UTF-8 content.") from None


def private(path):
    if path.resolve() != path:
        raise ValueError("Unsafe recovery location")
    info = path.lstat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Recovery data must be private")
    return info


def load(path):
    info = private(path)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
        raise ValueError("Invalid recovery file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not os.path.samestat(info, os.fstat(f.fileno())):
            stale()
        return f.read(LIMIT + 1)


def save(path, data):
    tmp = path.with_name("pending-" + secrets.token_hex(12))
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def key(folder, name):
    return folder / (digest(name.encode()) + ".json")


def record(path, entry):
    save(path, json.dumps(entry).encode())


def prepare(repo, folder, names, identity, revision, initial):
    """Capture the actual working copies once, before launching a client or formatter."""
    unique = set(names)
    if len(unique) > MAX_FILES or checkout.touches_tree(folder, repo):
        raise ValueError("Use at most 128 paths and private external storage")
    folder.mkdir(mode=0o700)
    private(folder)
    total = 0
    for name in sorted(unique):
        with pinned_parent(repo, name) as parent:
            data, stamp = inspect_file(parent, Path(name).name)
        path = key(folder, name)
        if data is not None:
            if workspace._ident("file", stamp[3], data) != initial.get(name):
                stale()
            total += len(data)
            if total > MAX_BATCH:
                raise ValueError("Recovery exceeds 32 MiB. Split the assignment.")
            save(path.with_suffix(".before"), data)
        elif name in initial:
            stale()
        record(
            path,
            dict(
                name=name,
                identity=identity,
                revision=revision,
                original=stamp,
                expected=stamp,
                size=len(data or b""),
                removed=0,
                review=False,
            ),
        )


def state(folder, name):
    private(folder)
    path = key(folder, name)
    entry = json.loads(load(path))
    if entry["name"] != name:
        stale()
    before = None
    if entry["original"] is not None:
        before = load(path.with_suffix(".before"))
        if digest(before) != entry["original"][-1]:
            raise ValueError("Recovery image damaged")
    return path, entry, before


def transform(data, args, *, readable, replace):
    text = args.get("text")
    op = args.get("operation", "edit" if "old" in args else "create")
    lf = args.get("final_newline", False)
    if (
        not isinstance(text, str)
        or type(lf) is not bool
        or op not in ("create", "append", "edit", "replace")
        or ("old" in args) != (op == "edit")
    ):
        raise Refusal("arguments", "Specify text and a valid operation. Only edit takes old.")
    if op == "create" and data is not None:
        raise Refusal("exists", "Destination exists. Use one exact old match or append.")
    if op != "create" and data is None:
        raise Refusal("missing", "Missing file. Use create only for a new file.")
    if op == "replace" and not replace:
        raise Refusal("permission", "Whole replacement needs separate supervisor authorization.")
    source = decode(data or b"")
    if "\r" in text.replace("\r\n", ""):
        raise Refusal("unsupported", "Invalid line ending")
    eol = "\r\n" if "\r\n" in source or (not source and "\r\n" in text) else "\n"

    def lines(value):
        return value.replace("\r\n", "\n").replace("\n", eol)

    text = lines(text)
    removed = 0
    if op == "edit":
        if not readable:
            raise Refusal("permission", "Replacement requires explicit read access")
        old = args["old"]
        if not isinstance(old, str) or not old:
            raise Refusal("arguments", "Specify nonempty old. Use append for an empty file.")
        old = lines(old)
        index = source.find(old)
        if index < 0:
            raise Refusal("missing", "Selector absent. Check the current range.")
        if source.find(old, index + 1) >= 0:
            raise Refusal("ambiguous", "Ambiguous selector. Include one unique anchor.")
        if old.strip() == source.strip():
            raise Refusal(
                "whole", "Use a smaller selector. Whole replacement requires operation replace and approval."
            )
        removed = loss(old, text)
        text = source[:index] + text + source[index + len(old) :]
    elif op == "append":
        if not text:
            raise Refusal("arguments", "Append needs nonempty text")
        text = source + text
    elif op == "replace":
        removed = loss(source, text)
    if lf and not text.endswith("\n"):
        text += eol
    if source and source.endswith("\n") != text.endswith("\n"):
        raise Refusal("unsupported", "Preserve the existing final newline state.")
    if source.startswith("\ufeff") and not text.startswith("\ufeff"):
        raise Refusal("unsupported", "Preserve the existing UTF-8 byte order mark.")
    raw = text.encode()
    decode(raw)
    return raw, removed


def loss(old, new):
    """Conservative removed-byte count, discounting common edges and pure insertion."""
    if old in new:
        return 0
    left = 0
    while left < min(len(old), len(new)) and old[left] == new[left]:
        left += 1
    right = 0
    while right < min(len(old), len(new)) - left and old[-1 - right] == new[-1 - right]:
        right += 1
    return len(old[left : len(old) - right].encode())


def loss_threshold(size):
    return min(4096, max(64, (size + 1) // 2))


def track(entry, count, remaining):
    if count:
        entry["loss_events"] = entry.get("loss_events", 0) + 1
    entry["removed"] += count
    size = entry["size"]
    cumulative = entry.get("loss_events", 0) >= 2 and entry["removed"] * 4 >= size * 3
    if (count and not remaining) or (
        size and (remaining * 4 < size or entry["removed"] >= loss_threshold(size) or cumulative)
    ):
        entry["review"] = True


def recheck(repo, name, parent, expected):
    with pinned_parent(repo, name) as current:
        if not os.path.samestat(os.fstat(current), os.fstat(parent)):
            stale()
        if inspect_file(current, Path(name).name)[1] != expected:
            stale()


def publish(repo, name, parent, raw, mode, path, entry):
    """A pending fingerprint makes an interrupted rename distinguishable from a foreign edit."""
    leaf = Path(name).name
    tmp = ".handoff-" + secrets.token_hex(16)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(raw)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
            stamp = fingerprint(os.fstat(out.fileno()), raw)
        entry["pending"] = stamp
        record(path, entry)
        if inspect_file(parent, tmp)[1] != stamp:
            stale()
        recheck(repo, name, parent, entry["expected"])
        if entry["expected"] is None:
            os.link(tmp, leaf, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
        else:
            os.replace(tmp, leaf, src_dir_fd=parent, dst_dir_fd=parent)
    finally:
        try:
            os.unlink(tmp, dir_fd=parent)
        except FileNotFoundError:
            pass
    os.fsync(parent)
    entry["expected"] = entry.pop("pending")
    record(path, entry)


def change(repo, policy, args):
    name = args["path"]
    folder = Path(policy["recovery"])
    path, entry, _ = state(folder, name)
    with pinned_parent(repo, name) as parent:
        data, stamp = inspect_file(parent, Path(name).name)
        if "pending" in entry or entry["expected"] != stamp:
            stale()
        raw, removed = transform(
            data, args, readable=name in policy["reads"], replace=name in policy.get("replace", ())
        )
        track(entry, removed, len(raw))
        publish(repo, name, parent, raw, stamp[3] if stamp else 0o600, path, entry)
    return "Assigned file updated. Repeat applicable QA."


def review(repo, folder, names):
    flagged = False
    for name in set(names):
        _, entry, _ = state(folder, name)
        with pinned_parent(repo, name) as parent:
            if "pending" in entry or inspect_file(parent, Path(name).name)[1] != entry["expected"]:
                stale()
        flagged |= entry["review"]
    return flagged


def format_inputs(repo, folder, names, before):
    """Bind each formatter operand to the last journal entry and the pre-launch audit."""
    inputs = {}
    total = 0
    for name in names:
        _, entry, _ = state(folder, name)
        with pinned_parent(repo, name) as parent:
            data, stamp = inspect_file(parent, Path(name).name)
        if stamp is None or "pending" in entry or stamp != entry["expected"]:
            stale()
        if workspace._ident("file", stamp[3], data) != before.get(name):
            stale()
        total += len(data)
        if total > MAX_BATCH:
            raise ValueError("Formatter inputs exceed 32 MiB. Split the assignment.")
        inputs[name] = (data, stamp)
    return inputs


def format_outputs(repo, inputs):
    """Pin results at normal process exit, before a potentially slow checkout audit."""
    outputs = {}
    for name in inputs:
        with pinned_parent(repo, name) as parent:
            _, outputs[name] = inspect_file(parent, Path(name).name)
    return outputs


def formatted(repo, folder, inputs, outputs, after):
    """Reconcile an audited, scope-checked invocation. Never adopt later changes."""
    updates = []
    for name, (previous, expected) in inputs.items():
        path, entry, original = state(folder, name)
        if "pending" in entry or expected != entry["expected"]:
            stale()
        with pinned_parent(repo, name) as parent:
            data, stamp = inspect_file(parent, Path(name).name)
        if (
            stamp is None
            or stamp != outputs[name]
            or workspace._ident("file", stamp[3], data) != after.get(name)
        ):
            stale()
        if stamp == expected:
            continue
        if previous != data:
            text = decode(data)
            track(entry, loss(decode(previous), text), len(data))
            # Retain the independent original-to-result check without accumulating it.
            if original and loss(decode(original), text) >= loss_threshold(len(original)):
                entry["review"] = True
        entry["expected"] = stamp
        updates.append((path, entry))
    for path, entry in updates:
        record(path, entry)


def restore(repo, batch, name, apply=False):
    folder = batch / "recovery"
    private(batch)
    if checkout.touches_tree(batch, repo) or ".git" in name.split("/") or workspace.protected({name: None}):
        raise ValueError("Use a private external batch")
    path, entry, before = state(folder, name)
    if entry["identity"]["root"] != str(repo):
        stale()
    with checkout.locked_checkout(repo, entry["identity"]), pinned_parent(repo, name) as parent:
        if list(checkout.head(repo)) != entry["revision"]:
            stale()
        data, stamp = inspect_file(parent, Path(name).name)
        if stamp != entry["expected"] and ("pending" not in entry or stamp != entry["pending"]):
            stale()
        if stamp == entry["original"] or (
            before is not None and data == before and stamp[3] == entry["original"][3]
        ):
            return "Already at original content"
        if not apply:
            return (
                "Would remove the unchanged new file"
                if before is None
                else "Would restore original bytes and mode"
            )
        entry["expected"] = stamp
        if before is None:
            recheck(repo, name, parent, stamp)
            os.unlink(Path(name).name, dir_fd=parent)
            os.fsync(parent)
            entry["expected"] = None
            entry.pop("pending", None)
            record(path, entry)
        else:
            publish(repo, name, parent, before, entry["original"][3], path, entry)
        return "Recovered. Review the diff and repeat validation."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("batch", type=Path)
    parser.add_argument("file")
    parser.add_argument("--apply", action="store_true")
    opts = parser.parse_args()
    try:
        print(restore(Path.cwd(), opts.batch, opts.file, opts.apply))
    except (ValueError, OSError, KeyError, TypeError, RuntimeError):
        sys.exit("Recovery refused. Check checkout, lock, private evidence and intervening changes.")
