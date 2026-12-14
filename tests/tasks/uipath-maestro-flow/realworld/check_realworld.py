#!/usr/bin/env python3
"""Graders for the real-world-prompt Flow tasks (tasks/uipath-maestro-flow/realworld).

Usage (cwd = sandbox root):
    python3 $REFERENCE_DIR/realworld/check_realworld.py <scenario> <check>

Each (scenario, check) pair is one requirement the user's own words state. The
checks read the compiled ``.flow`` and are deliberately implementation-agnostic:
they accept any node arrangement that delivers the requirement, because the
prompt never names a node type, a file path, or a skill.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared.flow_check import (  # noqa: E402
    _declared_input_global_keys,
    _global_leaves,
    collect_outputs,
    find_flow_file,
    find_project_dir,
    read_flow_input_vars,
    run_debug,
)


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def load_flow(path: str | None = None) -> dict[str, Any]:
    flow_path = Path(path or find_flow_file())
    try:
        return json.loads(flow_path.read_text())
    except json.JSONDecodeError as exc:
        fail(f"{flow_path} is not valid JSON: {exc}")
    raise AssertionError  # unreachable


def all_nodes(flow: dict[str, Any]) -> list[dict[str, Any]]:
    """Top-level nodes plus any nested in subflows."""
    found: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if isinstance(value.get("nodes"), list):
                for node in value["nodes"]:
                    if isinstance(node, dict) and "type" in node:
                        found.append(node)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(flow)
    seen: set[int] = set()
    unique = []
    for node in found:
        if id(node) not in seen:
            seen.add(id(node))
            unique.append(node)
    return unique


def ntype(node: dict[str, Any]) -> str:
    return str(node.get("type") or "").lower()


def blob(value: Any) -> str:
    return json.dumps(value, default=str).lower()


def is_trigger(node: dict[str, Any]) -> bool:
    return "trigger" in ntype(node)


def is_mock(node: dict[str, Any]) -> bool:
    return ntype(node) == "core.logic.mock"


def actions(flow: dict[str, Any]) -> list[dict[str, Any]]:
    return [n for n in all_nodes(flow) if not is_trigger(n) and not is_mock(n)]


def mentions(node: dict[str, Any], *needles: str) -> bool:
    text = blob(node)
    return any(needle in text for needle in needles)


def is_gate(node: dict[str, Any]) -> bool:
    return ntype(node) in ("core.logic.decision", "core.logic.switch")


def is_ai(node: dict[str, Any]) -> bool:
    kind = ntype(node)
    return kind.startswith(("uipath.agent", "uipath.core.agent", "uipath.ixp", "uipath.pattern"))


def is_hitl(node: dict[str, Any]) -> bool:
    return ntype(node).startswith("uipath.human-in-the-loop")


def ok(message: str) -> None:
    print(f"PASS: {message}")


# ── shared ──────────────────────────────────────────────────────────────────


def check_no_mocks(flow: dict[str, Any]) -> None:
    mocks = [n.get("id") for n in all_nodes(flow) if is_mock(n)]
    if mocks:
        fail(f"flow ships placeholder (mock) steps instead of real ones: {mocks}")
    ok("no placeholder steps")


# ── discount: executed, outcome-graded ──────────────────────────────────────

DISCOUNT_CASES = [
    ("gold", 2000, 1600.0),
    ("silver", 500, 450.0),
    ("bronze", 1200, 1080.0),
    ("gold", 400, 340.0),
]
_TIER_HINT = re.compile(r"tier|level|type|customer|status|member|segment|class|category", re.I)
_TOTAL_HINT = re.compile(r"total|amount|price|order|subtotal|value|cost", re.I)


def _numeric_leaves(payload: dict[str, Any]) -> list[float]:
    values: list[float] = []
    for leaf in collect_outputs(payload):
        if isinstance(leaf, bool):
            continue
        if isinstance(leaf, (int, float)):
            values.append(float(leaf))
        elif isinstance(leaf, str):
            cleaned = leaf.strip().lstrip("$").replace(",", "")
            try:
                values.append(float(cleaned))
            except ValueError:
                continue
    return values


def _discount_inputs(project_dir: str) -> tuple[str, str]:
    names = read_flow_input_vars(project_dir)
    if len(names) < 2:
        fail(f"expected an order total and a customer tier as inputs, found inputs {names}")
    totals = [n for n in names if _TOTAL_HINT.search(n) and not re.search(r"tier|level|member|segment", n, re.I)]
    tiers = [n for n in names if _TIER_HINT.search(n) and n not in totals]
    if not totals or not tiers:
        fail(f"cannot tell which input is the order total and which the customer tier: {names}")
    return tiers[0], totals[0]


def check_discount_runs(_flow: dict[str, Any]) -> None:
    tier_var, total_var = _discount_inputs(find_project_dir())
    casing = None
    for tier, total, expected in DISCOUNT_CASES:
        spellings = [casing(tier)] if casing else [tier, tier.capitalize(), tier.upper()]
        got: list[float] = []
        for spelling in spellings:
            payload = run_debug(inputs={tier_var: spelling, total_var: total}, timeout=240)
            got = _numeric_leaves(payload)
            if any(abs(value - expected) < 0.01 for value in got):
                if casing is None:
                    casing = {tier: str.lower, tier.capitalize(): str.capitalize, tier.upper(): str.upper}[spelling]
                break
        else:
            fail(f"{tier} customer, order {total}: expected final price {expected}, flow returned {got}")
        print(f"OK: {tier} / {total} -> {expected}")
    ok("all four orders priced correctly when the flow is run")


# ── jira bug -> slack ───────────────────────────────────────────────────────


def check_jira_trigger(flow: dict[str, Any]) -> None:
    triggers = [n for n in all_nodes(flow) if is_trigger(n)]
    if not any("jira" in ntype(n) for n in triggers):
        fail(f"flow does not start from a Jira event; triggers: {[ntype(n) for n in triggers]}")
    ok("starts when something happens in Jira")


def check_slack_post(flow: dict[str, Any]) -> None:
    posts = [n for n in actions(flow) if "slack" in ntype(n) or mentions(n, "slack.com/api", "hooks.slack.com")]
    if not posts:
        fail("no step posts to Slack")
    ok(f"posts to Slack ({[n.get('id') for n in posts]})")


def check_priority_filter(flow: dict[str, Any]) -> None:
    candidates = [n for n in all_nodes(flow) if is_trigger(n) or is_gate(n) or ntype(n) == "core.action.script"]
    hits = [n.get("id") for n in candidates if mentions(n, "priority") and re.search(r"high|critical|blocker|p1|p0", blob(n))]
    if not hits:
        fail("nothing limits the flow to high-priority issues")
    ok(f"filters on priority ({hits})")


def check_bug_filter(flow: dict[str, Any]) -> None:
    candidates = [n for n in all_nodes(flow) if is_trigger(n) or is_gate(n) or ntype(n) == "core.action.script"]
    hits = [
        n.get("id")
        for n in candidates
        if re.search(r"\bbugs?\b", blob(n)) or re.search(r'"issue_?type":\s*(?:"[^"]+"|\{"defaultvalue":\s*"[^"]+")', blob(n))
    ]
    if not hits:
        fail("nothing limits the flow to bugs; every issue type would be posted")
    ok(f"filters on issue type bug ({hits})")


# ── AP inbox ────────────────────────────────────────────────────────────────

_OUTLOOK = ("outlook", "office365", "graph.microsoft.com")


def check_email_trigger(flow: dict[str, Any]) -> None:
    triggers = [n for n in all_nodes(flow) if is_trigger(n)]
    if not any(any(k in ntype(n) for k in _OUTLOOK) or "email" in ntype(n) for n in triggers):
        fail(f"flow does not start on a new email; triggers: {[ntype(n) for n in triggers]}")
    ok("starts on each new email")


def check_ai_reads_email(flow: dict[str, Any]) -> None:
    readers = [n.get("id") for n in all_nodes(flow) if is_ai(n)]
    if not readers:
        fail("no AI step reads the email to tell an invoice apart and pull out vendor and amount")
    ok(f"an AI step reads the email ({readers})")


def check_human_approval(flow: dict[str, Any]) -> None:
    people = [n.get("id") for n in all_nodes(flow) if is_hitl(n)]
    if not people:
        fail("no human approval step for invoices over 5k")
    ok(f"a person approves ({people})")


def check_threshold(flow: dict[str, Any]) -> None:
    gates = [n for n in all_nodes(flow) if is_gate(n) or ntype(n) == "core.action.script"]
    hits = [n.get("id") for n in gates if re.search(r"(?<![\d.])5[_,]?000(?![\d])|5e3|5k", blob(n))]
    if not hits:
        fail("nothing compares the amount against 5,000")
    ok(f"routes on the 5,000 threshold ({hits})")


def check_vendor_reply(flow: dict[str, Any]) -> None:
    replies = [n.get("id") for n in actions(flow) if any(k in ntype(n) for k in _OUTLOOK) or mentions(n, "graph.microsoft.com")]
    if not replies:
        fail("no step emails the vendor back")
    ok(f"emails the vendor back ({replies})")


# ── github stale digest ─────────────────────────────────────────────────────


def check_schedule(flow: dict[str, Any]) -> None:
    triggers = [n for n in all_nodes(flow) if ntype(n) == "core.trigger.scheduled"]
    if not triggers:
        fail("flow is not on a schedule")
    text = " ".join(blob(n) for n in triggers)
    weekday = re.search(r"mon-fri|2-6|1-5|mon,tue,wed,thu,fri", text)
    eight = re.search(r"\b0 0 8\b|\b0 8\b|t08:00|\b0 0 (15|16)\b|\b0 (15|16)\b", text)
    if not weekday or not eight:
        fail(f"schedule is not weekdays at 8am: {text[:400]}")
    ok("runs on weekdays at 8am")


def check_github_issues(flow: dict[str, Any]) -> None:
    readers = [n.get("id") for n in actions(flow) if "github" in ntype(n) or mentions(n, "api.github.com")]
    if not readers:
        fail("no step reads issues from GitHub")
    ok(f"reads issues from GitHub ({readers})")


def check_stale(flow: dict[str, Any]) -> None:
    text = " ".join(blob(n) for n in actions(flow))
    two_weeks = re.search(r"(?<![\d.])14(?![\d])|two weeks|2 weeks|1209600|12096e5", text)
    updated = re.search(r"updated|last_?activity|modified", text)
    if not two_weeks or not updated:
        fail("nothing keeps only issues untouched for two weeks")
    ok("keeps only issues untouched for two weeks")


def check_digest_email(flow: dict[str, Any]) -> None:
    senders = [n for n in actions(flow) if any(k in ntype(n) for k in _OUTLOOK) or "mail" in ntype(n)]
    if not senders:
        fail("no step sends the email")
    text = " ".join(blob(n) for n in actions(flow))
    missing = [word for word, pattern in (("title", r"title"), ("link", r"html_?url|\burl\b|link"), ("assignee", r"assign")) if not re.search(pattern, text)]
    if missing:
        fail(f"the email is sent but the list leaves out: {missing}")
    ok("emails a list with title, link and assignee")


# ── brownfield credit cap ───────────────────────────────────────────────────

_FIXTURE = Path(__file__).resolve().parents[1] / "brownfield/fixture/BillingDisputeResolution/BillingDisputeResolution/BillingDisputeResolution.flow"
_EDITED = "BillingDisputeResolution/BillingDisputeResolution/BillingDisputeResolution.flow"
_CAP = re.compile(r"math\.min\(.{0,200}?\b500\b|[<>]=?\s*500\b|\b500\s*[<>]=?")


def _by_id(flow: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {n["id"]: n for n in flow.get("nodes", [])}


def check_cap_applied(_flow: dict[str, Any]) -> None:
    original, edited = _by_id(load_flow(str(_FIXTURE))), _by_id(load_flow(_EDITED))
    touched = [n for node_id, n in edited.items() if original.get(node_id) != n]
    hits = [n["id"] for n in touched if "500" in blob(n) and _CAP.search(blob(n)) and "credit" in blob(n)]
    if not hits:
        fail(f"no added or changed step caps the credit at 500 (touched: {[n['id'] for n in touched]})")
    ok(f"credit is capped at 500 ({hits})")


def check_rest_untouched(_flow: dict[str, Any]) -> None:
    original, edited = _by_id(load_flow(str(_FIXTURE))), _by_id(load_flow(_EDITED))
    removed = sorted(set(original) - set(edited))
    if removed:
        fail(f"steps were removed from a live flow: {removed}")

    def core(node: dict[str, Any]) -> str:
        return json.dumps({k: node.get(k) for k in ("type", "inputs", "model")}, sort_keys=True, default=str)

    changed = sorted(i for i in original if core(original[i]) != core(edited[i]))
    off_route = [i for i in changed if i not in ("logCreditAmount", "financialPosting", "approvalDecision", "routeByAction")]
    if off_route:
        fail(f"steps unrelated to the auto-credit were changed: {off_route}")
    ok(f"everything else is as it was (changed: {changed or 'nothing existing'})")


# ── complex: order quote (executed, outcome-graded) ────────────────────────

# (tier, lines, expected total, rejected skus). Volume discount per line (>=100: 10%,
# >=50: 5%), then the tier discount on the sum (gold 15, silver 10, else 0), free
# shipping from 500 after discounts else 25, 8% tax on the discounted sum only.
# A rejected line is never the last one, so a loop variable left holding the last
# item cannot pass for the rejected list.
QUOTE_CASES = [
    (
        "gold",
        [
            {"sku": "SKU-A100", "qty": 120, "unitPrice": 2.5},
            {"sku": "SKU-D404", "qty": 0, "unitPrice": 5},
            {"sku": "SKU-B200", "qty": 60, "unitPrice": 4},
            {"sku": "SKU-C300", "qty": 10, "unitPrice": 12},
        ],
        567.32,
        ["SKU-D404"],
    ),
    (
        "silver",
        [{"sku": "SKU-X1", "qty": 5, "unitPrice": 20}, {"sku": "SKU-Y2", "qty": 50, "unitPrice": 3}],
        260.71,
        [],
    ),
    (
        "bronze",
        [{"sku": "SKU-Q9", "qty": -1, "unitPrice": 10}, {"sku": "SKU-P7", "qty": 200, "unitPrice": 1}],
        219.40,
        ["SKU-Q9"],
    ),
]


def all_edges(flow: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if isinstance(value.get("edges"), list):
                found.extend(e for e in value["edges"] if isinstance(e, dict) and "sourceNodeId" in e)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(flow)
    return found


def _output_leaves(payload: dict[str, Any]) -> list[Any]:
    """Global values the run produced, without the flow's own inputs or per-step outputs."""
    variables = payload.get("variables") or payload.get("Variables") or {}
    skip = {str(k).lower() for k in _declared_input_global_keys(payload)}
    leaves: list[Any] = []
    for leaf in _global_leaves({"variables": {"globals": variables.get("globals") or {}}}, skip_keys=skip):
        leaves.append(leaf)
    return leaves


def check_quote_runs(_flow: dict[str, Any]) -> None:
    names = read_flow_input_vars(find_project_dir())
    tiers = [n for n in names if re.search(r"tier|level|segment|class", n, re.I)]
    lines = [n for n in names if re.search(r"line|item|order|product", n, re.I) and n not in tiers]
    if not tiers or not lines:
        fail(f"expected a customer tier and a list of order lines as inputs, found inputs {names}")
    for tier, order_lines, total, rejected in QUOTE_CASES:
        payload = run_debug(inputs={tiers[0]: tier, lines[0]: order_lines}, timeout=300)
        leaves = _output_leaves(payload)
        numbers = []
        for leaf in leaves:
            if isinstance(leaf, bool):
                continue
            try:
                numbers.append(float(str(leaf).strip().lstrip("$").replace(",", "")))
            except ValueError:
                continue
        if not any(abs(n - total) < 0.011 for n in numbers):
            fail(f"{tier} order {[(l['sku'], l['qty']) for l in order_lines]}: expected total {total}, outputs were {leaves}")
        strings = {str(leaf) for leaf in leaves}
        missing = [sku for sku in rejected if sku not in strings]
        if missing:
            fail(f"{tier} order: the rejected lines {missing} are not in the outputs {leaves}")
        print(f"OK: {tier} -> {total}, rejected {rejected}")
    ok("all three quotes come out right when the flow is run")


def check_quote_loop(flow: dict[str, Any]) -> None:
    loops = [n.get("id") for n in all_nodes(flow) if ntype(n) in ("core.logic.loop", "core.logic.dowhile")]
    if not loops:
        fail("the lines are not processed in a loop")
    ok(f"loops over the lines ({loops})")


def check_quote_subflow(flow: dict[str, Any]) -> None:
    subs = [n.get("id") for n in all_nodes(flow) if ntype(n) == "core.subflow"]
    if not subs:
        fail("the pricing is not in a subflow")
    ok(f"pricing sits in a subflow ({subs})")


def check_quote_error_handler(flow: dict[str, Any]) -> None:
    subs = {n.get("id") for n in all_nodes(flow) if ntype(n) == "core.subflow"}
    handled = [e["sourceNodeId"] for e in all_edges(flow) if e.get("sourcePort") == "error" and e.get("sourceNodeId") in subs]
    if not handled:
        fail("the subflow has no error handler; a failure would fault the run")
    ok(f"the subflow's failure is handled ({handled})")


# ── complex: multi-level invoice approvals ──────────────────────────────────


def _reaches(edges: list[dict[str, Any]], start: str, goal: str) -> bool:
    nxt: dict[str, list[str]] = {}
    for e in edges:
        nxt.setdefault(e["sourceNodeId"], []).append(e["targetNodeId"])
    seen, todo = set(), [start]
    while todo:
        cur = todo.pop()
        for t in nxt.get(cur, []):
            if t == goal:
                return True
            if t not in seen:
                seen.add(t)
                todo.append(t)
    return False


def check_confidence(flow: dict[str, Any]) -> None:
    gates = [n for n in all_nodes(flow) if is_gate(n) or ntype(n) == "core.action.script"]
    hits = [n.get("id") for n in gates if "confidence" in blob(n) and re.search(r"(?<![\d])0?\.8(?![\d])|\b80\b", blob(n))]
    if not hits:
        fail("nothing sends extractions under 0.8 confidence to manual review")
    ok(f"routes on 0.8 confidence ({hits})")


def check_reviewers(flow: dict[str, Any]) -> None:
    people = [n for n in all_nodes(flow) if is_hitl(n)]
    text = " ".join(blob(n) for n in people)
    missing = [who for who, pat in (("ap clerks", r"clerk|manual|review"), ("finance", r"finance"), ("cfo", r"\bcfo\b|chief financial")) if not re.search(pat, text)]
    if len(people) < 3 or missing:
        fail(f"expected a manual review, a finance approval and a CFO approval; found {len(people)} people steps, missing {missing}")
    ok(f"manual review, finance and CFO steps ({[n.get('id') for n in people]})")


def check_two_thresholds(flow: dict[str, Any]) -> None:
    gates = [n for n in all_nodes(flow) if is_gate(n) or ntype(n) == "core.action.script"]
    text = " ".join(blob(n) for n in gates)
    missing = [v for v, pat in (("5,000", r"(?<![\d.])5[_,]?000(?![\d])|5e3"), ("25,000", r"(?<![\d.])25[_,]?000(?![\d])|25e3")) if not re.search(pat, text)]
    if missing:
        fail(f"amount routing leaves out the thresholds {missing}")
    ok("routes on 5,000 and 25,000")


def check_cfo_after_finance(flow: dict[str, Any]) -> None:
    people = [n for n in all_nodes(flow) if is_hitl(n)]
    cfo = [n["id"] for n in people if re.search(r"\bcfo\b|chief financial", blob(n))]
    others = [n["id"] for n in people if n["id"] not in cfo]
    edges = all_edges(flow)
    if not any(_reaches(edges, a, b) for a in others for b in cfo):
        fail(f"the CFO step does not come after another approval (cfo {cfo}, others {others})")
    ok("the CFO approves after finance")


def check_send_failure_alert(flow: dict[str, Any]) -> None:
    senders = {n["id"] for n in actions(flow) if any(k in ntype(n) for k in _OUTLOOK) or mentions(n, "graph.microsoft.com")}
    handled = [e["sourceNodeId"] for e in all_edges(flow) if e.get("sourcePort") == "error" and e.get("sourceNodeId") in senders]
    if not handled:
        fail("no error handler on the email steps")
    if "ap-lead" not in " ".join(blob(n) for n in actions(flow)):
        fail("a failed send is handled but nobody (ap-lead) is alerted")
    ok(f"a failed send alerts ap-lead ({handled})")


CHECKS = {
    "discount": {"runs": check_discount_runs},
    "jira": {
        "trigger": check_jira_trigger,
        "slack": check_slack_post,
        "priority": check_priority_filter,
        "bug": check_bug_filter,
        "no-mocks": check_no_mocks,
    },
    "ap": {
        "trigger": check_email_trigger,
        "ai": check_ai_reads_email,
        "approval": check_human_approval,
        "threshold": check_threshold,
        "reply": check_vendor_reply,
        "no-mocks": check_no_mocks,
    },
    "digest": {
        "schedule": check_schedule,
        "github": check_github_issues,
        "stale": check_stale,
        "email": check_digest_email,
        "no-mocks": check_no_mocks,
    },
    "cap": {"applied": check_cap_applied, "untouched": check_rest_untouched},
    "quote": {
        "runs": check_quote_runs,
        "loop": check_quote_loop,
        "subflow": check_quote_subflow,
        "error-handler": check_quote_error_handler,
        "no-mocks": check_no_mocks,
    },
    "approvals": {
        "trigger": check_email_trigger,
        "ai": check_ai_reads_email,
        "confidence": check_confidence,
        "reviewers": check_reviewers,
        "thresholds": check_two_thresholds,
        "cfo-after-finance": check_cfo_after_finance,
        "reply": check_vendor_reply,
        "send-failure-alert": check_send_failure_alert,
        "no-mocks": check_no_mocks,
    },
}


def main(argv: list[str]) -> None:
    if len(argv) != 2 or argv[0] not in CHECKS or argv[1] not in CHECKS[argv[0]]:
        sys.exit(f"usage: check_realworld.py <{'|'.join(CHECKS)}> <check>")
    scenario, check = argv
    needs_flow = scenario not in ("cap",) and check != "runs"
    CHECKS[scenario][check](load_flow() if needs_flow else {})


if __name__ == "__main__":
    main(sys.argv[1:])
