"""Exercise the pre-commit guard in an isolated index with synthetic data."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_secret_check_uses_index_and_never_echoes_values(tmp_path):
    root = Path(__file__).resolve().parents[1]
    shutil.copyfile(root / ".gitignore", tmp_path / ".gitignore")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}

    def run(*args):
        return subprocess.run(args, cwd=tmp_path, capture_output=True, env=env, check=False)

    run("git", "init", "--quiet").check_returncode()
    canary = "only-in-this-" + tmp_path.name
    example = tmp_path / ".env.example"
    example.write_text("API_KEY=\n")
    (tmp_path / ".env").write_text(f"API_KEY={canary}\n")
    (tmp_path / ".env.local").write_text("stand-in")
    for name in ("password.txt", "api_key.txt", "api-keys.txt", "credentials.json"):
        (tmp_path / name).write_text("stand-in")
    (tmp_path / "client.py").write_text("token = None\npassword = password\n")
    (tmp_path / "output").mkdir()
    (tmp_path / "output" / "report.json").write_text("{}")
    run("git", "add", ".").check_returncode()
    assert set(run("git", "ls-files").stdout.splitlines()) == {
        b".env.example",
        b".gitignore",
        b"client.py",
    }

    def check():
        return run(sys.executable, "-I", str(root / "scripts/check_secrets.py"))

    check().check_returncode()
    run("git", "add", "-f", ".env.local").check_returncode()
    (tmp_path / "notes.txt").write_text(canary)
    field = "password"
    (tmp_path / "settings.py").write_text(f'{field} = "{tmp_path.name}"\n')
    (tmp_path / "config.ini").write_text(f"{field}=secret!a$b?#")
    (tmp_path / "private.py").write_text(f"{field} = " + repr("$xyz"))
    (tmp_path / "export.txt").write_text(f"{field}={canary}", encoding="utf-16")
    (tmp_path / "notes.md").write_text("sk-" + "proj-" + "a" * 30)
    example.write_text(f"{field}=unquoted!example\n")
    run("git", "add", ".").check_returncode()
    (tmp_path / "settings.py").write_text("")
    blocked = check()
    assert blocked.returncode == 1
    for path in (
        b".env.local",
        b"notes.txt",
        b"settings.py",
        b"notes.md",
        b".env.example",
        b"config.ini",
        b"private.py",
        b"export.txt",
    ):
        assert path in blocked.stderr
    assert canary.encode() not in blocked.stderr + blocked.stdout
    assert b"unquoted!example" not in blocked.stderr + blocked.stdout
    assert b"a" * 30 not in blocked.stderr + blocked.stdout
