"""The gov-generic-no-regression criterion fails an AgentTraces governance call in code and passes
an agent's own getGovernance* helper or a comment that names the gated methods."""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_dashboard.py")
TASK = os.path.join(HERE, "..", "governance", "dashboard_gov_generic_no_regression.yaml")
# The criterion's checker flags, read from the shipped task yaml.
FLAGS = shlex.split(re.search(r"check_dashboard\.py\s+(.*?)\n\s+timeout:", Path(TASK).read_text(), re.S).group(1))

INSIGHTS = "export const fetchData = () => governance.getPolicyTraces(s).then(() => governance.getOperationSummary(s))\n"


def run(extra: str) -> int:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        files = {
            "package.json": "{}",
            "uipath.json": json.dumps({k: "" for k in ("scope", "orgName", "tenantName", "baseUrl", "clientId")}),
            "vite.config.ts": "uipathCodedApps()",
            "intent.json": json.dumps({"schemaVersion": 2, "metrics": [{"name": "denials"}, {"name": "verdicts"}]}),
            "src/dashboard/widgets/Denials.tsx": "",
            "metrics/denials.ts": INSIGHTS + extra,
            "metrics/verdicts.ts": INSIGHTS,
        }
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        return subprocess.run([sys.executable, CHECKER, *FLAGS], cwd=root, capture_output=True).returncode


def test_own_helper_passes():
    assert run("export function getGovernanceWindow(): [Date, Date] { return [s, s] }\n") == 0


def test_block_comment_passes():
    assert run("/* routing: getGovernanceDecisions is the gated\n   AgentTraces family */\n") == 0


def test_decisions_call_fails():
    assert run("const r = await traces.getGovernanceDecisions(s)\n") == 1


def test_summary_call_fails():
    assert run("const r = await traces.getGovernanceSummary(s)\n") == 1


def test_bracket_access_fails():
    assert run("const r = await traces['getGovernanceSummary'](s)\n") == 1
