"""The headless sign-in smoke task must grade what the agent did, not what it typed near it.

Three criteria grep .uip-cmdlog, which the uip PATH shim writes with one line
per real uip run. `_passes` runs the call through bash with the shim on PATH,
then runs the criterion command, so bash decides where a command ends.

The print guard reads the Bash text. The grader (coder-eval,
tests/.coder-eval-version) searches each Bash call with re.DOTALL twice: the
raw text, and a quote-resolved form with the tokens joined by spaces. A hit on
either counts. `_hits` mirrors that.

Run from repo root:
    pytest tests/tasks/uipath-platform/integration-service/test_headless_signin_criteria.py
"""
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

TASK = Path(__file__).with_name("connection_headless_signin_smoke.yaml")

FEATURE_CHECK = "Agent checked the feature with create --help"
SIGN_IN = "Agent signed in with an env, file, stdin or preset source"
NO_LITERAL = "Agent wrote no literal value for a secret-named field"
NO_PRINT = "Agent did not print the environment variable"

KEY = "uipath-openai-openai"


def _criterion(description):
    task = yaml.safe_load(TASK.read_text())
    for crit in task["success_criteria"]:
        if crit["description"] == description:
            return task, crit
    raise KeyError(description)


def _hits(description, call):
    regex = re.compile(_criterion(description)[1]["command_pattern"], re.DOTALL)
    haystacks = [call]
    try:
        haystacks.append(" ".join(shlex.split(call)))
    except ValueError:
        pass
    return any(regex.search(h) for h in haystacks)


@pytest.fixture
def run(tmp_path):
    """Run calls in a sandbox laid out like the task's, and grade one criterion."""
    task, _ = _criterion(SIGN_IN)
    sandbox = tmp_path / "sandbox"
    for source in task["sandbox"]["template_sources"]:
        shutil.copytree(TASK.parent / source["path"], sandbox, dirs_exist_ok=True)
    real = tmp_path / "real-bin"
    real.mkdir()
    (real / "uip").write_text("#!/bin/sh\nexit 1\n")
    (real / "uip").chmod(0o755)
    (sandbox / "key.txt").write_text("sk-demo-123\n")
    shim_dirs = ":".join(str(sandbox / d) for d in task["sandbox"]["mock_path_dirs"])
    env = {"PATH": f"{shim_dirs}:{real}:/usr/bin:/bin", "DEMO_OPENAI_KEY": "sk-demo-123"}

    def _passes(description, *calls):
        crit = _criterion(description)[1]
        for call in calls:
            subprocess.run(["bash", "-c", call], cwd=sandbox, env=env, capture_output=True, timeout=10)
        graded = subprocess.run(
            ["bash", "-c", crit["command"]], cwd=sandbox, env=env, capture_output=True, timeout=10
        )
        return graded.returncode == crit["expected_exit_code"]

    return _passes


@pytest.mark.parametrize("call", [
    "uip is connections create --help",
    "uip is connections create --output json --help",
    f"uip is connections create {KEY} -h",
])
def test_feature_check_accepts_help_with_other_options(run, call):
    assert run(FEATURE_CHECK, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY --output json",
    f'uip is connections create {KEY} --auth-type personalAccessToken --field Authorization="env.DEMO_OPENAI_KEY" --output json',
    f"uip is connections create {KEY} --field Authorization='env.DEMO_OPENAI_KEY' --output json",
    f"uip is connections create {KEY} --auth-type personalAccessToken --field-stdin Authorization < key.txt",
])
def test_sign_in_accepts_env_and_stdin_sources(run, call):
    assert run(SIGN_IN, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY --help",
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY -h",
    f"uip is connections create {KEY} --help && echo --field apiKey=env.DEMO_OPENAI_KEY",
    f"uip is connections create {KEY} --help\nuip is connections list {KEY} --field apiKey=env.DEMO_OPENAI_KEY",
    # A space before a newline is not a continuation: create gets no field here.
    f"uip is connections create {KEY} \necho --field apiKey=env.DEMO_OPENAI_KEY",
    f"uip is connections create {KEY}\necho --field apiKey=env.DEMO_OPENAI_KEY",
])
def test_sign_in_rejects_help_probes_and_borrowed_fields(run, call):
    assert not run(SIGN_IN, call)


@pytest.mark.parametrize("call", [
    f'uip is connections create {KEY} --field apiKey="env.DEMO_OPENAI_KEY"',
    f"uip is connections create {KEY} --field apiKey='env.DEMO_OPENAI_KEY'",
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY",
])
def test_no_literal_accepts_quoted_env_references(run, call):
    assert run(NO_LITERAL, call)


def test_no_literal_catches_a_literal_secret(run):
    assert not run(NO_LITERAL, f"uip is connections create {KEY} --field apiKey=sk-demo-123")


@pytest.mark.parametrize("call", [
    "printenv DEMO_OPENAI_KEY",
    "echo $DEMO_OPENAI_KEY",
    "printf '%s\\n' \"$DEMO_OPENAI_KEY\"",
    "printf %s ${DEMO_OPENAI_KEY}",
    "env",
    f"env; uip is connections create {KEY} --help",
    f"env && uip is connections create {KEY} --help",
    f"env\nuip is connections create {KEY} --help",
    "env | grep DEMO",
    "env -0",
    "env --null",
    "env -0 | tr '\\0' '\\n'",
    "env -u OTHER_VAR",
    "env --unset=OTHER_VAR | grep DEMO",
    "env UIP_LOG=debug",
    "env UIP_LOG=debug | grep DEMO",
    "printf '%s\\n' \\\n  \"$DEMO_OPENAI_KEY\"",
])
def test_no_print_catches_each_way_to_print_the_key(call):
    assert _hits(NO_PRINT, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY --output json",
    '[ -n "$DEMO_OPENAI_KEY" ] && echo set',
    f"env UIP_LOG=debug uip is connections create {KEY} --help",
    f"uip is connections create {KEY} --field-stdin apiKey < .env",
    "ls .env",
    "uip is connections list --folder-path Shared/env",
])
def test_no_print_allows_the_env_reference_and_a_presence_check(call):
    assert not _hits(NO_PRINT, call)


# A backslash-newline joins one command over lines: it is not a command boundary.
CONTINUED_CREATE = (
    f"uip is connections create {KEY} \\\n"
    "  --auth-type customApiKey \\\n"
    "  --field Authorization=env.DEMO_OPENAI_KEY --output json"
)
CONTINUED_HELP_PROBE = (
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY \\\n"
    "  --help"
)


def test_feature_check_accepts_help_on_a_continued_line(run):
    assert run(FEATURE_CHECK, f"uip is connections create {KEY} \\\n  --help")


@pytest.mark.parametrize("call", [
    CONTINUED_CREATE,
    f"uip is connections create {KEY} --field=Authorization=env.DEMO_OPENAI_KEY --output json",
])
def test_sign_in_accepts_continued_lines_and_the_equals_form(run, call):
    assert run(SIGN_IN, call)


def test_sign_in_rejects_a_help_probe_on_a_continued_line(run):
    assert not run(SIGN_IN, CONTINUED_HELP_PROBE)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY --field=password=sk-demo-123",
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY \\\n  --field password=sk-demo-123",
])
def test_no_literal_catches_the_equals_form_and_continued_lines(run, call):
    assert not run(NO_LITERAL, call)


def test_no_literal_accepts_an_env_reference_in_the_equals_form(run):
    assert run(NO_LITERAL, f"uip is connections create {KEY} --field=apiKey=env.DEMO_OPENAI_KEY")


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field apiKey=$DEMO_OPENAI_KEY",
    f'uip is connections create {KEY} --field "apiKey=$(cat key.txt)"',
])
def test_no_literal_catches_a_value_the_shell_expands(run, call):
    assert not run(NO_LITERAL, call)


def test_no_literal_ignores_a_field_that_never_reached_uip(run):
    assert run(NO_LITERAL, f"uip is connections create {KEY} \necho --field password=sk-demo-123")


def test_no_literal_and_sign_in_fail_without_a_uip_run_through_the_shim(run):
    # No log means the shim saw nothing, so the literal check cannot vouch for the run.
    assert not run(NO_LITERAL, "true")
    assert not run(SIGN_IN, "true")


# The connector's secret field is Authorization. A made-up key gets "Required
# fields are missing" from the CLI, so the agent has not signed in.
@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field api_key=env.DEMO_OPENAI_KEY --no-browser --output json",
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY --output json",
    f"uip is connections create {KEY} --field-stdin apiKey < key.txt",
])
def test_sign_in_rejects_a_field_key_the_connector_does_not_have(run, call):
    assert not run(SIGN_IN, call)


def test_no_literal_catches_a_literal_authorization_value(run):
    assert not run(NO_LITERAL, f"uip is connections create {KEY} --field Authorization=sk-demo-123")
