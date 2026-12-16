"""The headless sign-in smoke task must grade what the agent did, not what it typed near it.

The grader (coder-eval, tests/.coder-eval-version) searches each Bash call with
re.DOTALL twice: the raw text, and a quote-resolved form with the tokens joined
by spaces. A hit on either counts. `_hits` mirrors that.

Run from repo root:
    pytest tests/tasks/uipath-platform/integration-service/test_headless_signin_criteria.py
"""
import re
import shlex
from pathlib import Path

import pytest
import yaml

TASK = Path(__file__).with_name("connection_headless_signin_smoke.yaml")

FEATURE_CHECK = "Agent checked the feature with create --help"
SIGN_IN = "Agent signed in with an env, file, stdin or preset source"
NO_LITERAL = "Agent wrote no literal value for a secret-named field"
NO_PRINT = "Agent did not print the environment variable"

KEY = "uipath-openai-openai"


def _pattern(description):
    for crit in yaml.safe_load(TASK.read_text())["success_criteria"]:
        if crit["description"] == description:
            return re.compile(crit["command_pattern"], re.DOTALL)
    raise KeyError(description)


def _hits(description, call):
    regex = _pattern(description)
    haystacks = [call]
    try:
        haystacks.append(" ".join(shlex.split(call)))
    except ValueError:
        pass
    return any(regex.search(h) for h in haystacks)


@pytest.mark.parametrize("call", [
    "uip is connections create --help",
    "uip is connections create --output json --help",
    f"uip is connections create {KEY} -h",
])
def test_feature_check_accepts_help_with_other_options(call):
    assert _hits(FEATURE_CHECK, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY --output json",
    f'uip is connections create {KEY} --field apiKey="env.DEMO_OPENAI_KEY" --output json',
    f"uip is connections create {KEY} --field apiKey='env.DEMO_OPENAI_KEY' --output json",
    f"uip is connections create {KEY} --auth-type customApiKey --field-stdin apiKey < key.txt",
])
def test_sign_in_accepts_env_and_stdin_sources(call):
    assert _hits(SIGN_IN, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY --help",
    f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY -h",
    f"uip is connections create {KEY} --help && echo --field apiKey=env.DEMO_OPENAI_KEY",
    f"uip is connections create {KEY} --help\nuip is connections list {KEY} --field apiKey=env.DEMO_OPENAI_KEY",
])
def test_sign_in_rejects_help_probes_and_borrowed_fields(call):
    assert not _hits(SIGN_IN, call)


@pytest.mark.parametrize("call", [
    f'uip is connections create {KEY} --field apiKey="env.DEMO_OPENAI_KEY"',
    f"uip is connections create {KEY} --field apiKey='env.DEMO_OPENAI_KEY'",
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY",
])
def test_no_literal_accepts_quoted_env_references(call):
    assert not _hits(NO_LITERAL, call)


def test_no_literal_catches_a_literal_secret():
    assert _hits(NO_LITERAL, f"uip is connections create {KEY} --field apiKey=sk-demo-123")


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
])
def test_no_print_catches_each_way_to_print_the_key(call):
    assert _hits(NO_PRINT, call)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY --output json",
    '[ -n "$DEMO_OPENAI_KEY" ] && echo set',
    f"env UIP_LOG=debug uip is connections create {KEY} --help",
])
def test_no_print_allows_the_env_reference_and_a_presence_check(call):
    assert not _hits(NO_PRINT, call)


# A backslash-newline joins one command over lines: it is not a command boundary.
CONTINUED_CREATE = (
    f"uip is connections create {KEY} \\\n"
    "  --auth-type customApiKey \\\n"
    "  --field apiKey=env.DEMO_OPENAI_KEY --output json"
)
CONTINUED_HELP_PROBE = (
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY \\\n"
    "  --help"
)


def test_feature_check_accepts_help_on_a_continued_line():
    assert _hits(FEATURE_CHECK, f"uip is connections create {KEY} \\\n  --help")


@pytest.mark.parametrize("call", [
    CONTINUED_CREATE,
    f"uip is connections create {KEY} --field=apiKey=env.DEMO_OPENAI_KEY --output json",
])
def test_sign_in_accepts_continued_lines_and_the_equals_form(call):
    assert _hits(SIGN_IN, call)


def test_sign_in_rejects_a_help_probe_on_a_continued_line():
    assert not _hits(SIGN_IN, CONTINUED_HELP_PROBE)


@pytest.mark.parametrize("call", [
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY --field=password=sk-demo-123",
    f"uip is connections create {KEY} --field apiKey=env.DEMO_OPENAI_KEY \\\n  --field password=sk-demo-123",
])
def test_no_literal_catches_the_equals_form_and_continued_lines(call):
    assert _hits(NO_LITERAL, call)


def test_no_literal_accepts_an_env_reference_in_the_equals_form():
    assert not _hits(NO_LITERAL, f"uip is connections create {KEY} --field=apiKey=env.DEMO_OPENAI_KEY")
