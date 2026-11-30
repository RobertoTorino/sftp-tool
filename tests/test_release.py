# SPDX-License-Identifier: GPL-3.0-or-later

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release", ROOT / "tools" / "release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.mark.parametrize("bump, expected", [("patch", "2.2.3"), ("minor", "2.3.0"), ("major", "3.0.0"),
                                            ("2.4.0", "2.4.0")])
def test_next_version(bump, expected):
    assert release.next_version("2.2.2", bump) == expected


@pytest.mark.parametrize("bump", ["2.2.2", "2.1.9", "2.2", "next"])
def test_next_version_refuses_an_older_or_odd_version(bump):
    with pytest.raises(SystemExit):
        release.next_version("2.2.2", bump)


def test_the_version_line_of_init_is_replaced():
    text = 'APP_ID = "sftp-tools"\n__version__ = "2.2.2"\nINFO = 1\n'
    assert release.set_init_version(text, "2.2.3") == 'APP_ID = "sftp-tools"\n__version__ = "2.2.3"\nINFO = 1\n'


def test_the_real_init_has_the_version_of_VERSION():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert release.INIT_VERSION.search((ROOT / "sftp_tools" / "__init__.py").read_text(encoding="utf-8")) \
        .group(1) == version


def test_the_top_entry_and_its_summary():
    changelog = "Changelog: 30-11-2026 12:00:00\nFix errors in the log.\n- more\n\nChangelog: 17-11-2026\nOld.\n"
    entry = release.top_entry(changelog)
    assert entry == "Changelog: 30-11-2026 12:00:00\nFix errors in the log.\n- more"
    assert release.summary(entry) == "Fix errors in the log."


def test_a_changelog_without_an_entry_is_refused():
    with pytest.raises(SystemExit):
        release.top_entry("Some text\n")


def test_the_tests_run_with_the_checkouts_virtual_environment(tmp_path):
    assert release.python_for_tests(tmp_path) == release.sys.executable
    python = tmp_path / ".venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_text("")
    assert release.python_for_tests(tmp_path) == str(python)
