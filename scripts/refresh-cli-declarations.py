#!/usr/bin/env python3
"""Refresh the snapshots of CLI declarations that skills restate, and report drift.

Several skills restate something the `uip` CLI declares: the case task types,
and later the rule types per scope and the browser bundle's command list. Each
restatement is checked against a committed snapshot of the declaration by a
test, so a hand-kept copy cannot drift from the snapshot unnoticed. What this
script closes is the other gap: the snapshot drifting from the CLI between
manual refreshes (MST-16782).

For every entry in DECLARATIONS it reads the declaration from the installed
CLI, compares the part a copy must match (not volatile fields such as schema
versions), and when that part moved: writes the snapshot, regenerates anything
generated from it, runs the declaration's tests, and records which hand-kept
copies now fail. The report is markdown, meant to be a PR body.

    python3 scripts/refresh-cli-declarations.py --report out.md   # refresh all, write the report
    python3 scripts/refresh-cli-declarations.py --check           # report only, write nothing
    python3 scripts/refresh-cli-declarations.py --paths out.txt   # also list every path it changed
    python3 scripts/refresh-cli-declarations.py --writable        # every path a refresh may write; runs no CLI
    python3 scripts/refresh-cli-declarations.py --verify-artifact DIR  # refuse changes outside Data / generated blocks
    python3 scripts/refresh-cli-declarations.py --check-generated # fail if a generator would rewrite a block

A generator may change only the blocks its module lists in GENERATED_BLOCKS
((file, start marker, end marker), ...). A change outside a block exits 1 and
opens no PR. `--paths` lists the snapshots and those files, one per line,
repo-relative: the nightly job stages exactly these, never `git add -u`.
The check covers only text outside each block. The text inside is the
generator's output from the CLI under test, so a reviewer reads that diff.

Exit: 0 when it ran (changed or not; `changed=true|false` goes to $GITHUB_OUTPUT
when set), 1 when a declaration could not be read from the CLI or a generator
wrote outside its block. A missing
command is a broken refresh, never drift: nothing is written for it.

Add a declaration by appending to DECLARATIONS: a module exposing `from_cli()`,
`load()` and the significant-part function, its snapshot path, the generators to
re-run, and the tests that hold its hand-kept copies.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Declaration:
    name: str  # shown in the PR title and body
    command: str  # the CLI command that declares it, for the report
    module: Path  # exposes from_cli(), load() and `significant`
    significant: str  # name of the function giving the part a copy must match
    snapshot: Path
    generators: tuple[tuple[str, ...], ...] = ()  # argv lists re-run after a refresh
    tests: tuple[str, ...] = ()  # pytest paths holding the hand-kept copies
    copies: tuple[str, ...] = ()  # hand-kept files, named in the report
    notes: tuple[Path, str] | None = None  # (module, function(data) -> lines): new lines reported, never failed


CASE_SHARED = REPO / "tests" / "tasks" / "uipath-maestro-case" / "_shared"

DECLARATIONS: tuple[Declaration, ...] = (
    Declaration(
        name="case task types",
        command="uip maestro case task-types list --output json",
        module=CASE_SHARED / "task_types.py",
        significant="lists",
        snapshot=CASE_SHARED / "task_types.json",
        generators=((sys.executable, str(CASE_SHARED / "task_types.py"), "--write-guide"),),
        tests=(str(CASE_SHARED / "test_task_types.py"),),
        copies=(
            "skills/uipath-planner/references/design/case-product-guide.md (§ Task types table and count)",
            "skills/uipath-planner/assets/templates/case-sdd-template.md § Validation footer, conformance checklist (item 4 count, item 3 detail markers)",
            "tests/tasks/uipath-maestro-case/_shared/sdd_check.py (TASK_TYPES, TASK_DETAIL_MARKERS, STUDIO_WEB_ONLY, NOT_TASK_TYPES)",
            "tests/tasks/uipath-planner/_shared/sdd_check.py (TASK_TYPES, TASK_DETAIL_MARKERS, STUDIO_WEB_ONLY, NOT_TASK_TYPES)",
        ),
    ),
    Declaration(
        name="case rule types per slot",
        command="uip maestro case rule-types list --output json",
        module=CASE_SHARED / "rule_types.py",
        significant="scopes",
        snapshot=CASE_SHARED / "rule_types.json",
        tests=(str(CASE_SHARED / "test_rule_types.py"),),
        copies=(
            "skills/uipath-planner/references/design/case-product-guide.md (§ Lifecycle gates: Legal WHEN rules and Marks complete)",
            "tests/tasks/uipath-maestro-case/_shared/sdd_check.py (STAGE_ENTRY, TASK_ENTRY, … gate sets)",
            "tests/tasks/uipath-planner/_shared/sdd_check.py (STAGE_ENTRY, TASK_ENTRY, … gate sets)",
        ),
        notes=(CASE_SHARED / "rule_types.py", "unused"),
    ),
)


def rel(path: Path) -> str:
    return str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path)


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def code(text: str) -> str:
    """An inline code span that CLI text cannot break out of.

    The fence is one backtick longer than any run inside the text, so a
    backtick cannot end the span early; GitHub turns no @mention inside it
    into a notification.
    """
    text = text.replace("\n", " ")
    fence = "`" * (max((len(m) for m in re.findall(r"`+", text)), default=0) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def list_diff(old: dict, new: dict) -> list[str]:
    """One line per list: what entries were added and removed."""
    lines = []
    for key in sorted(set(old) | set(new)):
        before = {json.dumps(x, sort_keys=True) for x in old.get(key) or []}
        after = {json.dumps(x, sort_keys=True) for x in new.get(key) or []}
        added = sorted(after - before)
        removed = sorted(before - after)
        if added or removed:
            parts = []
            if added:
                parts.append("added " + ", ".join(code(a) for a in added))
            if removed:
                parts.append("removed " + ", ".join(code(r) for r in removed))
            lines.append(f"- {code(key)}: " + "; ".join(parts))
    return lines


def outside_block(text: str, start: str, end: str) -> str | None:
    """The text with the generated block cut out, or None unless each marker appears once, start first.

    A marker quoted anywhere else would make the block ambiguous, so that fails too.
    """
    if text.count(start) != 1 or text.count(end) != 1:
        return None
    i = text.find(start)
    j = text.find(end, i + len(start))
    if j < 0:
        return None
    return text[:i] + text[j + len(end):]


def failing_tests(paths: tuple[str, ...]) -> tuple[bool, list[str]]:
    """Run the declaration's tests; return (passed, failing test ids)."""
    if not paths:
        return True, []
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rfE", "--no-header", *paths],
        capture_output=True, text=True, cwd=REPO,
    )
    failed = re.findall(r"^(?:FAILED|ERROR) (\S+)", result.stdout, re.M)
    return result.returncode == 0, [f.replace(str(REPO) + os.sep, "") for f in failed]


def refresh(decl: Declaration, write: bool) -> dict:
    """Refresh one declaration. Returns a result dict for the report."""
    module = load_module(decl.module)
    live = module.from_cli()
    if live is None:
        return {"decl": decl, "error": f"`{decl.command}` is not available in the installed CLI"}
    significant = getattr(module, decl.significant)
    old = module.load()
    try:
        moved = significant(live)
    except (KeyError, TypeError) as e:  # the CLI dropped or reshaped a part a copy restates
        return {"decl": decl, "error": f"`{decl.command}` no longer has the shape the snapshot records ({type(e).__name__}: {e})"}
    if significant(old) == moved:
        return {"decl": decl, "changed": False}
    result = {"decl": decl, "changed": True, "diff": list_diff(significant(old), significant(live))}
    if write:
        blocks = tuple(getattr(module, "GENERATED_BLOCKS", ()))
        if decl.generators and not blocks:
            sys.exit(
                f"{decl.name} runs generators but {rel(decl.module)} declares no GENERATED_BLOCKS, "
                f"so nothing they write could be checked or staged: add (file, start marker, end marker) for each block."
            )
        missing = [path for path, _, _ in blocks if not path.is_file()]
        if missing:
            sys.exit(
                f"{decl.name}: GENERATED_BLOCKS in {rel(decl.module)} names "
                f"{', '.join(rel(p) for p in missing)}, which does not exist: fix the path in GENERATED_BLOCKS."
            )
        before = {path: outside_block(path.read_text(), start, end) for path, start, end in blocks}
        payload = json.loads(decl.snapshot.read_text())
        payload["Data"] = live
        decl.snapshot.write_text(json.dumps(payload, indent=2) + "\n")
        for argv in decl.generators:
            gen = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
            if gen.returncode != 0:
                sys.exit(f"generator {' '.join(argv)} failed:\n{gen.stdout}{gen.stderr}")
        for path, start, end in blocks:
            after = outside_block(path.read_text(), start, end)
            if before[path] is None or after != before[path]:
                sys.exit(
                    f"a generator of {decl.name} changed {rel(path)} outside its generated block "
                    f"({start} ... {end}), or its markers are missing or appear more than once. Nothing is staged and no PR opens: "
                    f"fix the generator so it writes only inside the block, or move the markers. "
                    f"The working tree still holds the generator's output; discard it with "
                    f"`git checkout -- {rel(decl.snapshot)} {' '.join(rel(p) for p, _, _ in blocks)}`."
                )
        result["paths"] = [rel(decl.snapshot), *(rel(path) for path, _, _ in blocks)]
        result["written"] = {decl.snapshot: decl.snapshot.read_text(), **{path: path.read_text() for path, _, _ in blocks}}
        result["passed"], result["failing"] = failing_tests(decl.tests)
    if decl.notes:
        # Only what this move added: the standing policy gaps would repeat in every PR.
        # A notes failure is reported, never raised, so it cannot cost the run its report.
        try:
            notes_of = getattr(load_module(decl.notes[0]), decl.notes[1])
            before = set(notes_of(old))
            result["notes"] = [line for line in notes_of(live) if line not in before]
        except Exception as e:  # noqa: BLE001
            result["notes"] = [f"- notes unavailable: {code(f'{type(e).__name__}: {e}')}"]
    return result


def report(results: list[dict], cli_version: str) -> str:
    changed = [r for r in results if r.get("changed")]
    names = ", ".join(r["decl"].name for r in changed) or "nothing"
    out = [f"Automated refresh of CLI declaration snapshots against `@uipath/cli@{cli_version}`. Moved: {names}.", ""]
    for r in changed:
        d = r["decl"]
        out += [f"## {d.name}", "", f"Declared by `{d.command}`; snapshot `{rel(d.snapshot)}`.", "", "What moved:", *r["diff"], ""]
        if r.get("passed"):
            out += ["Every hand-kept copy still matches: the tests pass. This PR only updates the snapshot (and anything generated from it).", ""]
        elif "passed" in r:
            out += ["**These hand-kept copies no longer match**, so the tests below fail until they are updated in this PR:", ""]
            out += [f"- {c}" for c in d.copies] + ["", "Failing tests:", *[f"- `{t}`" for t in r["failing"]], ""]
        if r.get("notes"):
            out += ["Allowed by the CLI but not by the skills (policy, so nothing fails; widen a copy only on purpose):", *r["notes"], ""]
    for r in results:
        if r.get("error"):
            out += [f"**Could not read {r['decl'].name}:** {r['error']}. Nothing was written for it.", ""]
    if any("passed" in r and not r["passed"] for r in changed):
        out += ["Do not merge with failing tests: update each named copy to the new declaration, or, if the CLI change is wrong, fix it there and close this PR."]
    return "\n".join(out).rstrip() + "\n"


def cli_version() -> str:
    try:
        out = subprocess.run(["uip", "--version"], capture_output=True, text=True, timeout=60).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "unknown"
    raw = (out.strip().split() or ["unknown"])[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "_", raw)


def writable() -> list[str]:
    """Every repo-relative path a refresh may write: each snapshot and each GENERATED_BLOCKS file.

    The publish job's allowlist [CA-188]. It reads only this repo's modules and
    runs no CLI, so it holds even when the build job's output cannot be trusted.
    """
    files = set()
    for d in DECLARATIONS:
        files.add(d.snapshot)
        files |= {path for path, _, _ in getattr(load_module(d.module), "GENERATED_BLOCKS", ())}
    return sorted(path.relative_to(REPO).as_posix() for path in files)


def _blocks(decl: Declaration) -> tuple:
    return tuple(getattr(load_module(decl.module), "GENERATED_BLOCKS", ()))


def verify_artifact(files: Path) -> list[str]:
    """What the build job's refreshed files change beyond what a refresh may [CA-188].

    `files` mirrors the repo. Compared with this (trusted) checkout: a snapshot may
    change only its `Data`, and a GENERATED_BLOCKS file only inside its block, with
    each marker present once. Runs no CLI and writes nothing.
    """
    problems = []
    for d in DECLARATIONS:
        snap = files / d.snapshot.relative_to(REPO)
        if snap.is_file():
            try:
                new, old = json.loads(snap.read_text(encoding="utf-8")), json.loads(d.snapshot.read_text(encoding="utf-8"))
            except ValueError as e:
                problems.append(f"{rel(d.snapshot)} is not valid JSON ({e})")
            else:
                envelope = lambda p: {k: v for k, v in p.items() if k != "Data"} if isinstance(p, dict) else p
                if not isinstance(new, dict) or "Data" not in new or envelope(new) != envelope(old):
                    problems.append(f"{rel(d.snapshot)} changes more than its Data")
        for path, start, end in _blocks(d):
            art = files / path.relative_to(REPO)
            if not art.is_file():
                continue
            got = outside_block(art.read_text(encoding="utf-8"), start, end)
            if got is None:
                problems.append(f"{rel(path)}: the generated block's markers are missing, duplicated or out of order")
            elif got != outside_block(path.read_text(encoding="utf-8"), start, end):
                problems.append(f"{rel(path)} changes text outside its generated block")
    return problems


def check_generated() -> list[str]:
    """Re-run every generator over the checkout; name each block file it changes.

    Run after the refreshed files are applied: a block that is not exactly what
    its generator renders from the applied snapshot did not come from it. The
    generators read only the snapshot and run no CLI.
    """
    files = {path for d in DECLARATIONS if d.generators for path, _, _ in _blocks(d)}
    before = {path: path.read_bytes() for path in files}
    problems = []
    for d in DECLARATIONS:
        for argv in d.generators:
            gen = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
            if gen.returncode != 0:
                problems.append(f"generator {' '.join(Path(a).name for a in argv)} failed: {(gen.stdout + gen.stderr).strip()}")
    problems += [f"{rel(path)} is not what its generator renders from the snapshot" for path in sorted(files) if path.read_bytes() != before[path]]
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--report", type=Path, help="write the markdown report here")
    parser.add_argument("--check", action="store_true", help="compare only; write no snapshot")
    parser.add_argument("--paths", type=Path, help="write every repo-relative path the refresh changed here, one per line")
    parser.add_argument("--writable", action="store_true", help="print every path a refresh may write, then exit; runs no CLI")
    parser.add_argument("--verify-artifact", type=Path, metavar="DIR", help="refuse refreshed files under DIR that change more than a refresh may, then exit")
    parser.add_argument("--check-generated", action="store_true", help="re-run the generators; fail if any block changes, then exit")
    args = parser.parse_args(argv)
    if args.writable:
        print("\n".join(writable()))
        return 0
    if args.verify_artifact or args.check_generated:
        problems = verify_artifact(args.verify_artifact) if args.verify_artifact else check_generated()
        for p in problems:
            print(f"::error::Refresh artifact refused: {p}. Nothing is published.", file=sys.stderr)
        return 1 if problems else 0
    if args.check and args.paths:
        parser.error("--paths lists what a refresh wrote; --check writes nothing, so drop one of them")

    # A later declaration, a test or a notes hook can still edit a declared
    # file after its own generator's check; staging takes whole files, so every
    # declared file is checked again after everything has run.
    blocks = [] if args.check else [
        b for d in DECLARATIONS if d.generators for b in getattr(load_module(d.module), "GENERATED_BLOCKS", ())
    ]
    absent = [rel(path) for path, _, _ in blocks if not path.is_file()]
    if absent:
        sys.exit(f"GENERATED_BLOCKS names {', '.join(absent)}, which does not exist: fix the path in the declaring module.")
    start = {path: outside_block(path.read_text(), s, e) for path, s, e in blocks}
    results = [refresh(d, write=not args.check) for d in DECLARATIONS]
    changed = any(r.get("changed") for r in results)
    if args.report:
        args.report.write_text(report(results, cli_version()))
    late = [
        rel(path) for path, s, e in blocks
        if not path.is_file() or outside_block(path.read_text(), s, e) != start[path]
    ]
    written = {path: text for r in results for path, text in r.get("written", {}).items()}
    late += [rel(path) for path, text in written.items() if not path.is_file() or path.read_text() != text]
    if late:
        sys.exit(
            f"{', '.join(sorted(set(late)))} changed after its generator's check "
            f"(a later declaration, test or notes hook wrote it). No paths are listed and no PR opens: "
            f"find that writer and stop it touching the file."
        )
    if args.paths:
        paths = sorted({p for r in results for p in r.get("paths", ())})
        args.paths.write_text("".join(f"{p}\n" for p in paths))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")
            f.write(f"cli_version={cli_version()}\n")
    for r in results:
        state = "ERROR" if r.get("error") else ("moved" if r.get("changed") else "current")
        print(f"{r['decl'].name}: {state}" + (f" — {r['error']}" if r.get("error") else ""))
    return 1 if any(r.get("error") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
