#!/usr/bin/env python3
"""Activation smoke gate for a single skill.

Runs the activation eval restricted to one skill's positives and fails if
recall.yes drops more than DROP_PP (10pp) below the skill's baseline.
Re-baseline by editing BASELINES_PCT after a fresh full activation run.

Usage: activation_gate.py --skill uipath-platform
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# The gate's agent model. Passed explicitly rather than pinned in
# experiments/activation.yaml so one variable moves every eval entry point in this
# repo, and so the model the baselines below were measured against is visible at the
# call site. No default: the baselines are model-specific, so silently gating a
# different model than the one they were measured on would report a meaningless
# verdict. NOT $BEDROCK_MODEL: that is the evaluation-side model (llm_judge + the
# simulated user), which must not move with the agent under test.
AGENT_MODEL = os.environ.get("AGENT_MODEL", "").strip()

# Rounded recall.yes baseline (in %) per skill, measured 2026-09-23 over each
# skill's FULL positive set on claude-opus-5-5 via Bedrock at max_turns: 1 —
# the same model and full-set measurement the gate itself runs. The gate task
# pins run_limits.max_turns: 1 (task layer overrides the experiment's 3 via
# per-key field-merge) so baseline and gate stay directly comparable; at 3
# turns engagement is a monotone union over the trajectory, recall could only
# rise, and every baseline would become an easier floor. Nearest 5%. The gate
# fails a skill whose recall.yes drops more than DROP_PP below its baseline.
# Re-baseline (at max_turns: 1) after a fresh full activation run.
BASELINES_PCT: dict[str, int] = {
    "uipath-troubleshoot": 100,
    "uipath-feedback": 100,
    "uipath-governance": 100,
    "uipath-ixp": 100,
    "uipath-mcp-servers": 100,
    # Measured on #4624's gate runs, 2026-11-23/24: 34/34 on each of three.
    "uipath-a2a-agents": 100,
    "uipath-tasks": 100,
    "uipath-human-in-the-loop": 100,
    "uipath-rpa": 90,
    "uipath-test": 100,
    # uipath-platform re-measured 2026-09-22. The prior 100 figure was last
    # confirmed green on 2026-08-18 (#2550, actions/runs/31782135580); the
    # activation dataset is unchanged since (136 rows both dates), but the
    # gate stack moved underneath it — coder-eval 0.9.6 -> 0.12.4, and the
    # agent model arrives from the BEDROCK_MODEL secret as a CLI flag, so it
    # can change with no commit in this repo. Measured recall over the full
    # positive set today: 87.4% on a branch whose description + the in-window
    # head of when_to_use are byte-identical to main, so that figure is main's
    # own current recall (actions/runs/35741815547); 85.9% and 85.2% on two
    # unrelated branches that each add a few tokens to when_to_use
    # (actions/runs/35731472096, actions/runs/35737998987). Main failing its
    # own 90% floor blocked every PR touching platform frontmatter. Run-to-run
    # spread is ~2pp; 85 sits at the nearest 5% below main's measurement and
    # DROP_PP absorbs the spread. Re-baseline again after the next full
    # activation run.
    #
    # Note for anyone re-measuring: description + when_to_use is truncated at
    # 1536 chars in the skill listing, and this skill is at ~2.6k. Tokens
    # appended past that cutoff change nothing; tokens inserted before it
    # displace whatever they push over.
    "uipath-platform": 85,
    "uipath-maestro-flow": 95,
    "uipath-maestro-bpmn": 100,
    "uipath-admin": 100,
    "uipath-review": 90,
    "uipath-planner": 95,
    "uipath-coded-apps": 90,
    "uipath-solution": 100,
    "uipath-agents": 100,
    "uipath-maestro-case": 95,
    "uipath-api-workflow": 100,
    "uipath-functions": 100,
    # uipath-extension: measured 2026-11-22 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two
    # runs that agree at 16/16: actions/runs/45051408714 (placeholder 0) and 45051763197 (this baseline).
    "uipath-extension": 100,
    # uipath-genome: measured under this name on its 11 rows: 8/11 (actions/runs/42999979392) and 7/11
    # (43022865492). The gate lists plugin skills by name only at its context size; on the misses (002, 003,
    # 005, 008: "implement", "execute", "run the migration") the agent reads the genome first instead of
    # invoking the skill. At full context Claude Code routes all 11 rows to it. 60 is the nearest 5% below.
    "uipath-genome": 60,
    # Measured 2026-11-18 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two runs that agree:
    # actions/runs/44360294111 and 44360301335. Nightly 2026-11-18_04-18-55 (sampled, multi-turn) also has all six at 100%.
    "uipath-activity-migrator": 100,  # 40/40
    "uipath-bundles": 95,  # 36/37 (97.3%), nearest 5% below
    "uipath-connector-builder": 100,  # 52/52
    "uipath-insights": 100,  # 61/61
    "uipath-process-mining": 100,  # 19/19
    "uipath-rules": 100,  # 30/30
    # uipath-ontology: measured 52/52 (actions/runs/44284706628, 44293074603) on an earlier row set that held 25
    # SDD/PDD/design-document prompts. Those rows are gone: the planner claims every PDD and SDD, and this skill
    # builds an ontology from one only when it is invoked for it, so no activation row may carry one (the skill's
    # contract test forbids it). The set is now 26 rows, 15 for Data-model mode and 11 for Resource mode, and has
    # not been re-measured under the two-mode description.
    "uipath-ontology": 100,
    # Measured 2026-11-19 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two runs:
    # actions/runs/44524900995 and 44524919210. Each run missed a different row (020, then 031).
    "uipath-vertical-solutions": 95,  # 31/32 (96.9%) both runs, nearest 5% below
    # Measured 2026-11-24 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two runs:
    # actions/runs/45421298006 and 45421319192.
    "uipath-automationhub": 100,  # 34/34
    # Measured 2026-11-19 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two runs:
    # actions/runs/44524900995 and 44524919210.
    "uipath-aops": 100,  # 39/39
    # Measured as uipath-idp 2026-11-26 and 2026-12-02 on claude-opus-5-5 with this gate (max_turns: 1, full positive
    # set), two runs: actions/runs/45847215739 and 46836992096.
    "uipath-documents": 100,  # 25/25
    # Measured 2026-12-10 on claude-opus-5-5 with this gate (max_turns: 1, full positive set), two runs:
    # actions/runs/48519241030 and 48521141061.
    "uipath-mobile": 100,  # 40/40
}

DROP_PP = 10


def _build_task_yaml(skill: str, dataset: Path) -> str:
    # Threshold gating lives in Python (see main) — keeping it out of the
    # YAML avoids two enforcement points with potentially different
    # comparison semantics at the boundary.
    #
    # stop_early: {{on_pass: stop}} is the coder-eval 0.9.5 arming — 0.9.5
    # removed the stop_when field (breaking change); per-criterion stop_early
    # blocks replace it, the same migration #2504 applied to activation.yaml.
    # Gate rows are all positives, so pass-stop arms: the run
    # ends the moment {skill} engages, with the verdict a full run would
    # have produced (any-engagement latch is monotonic), and a recall miss
    # never fires a live event so it still runs to the cap. With a single
    # positive criterion and no distractors, early stop cannot change
    # recall.yes — only cost.
    return f"""\
task_id: skill-activation-gate-{skill}
description: Single-skill activation gate (positives only) for {skill}
tags: [activation, gate]

sandbox:
  driver: tempdir
  python: {{}}

dataset:
  paths:
    - {dataset}

# Baselines were measured at max_turns: 1 — pin it here (task layer wins the
# per-key merge over the experiment's 3) so the gate measures the same thing.
# Early stop arms per-criterion via the stop_early block below (0.9.5 shape).
run_limits:
  max_turns: 1

initial_prompt: "${{row.prompt}}"

success_criteria:
  - type: skill_triggered
    description: "{skill} activation"
    skill_name: {skill}
    expected_skill: "${{row.expected_skill}}"
    stop_early:
      on_pass: stop
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", required=True)
    skill = parser.parse_args().skill

    if not AGENT_MODEL:
        print("ERROR: AGENT_MODEL is unset — set the CLAUDE_CODE_MODEL repo variable", file=sys.stderr)
        return 2

    if skill not in BASELINES_PCT:
        print(f"SKIP: no baseline for {skill!r}", file=sys.stderr)
        return 0

    baseline = BASELINES_PCT[skill]
    threshold_pct = baseline - DROP_PP
    threshold = threshold_pct / 100.0

    repo_root = Path(__file__).resolve().parents[2]
    dataset = (repo_root / "tests" / "tasks" / "activation" / f"{skill}.jsonl").resolve()
    if not dataset.is_file():
        print(f"ERROR: dataset {dataset} missing", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix=f"activation-gate-{skill}-") as tmp:
        tmp_path = Path(tmp)
        task_yaml = tmp_path / "gate.yaml"
        task_yaml.write_text(_build_task_yaml(skill, dataset), encoding="utf-8")
        run_dir = tmp_path / "run"

        result = subprocess.run(
            [
                "coder-eval", "run", str(task_yaml),
                "-e", "tests/experiments/activation.yaml",
                "--model", AGENT_MODEL,
                "-j", "4",
                "--run-dir", str(run_dir),
            ],
            cwd=repo_root, check=False,
        )
        # coder-eval exits non-zero whenever any individual task fails its
        # criteria. That's exactly the case DROP_PP is designed to absorb —
        # the threshold check below is the single source of truth. Only
        # treat the run as broken if suite.json never materialised.
        if result.returncode != 0:
            print(
                f"::notice::coder-eval exited with code {result.returncode} "
                f"(per-task failures expected; deferring to threshold check)",
                file=sys.stderr,
            )

        # ACTIVATION_GATE_KEEP_DIR keeps the run dir after the temp dir goes. The workflow
        # scrubs it (.github/scripts/scrub-run-artifacts.py) before publishing; the scrub
        # needs the whole run dir, run.json included. Sandboxes and installs are left out.
        keep = os.environ.get("ACTIVATION_GATE_KEEP_DIR")
        if keep and run_dir.is_dir():
            shutil.copytree(
                run_dir, Path(keep) / skill, dirs_exist_ok=True, symlinks=True,
                ignore=shutil.ignore_patterns("artifacts", "node_modules", ".venv"),
            )

        suite_json = run_dir / "default" / f"skill-activation-gate-{skill}" / "suite.json"
        if not suite_json.is_file():
            print(f"ERROR: {suite_json} missing", file=sys.stderr)
            return 2

        data = json.loads(suite_json.read_text(encoding="utf-8"))
        metrics = next(
            (agg["metrics"]
             for agg in data.get("criterion_aggregates", [])
             if agg.get("criterion_type") == "skill_triggered"),
            None,
        )
        recall = metrics.get("recall.yes") if metrics else None
        if recall is None:
            print("ERROR: recall.yes missing in suite.json", file=sys.stderr)
            return 2

        # A timed-out/errored row has no criterion result and is EXCLUDED from
        # recall's denominator, not counted as a miss — recall alone can look
        # fine on a partial run. Require every row to have been scored.
        completion = metrics.get("completion_rate")
        if completion is not None and completion < 1.0:
            print(
                f"::error::activation-gate {skill}: completion_rate "
                f"{completion * 100:.1f}% < 100% — rows dropped from the "
                f"denominator (timeout/error); recall.yes is not trustworthy"
            )
            return 1

        recall_pct = recall * 100
        if recall < threshold:
            print(
                f"::error::activation-gate {skill}: recall.yes "
                f"{recall_pct:.1f}% < {threshold_pct}% "
                f"(baseline {baseline} - {DROP_PP}pp)"
            )
            return 1
        print(
            f"::notice::activation-gate {skill}: PASS "
            f"({recall_pct:.1f}% >= {threshold_pct}%)"
        )
        return 0


if __name__ == "__main__":
    sys.exit(main())
