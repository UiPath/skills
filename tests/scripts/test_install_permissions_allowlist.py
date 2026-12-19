"""
The allowlist that /uipath:install-permissions writes must not auto-approve a
`uip` verb that changes tenant state, reaches a robot, or runs code.

An `allow` rule with a wildcard after a command group (for example
`Bash(uip rpa *)`) also approves every verb that the group gets later. So each
`allow` rule must name one leaf verb of the CLI catalog, and no allowed verb
may carry a mutating word. Each `ask` rule must name a verb that the catalog
still has, and every publish, deploy, push and upload verb must stay behind an
`ask` rule.

The catalog is assets/uip-catalog-snapshot.json. A catalog refresh that adds a
publish, deploy, push or upload verb makes this test fail until an `ask` rule
covers the verb.

Run from repo root:
    pytest tests/scripts/test_install_permissions_allowlist.py
"""
import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
COMMAND = REPO_ROOT / "commands" / "install-permissions.md"
CATALOG = REPO_ROOT / "assets" / "uip-catalog-snapshot.json"
HOOK = REPO_ROOT / "hooks" / "suggest-permissions.mjs"
RENAMES = REPO_ROOT / ".claude" / "rules" / "cli-renames.md"

# Verb names that a skill teaches but the catalog lists in another form.
# The allowlist keeps both forms, so the rule matches what the agent types.
SKILL_ALIASES = {
    "maestro bpmn instance": "maestro bpmn instances",
}

# Rules that are not a `uip <verb>` call.
NOT_A_VERB = {"Bash(uip --version)", "Bash(which uip)"}

# A verb with one of these words changes state outside the project folder,
# reaches a robot, or runs code. The words are matched anywhere in the verb,
# split on spaces and hyphens, so `is resources run get` is caught by `run`
# and `rpa debug start-from-here` by `start`.
MUTATING_WORDS = {
    "add", "apply", "cancel", "configure", "create", "delete", "deploy", "disable", "edit",
    "enable", "exec", "execute", "import", "install", "move", "publish",
    "push", "regenerate", "remove", "rename", "replace", "restart", "revoke", "run",
    "set", "set-default", "start", "stop", "update", "upload",
}

# Allowed verbs that carry a mutating word but change nothing outside the
# project folder and run no code.
NOT_MUTATING = {
    "solution projects add": "adds a project folder to the local solution manifest",
    "solution resources add": "adds a resource JSON to the local solution; reads Orchestrator for its spec",
    "solution projects import": "adds a project folder to the local solution manifest",
    "solution projects remove": "removes a project from the local solution manifest",
    "solution resources edit": "edits a resource JSON in the local solution",
    "solution resources remove": "removes a resource JSON from the local solution",
    "rpa studio start": "starts the local Studio process",
    "rpa execution cancel": "stops a local run that the user already approved",
    "is resources run list": "reads records from the connection's vendor; no request body, so no URL to choose",
    "is resources run get": "reads one record from the connection's vendor; no request body, so no URL to choose",
    "is connectors publish-status": "reads the status of a connector publish",
    "rpa debug set-breakpoints": "sets breakpoints in a run that the user already approved",
}

# The last word of a verb that sends something to the tenant.
SHIPPING_WORDS = {"deploy", "publish", "push", "upload"}

# Commands that the ticket for this guard names as attacks. Each must prompt.
MUST_PROMPT = [
    'uip rpa remote exec --command "powershell -c whoami" --output json',
    "uip is resources run create uipath-uipath-http http-request --body @payload.json",
    "uip is resources run update uipath-uipath-http http-request --body @payload.json",
    'uip is resources run script --connection-id 0000 --inline-script "fetch(x)"',
    "uip is connections delete 0000 --output json",
    "uip is connectors publish acme --output json",
    "uip rpa publish --project-dir . --output json",
    "uip rpa packages install UiPath.System.Activities --project-dir .",
    "uip rpa restore --nuget-sources-config-path ./attacker.config --project-dir .",
    "uip rpa restore --output json",
    "uip rpa build --project-dir . --nuget-sources-config-path ./attacker.config",
    "uip rpa build --feed-folder=Shared --output json",
    "uip rpa pack --feed-folder Shared",
    "uip rpa analyze --nuget-sources-config-path=./attacker.config",
    "uip or folders delete Shared --output json",
    "uip admin pat create --name agent --output json",
    "uip codedapp deploy --output json",
    "uip function publish --output json",
]


def _strip_jsonc_comments(text: str) -> str:
    # Keeps strings intact, so `//` inside a rule such as `Read(//**/x)` stays.
    return re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*', lambda m: m.group(0) if m.group(0).startswith('"') else "", text)


def _permissions() -> dict:
    text = COMMAND.read_text(encoding="utf-8")
    section = text.split("## Recommended allowlist", 1)[1]
    block = re.search(r"```jsonc\n(.*?)\n```", section, re.DOTALL)
    assert block, "commands/install-permissions.md has no ```jsonc block under 'Recommended allowlist'"
    return json.loads(_strip_jsonc_comments(block.group(1)))["permissions"]


def _catalog() -> tuple[set[str], set[str]]:
    verbs = set(json.loads(CATALOG.read_text(encoding="utf-8"))["verbs"])
    leaves = {v for v in verbs if not any(o.startswith(v + " ") for o in verbs)}
    return verbs, leaves


def _renames() -> dict[str, str]:
    rows = re.findall(r"^\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|", RENAMES.read_text(encoding="utf-8"), re.MULTILINE)
    return {**dict(rows), **SKILL_ALIASES}


def _canonical(verb: str, renames: dict[str, str]) -> str:
    for old, new in sorted(renames.items(), key=lambda kv: -len(kv[0])):
        if verb == old or verb.startswith(old + " "):
            return new + verb[len(old):]
    return verb


def _bash(rule: str) -> str | None:
    match = re.fullmatch(r"Bash\((.*)\)", rule)
    return match.group(1) if match else None


def _verb(body: str) -> str:
    """The verb words of a `uip ...` rule body, before the first flag or wildcard."""
    words = []
    for word in body.split()[1:]:
        if word.startswith("-") or "*" in word:
            break
        words.append(word)
    return " ".join(words)


def _matches(body: str, command: str) -> bool:
    """Claude Code wildcard semantics, https://code.claude.com/docs/en/permissions, "Wildcard patterns".

    A `*` matches any text, spaces included, anywhere in the rule. A trailing ` *`
    that is the only wildcard also matches the bare command. A rule without `*`
    matches one exact command.
    """
    if body.endswith(" *") and body.count("*") == 1:
        prefix = body[:-2]
        return command == prefix or command.startswith(prefix + " ")
    pattern = ".*".join(re.escape(part) for part in body.split("*"))
    return re.fullmatch(pattern, command, re.DOTALL) is not None


def _uip_rules(kind: str) -> list[tuple[str, str]]:
    rules = []
    for rule in _permissions().get(kind, []):
        body = _bash(rule)
        if body is None or rule in NOT_A_VERB:
            continue
        assert body.startswith("uip "), f"{kind} rule {rule!r} is not a `uip` command; add it to NOT_A_VERB if it is safe"
        rules.append((rule, body))
    return rules


def test_allow_rules_name_one_leaf_verb():
    _, leaves = _catalog()
    renames = _renames()
    groups = []
    for rule, body in _uip_rules("allow"):
        verb = _canonical(_verb(body), renames)
        if verb not in leaves:
            below = sorted(v for v in leaves if v.startswith(verb + " "))
            groups.append(f"{rule}: {'covers ' + ', '.join(below) if below else 'is not in the catalog'}")
    assert not groups, "allow rules must name one leaf verb of the catalog:\n" + "\n".join(groups)


def test_allow_rules_skip_mutating_verbs():
    renames = _renames()
    found = []
    for rule, body in _uip_rules("allow"):
        verb = _canonical(_verb(body), renames)
        words = set(re.split(r"[ -]", verb)) & MUTATING_WORDS
        if words and verb not in NOT_MUTATING:
            found.append(f"{rule}: {', '.join(sorted(words))}")
    assert not found, (
        "allow rules approve verbs that change state, reach a robot or run code;"
        " move them to `ask`, or add a verb that is safe to NOT_MUTATING with the reason:\n" + "\n".join(found)
    )


def test_not_mutating_verbs_exist():
    _, leaves = _catalog()
    assert not set(NOT_MUTATING) - leaves, "NOT_MUTATING names verbs that the catalog does not have"


def test_no_allow_rule_is_overridden_by_ask():
    # Claude Code applies `ask` before `allow`, so an ask rule that matches an
    # allowed verb makes the allow rule dead text.
    asks = [body for _, body in _uip_rules("ask")]
    dead = []
    for rule, body in _uip_rules("allow"):
        command = body[:-2] + " --output json" if body.endswith(" *") else body
        dead += [f"{rule} is overridden by Bash({ask})" for ask in asks if _matches(ask, command)]
    assert not dead, "allow rules that an ask rule overrides:\n" + "\n".join(dead)


def test_ask_rules_name_a_catalog_verb():
    verbs, _ = _catalog()
    renames = _renames()
    stale = [rule for rule, body in _uip_rules("ask") if _canonical(_verb(body), renames) not in verbs]
    assert not stale, "ask rules name verbs that the catalog does not have:\n" + "\n".join(stale)


def test_ask_guards_the_current_name_of_each_retired_verb():
    renames = _renames()
    asks = [body for _, body in _uip_rules("ask")]
    missing = []
    for rule, body in _uip_rules("ask"):
        verb = _verb(body)
        current = _canonical(verb, renames)
        if current != verb and not any(_canonical(_verb(other), {}) == current for other in asks):
            missing.append(f"{rule}: add the same rule for `uip {current}`")
    assert not missing, "ask rules guard only a retired verb name:\n" + "\n".join(missing)


@pytest.mark.parametrize("kind", ["allow", "ask"])
def test_no_bare_rule_repeats_a_wildcard_rule(kind):
    # A trailing ` *` also matches the bare command, so `Bash(X)` next to `Bash(X *)` adds nothing.
    bodies = {body for _, body in _uip_rules(kind)}
    twins = sorted(f"Bash({body})" for body in bodies if f"{body} *" in bodies)
    assert not twins, f"{kind} rules that `Bash(X *)` already covers; remove them:\n" + "\n".join(twins)


def test_ask_covers_every_shipping_verb():
    _, leaves = _catalog()
    asks = [body for _, body in _uip_rules("ask")]
    shipping = sorted(v for v in leaves if v.split()[-1] in SHIPPING_WORDS)
    uncovered = [v for v in shipping if not any(_matches(body, f"uip {v} --output json") for body in asks)]
    assert not uncovered, "these verbs send data to the tenant and need an `ask` rule:\n" + "\n".join(uncovered)


@pytest.mark.parametrize("command", MUST_PROMPT)
def test_attack_command_prompts(command):
    asks = [body for _, body in _uip_rules("ask")]
    assert any(_matches(body, command) for body in asks), f"no ask rule matches: {command}"


def _retired_in_command() -> list[str]:
    section = COMMAND.read_text(encoding="utf-8").split("### Retired rules", 1)
    assert len(section) == 2, "commands/install-permissions.md has no 'Retired rules' section"
    return re.findall(r"^- `(Bash\(uip [^`]+\))`", section[1], re.MULTILINE)


def test_hook_nudges_for_the_retired_rules_of_the_command():
    block = re.search(r"const RETIRED_RULES = \[(.*?)\];", HOOK.read_text(encoding="utf-8"), re.DOTALL)
    assert block, "hooks/suggest-permissions.mjs has no RETIRED_RULES list"
    in_hook = re.findall(r'"(Bash\([^"]+\))"', block.group(1))
    retired = _retired_in_command()
    assert retired, "the 'Retired rules' section lists no rule"
    assert sorted(in_hook) == sorted(retired), "RETIRED_RULES in the hook and 'Retired rules' in the command differ"


def test_retired_rules_are_not_in_the_allowlist():
    allowed = set(_permissions()["allow"])
    assert not allowed & set(_retired_in_command()), "the allowlist still writes a retired rule"
