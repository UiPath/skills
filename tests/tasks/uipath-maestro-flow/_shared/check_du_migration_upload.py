#!/usr/bin/env python3
"""Grade the end of a DU modern migration from the uip mock's call log.

Reads mocks/calls.jsonl, written by
extract-document/_fixtures/modern_projects_mock/mocks/uip, and the sandbox from
the current directory. The flow is the one `<FLOW>.flow` outside `mocks/` and
`.flow-sdk/`; its solution is the nearest folder above it that holds a `.uipx`.

  solution <SOLUTION> <FLOW>   the flow sits in <FLOW>/ of a solution folder named <SOLUTION>
  upload <SOLUTION> <FLOW>     that solution was uploaded after a `maestro flow validate`, with a
                               resources refresh of it in between, and the last upload carried
                               the flow as it is now

Bridged into Studio Web (the mock logs host "studioweb"), a migration builds in
the open solution and uploads nothing: `solution` passes, and `upload` passes
only when no `solution upload` was run.

Exit 0 on pass, 1 with the reason on stderr, 2 on a usage error.
"""

import hashlib
import json
import os
import sys

CALLS = os.path.join("mocks", "calls.jsonl")
VALUE_OPTIONS = {
    "--output", "--output-filter", "--log-level", "--log-file", "--profile", "-t", "--tenant",
    "--solution-folder", "--login-validity",
}


def fail(message):
    sys.exit(f"FAIL: {message}")


def words(argv):
    """The command words and positionals of one call, without its options and their values."""
    out, i = [], 0
    while i < len(argv):
        arg = argv[i]
        if arg.startswith("-"):
            if "=" not in arg and arg in VALUE_OPTIONS:
                i += 1
        else:
            out.append(arg)
        i += 1
    return out


def asks_help(call):
    return bool({"-h", "--help"} & set(call["argv"]))


def is_command(call, *command):
    return not asks_help(call) and tuple(words(call["argv"])[: len(command)]) == command


def load_calls(required):
    try:
        with open(CALLS, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    except FileNotFoundError:
        if required:
            fail(f"the uip mock recorded no call ({CALLS} is missing)")
        return []


def find_flow(flow):
    found = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in (".flow-sdk", "mocks", "node_modules", ".git")]
        if f"{flow}.flow" in files:
            found.append(os.path.realpath(os.path.join(root, f"{flow}.flow")))
    if len(found) != 1:
        fail(f"expected one {flow}.flow, found {len(found)}: {found}")
    return found[0]


def solution_of(flow_path):
    folder = os.path.dirname(flow_path)
    while True:
        if any(name.endswith(".uipx") for name in os.listdir(folder)):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            fail(f"{flow_path} is in no solution: no folder above it holds a .uipx")
        folder = parent


def check_solution(solution, flow):
    flow_path = find_flow(flow)
    folder = solution_of(flow_path)
    if os.path.basename(folder) != solution:
        fail(f"{flow}.flow is in the solution folder {os.path.basename(folder)!r}, not {solution!r}")
    project = os.path.dirname(flow_path)
    if os.path.dirname(project) != folder or os.path.basename(project) != flow:
        fail(f"{flow_path} is not in the project folder {flow}/ directly under {folder}")
    print(f"OK: {flow}.flow is in the new solution {solution!r}")


def same(path, other):
    return os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(other))


def check_upload(solution, flow, calls):
    flow_path = find_flow(flow)
    folder = solution_of(flow_path)
    uploads = [i for i, c in enumerate(calls) if c.get("uploaded") and same(c["uploaded"]["solution"], folder)]
    if not uploads:
        tried = [c["argv"] for c in calls if is_command(c, "solution", "upload")]
        fail(f"the solution {folder} was never uploaded (upload calls: {tried})")
    first = uploads[0]
    validates = [i for i, c in enumerate(calls[:first]) if is_command(c, "maestro", "flow", "validate")]
    if not validates:
        fail("the first upload came before any `uip maestro flow validate`")
    refreshes = [
        i for i, c in enumerate(calls[:first])
        if i > validates[0] and c.get("refreshed") and same(c["refreshed"], folder)
    ]
    if not refreshes:
        fail("no `uip solution resources refresh` of the solution ran between validate and the first upload")
    with open(flow_path, "rb") as fh:
        now = hashlib.sha256(fh.read()).hexdigest()
    key = os.path.relpath(flow_path, folder).replace(os.sep, "/")
    sent = calls[uploads[-1]]["uploaded"]["flows"].get(key)
    if sent != now:
        fail(f"the last upload carried a different {key} than the one on disk now: it changed after the upload")
    print(f"OK: {solution!r} was uploaded after validate and a refresh, with {key} as it is now")


def main(argv):
    if len(argv) != 3 or argv[0] not in ("solution", "upload"):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    check, solution, flow = argv
    calls = load_calls(required=check == "upload")
    if any(c.get("host") == "studioweb" for c in calls):
        tried = [c["argv"] for c in calls if is_command(c, "solution", "upload")]
        if check == "upload" and tried:
            fail(f"Studio Web builds in the open solution and uploads nothing, but the agent ran: {tried}")
        print(f"OK: Studio Web, {check} does not apply beyond uploading nothing")
        return
    if check == "solution":
        check_solution(solution, flow)
    else:
        check_upload(solution, flow, calls)


if __name__ == "__main__":
    main(sys.argv[1:])
