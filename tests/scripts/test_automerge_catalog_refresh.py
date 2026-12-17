"""Dry runs of the catalog auto-merger against a stubbed `gh` [CA-190].

Branch name and the `automated` label are writable by anyone with push access,
so they only pick candidates. These tests run the workflow's real merge script
and check that only a PR authored by the repo-bot App, touching only the files
the refresh writes, reaches `gh pr merge`.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "automerge-catalog-refresh.yml"
BOT_SLUG = "uipath-skills-repo-bot"
REQUIRED = ["Fast checks"]
SNAPSHOT = "assets/uip-catalog-snapshot.json"
RATCHET = "tests/scripts/studioweb-browser-commands.json"

STUB_GH = r"""#!/usr/bin/env bash
filter=.
for ((i = 1; i < $#; i++)); do
  [ "${!i}" = "--jq" ] && { j=$((i + 1)); filter="${!j}"; }
done
case "$1 $2" in
  "api repos/"*) cat "$STUB_DIR/required.json" ;;
  "pr list") cat "$STUB_DIR/candidates.txt" ;;
  "pr view") jq -r "$filter" "$STUB_DIR/pr-$3.json" ;;
  "pr merge") echo "$3" >> "$STUB_DIR/merged.txt" ;;
  *) echo "unexpected gh call: $*" >&2; exit 2 ;;
esac
"""


def _bash():
    # On Windows `bash` on PATH may be WSL, which cannot see this filesystem
    # the same way; prefer Git Bash there.
    git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
    return str(git_bash) if os.name == "nt" and git_bash.exists() else shutil.which("bash")


BASH = _bash()
pytestmark = pytest.mark.skipif(not BASH or not shutil.which("jq"), reason="needs bash and jq")


def _merge_script():
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["automerge"]["steps"]
    return next(s["run"] for s in steps if s.get("name") == "Merge eligible refresh PRs")


def _pr(author=f"app/{BOT_SLUG}", files=(SNAPSHOT,), changed=None, branch="auto/refresh-uip-catalog-1.0.0-x"):
    return {
        "headRefName": branch,
        "headRefOid": "0" * 40,
        "author": {"login": author},
        "files": [{"path": f} for f in files],
        "changedFiles": len(files) if changed is None else changed,
        "statusCheckRollup": [{"name": n, "status": "COMPLETED", "conclusion": "SUCCESS"} for n in REQUIRED + ["Build and inspect every skill package"]],
    }


def _run(tmp_path, prs, bot_slug=BOT_SLUG, manual=None):
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "gh").write_text(STUB_GH, newline="\n")
    (stub / "gh").chmod(0o755)
    (stub / "required.json").write_text(json.dumps(REQUIRED))
    (stub / "candidates.txt").write_text("\n".join(str(n) for n in prs), newline="\n")
    for number, pr in prs.items():
        (stub / f"pr-{number}.json").write_text(json.dumps(pr))
    script = tmp_path / "merge.sh"
    script.write_text(_merge_script(), newline="\n")
    env = {
        **os.environ,
        "STUB_DIR": stub.as_posix(),
        "GITHUB_REPOSITORY": "UiPath/skills",
        "GH_REPO": "UiPath/skills",
        "BOT_SLUG": bot_slug,
        "MANUAL_PR": manual or "",
    }
    # Put the stub first on bash's own PATH, which on Windows differs from ours.
    cmd = f'export PATH="$(cygpath -u "$STUB_DIR" 2>/dev/null || echo "$STUB_DIR"):$PATH"; bash "$1"'
    result = subprocess.run([BASH, "-c", cmd, "_", script.as_posix()], env=env, capture_output=True, text=True)
    merged = stub / "merged.txt"
    return result, merged.read_text().split() if merged.exists() else []


@pytest.mark.parametrize("author", [f"app/{BOT_SLUG}", f"{BOT_SLUG}[bot]"])
def test_a_bot_authored_catalog_refresh_is_merged(tmp_path, author):
    result, merged = _run(tmp_path, {7: _pr(author=author, files=(SNAPSHOT, RATCHET))})
    assert result.returncode == 0, result.stderr
    assert merged == ["7"]


def test_a_human_authored_pr_on_the_refresh_branch_is_not_merged(tmp_path):
    result, merged = _run(tmp_path, {7: _pr(author="some-writer")})
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "is not the repo-bot App" in result.stdout


def test_a_bot_pr_that_also_changes_a_hook_is_not_merged(tmp_path):
    result, merged = _run(tmp_path, {7: _pr(files=(SNAPSHOT, "hooks/set-session-env.mjs"))})
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "hooks/set-session-env.mjs" in result.stdout


def test_a_truncated_file_list_is_not_merged(tmp_path):
    result, merged = _run(tmp_path, {7: _pr(changed=150)})
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "file list truncated" in result.stdout


def test_manual_dispatch_applies_the_same_gates(tmp_path):
    result, merged = _run(tmp_path, {7: _pr(author="some-writer")}, manual="7")
    assert result.returncode == 0, result.stderr
    assert merged == []


def test_only_the_eligible_pr_of_several_is_merged(tmp_path):
    prs = {7: _pr(author="some-writer"), 8: _pr(), 9: _pr(files=(".github/workflows/x.yml",))}
    result, merged = _run(tmp_path, prs)
    assert result.returncode == 0, result.stderr
    assert merged == ["8"]


def test_an_unresolved_bot_slug_refuses_to_merge(tmp_path):
    result, merged = _run(tmp_path, {7: _pr()}, bot_slug="")
    assert result.returncode == 1
    assert merged == []
