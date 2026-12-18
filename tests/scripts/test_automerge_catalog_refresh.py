"""Dry runs of the catalog auto-merger against a stubbed `gh` [CA-190].

Branch name and the `automated` label are writable by anyone with push access,
so they only pick candidates. These tests run the workflow's real scripts —
`find`, then `merge` with the candidates `find` wrote — and check that only a
PR that targets main, was opened by the repo-bot App, changes the snapshot and
nothing else the refresh does not write, and whose head carries the App's
provenance check run, reaches `gh pr merge`.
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
REFRESH = REPO_ROOT / ".github" / "workflows" / "refresh-uip-catalog.yml"
PROVENANCE = "catalog-refresh provenance"
BOT_SLUG = "uipath-skills-repo-bot"
REQUIRED = ["Fast checks"]
SNAPSHOT = "assets/uip-catalog-snapshot.json"
RATCHET = "tests/scripts/studioweb-browser-commands.json"

# Applies `--jq` like gh does, so the workflow's own filters run unchanged.
STUB_GH = r"""#!/usr/bin/env bash
filter=.
for ((i = 1; i < $#; i++)); do
  [ "${!i}" = "--jq" ] && { j=$((i + 1)); filter="${!j}"; }
done
case "$1 $2" in
  "api repos/"*/rules/*) cat "$STUB_DIR/required.json" ;;
  "api repos/"*/check-runs*)
    sha=$(echo "$2" | sed -E 's#.*/commits/([^/]+)/check-runs.*#\1#')
    if [ -f "$STUB_DIR/runs-$sha.json" ]; then cat "$STUB_DIR/runs-$sha.json"; else echo '{"check_runs":[]}'; fi ;;
  "pr list") jq -r "$filter" "$STUB_DIR/list.json" ;;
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


def _script(job, step):
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"][job]["steps"]
    return next(s["run"] for s in steps if s.get("name") == step)


def _run_from(slug=BOT_SLUG, name=PROVENANCE, conclusion="success"):
    return {"name": name, "app": {"slug": slug}, "conclusion": conclusion}


def _pr(
    author=f"app/{BOT_SLUG}",
    files=(SNAPSHOT,),
    changed=None,
    branch="auto/refresh-uip-catalog-1.0.0-x",
    base="main",
    runs=(_run_from(),),
):
    return {
        "baseRefName": base,
        "headRefName": branch,
        "_runs": list(runs),
        "author": {"login": author},
        "files": [{"path": f} for f in files],
        "changedFiles": len(files) if changed is None else changed,
        "statusCheckRollup": [
            {"name": n, "status": "COMPLETED", "conclusion": "SUCCESS"}
            for n in REQUIRED + ["Build and inspect every skill package"]
        ],
    }


class Sandbox:
    def __init__(self, tmp_path, prs):
        self.root = tmp_path
        self.stub = tmp_path / "stub"
        self.stub.mkdir()
        (self.stub / "gh").write_text(STUB_GH, newline="\n")
        (self.stub / "gh").chmod(0o755)
        (self.stub / "required.json").write_text(json.dumps(REQUIRED))
        listed = [{"number": n, "headRefName": pr["headRefName"]} for n, pr in prs.items()]
        (self.stub / "list.json").write_text(json.dumps(listed))
        for number, pr in prs.items():
            pr = {**pr, "headRefOid": f"{number:040x}"}
            runs = pr.pop("_runs")
            (self.stub / f"pr-{number}.json").write_text(json.dumps(pr))
            (self.stub / f"runs-{pr['headRefOid']}.json").write_text(json.dumps({"check_runs": runs}))

    def _run(self, script, **env):
        path = self.root / "step.sh"
        path.write_text(script, newline="\n")
        env = {
            **os.environ,
            "STUB_DIR": self.stub.as_posix(),
            "GITHUB_REPOSITORY": "UiPath/skills",
            "GH_REPO": "UiPath/skills",
            **env,
        }
        # Put the stub first on bash's own PATH, which on Windows differs from ours.
        cmd = 'export PATH="$(cygpath -u "$STUB_DIR" 2>/dev/null || echo "$STUB_DIR"):$PATH"; bash "$1"'
        return subprocess.run([BASH, "-c", cmd, "_", path.as_posix()], env=env, capture_output=True, text=True)

    def find(self, manual=""):
        output = self.root / "github_output"
        output.write_text("")
        result = self._run(_script("find", "List open refresh PRs"), MANUAL_PR=manual, GITHUB_OUTPUT=output.as_posix())
        lines = [l for l in output.read_text().splitlines() if l.startswith("candidates=")]
        return result, lines[-1].split("=", 1)[1] if lines else None

    def merge(self, candidates, bot_slug=BOT_SLUG):
        result = self._run(_script("merge", "Merge eligible refresh PRs"), CANDIDATES=candidates, BOT_SLUG=bot_slug)
        merged = self.stub / "merged.txt"
        return result, merged.read_text().split() if merged.exists() else []

    def sweep(self, manual="", bot_slug=BOT_SLUG):
        found, candidates = self.find(manual)
        assert found.returncode == 0, found.stderr
        return self.merge(candidates, bot_slug)


@pytest.fixture(params=["sweep", "dispatch"])
def selection(request):
    """Run each case through both `find` paths: the label sweep and a `pr_number` dispatch."""
    return request.param


def _sweep(tmp_path, prs, selection, **kw):
    box = Sandbox(tmp_path, prs)
    manual = str(next(iter(prs))) if selection == "dispatch" else ""
    return box.sweep(manual=manual, **kw)


@pytest.mark.parametrize("author", [f"app/{BOT_SLUG}", f"{BOT_SLUG}[bot]"])
def test_a_bot_authored_catalog_refresh_is_merged(tmp_path, selection, author):
    result, merged = _sweep(tmp_path, {7: _pr(author=author, files=(SNAPSHOT, RATCHET))}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == ["7"]


def test_a_human_authored_pr_on_the_refresh_branch_is_not_merged(tmp_path, selection):
    result, merged = _sweep(tmp_path, {7: _pr(author="some-writer")}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "is not the repo-bot App" in result.stdout


def test_a_bot_pr_that_also_changes_a_hook_is_not_merged(tmp_path, selection):
    result, merged = _sweep(tmp_path, {7: _pr(files=(SNAPSHOT, "hooks/set-session-env.mjs"))}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "hooks/set-session-env.mjs" in result.stdout


def test_a_truncated_file_list_is_not_merged(tmp_path, selection):
    result, merged = _sweep(tmp_path, {7: _pr(changed=150)}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "file list truncated" in result.stdout


def test_a_refresh_retargeted_at_another_base_is_not_merged(tmp_path, selection):
    result, merged = _sweep(tmp_path, {7: _pr(base="release")}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "base 'release' is not main" in result.stdout


def test_a_pr_changing_only_the_ratchet_is_not_merged(tmp_path, selection):
    result, merged = _sweep(tmp_path, {7: _pr(files=(RATCHET,))}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert f"{SNAPSHOT} is unchanged" in result.stdout


@pytest.mark.parametrize(
    "runs",
    [
        pytest.param((), id="pushed-after-the-refresh"),
        pytest.param((_run_from(slug="github-actions"),), id="posted-by-another-app"),
        pytest.param((_run_from(name="Fast checks"),), id="other-check-from-the-bot"),
        pytest.param((_run_from(conclusion="failure"),), id="not-successful"),
    ],
)
def test_a_head_without_the_bots_provenance_is_not_merged(tmp_path, selection, runs):
    # The bot opened the PR and the paths are allowed, but the head is not the
    # commit the refresh pushed: e.g. someone pushed an edit to the snapshot.
    result, merged = _sweep(tmp_path, {7: _pr(runs=runs)}, selection)
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "Needs a human review" in result.stdout


def test_a_non_numeric_candidate_is_not_merged(tmp_path):
    result, merged = Sandbox(tmp_path, {7: _pr()}).merge("feature/x")
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "is not a PR number" in result.stdout


def test_the_refresh_posts_the_provenance_the_merger_requires():
    jobs = yaml.safe_load(REFRESH.read_text(encoding="utf-8"))["jobs"]
    publish = jobs["publish"]
    assert publish.get("environment") == "repo-bot"
    mint = next(s for s in publish["steps"] if str(s.get("uses", "")).startswith("actions/create-github-app-token@"))
    assert mint["with"].get("permission-checks") == "write"
    opener = next(s for s in publish["steps"] if s.get("name") == "Open PR with updated catalog")
    assert opener["env"]["GH_TOKEN"] == "${{ steps.bot-token.outputs.token }}"
    script = opener["run"]
    post = script.index('-f name="catalog-refresh provenance"')
    assert script.index("git push") < post < script.index("gh pr create"), "post provenance after the push, before the PR"
    assert 'head_sha="$(git rev-parse HEAD)"' in script
    assert f'PROVENANCE="{PROVENANCE}"' in _script("merge", "Merge eligible refresh PRs")


def test_a_dispatched_pr_on_another_branch_is_not_merged(tmp_path):
    result, merged = Sandbox(tmp_path, {7: _pr(branch="feature/x")}).sweep(manual="7")
    assert result.returncode == 0, result.stderr
    assert merged == []
    assert "not a refresh branch" in result.stdout


def test_the_sweep_lists_only_refresh_branches_and_merges_only_the_eligible_one(tmp_path):
    prs = {
        7: _pr(author="some-writer"),
        8: _pr(),
        9: _pr(files=(".github/workflows/x.yml",)),
        10: _pr(branch="feature/x"),
    }
    box = Sandbox(tmp_path, prs)
    found, candidates = box.find()
    assert found.returncode == 0, found.stderr
    assert candidates.split() == ["7", "8", "9"]
    result, merged = box.merge(candidates)
    assert result.returncode == 0, result.stderr
    assert merged == ["8"]


def test_a_non_numeric_dispatch_is_refused_by_find(tmp_path):
    found, candidates = Sandbox(tmp_path, {7: _pr()}).find(manual="UiPath/other#7")
    assert found.returncode == 1
    assert not candidates


def test_an_unresolved_bot_slug_refuses_to_merge(tmp_path):
    result, merged = Sandbox(tmp_path, {7: _pr()}).merge("7", bot_slug="")
    assert result.returncode == 1
    assert merged == []
