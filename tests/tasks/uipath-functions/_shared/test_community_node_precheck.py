"""Unit tests for the Python allow list pre-check in the community node guide.

The snippet lives in `community-node-dependencies-guide.md`, so these tests
extract it and run it as written. The index reads the list with a YAML parser
and rejects every element that is not a string. A bare `true`, `null` or `123`
is not a string, so the pre-check must report `unknown` for it. If it treated
the value as a package name, it would call the policy readable while the index
rejects the whole file.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

GUIDE = (
    Path(__file__).resolve().parents[4]
    / "skills/uipath-functions/references/python/community-node-dependencies-guide.md"
)
PYPI = "https://pypi.org/simple"


def _snippet() -> str:
    match = re.search(
        r"python3 - \"\$LIST\" <<'PY'\n(.*?)\nPY\n", GUIDE.read_text(), re.DOTALL
    )
    assert match, "pre-check heredoc not found in the guide"
    return match.group(1)


def _run(tmp_path: Path, allow_list: str, locked: list[str]):
    (tmp_path / "list.yaml").write_text(allow_list)
    packages = "".join(
        f'[[package]]\nname = "{name}"\nsource = {{ registry = "{PYPI}" }}\n\n'
        for name in locked
    )
    (tmp_path / "uv.lock").write_text(packages)
    (tmp_path / "check.py").write_text(_snippet())
    return subprocess.run(
        [sys.executable, str(tmp_path / "check.py"), str(tmp_path / "list.yaml")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "bare",
    [
        "true",
        "True",
        "false",
        "null",
        "Null",
        "123",
        "1.5",
        "1e3",
        "1_000",
        "0x1f",
        "0o17",
        "yes",
        "off",
    ],
)
def test_unquoted_non_string_value_is_unknown(tmp_path, bare):
    result = _run(tmp_path, f"- httpx\n- {bare}\n", ["httpx"])
    assert result.returncode != 0
    assert result.stderr.startswith("unknown:")
    assert result.stdout == ""


@pytest.mark.parametrize("quoted", ["'true'", '"true"', "'null'", '"123"', "'1.5'"])
def test_quoted_value_is_a_package_name(tmp_path, quoted):
    name = quoted.strip("'\"")
    result = _run(tmp_path, f"- {quoted}\n", [name, "extra-pkg"])
    assert result.returncode == 0
    assert result.stdout.split() == ["extra-pkg"]


@pytest.mark.parametrize("name", ["httpx", "2captcha", "3to2", "py-1e3", "Pillow"])
def test_plain_name_is_accepted(tmp_path, name):
    result = _run(tmp_path, f"# policy\n\n- {name} # why\n", [name])
    assert result.returncode == 0
    assert result.stdout == ""


def test_missing_package_is_reported(tmp_path):
    result = _run(tmp_path, "- httpx\n", ["httpx", "requests"])
    assert result.returncode == 0
    assert result.stdout.split() == ["requests"]


@pytest.mark.parametrize("bad", ["- 'httpx\n", "- [a, b]\n", "- httpx: 1\n"])
def test_other_malformed_lines_stay_unknown(tmp_path, bad):
    result = _run(tmp_path, bad, ["httpx"])
    assert result.returncode != 0
    assert result.stderr.startswith("unknown:")
