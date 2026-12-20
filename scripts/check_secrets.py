"""Check the Git index locally. Report only paths and reasons, never the matched text."""

import os
import re
import subprocess
import sys
from pathlib import Path


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


# Keep this small and offline. Match common pasted tokens even outside assignments.
TOKEN = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    rb"|\b(?:sk-(?:proj-)?[\w-]{20,}|AIza[\w-]{30,}|gh[pousr]_\w{30,}"
    rb"|github_pat_\w{30,}|AKIA[A-Z0-9]{16})"
    rb"|(?i:\bbearer[ \t]+[\w.+/=-]{18,}|\w+://[^/\s:@]+:[^/\s@]+@)"
)
FIELD = rb"[\w.-]*(?:api[-_]?key|password|passwd|pwd|secret|token|private[-_]?key|access[-_]?key)"
LITERAL = re.compile(
    rb"(?im)\b" + FIELD + rb"""['"]?[ \t]*(?::[ \t]*(?:str|bytes))?[ \t]*[:=][ \t]*"""
    rb"""(?:[br]?["'][^"'\r\n]+["']|(?!(?:None|null|token|password|secret|str,?)[ \t]*\r?$)"""
    rb"""[^\s"'()]+[ \t]*\r?$)"""
)


def normalize(data: bytes) -> bytes:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace").encode()
    return data.removeprefix(b"\xef\xbb\xbf")


def filled_example(data: bytes) -> bool:
    for raw in data.splitlines():
        line = raw.strip()
        if line and not line.startswith(b"#") and not re.fullmatch(rb"\w+=[ \t]*", line):
            return True
    return False


def local_values() -> set[bytes]:
    """Also catch an exact credential copied from local dotenv into an unrelated file."""
    values = set()
    for path in Path(".").glob(".env*"):
        if not path.is_file() or path.is_symlink() or path.name == ".env.example":
            continue
        for line in normalize(path.read_bytes()).splitlines():
            name, sep, raw = line.partition(b"=")
            if sep and re.fullmatch(FIELD, name.strip().removeprefix(b"export "), re.IGNORECASE):
                value = raw.split(b" #", 1)[0].strip().strip(b"'\"")
                if len(value) >= 8:
                    values.add(value)
    return values


def main() -> int:
    ignored = git("ls-files", "-ci", "--exclude-per-directory=.gitignore", "-z")
    problems = {os.fsdecode(p): "local-only file" for p in ignored.split(b"\0") if p}
    values = local_values()
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, oid, _stage = metadata.split()
        path = os.fsdecode(raw_path)
        if path in problems or mode == b"160000":
            continue
        data = normalize(git("cat-file", "blob", oid.decode("ascii")))
        if Path(path).name == ".env.example" and filled_example(data):
            problems[path] = "example settings must be blank"
        elif TOKEN.search(data) or LITERAL.search(data) or any(v in data for v in values):
            problems[path] = "possible credential"
    for path, reason in sorted(problems.items()):
        print(f"Blocked {path!r} ({reason}). Keep private values in .env.", file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
