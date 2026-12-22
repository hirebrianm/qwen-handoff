"""Offline Markdown link check. Only public inventory entries can be targets."""

import os
import posixpath
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit


def public(path):
    private = {
        ".local",
        ".qwen",
        ".git",
        ".codex",
        ".venv",
        "venv",
        "__pycache__",
        "htmlcov",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "assignments",
        "artifacts",
    }
    return not private.intersection(part.casefold() for part in path.parts)


def inventory():
    output = subprocess.check_output(  # noqa: S603 - development Git on reviewed PATH
        ["git", "ls-files", "-zc", "--others", "--exclude-standard"]  # noqa: S607 - curated PATH
    )
    result = set()
    for name in output.split(b"\0"):
        if name:
            path = Path(os.fsdecode(name))
            if (
                public(path)
                and path.resolve() == Path.cwd() / path
                and path.is_file()
                and path.stat().st_nlink == 1
            ):
                result.add(path)
    return result


def prose(text):
    fence = ""
    if text.startswith("---\n"):
        text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    for line in text.splitlines():
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = ""
        elif match := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
        elif not line.startswith(("    ", "\t")):
            yield (
                re.sub(r"(`+)(.+?)\1", r"\2", line)
                if line.startswith("#")
                else re.sub(r"(`+).*?\1", "", line)
            )


def anchors(lines):
    used = set()
    for line in lines:
        if heading := re.match(r"^ {0,3}#{1,6}\s+(.+)", line):
            title = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", heading[1])
            title = re.sub(r"<[^>]*>|\s+#+$", "", title).strip().lower()
            slug = "".join(c for c in title if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(
                " ", "-"
            )
            name, i = slug, 0
            while name in used:
                i += 1
                name = f"{slug}-{i}"
            used.add(name)
        used.update(re.findall(r"""<(?:a|h[1-6])\s+(?:id|name)=["']([^"']+)""", line))
    return used


def destinations(line):
    if ref := re.match(r"^ {0,3}\[[^]]+\]:\s*(<[^>]+>|\S+)", line):
        yield ref[1].strip("<>")
    for match in re.finditer(r"(?<!\\)\[[^\]]*\]\(", line):
        rest = line[match.end() :].lstrip()
        if rest.startswith("<"):
            yield rest[1:].partition(">")[0]
            continue
        depth = 0
        end = 0
        while end < len(rest):
            c = rest[end]
            if c == "\\" and end + 1 < len(rest):
                end += 2
                continue
            if c.isspace() or (c == ")" and depth == 0):
                break
            depth += int(c == "(") - int(c == ")")
            end += 1
        yield re.sub(r"\\([ ()])", r"\1", rest[:end])


def check(files, docs):
    content = {path: list(prose(path.read_text())) for path in docs}
    headings = {path: anchors(lines) for path, lines in content.items()}
    available = files | {parent for path in files for parent in path.parents}
    errors = []
    for source, lines in content.items():
        for line in lines:
            for url in destinations(line):
                parts = urlsplit(url)
                if parts.scheme in {"http", "https", "mailto", "tel"} or url.startswith("//"):
                    continue
                path = unquote(parts.path)
                fragment = unquote(parts.fragment)
                target = Path(posixpath.normpath(str(source.parent / path))) if path else source
                if (
                    parts.scheme
                    or target not in available
                    or (fragment and fragment not in headings.get(target, set()))
                ):
                    errors.append(f"{source}: unresolved local link {url!r}")
    if errors:
        sys.exit("\n".join(errors[:20]))
