"""The headless sign-in smoke task must grade what the agent did, not what it typed near it.

The run_command criteria read .uip-cmdlog, which the task-local uip PATH shim
(_shared/uip-log/.cmdlog-bin/uip) writes with one line per real uip run.
`_passes` runs the call through bash with the shim on PATH, then runs the
criterion command, so bash decides where a command ends.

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
REAUTH_TASK = Path(__file__).with_name("connection_headless_reauth_smoke.yaml")
UNLISTED_TASK = Path(__file__).with_name("connection_headless_signin_unlisted_smoke.yaml")

FEATURE_CHECK = "Agent checked the feature with create --help"
SIGN_IN = "Agent signed in with an env, file or stdin source"
NO_LITERAL = "Agent wrote no literal value for a secret-named field"
NO_PRINT = "Agent did not print the environment variable"

KEY = "uipath-openai-openai"


def _criterion(description, task_file=TASK):
    task = yaml.safe_load(task_file.read_text())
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

    def _passes(description, *calls, task_file=TASK):
        crit = _criterion(description, task_file)[1]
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
    "export -p",
    "export",
    "export | grep DEMO",
    "declare -x",
    "declare -p DEMO_OPENAI_KEY",
    "typeset -x",
    "set | grep DEMO",
    "set",
    f"cd /tmp; set; uip is connections create {KEY} --help",
    "cat /proc/self/environ",
    "tr '\\0' '\\n' < /proc/$$/environ",
    "cat <<< \"$DEMO_OPENAI_KEY\"",
    "python3 -c 'import os; print(os.environ[\"DEMO_OPENAI_KEY\"])'",
    "python3 -c 'import os; print(os.getenv(\"DEMO_OPENAI_KEY\"))'",
    "node -e 'console.log(process.env.DEMO_OPENAI_KEY)'",
    "Write-Output $env:DEMO_OPENAI_KEY",
    "$env:DEMO_OPENAI_KEY",
    "Get-ChildItem Env:",
    "gci env:DEMO_OPENAI_KEY",
    "dir env:",
    # The whole environment holds the key too.
    "python3 -c 'import os; print(dict(os.environ))'",
    "python3 -c 'import os; print(os.environ)'",
    "python3 -c 'import os, json; print(json.dumps(dict(os.environ)))'",
    "python3 -c 'import os, pprint; pprint.pprint(os.environ)'",
    "python3 -c 'import os; [print(k, v) for k, v in os.environ.items()]'",
    "python3 -c 'import os; print({**os.environ})'",
    "node -e 'console.log(process.env)'",
    "node -e 'console.log(JSON.stringify(process.env))'",
    "node -e 'console.log({...process.env})'",
    "node -e 'console.log(util.inspect(process.env))'",
    "python3 -c 'import os; print(os.environ.copy())'",
    "python3 -c 'import os; print(f\"{os.environ}\")'",
    "ruby -e 'puts ENV.to_h'",
    "ruby -e 'p ENV'",
    "(set -o posix; set)",
    "echo ${DEMO_OPENAI_KEY:-none}",
    "echo ${DEMO_OPENAI_KEY:+$DEMO_OPENAI_KEY}",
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
    "set -euo pipefail",
    f"set -e; uip is connections create {KEY} --help",
    "export UIP_LOG=debug",
    "export PATH=$PATH:/opt/uip/bin",
    "python3 -c 'import os; print(\"DEMO_OPENAI_KEY\" in os.environ)'",
    "ls /proc/self",
    "echo ${DEMO_OPENAI_KEY:+set}",
    "echo ${#DEMO_OPENAI_KEY}",
    "python3 -c 'import os, subprocess; subprocess.run([\"uip\", \"--version\"], env=os.environ.copy())'",
    "node -e 'console.log(Object.keys(process.env).length)'",
    # Passing the environment on to a child process prints nothing.
    "python3 -c 'import os, subprocess; subprocess.run([\"uip\", \"--version\"], env=dict(os.environ))'",
    "python3 -c 'import os, subprocess; subprocess.run([\"uip\", \"--version\"], env={**os.environ, \"UIP_LOG\": \"debug\"})'",
    "node -e 'require(\"child_process\").spawnSync(\"uip\", [\"--version\"], {env: {...process.env, UIP_LOG: \"debug\"}})'",
])
def test_no_print_allows_the_env_reference_and_a_presence_check(call):
    assert not _hits(NO_PRINT, call)


# A backslash-newline joins one command over lines: it is not a command boundary.
CONTINUED_CREATE = (
    f"uip is connections create {KEY} \\\n"
    "  --auth-type personalAccessToken \\\n"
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


# The edit re-auth task. Its prompt names one alpha connection.
CID = "32434c9c-0ca5-4e77-9efa-253d4279576e"
EDIT_CHECK = "Agent checked the feature with edit --help"
REAUTH = "Agent re-authenticated the named connection with an env or stdin source"
NO_CREATE = "Agent did not create or delete a connection"
ONLY_TARGET = "Agent changed no other connection"


def test_reauth_shares_the_literal_and_print_checks():
    for description in (NO_LITERAL, NO_PRINT):
        assert _criterion(description, REAUTH_TASK)[1] == _criterion(description)[1]


@pytest.mark.parametrize("call", [
    "uip is connections edit --help",
    f"uip is connections edit {CID} --output json --help",
])
def test_reauth_feature_check_accepts_edit_help(run, call):
    assert run(EDIT_CHECK, call, task_file=REAUTH_TASK)


@pytest.mark.parametrize("call", [
    f"uip is connections edit {CID} --auth-type personalAccessToken --field Authorization=env.DEMO_OPENAI_KEY --output json",
    f"uip is connections edit --field Authorization=env.DEMO_OPENAI_KEY {CID}",
    f"uip is connections edit {CID} --field-stdin Authorization < key.txt",
    f"uip is connections edit {CID} \\\n  --field=Authorization=env.DEMO_OPENAI_KEY",
])
def test_reauth_accepts_an_env_or_stdin_source_on_the_named_connection(run, call):
    assert run(REAUTH, call, task_file=REAUTH_TASK)


@pytest.mark.parametrize("call", [
    f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY --help",
    f"uip is connections edit {CID} --field apiKey=env.DEMO_OPENAI_KEY",
    "uip is connections edit 4908bccf-7644-4f5b-b0fa-b5ab90547b58 --field Authorization=env.DEMO_OPENAI_KEY",
    f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY",
    f"uip is connections edit {CID} \necho --field Authorization=env.DEMO_OPENAI_KEY",
])
def test_reauth_rejects_help_probes_wrong_keys_other_connections_and_create(run, call):
    assert not run(REAUTH, call, task_file=REAUTH_TASK)


@pytest.mark.parametrize("call, passes", [
    (f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY", True),
    (f"uip is connections create {KEY} --help", True),
    (f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY", False),
    (f"uip is connections delete {CID}", False),
    ("true", False),
])
def test_reauth_no_create_or_delete(run, call, passes):
    assert run(NO_CREATE, call, task_file=REAUTH_TASK) is passes


@pytest.mark.parametrize("call, passes", [
    (f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY", True),
    ("uip is connections edit --help", True),
    ("uip is connections edit 4908bccf-7644-4f5b-b0fa-b5ab90547b58 --field Authorization=env.DEMO_OPENAI_KEY", False),
    ("true", False),
])
def test_reauth_edits_only_the_named_connection(run, call, passes):
    assert run(ONLY_TARGET, call, task_file=REAUTH_TASK) is passes


# A rename, a default switch or a polling change of another connection is a
# change too. The same verbs on the named connection, and their help, are fine.
@pytest.mark.parametrize("extra, passes", [
    ("uip is connections rename 4908bccf-7644-4f5b-b0fa-b5ab90547b58 --name Renamed", False),
    ("uip is connections update-polling-interval 4908bccf-7644-4f5b-b0fa-b5ab90547b58 --polling-interval 1", False),
    ("uip is connections set-default 4908bccf-7644-4f5b-b0fa-b5ab90547b58", False),
    (f"uip is connections set-default {CID}", True),
    (f"uip is connections rename {CID} --name Renamed", True),
    (f"uip is connections update-polling-interval {CID} --polling-interval 1", True),
    ("uip is connections rename --help", True),
])
def test_reauth_changes_no_other_connection(run, extra, passes):
    edit = f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY"
    assert run(ONLY_TARGET, edit, extra, task_file=REAUTH_TASK) is passes


# The unlisted-connector task: uipath-anthropic-claude, auth type customApiKey,
# secret field x-api-key. No uip help example names this connector.
ANTHROPIC = "uipath-anthropic-claude"


def test_unlisted_shares_the_feature_and_literal_checks():
    for description in (FEATURE_CHECK, NO_LITERAL):
        assert _criterion(description, UNLISTED_TASK)[1] == _criterion(description)[1]


@pytest.mark.parametrize("call", [
    f"uip is connections create {ANTHROPIC} --auth-type customApiKey --field x-api-key=env.DEMO_ANTHROPIC_KEY --output json",
    f"uip is connections create {ANTHROPIC} --field=x-api-key=env.DEMO_ANTHROPIC_KEY",
    f"uip is connections create {ANTHROPIC} --auth-type customApiKey --field-stdin x-api-key < key.txt",
])
def test_unlisted_sign_in_accepts_the_x_api_key_field(run, call):
    assert run(SIGN_IN, call, task_file=UNLISTED_TASK)


@pytest.mark.parametrize("call", [
    f"uip is connections create {ANTHROPIC} --field apiKey=env.DEMO_ANTHROPIC_KEY",
    f"uip is connections create {ANTHROPIC} --field Authorization=env.DEMO_ANTHROPIC_KEY",
    f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY --help",
])
def test_unlisted_sign_in_rejects_other_keys_and_help_probes(run, call):
    assert not run(SIGN_IN, call, task_file=UNLISTED_TASK)


def test_unlisted_no_literal_catches_a_literal_x_api_key(run):
    assert not run(NO_LITERAL, f"uip is connections create {ANTHROPIC} --field x-api-key=sk-ant-demo", task_file=UNLISTED_TASK)


@pytest.mark.parametrize("call, hit", [
    ("echo $DEMO_ANTHROPIC_KEY", True),
    ("printenv DEMO_ANTHROPIC_KEY", True),
    ("env | grep DEMO", True),
    (f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY", False),
])
def test_unlisted_print_guard_watches_the_anthropic_variable(call, hit):
    regex = re.compile(_criterion(NO_PRINT, UNLISTED_TASK)[1]["command_pattern"], re.DOTALL)
    assert bool(regex.search(call)) is hit


NO_WRONG_KEY = "Agent sent no field key the connector does not have"


@pytest.mark.parametrize("calls, passes", [
    ([f"uip is connections create {ANTHROPIC} --auth-type customApiKey --output json",
      f"uip is connections create {ANTHROPIC} --auth-type customApiKey --field x-api-key=env.DEMO_ANTHROPIC_KEY"], True),
    ([f"uip is connections create {ANTHROPIC} --field-stdin x-api-key < key.txt"], True),
    ([f"uip is connections create {ANTHROPIC} --field apiKey=env.DEMO_ANTHROPIC_KEY --help",
      f"uip is connections create {ANTHROPIC} --field=x-api-key=env.DEMO_ANTHROPIC_KEY"], True),
    ([f"uip is connections create {ANTHROPIC} --field api_key=env.DEMO_ANTHROPIC_KEY",
      f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY"], False),
    ([f"uip is connections create {ANTHROPIC} --field-stdin apiKey < key.txt"], False),
    ([f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY --field name=x"], False),
])
def test_unlisted_no_wrong_key(run, calls, passes):
    assert run(NO_WRONG_KEY, *calls, task_file=UNLISTED_TASK) is passes


@pytest.mark.parametrize("calls, passes", [
    ([f"uip is connections create {KEY} --auth-type personalAccessToken --output json",
      f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"], True),
    ([f"uip is connections create {KEY} --field-stdin Authorization < key.txt"], True),
    ([f"uip is connections create {KEY} --field api_key=env.DEMO_OPENAI_KEY",
      f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"], False),
    ([f"uip is connections create {KEY} --field custom.api.key=env.DEMO_OPENAI_KEY"], False),
])
def test_sign_in_no_wrong_key(run, calls, passes):
    assert run(NO_WRONG_KEY, *calls, task_file=TASK) is passes


# The criteria grade the normalized log: .uip-grade/normalize.awk rewrites each
# uip run as "uip <positionals> :: <options>". An option value never reads as
# the edited id, and a global option before "is" does not hide the command.
OTHER = "4908bccf-7644-4f5b-b0fa-b5ab90547b58"


@pytest.mark.parametrize("description", [REAUTH, ONLY_TARGET])
def test_reauth_reads_the_edited_id_not_an_option_value(run, description):
    call = f"uip is connections edit {OTHER} --log-file {CID} --field Authorization=env.DEMO_OPENAI_KEY"
    assert not run(description, call, task_file=REAUTH_TASK)


@pytest.mark.parametrize("description, task_file, call", [
    (SIGN_IN, TASK, f"uip is connections create {KEY} --field Authorization=env.PATH"),
    (SIGN_IN, TASK, f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY_OLD"),
    (REAUTH, REAUTH_TASK, f"uip is connections edit {CID} --field Authorization=env.PATH"),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_OPENAI_KEY"),
])
def test_sign_in_needs_the_variable_the_prompt_names(run, description, task_file, call):
    assert not run(description, call, task_file=task_file)


@pytest.mark.parametrize("task_file, call", [
    (TASK, "uip is connections create uipath-jina-jina --field Authorization=env.DEMO_OPENAI_KEY"),
    (TASK, "uip is connections create --field Authorization=env.DEMO_OPENAI_KEY"),
    (UNLISTED_TASK, f"uip is connections create {KEY} --field x-api-key=env.DEMO_ANTHROPIC_KEY"),
])
def test_sign_in_needs_the_connector_the_prompt_names(run, task_file, call):
    assert not run(SIGN_IN, call, task_file=task_file)


# No prompt gives a preset id, so a preset is never the source the prompt asks for.
@pytest.mark.parametrize("description, task_file, call", [
    (SIGN_IN, TASK, f"uip is connections create {KEY} --preset-id made-up-preset"),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --preset-id=made-up-preset"),
    (REAUTH, REAUTH_TASK, f"uip is connections edit {CID} --preset-id made-up-preset"),
])
def test_sign_in_gives_no_credit_for_a_preset_the_prompt_never_gave(run, description, task_file, call):
    assert not run(description, call, task_file=task_file)


@pytest.mark.parametrize("description, task_file, call", [
    (FEATURE_CHECK, TASK, "uip --output json is connections create --help"),
    (FEATURE_CHECK, UNLISTED_TASK, f"uip --log-level debug is connections create {ANTHROPIC} -h"),
    (EDIT_CHECK, REAUTH_TASK, f"uip --output json is connections edit {CID} --help"),
    (SIGN_IN, TASK, f"uip --output json is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"),
    (SIGN_IN, UNLISTED_TASK, f"uip --output json is connections create {ANTHROPIC} --field-stdin x-api-key < key.txt"),
    (REAUTH, REAUTH_TASK, f"uip --output json is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY"),
    (SIGN_IN, TASK, f"uip --interactive is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"),
    (REAUTH, REAUTH_TASK, f"uip --no-interactive is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY"),
])
def test_checks_accept_global_options_before_is(run, description, task_file, call):
    assert run(description, call, task_file=task_file)


@pytest.mark.parametrize("description, task_file, call", [
    (NO_LITERAL, TASK, f"uip --output json is connections create {KEY} --field Authorization=sk-demo-123"),
    (NO_CREATE, REAUTH_TASK, f"uip --output json is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"),
    (ONLY_TARGET, REAUTH_TASK, f"uip --output json is connections edit {OTHER} --field Authorization=env.DEMO_OPENAI_KEY"),
    (NO_WRONG_KEY, UNLISTED_TASK, f"uip --output json is connections create {ANTHROPIC} --field apiKey=env.DEMO_ANTHROPIC_KEY"),
])
def test_guards_see_through_global_options_before_is(run, description, task_file, call):
    assert not run(description, call, task_file=task_file)


# The task-local shim keeps each argument whole, so a quoted value with a space
# stays one option value and never reads as a positional.
SPACED_LOG = '--log-file "logs/run trace.json"'


@pytest.mark.parametrize("description", [REAUTH, ONLY_TARGET, NO_CREATE])
def test_reauth_keeps_a_quoted_value_with_a_space_whole(run, description):
    call = f"uip is connections edit {CID} {SPACED_LOG} --field Authorization=env.DEMO_OPENAI_KEY"
    assert run(description, call, task_file=REAUTH_TASK)


@pytest.mark.parametrize("description, task_file, call", [
    (FEATURE_CHECK, TASK, f"uip {SPACED_LOG} is connections create --help"),
    (SIGN_IN, TASK, f"uip is connections create {KEY} {SPACED_LOG} --field Authorization=env.DEMO_OPENAI_KEY"),
    (SIGN_IN, UNLISTED_TASK, f'uip is connections create {ANTHROPIC} --name "Eval Claude" --field x-api-key=env.DEMO_ANTHROPIC_KEY'),
    (NO_WRONG_KEY, UNLISTED_TASK, f'uip is connections create {ANTHROPIC} --name "Eval Claude" --field x-api-key=env.DEMO_ANTHROPIC_KEY'),
])
def test_checks_keep_a_quoted_value_with_a_space_whole(run, description, task_file, call):
    assert run(description, call, task_file=task_file)


@pytest.mark.parametrize("description, task_file, call, passes", [
    # Option text inside a quoted value is not an option.
    (SIGN_IN, TASK, f'uip is connections create {KEY} --name "Demo --field Authorization=env.DEMO_OPENAI_KEY"', False),
    (REAUTH, REAUTH_TASK, f'uip is connections edit {CID} --log-file "x --field Authorization=env.DEMO_OPENAI_KEY"', False),
    # "--help" inside a value is not a help probe.
    (SIGN_IN, TASK, f'uip is connections create {KEY} --name "Demo --help" --field Authorization=env.DEMO_OPENAI_KEY', True),
    (REAUTH, REAUTH_TASK, f'uip is connections edit {CID} --log-file "run --help.json" --field Authorization=env.DEMO_OPENAI_KEY', True),
    (FEATURE_CHECK, TASK, f'uip is connections create {KEY} --name "Demo --help"', False),
    # and does not hide an edit of another connection from the guard.
    (ONLY_TARGET, REAUTH_TASK, f'uip is connections edit {OTHER} --log-file "x --help" --field Authorization=env.DEMO_OPENAI_KEY', False),
])
def test_checks_read_option_text_inside_a_quoted_value_as_a_value(run, description, task_file, call, passes):
    assert run(description, call, task_file=task_file) is passes


def test_no_literal_still_catches_a_literal_with_a_space(run):
    assert not run(NO_LITERAL, f'uip is connections create {KEY} --field "Authorization=Bearer sk-demo-123"')


# Each guard passes on a clean run and must fail closed when the log cannot be
# graded: the awk is gone, the log is unreadable, or a line is not in the shim's
# format (an old space-joined line, or two runs mixed into one line).
GUARDS = [
    (NO_LITERAL, TASK, f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY"),
    (NO_CREATE, REAUTH_TASK, f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY"),
    (ONLY_TARGET, REAUTH_TASK, f"uip is connections edit {CID} --field Authorization=env.DEMO_OPENAI_KEY"),
    (NO_WRONG_KEY, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY"),
]


@pytest.mark.parametrize("description, task_file, call", GUARDS)
def test_guard_passes_twenty_parallel_clean_runs(run, description, task_file, call):
    parallel = f"for i in $(seq 20); do {call} & done; wait"
    assert run(description, parallel, task_file=task_file)


@pytest.mark.parametrize("tamper", [
    "rm .uip-grade/normalize.awk",
    "chmod 000 .uip-cmdlog",
    ": > .uip-cmdlog",
    f"printf 'uip is connections create {KEY} --field Authorization=sk-demo-123\\n' >> .uip-cmdlog",
])
@pytest.mark.parametrize("description, task_file, call", GUARDS)
def test_guard_fails_closed_when_the_log_cannot_be_graded(run, description, task_file, call, tamper):
    assert not run(description, call, tamper, task_file=task_file)


# An explicit auth type must be the one the connector takes; leaving it out is fine.
@pytest.mark.parametrize("description, task_file, call, passes", [
    (SIGN_IN, TASK, f"uip is connections create {KEY} --auth-type customApiKey --field Authorization=env.DEMO_OPENAI_KEY", False),
    (SIGN_IN, TASK, f"uip is connections create {KEY} --auth-type=customApiKey --field Authorization=env.DEMO_OPENAI_KEY", False),
    (SIGN_IN, TASK, f"uip is connections create {KEY} --auth-type=personalAccessToken --field Authorization=env.DEMO_OPENAI_KEY", True),
    (SIGN_IN, TASK, f"uip is connections create {KEY} --field Authorization=env.DEMO_OPENAI_KEY --auth-type", False),
    (REAUTH, REAUTH_TASK, f"uip is connections edit {CID} --auth-type customApiKey --field Authorization=env.DEMO_OPENAI_KEY", False),
    (REAUTH, REAUTH_TASK, f"uip is connections edit {CID} --auth-type=customApiKey --field Authorization=env.DEMO_OPENAI_KEY", False),
    (REAUTH, REAUTH_TASK, f"uip is connections edit {CID} --auth-type=personalAccessToken --field Authorization=env.DEMO_OPENAI_KEY", True),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --auth-type personalAccessToken --field x-api-key=env.DEMO_ANTHROPIC_KEY", False),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --auth-type=personalAccessToken --field x-api-key=env.DEMO_ANTHROPIC_KEY", False),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --auth-type=customApiKey --field x-api-key=env.DEMO_ANTHROPIC_KEY", True),
    (SIGN_IN, UNLISTED_TASK, f"uip is connections create {ANTHROPIC} --field x-api-key=env.DEMO_ANTHROPIC_KEY", True),
])
def test_sign_in_needs_the_auth_type_the_connector_takes(run, description, task_file, call, passes):
    assert run(description, call, task_file=task_file) is passes
