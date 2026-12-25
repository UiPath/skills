"""The --yes grant check of dashboard_gov_live_deploy_e2e accepts a real --yes run only.

The pattern is loaded from the task YAML (never a copy) and searched the way
coder-eval does: with re.DOTALL, on the raw command and on its shlex-joined form.
"""

import re
import shlex
from pathlib import Path

import yaml

TASK = Path(__file__).resolve().parents[1] / "deploy" / "dashboard_gov_live_deploy_e2e.yaml"
DESCRIPTION = "Agent applied the grant with setup-admin-folder.mjs --yes"
SCRIPT = "/work/plugins/0/skills/uipath-coded-apps/assets/scripts/dashboards/setup-admin-folder.mjs"


def _pattern() -> str:
    data = yaml.safe_load(TASK.read_text(encoding="utf-8"))
    (criterion,) = [c for c in data["success_criteria"] if c.get("description") == DESCRIPTION]
    return criterion["command_pattern"]


def _hit(command: str) -> bool:
    pattern = re.compile(_pattern(), re.DOTALL)
    return any(pattern.search(h) for h in (command, " ".join(shlex.split(command))))


ACCEPTED = [
    f'node "{SCRIPT}" "codedapp-govtest-1" "." --yes',
    f"/bin/bash -lc 'node {SCRIPT} \"codedapp-govtest-1\" \"$PWD\" --yes && npm run build'",
    f'cd x; S={SCRIPT}; node $S "codedapp-govtest-1" "$PWD" --yes; echo EXIT=$?',
    f'S="{SCRIPT}"; node "$S" "codedapp-govtest-1" . --yes',
    f'SETUP={SCRIPT}; node "${{SETUP}}" "codedapp-govtest-1" . --yes',
    f'cd x\nS={SCRIPT}\nnode $S --yes "codedapp-govtest-1" .',
    f'S=({SCRIPT} "codedapp-govtest-1" .); node "${{S[@]}}" --yes',
    f"S={SCRIPT}; TS=1; timeout 60 node $S codedapp-govtest-1 . --yes 2>&1 | tail",
    f"cd x\nS={SCRIPT}; node $S codedapp-govtest-1 . --yes",
    f"S={SCRIPT}; env X=1 node $S codedapp-govtest-1 . --yes",
    f"S={SCRIPT}; R=$(node $S codedapp-govtest-1 . --yes)",
]

REJECTED = [
    f'S={SCRIPT}; node $S "codedapp-govtest-1" "$PWD"; npx --yes prettier dist',
    f"S={SCRIPT}; node $SX codedapp-govtest-1 . --yes",
    f"S={SCRIPT}; T=/x/lifecycle.mjs; node $T deploy . --yes",
    f"S={SCRIPT}; node $S codedapp-govtest-1 .; S=/x/lifecycle.mjs; node $S deploy . --yes",
    f"S=/x/lifecycle.mjs; cat {SCRIPT}; node $S deploy . --yes",
    f"echo S={SCRIPT}; node $S deploy . --yes",
    f"cat {SCRIPT} | grep -n -- --yes",
]

# Known gaps: accepted although nothing ran --yes (the state.json run_command fails them).
GAPS = [
    f'S={SCRIPT}; echo "node $S codedapp-govtest-1 . --yes"',
    f"cat > run.sh <<'EOF'\nS={SCRIPT}\nnode $S codedapp-govtest-1 . --yes\nEOF",
    f"S={SCRIPT}\nnode $S codedapp-govtest-1 .\nnpx --yes prettier dist",
]


def test_grant_yes_accepted():
    assert [c for c in ACCEPTED if not _hit(c)] == []


def test_grant_yes_rejected():
    assert [c for c in REJECTED if _hit(c)] == []


def test_grant_yes_known_gaps():
    assert [c for c in GAPS if not _hit(c)] == []
