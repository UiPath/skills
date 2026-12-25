"""The no-create guard of decided_chain_projects ignores a create command that only asks for --help / -h.

The pattern is read from the task yaml. hits() uses coder_eval's own haystacks when coder_eval is installed;
otherwise it approximates them: the raw command plus its shlex-joined form, any hit counts (no bash -c unwrap,
no argv-list JSON form). Run: pytest tests/tasks/uipath-genome/_shared/ -v
"""

import re
import shlex
from pathlib import Path

import pytest
import yaml

try:
    from coder_eval.criteria.command_executed import _match_haystacks
except ImportError:
    _match_haystacks = None

TASK = Path(__file__).resolve().parent.parent / "decided_chain_projects" / "decided_chain_projects.yaml"
CRITERIA = yaml.safe_load(TASK.read_text(encoding="utf-8"))["success_criteria"]
PATTERN = re.compile(
    next(c["command_pattern"] for c in CRITERIA if c["description"].startswith("Nothing is created")), re.DOTALL
)


def hits(command: str) -> bool:
    if _match_haystacks is not None:
        haystacks = _match_haystacks(command, is_shell=True)
    else:
        haystacks = [command]
        try:
            haystacks.append(" ".join(shlex.split(command)))
        except ValueError:
            pass
    return any(PATTERN.search(h) for h in haystacks)


@pytest.mark.parametrize("command", [
    "uip or queues create --help 2>&1 | sed -n '1,60p' | grep -iE \"retry|unique\"",
    "uip or queues --help 2>&1 | head -30; uip or queues create --help 2>&1 | head -60",
    "uip or queues create -h",
    'uip or queues create "Invoice_Dispatch" --help',
    "uip or queues create 'Invoice Dispatch' --help",
    "$UIP or assets create --help --output json",
    "env X=1 uip or queues create --help",
    "USAGE=$(uip or queues create --help)",
])
def test_help_call_not_counted(command):
    assert not hits(command)


@pytest.mark.parametrize("command", [
    'uip or queues create "Invoice_Dispatch" --folder-path "Shared"',
    'uip or queues create --help; uip or queues create "Invoice_Dispatch"',
    'uip or queues create "Invoice_Dispatch"; uip or assets --help',
    "uip or queues create Q && uip or assets list --help",
    "uip or queues create Q | uip or assets list -h",
    'uip or queues create "Invoice_Dispatch"   # defaults from --help',
    'uip or queues create "Invoice_Dispatch" --description "see uip or queues create --help"',
    'uip or queues create "Invoice_Dispatch" -- --help',
    'uip or assets create "HelpDesk" --value "ap-help@example.com"',
    "uip or assets create Q --value x --help-desk",
    "uip or assets create Q --value ap--help-desk",
    "timeout 60 uip df records insert --entity Invoice",
    "env X=1 uip or queues create Q",
    "ID=$(uip or queues create Q --output json)",
    "cat > make.sh <<'EOF'\nuip or queues create \"Invoice_Dispatch\"\nEOF\nbash make.sh",
])
def test_real_create_counted(command):
    assert hits(command)
