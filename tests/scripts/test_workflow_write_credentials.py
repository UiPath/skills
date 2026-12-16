"""Guards the repo-write credential split that replaced the personal GH_PAT [CA-188].

A repository secret is readable by any workflow pushed on any branch, so a
credential that can write to this repo or bypass its rulesets must live in the
`repo-bot` environment, which deploys only from main. The read-only App key may
stay a repository secret because the tokens it mints can only read contents.
"""

from pathlib import Path

import pytest
import yaml

WORKFLOWS = sorted((Path(__file__).resolve().parents[2] / ".github" / "workflows").glob("*.y*ml"))
MINT_ACTION = "actions/create-github-app-token@"


def _jobs():
    for path in WORKFLOWS:
        for name, job in (yaml.safe_load(path.read_text(encoding="utf-8")).get("jobs") or {}).items():
            yield f"{path.name}:{name}", job


def _mint_steps():
    for where, job in _jobs():
        for step in job.get("steps") or []:
            if str(step.get("uses", "")).startswith(MINT_ACTION):
                yield where, job, step


def _environment(job):
    env = job.get("environment")
    return env.get("name") if isinstance(env, dict) else env


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_no_workflow_uses_the_personal_pat(path):
    assert "secrets.GH_PAT" not in path.read_text(encoding="utf-8")


def test_the_repo_bot_key_is_only_read_inside_the_repo_bot_environment():
    holders = [(where, job) for where, job in _jobs() if "REPO_BOT_PRIVATE_KEY" in str(job)]
    assert holders, "no job mints a repo-bot token; this guard has nothing to check"
    for where, job in holders:
        assert _environment(job) == "repo-bot", f"{where} reads REPO_BOT_PRIVATE_KEY outside the repo-bot environment"


def test_repo_read_tokens_are_read_only_and_scoped_to_named_repositories():
    reads = [(where, step["with"]) for where, _, step in _mint_steps() if "REPO_READ_PRIVATE_KEY" in str(step.get("with", {}))]
    assert reads, "no job mints a repo-read token; this guard has nothing to check"
    for where, with_ in reads:
        permissions = {k: v for k, v in with_.items() if k.startswith("permission-")}
        assert permissions == {"permission-contents": "read"}, f"{where} asks the repo-read App for {permissions}"
        assert with_.get("repositories"), f"{where} mints a repo-read token for every installed repository"


def test_every_minted_token_names_its_permissions():
    for where, _, step in _mint_steps():
        assert any(k.startswith("permission-") for k in step.get("with", {})), f"{where} mints a token with every permission the App has"
