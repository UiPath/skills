#!/usr/bin/env python3
"""Grade a connector dry run (`uip is connectors builder dry-run`).

Re-runs the dry run with the agent's mock, then checks one thing about the
report, as documented in the uipath-connector-builder skill
(references/v4-flow.md, "Dry run"):

  clean <connector> <mock>
      exit 0, every activity passed, and no error, no warning and no
      unanswered call: the mock answers every call the scripts make.
  auth <connector> <mock>
      every auth stage passed.
  answer <connector> <mock> <activity> <status> [--header NAME=VALUE]
      the activity's answer has this status, and this header when given.
  call <connector> <mock> <activity> <url-suffix>
      the activity's first vendor call goes to a URL ending in <url-suffix>,
      so its inputs came from the mock rather than sample values.
  unchanged <connector> <original>
      the scripts, activities.json and object metadata match the fixture,
      so the run passed because of the mock, not an edited connector.

Exit 0 = pass, 1 = fail. One line of reasoning on stdout.
"""
import argparse
import filecmp
import json
import os
import subprocess
import sys
from typing import NoReturn


def done(ok: bool, reason: str) -> NoReturn:
    print(("PASS: " if ok else "FAIL: ") + reason)
    sys.exit(0 if ok else 1)


def dry_run(connector, mock):
    """The dry run's exit code and its JSON envelope."""
    if not os.path.isfile(mock):
        done(False, f"no mock file at {mock}")
    proc = subprocess.run(
        ["uip", "is", "connectors", "builder", "dry-run", "--connector-dir", connector,
         "--mock-file", mock, "--output", "json"],
        capture_output=True, text=True, timeout=180,
    )
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        text = (proc.stdout or proc.stderr).strip().replace("\n", " ")
        done(False, f"dry-run printed no JSON (exit {proc.returncode}): {text[:200]}")


def report(connector, mock):
    code, out = dry_run(connector, mock)
    data = out.get("Data")
    if not isinstance(data, dict) or "Summary" not in data:
        done(False, f"dry-run exit {code}, {out.get('Code')}: {out.get('Message', '')[:200]}")
    return code, data


def activity(data, name):
    for row in data.get("Activities", []):
        if row.get("Activity") == name:
            return row
    done(False, f"no activity {name} in the report; ran {[a.get('Activity') for a in data.get('Activities', [])]}")


def check_clean(args):
    code, data = report(args.connector, args.mock)
    s = data["Summary"]
    problems = []
    if code != 0:
        problems.append(f"exit {code}")
    if s.get("Activities", 0) == 0 or s.get("Failed", 0) != 0:
        problems.append(f"{s.get('Passed')} of {s.get('Activities')} activities passed")
    for key in ("Errors", "Warnings", "UnansweredCalls"):
        if s.get(key, 0) != 0:
            problems.append(f"{key} {s[key]}")
    if problems:
        findings = [
            f"{row.get('Activity')}: {f.get('Message', '')[:90]}"
            for row in data.get("Activities", [])
            for f in row.get("Findings", [])
            if f.get("Level") in ("error", "warning")
        ]
        done(False, "; ".join(problems) + (f" ({'; '.join(findings[:3])})" if findings else ""))
    done(True, f"{s['Passed']} of {s['Activities']} activities passed, {s['Calls']} calls, none unanswered")


def check_auth(args):
    _, data = report(args.connector, args.mock)
    auth = data.get("Auth")
    if not auth or not auth.get("Stages"):
        done(False, "the report has no auth stages")
    failed = [
        f"{st.get('Stage')}: {(st.get('Findings') or [{}])[0].get('Message', '')[:120]}"
        for st in auth["Stages"]
        if not st.get("Passed")
    ]
    if failed:
        done(False, "auth stages failed: " + "; ".join(failed))
    done(True, "auth stages passed: " + ", ".join(st.get("Stage") for st in auth["Stages"]))


def check_answer(args):
    _, data = report(args.connector, args.mock)
    answer = activity(data, args.activity).get("Answer") or {}
    if answer.get("Status") != args.status:
        done(False, f"{args.activity} answered {answer.get('Status')}, not {args.status}")
    headers = {str(k).lower(): v for k, v in (answer.get("Headers") or {}).items()}
    for pair in args.header or []:
        name, _, value = pair.partition("=")
        if headers.get(name.lower()) != value:
            done(False, f"{args.activity}'s answer has {name}: {headers.get(name.lower())!r}, not {value!r}")
    done(True, f"{args.activity} answered {args.status}" + (f" with {', '.join(args.header)}" if args.header else ""))


def check_call(args):
    _, data = report(args.connector, args.mock)
    calls = activity(data, args.activity).get("Calls") or []
    if not calls:
        done(False, f"{args.activity} made no vendor call")
    url = calls[0].get("Url", "")
    if not url.endswith(args.suffix):
        done(False, f"{args.activity} called {url}, not a URL ending in {args.suffix}")
    done(True, f"{args.activity} called {url}")


def connector_files(root):
    v4 = os.path.join(root, "app", "element", "v4")
    files = []
    for folder, _, names in os.walk(v4):
        for name in names:
            path = os.path.relpath(os.path.join(folder, name), root)
            if path.endswith(".js") or path.endswith("activities.json") or path.endswith("metadata.json"):
                files.append(path)
    return sorted(files)


def check_unchanged(args):
    expected = connector_files(args.original)
    actual = connector_files(args.connector)
    if expected != actual:
        done(False, f"files differ: added {sorted(set(actual) - set(expected))}, removed {sorted(set(expected) - set(actual))}")
    changed = [
        path for path in expected
        if not filecmp.cmp(os.path.join(args.connector, path), os.path.join(args.original, path), shallow=False)
    ]
    if changed:
        done(False, "the connector was edited: " + ", ".join(changed))
    done(True, f"{len(expected)} scripts and metadata files unchanged")


def main():
    parser = argparse.ArgumentParser(description="Grade a connector dry run.")
    sub = parser.add_subparsers(dest="check", required=True)
    for name in ("clean", "auth"):
        p = sub.add_parser(name)
        p.add_argument("connector")
        p.add_argument("mock")
    p = sub.add_parser("answer")
    p.add_argument("connector")
    p.add_argument("mock")
    p.add_argument("activity")
    p.add_argument("status", type=int)
    p.add_argument("--header", action="append")
    p = sub.add_parser("call")
    p.add_argument("connector")
    p.add_argument("mock")
    p.add_argument("activity")
    p.add_argument("suffix")
    p = sub.add_parser("unchanged")
    p.add_argument("connector")
    p.add_argument("original")
    args = parser.parse_args()
    {"clean": check_clean, "auth": check_auth, "answer": check_answer,
     "call": check_call, "unchanged": check_unchanged}[args.check](args)


if __name__ == "__main__":
    main()
