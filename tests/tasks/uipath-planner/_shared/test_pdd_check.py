"""pdd-check.mjs: a PDD written from a genome keeps every template section and its genome fingerprint, and its
body names no genome id and no build identifier.

    python3 -m pytest tests/tasks/uipath-planner/_shared/test_pdd_check.py
"""

import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPTS = REPO / "skills" / "uipath-planner" / "scripts"
SCRIPT = SCRIPTS / "pdd-check.mjs"
TEMPLATE = REPO / "skills" / "uipath-planner" / "assets" / "templates" / "pdd-template.md"

GENOME = "<!-- UIPATH-AUTOMATION-GENOME: component -->\n# Refunds\n\n## Overview\n\nRefunds under 100 are paid.\n"

PDD = """# Process Definition Document — Refunds

<!-- planner-pdd:v1 -->
## 1. Document Control

| Field | Value |
|---|---|
| **Genome** | refunds-genome.md · genome-sha256 {fingerprint} |

## 2. Introduction

## 3. Process Overview

## 4. Process Map

```mermaid
flowchart TD
    S1[1. Pay the refund] --> {node}
```

## 5. Process Steps

### Step 1 — Pay the refund

{step}

## 6. Business Rules

## 7. Exceptions

## 8. Messages and Reports

## 9. Changes From Today's Process

## 10. Known Limitations

## 11. Open Points

| Id | Question | Until it is answered | Answered by |
|---|---|---|---|
| D3 | Who approves a refund over 100? | It waits | The process owner |

## 12. Sign-off

## Appendix A — Message Texts

## Appendix B — Names People See

| Thing | Name as people see it |
|---|---|
| Refunds workbook | `Refund_Log.xlsx` |

## Appendix C — Traceability

| PDD rule | Genome source |
|---|---|
| R1 | refunds-genome.md § Business Rules, Step 1: Pay the refund, item 1 |
"""

CLEAN_STEP = "The automation pays a refund under 100 (R1) and sends the `Approved` reply to the requester."
CLEAN_NODE = "End([Refund paid])"


def fingerprint(genome: Path) -> str:
    done = subprocess.run(["node", str(SCRIPTS / "sdd-fingerprint.mjs"), "--genome", str(genome)], capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def run(tmp_path):
    genome = tmp_path / "refunds-genome.md"
    genome.write_text(GENOME, encoding="utf-8")

    def check(step=CLEAN_STEP, node=CLEAN_NODE, fp=None, text=None):
        path = tmp_path / "refunds-pdd.md"
        path.write_text(text if text is not None else PDD.format(fingerprint=fp or fingerprint(genome), step=step, node=node), encoding="utf-8")
        done = subprocess.run(["node", str(SCRIPT), str(path)], capture_output=True, text=True, encoding="utf-8", check=False)
        return done.returncode, done.stdout

    return check


def test_a_clean_pdd_passes(run):
    """Its genome ids sit in Open Points and Appendix C, and a file name in Appendix B."""
    rc, out = run()
    assert rc == 0, out
    assert out.startswith("OK:")


@pytest.mark.parametrize("token", ["D12", "CQ4"])
def test_a_genome_id_in_the_body_fails(run, token):
    rc, out = run(step=f"The automation pays the refund ({token}).")
    assert rc == 1
    assert "genome id" in out and token in out


@pytest.mark.parametrize("token", ["`RefundStatus`", "`approvalOutcome`", "`refund_amount`", "`Main.xaml`", "refund_amount", "Inbox/Refund_Requests", "ON_HOLD"])
def test_a_build_identifier_in_the_body_fails(run, token):
    rc, out = run(step=f"The automation sets {token} when it pays.")
    assert rc == 1
    assert "build identifier" in out


@pytest.mark.parametrize("token", ["`Approved`", "`EUR`", "`100`", "`D12`", "`ON_HOLD`", "`CC_1001`", "`Refund paid - {request}`", "the eRefund portal", "https://example.com/a_b"])
def test_a_value_people_see_passes(run, token):
    """A quoted value a rule tests stays in the rule, a code that looks like a genome id or a code in capitals included."""
    rc, out = run(step=f"The reply holds {token}.")
    assert rc == 0, out


@pytest.mark.parametrize("token", ["three robots", "the purchasing robot account", "The Robot"])
def test_a_robot_in_the_body_fails(run, token):
    rc, out = run(step=f"The automation signs in with {token}.")
    assert rc == 1
    assert "robot(s) named in the body" in out


def test_a_process_map_node_id_passes(run):
    rc, out = run(node="D1{More refunds?}")
    assert rc == 0, out


def test_a_genome_id_in_a_process_map_label_fails(run):
    rc, out = run(node="S2[2. Check D12]")
    assert rc == 1
    assert "genome id" in out and "D12" in out


def test_a_stale_fingerprint_fails(run):
    rc, out = run(fp="0" * 64)
    assert rc == 1
    assert "does not match" in out


def test_a_missing_section_and_marker_fail(run):
    rc, out = run(text="# PDD\n\n## 1. Document Control\n")
    assert rc == 1
    assert "planner-pdd:v1" in out
    assert "missing section(s)" in out and "Appendix C — Traceability" in out


def test_the_template_has_every_section_the_check_requires(tmp_path):
    """The template and the check name the same sections: the template fails only on its placeholders."""
    path = tmp_path / "template-pdd.md"
    path.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    done = subprocess.run(["node", str(SCRIPT), str(path)], capture_output=True, text=True, encoding="utf-8", check=False)
    assert "missing section" not in done.stdout, done.stdout
    assert "planner-pdd:v1" not in done.stdout, done.stdout
