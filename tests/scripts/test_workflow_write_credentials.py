"""Guards the repo-write credential split that replaced the personal GH_PAT [CA-188].

A repository secret is readable by any workflow pushed on any branch, so a
credential that can write to this repo or bypass its rulesets lives in the
`repo-bot` environment, which deploys only from main. GitHub itself keeps an
environment secret out of other jobs; these tests guard what it does not:

- a job holding the repo-bot key runs no npm, node, pip or `uip`, and no action
  beyond checkout, artifact download and the token mint, so no install script
  shares its runner while the key or the token exists;
- a job that installs or runs the CLI, in a workflow that holds the key, gets
  no write permission and no persisted GITHUB_TOKEN;
- a repo-bot job that commits disables git hooks first and skips them;
- the auto-merger keeps its repo-wide trigger and can read check runs.

The read-only App key may stay a repository secret because the tokens it
mints can only read contents.
"""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
ACTIONS = sorted((ROOT / ".github" / "actions").glob("**/action.y*ml"))
MINT_ACTION = "actions/create-github-app-token@"
BOT_KEY = "REPO_BOT_PRIVATE_KEY"
# What a repo-bot job may run: checkout, the artifact download and the mint.
BOT_JOB_ACTIONS = ("actions/checkout@", "actions/download-artifact@", MINT_ACTION)
# Commands that install or run third-party code, in command position (so a
# commit message mentioning "uip" does not count).
UNTRUSTED = re.compile(
    r"(^\s*|[;&|]\s*|\$\(\s*)(npm|npx|node|pip3?|uip)(\s|$)|build-uip-catalog\.py|refresh-cli-declarations\.py --(report|paths)",
    re.M,
)


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _jobs(paths=WORKFLOWS):
    for path in paths:
        for name, job in (_load(path).get("jobs") or {}).items():
            yield path, name, job


def _environment(job):
    env = job.get("environment")
    return env.get("name") if isinstance(env, dict) else env


def _code(step):
    return "\n".join(l for l in (step.get("run") or "").splitlines() if not l.strip().startswith("#"))


def _bot_jobs():
    jobs = [(p, n, j) for p, n, j in _jobs() if BOT_KEY in str(j)]
    assert jobs, "no job mints a repo-bot token; this guard has nothing to check"
    return jobs


def _mint_steps():
    for path, name, job in _jobs():
        for step in job.get("steps") or []:
            if str(step.get("uses", "")).startswith(MINT_ACTION):
                yield f"{path.name}:{name}", step


@pytest.mark.parametrize("path", WORKFLOWS + ACTIONS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_no_workflow_uses_the_personal_pat(path):
    assert "secrets.GH_PAT" not in path.read_text(encoding="utf-8")


def test_the_repo_bot_key_is_only_read_inside_the_repo_bot_environment():
    for path in WORKFLOWS:
        assert BOT_KEY not in str(_load(path).get("env", {})), f"{path.name} reads {BOT_KEY} in its workflow-level env"
    for path, name, job in _bot_jobs():
        assert _environment(job) == "repo-bot", f"{path.name}:{name} reads {BOT_KEY} outside the repo-bot environment"


def test_repo_bot_jobs_refuse_self_hosted_runners_before_checkout_or_mint():
    for path, name, job in _bot_jobs():
        guard = job["steps"][0].get("run", "")
        for runner in ("self-hosted", "github-hosted"):
            result = subprocess.run(["bash", "-c", guard], env={"RUNNER_ENVIRONMENT": runner})
            assert (result.returncode == 0) == (runner == "github-hosted"), (path, name)


def test_a_repo_bot_job_runs_no_npm_node_or_cli():
    for path, name, job in _bot_jobs():
        for step in job.get("steps") or []:
            uses = step.get("uses")
            if uses:
                assert str(uses).startswith(BOT_JOB_ACTIONS), f"{path.name}:{name} runs {uses} where the repo-bot key is in reach"
            assert not UNTRUSTED.search(_code(step)), f"{path.name}:{name} step {step.get('name')!r} runs third-party code where the repo-bot key is in reach"


def test_a_job_that_installs_or_runs_the_cli_holds_no_write_credential():
    bot_workflows = {path for path, _, _ in _bot_jobs()}
    checked = 0
    for path, name, job in _jobs(sorted(bot_workflows)):
        steps = job.get("steps") or []
        if not any(UNTRUSTED.search(_code(s)) for s in steps):
            continue
        checked += 1
        where = f"{path.name}:{name}"
        assert _environment(job) is None, f"{where} runs the CLI inside an environment"
        perms = job.get("permissions")
        assert isinstance(perms, dict), f"{where} inherits the workflow's permissions; set read-only ones on the job"
        assert "write" not in perms.values(), f"{where} runs the CLI with a write-capable GITHUB_TOKEN: {perms}"
        for step in steps:
            if str(step.get("uses", "")).startswith("actions/checkout@") and "repository" not in (step.get("with") or {}):
                assert (step.get("with") or {}).get("persist-credentials") is False, f"{where} persists GITHUB_TOKEN in .git/config"
    assert checked, "no CLI-running job found next to a repo-bot job; this guard has nothing to check"


def test_a_repo_bot_job_takes_build_output_only_through_the_allowlist():
    for path, name, job in _bot_jobs():
        steps = job.get("steps") or []
        downloads = [i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("actions/download-artifact@")]
        if not downloads:
            continue
        applies = [i for i, s in enumerate(steps) if "scripts/apply-refresh-files.py" in _code(s)]
        mint = next(i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith(MINT_ACTION))
        assert applies and min(applies) > max(downloads) and max(applies) < mint, f"{path.name}:{name} must apply the artifact through apply-refresh-files.py before minting"


def test_a_repo_bot_job_that_commits_skips_git_hooks():
    for path, name, job in _bot_jobs():
        for step in job.get("steps") or []:
            lines = [l.strip() for l in _code(step).splitlines()]
            git = [i for i, l in enumerate(lines) if re.match(r"git (add|commit|push)\b|git --literal-pathspecs add\b", l)]
            if not git:
                continue
            where = f"{path.name}:{name} step {step.get('name')!r}"
            hooks = [i for i, l in enumerate(lines) if l == "git config --local core.hooksPath /dev/null"]
            assert hooks and hooks[0] < git[0], f"{where} runs git before disabling hooks"
            for l in lines:
                if re.search(r"git (commit|push)\b", l):
                    assert "--no-verify" in l, f"{where}: {l}"


def test_repo_read_tokens_are_read_only_and_scoped_to_named_repositories():
    reads = [(where, step["with"]) for where, step in _mint_steps() if "REPO_READ_PRIVATE_KEY" in str(step.get("with", {}))]
    assert reads, "no job mints a repo-read token; this guard has nothing to check"
    for where, with_ in reads:
        permissions = {k: v for k, v in with_.items() if k.startswith("permission-")}
        assert permissions == {"permission-contents": "read"}, f"{where} asks the repo-read App for {permissions}"
        assert with_.get("repositories"), f"{where} mints a repo-read token for every installed repository"


def test_repo_read_tokens_reach_only_the_two_internal_repositories():
    # The repo-read key is a repository secret, so every writer of this repo can
    # mint with it. That is acceptable only because both repos are internal (every
    # org member reads them already) and this repo has no outside collaborator
    # with write. Widening the list needs the same check.
    for where, step in _mint_steps():
        with_ = step.get("with", {})
        if "REPO_READ_PRIVATE_KEY" in str(with_):
            assert with_.get("owner") == "UiPath", where
            assert set(str(with_["repositories"]).replace(",", " ").split()) <= {"cli", "coder_eval_uipath"}, where


def test_only_the_auto_merger_token_can_write_contents():
    # The refresh jobs push with the checkout's GITHUB_TOKEN; their App token
    # only opens the PR and labels it. Only `gh pr merge` needs contents:write.
    writers = [where for where, step in _mint_steps() if step.get("with", {}).get("permission-contents") == "write"]
    assert writers == ["automerge-catalog-refresh.yml:merge"], writers


def test_every_minted_token_names_its_permissions():
    for where, step in _mint_steps():
        assert any(k.startswith("permission-") for k in step.get("with", {})), f"{where} mints a token with every permission the App has"


AUTOMERGE = ROOT / ".github" / "workflows" / "automerge-catalog-refresh.yml"


def test_the_auto_merger_keeps_its_repo_wide_trigger():
    # Refresh branches are pushed with GITHUB_TOKEN, so no check suite on them
    # starts a workflow: only suites on other branches wake the sweep.
    wf = _load(AUTOMERGE)
    on = wf.get("on", wf.get(True))
    assert "completed" in on["check_suite"]["types"]
    for name, job in wf["jobs"].items():
        assert "check_suite" not in str(job.get("if", "")), f"{name} filters on the triggering check suite"


def test_the_auto_merger_deploys_repo_bot_only_when_a_keyless_job_found_a_pr():
    jobs = _load(AUTOMERGE)["jobs"]
    merge = next(j for j in jobs.values() if _environment(j) == "repo-bot")
    needs = merge.get("needs")
    needs = [needs] if isinstance(needs, str) else needs
    assert needs and all(_environment(jobs[n]) is None for n in needs)
    assert "candidates" in str(merge.get("if", ""))


def test_the_auto_merger_token_can_read_check_runs():
    jobs = _load(AUTOMERGE)["jobs"]
    mint = next(s for j in jobs.values() for s in j.get("steps") or [] if str(s.get("uses", "")).startswith(MINT_ACTION))
    assert mint["with"].get("permission-checks") == "read", "statusCheckRollup returns no check runs without checks:read"


def test_only_the_clean_rekey_job_supplies_the_catalog_publish_artifact():
    jobs = _load(ROOT / ".github/workflows/refresh-uip-catalog.yml")["jobs"]
    assert jobs["publish"]["needs"] == "rekey"
    steps = jobs["rekey"]["steps"]
    assert not _environment(jobs["rekey"]) and "write" not in jobs["rekey"]["permissions"].values()
    uploads = [s["with"]["path"] for s in jobs["build"]["steps"] if "upload-artifact@" in s.get("uses", "")]
    assert uploads == ["assets/uip-catalog-snapshot.json"]
    assert any("studioweb-browser-commands.mjs --rekey" in _code(s) for s in steps)
    download = next(s for s in jobs["publish"]["steps"] if "download-artifact@" in s.get("uses", ""))
    assert download["with"]["artifact-ids"] == "${{ needs.rekey.outputs.artifact_id }}"
