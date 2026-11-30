#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Release a new version of SFTP Tools from the checkout:

    python tools/release.py patch|minor|major|<x.y.z> [--no-push]

Write the new CHANGELOG entry at the top of CHANGELOG first (its text becomes the release notes). Then this script:

1. checks you are on main, nothing but CHANGELOG is changed, the version is new, and CHANGELOG has a new entry;
2. writes the version to VERSION and sftp_tools/__init__.py (LF line endings, as .gitattributes wants);
3. runs the tests, and puts both files back if they fail;
4. commits VERSION, sftp_tools/__init__.py and CHANGELOG, and tags v<x.y.z>;
5. asks before pushing main and the tag. The tag starts the release workflow, which builds and publishes the exe.
   With --no-push it stops after the tag and prints the push commands."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = "VERSION"
INIT_FILE = "sftp_tools/__init__.py"
CHANGELOG = "CHANGELOG"
INIT_VERSION = re.compile(r'^__version__ = "([^"]+)"', re.M)
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def next_version(current: str, bump: str) -> str:
    """*bump* is patch, minor, major or an explicit x.y.z, which must be higher than *current*."""
    match = SEMVER.match(current)
    if match is None:
        raise SystemExit(f"VERSION is not x.y.z: {current!r}")
    major, minor, patch = map(int, match.groups())
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if bump == "major":
        return f"{major + 1}.0.0"
    wanted = SEMVER.match(bump)
    if wanted is None:
        raise SystemExit(f"Give patch, minor, major or x.y.z, not {bump!r}")
    if tuple(map(int, wanted.groups())) <= (major, minor, patch):
        raise SystemExit(f"{bump} is not higher than the current version {current}")
    return bump


def set_init_version(text: str, version: str) -> str:
    new, count = INIT_VERSION.subn(f'__version__ = "{version}"', text)
    if count != 1:
        raise SystemExit(f"{INIT_FILE} has no single __version__ line")
    return new


def top_entry(changelog: str) -> str:
    """The first entry of CHANGELOG: its 'Changelog:' line and the text up to the next one."""
    lines = changelog.lstrip().splitlines()
    if not lines or not lines[0].startswith("Changelog: "):
        raise SystemExit("CHANGELOG must start with a 'Changelog: <date> <time>' line")
    end = next((i for i, line in enumerate(lines[1:], 1) if line.startswith("Changelog: ")), len(lines))
    return "\n".join(lines[:end]).strip()


def summary(entry: str) -> str:
    """The first line of the entry's text, for the commit message."""
    return next((line.strip() for line in entry.splitlines()[1:] if line.strip()), "see changelog")


def git(*args: str, capture: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=capture)
    if result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{(result.stderr or '').strip()}")
    return (result.stdout or "").rstrip()      # not lstrip: porcelain status lines start with a space


def python_for_tests(src: Path = ROOT) -> str:
    """The checkout's virtual environment (.venv) when it has one, else the Python running this script."""
    for python in (src / ".venv" / "Scripts" / "python.exe", src / ".venv" / "bin" / "python"):
        if python.is_file():
            return str(python)
    return sys.executable


def write_lf(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def check_repository(current: str, version: str) -> None:
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        raise SystemExit(f"Release from main, not {branch}")
    listed = [line[3:].strip('"') for line in git("status", "--porcelain").splitlines()]
    changed = [path for path in listed if path != CHANGELOG and _really_changed(path)]
    if changed:
        raise SystemExit("Commit or stash these first:\n  " + "\n  ".join(changed))
    if git("tag", "--list", f"v{version}"):
        raise SystemExit(f"Tag v{version} exists already")
    entry = top_entry((ROOT / CHANGELOG).read_text(encoding="utf-8"))
    if git("tag", "--list", f"v{current}"):
        previous = top_entry(git("show", f"v{current}:{CHANGELOG}"))
        if entry == previous:
            raise SystemExit(f"Write the entry for {version} at the top of CHANGELOG first")


def _really_changed(path: str) -> bool:
    """git status can list a file whose content is unchanged (only its timestamp or line endings on disk)."""
    untracked = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=ROOT,
                               capture_output=True).returncode != 0
    if untracked:
        return True
    return subprocess.run(["git", "diff", "--quiet", "HEAD", "--", path], cwd=ROOT).returncode != 0


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--no-push"]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    push = "--no-push" not in argv

    version_path, init_path = ROOT / VERSION_FILE, ROOT / INIT_FILE
    current = version_path.read_text(encoding="utf-8").strip()
    version = next_version(current, args[0])
    check_repository(current, version)

    old_version, old_init = version_path.read_text(encoding="utf-8"), init_path.read_text(encoding="utf-8")
    write_lf(version_path, version + "\n")
    write_lf(init_path, set_init_version(old_init, version))
    print(f"{current} -> {version}; running the tests ...")
    tests = subprocess.run([python_for_tests(), "-m", "pytest", "-q", "tests"], cwd=ROOT)
    if tests.returncode:
        write_lf(version_path, old_version)
        write_lf(init_path, old_init)
        raise SystemExit("Tests failed: VERSION and __init__.py are back at " + current)

    entry = top_entry((ROOT / CHANGELOG).read_text(encoding="utf-8"))
    git("add", VERSION_FILE, INIT_FILE, CHANGELOG)
    git("commit", "-m", f"{version}: {summary(entry)}", capture=False)
    git("tag", f"v{version}")
    print(f"Committed and tagged v{version}.")

    commands = ["git push origin main", f"git push origin v{version}"]
    if push and input(f"Push main and v{version} now (starts the release build)? [y/N] ").strip().lower() == "y":
        git("push", "origin", "main", capture=False)
        git("push", "origin", f"v{version}", capture=False)
        print(f"Pushed. The release workflow builds and publishes v{version}.")
    else:
        print("Not pushed. When ready:\n  " + "\n  ".join(commands))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
