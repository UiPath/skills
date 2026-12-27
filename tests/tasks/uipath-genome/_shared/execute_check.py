#!/usr/bin/env python3
"""Checks for a genome build (uipath-genome) run, from the sandbox root.

Usage:
  execute_check.py build [--all]               the one RPA project built from the genome compiles (uip rpa build);
                                               --all: every RPA project compiles
  execute_check.py projects --expect NAME …    the RPA projects are exactly the named ones, each by its folder
                                               name or its project.json name
  execute_check.py settings --expect NAME …    that project reads every named setting as an Orchestrator asset:
                                               each name is an asset read's asset name, or a cell of a
                                               configuration workbook's Assets sheet
  execute_check.py open-items --expect TOKEN … [--sections]   a Markdown file outside every project, under any
                                               name, headed '# Open items' and naming every expected token;
                                               --sections also requires the always-present section headings
  execute_check.py handoff [--open-items]      a '<slug>-handoff' folder outside every project whose README.md
                                               has the completion report's Status and Configuration answers
                                               sections; --open-items also requires the open items inside it
  execute_check.py genome-unchanged <genome> <reference>   the build changed nothing in the genome but what it writes
                                               there: the Status table, '## Record of the Build' and new rows of
                                               '## Decided'

Cross-platform on purpose: coder-eval runs run_command through cmd.exe on Windows, so criteria call this
script through `python -c` and read REFERENCE_DIR from the environment. Exit 0 on pass, 1 with a reason.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# scratch/: the throwaway discovery and probe projects the skill puts in the working folder, never the build
SKIP_DIRS = {".local", ".git", "node_modules", ".venv", ".upgrade", "fixtures", "scratch"}
SECTIONS = ["## Access", "## Package and deployment", "## Assets", "## Others", "## Triggers"]


def rpa_projects(root: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if "project.json" in filenames:
            try:
                manifest = json.loads((Path(dirpath) / "project.json").read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if "main" in manifest or "entryPoints" in manifest:
                found.append(Path(dirpath).resolve())
    return found


def one_project() -> Path:
    projects = rpa_projects(Path("."))
    if len(projects) != 1:
        sys.exit(f"FAIL: expected exactly one RPA project, found {len(projects)}: {', '.join(map(str, projects)) or 'none'}")
    return projects[0]


def cmd_build(a: argparse.Namespace) -> int:
    projects = rpa_projects(Path(".")) if a.all else [one_project()]
    if not projects:
        sys.exit("FAIL: no RPA project found")
    uip = shutil.which("uip") or "uip"
    failed = 0
    for project in projects:
        code = subprocess.call([uip, "rpa", "build", str(project), "--output", "json"])
        print(("OK" if code == 0 else "FAIL") + f": uip rpa build {project} exited {code}")
        failed += code != 0
    return 0 if not failed else 1


def project_name(project: Path) -> str:
    try:
        return json.loads((project / "project.json").read_text(encoding="utf-8-sig")).get("name") or ""
    except (OSError, ValueError, AttributeError):
        return ""


def cmd_projects(a: argparse.Namespace) -> int:
    projects = rpa_projects(Path("."))
    names = [{p.name, project_name(p)} for p in projects]
    missing = [n for n in a.expect if not any(n in found for found in names)]
    extra = [str(p) for p, found in zip(projects, names) if not found & set(a.expect)]
    if missing or extra:
        print(f"FAIL: missing {missing or 'none'}; unexpected projects {extra or 'none'}")
        return 1
    print(f"OK: projects {', '.join(a.expect)}")
    return 0


XAML_ASSET_READ = re.compile(r"<(\w+:)?(GetRobotAsset|GetRobotCredential|GetAsset|GetCredential)\b(?:[^>]*?/>|.*?</(?:\w+:)?\2>)", re.S)
XAML_ASSET_NAME = re.compile(r'\bAssetName="([^"]*)"|\.AssetName>(.*?)</', re.S)
CODE_ASSET_READ = re.compile(r"\b(?:GetAsset|GetRobotAsset|GetCredential|GetRobotCredential)\s*\(\s*([^,)]*)")
SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def resolve_name(argument: str, text: str) -> str:
    """The asset-name argument, plus the value of the one identifier it names (a constant, a variable's default)."""
    m = re.fullmatch(r"\s*\[?\s*(\w+)\s*\]?\s*", html.unescape(argument))
    if not m:
        return argument
    ident = re.escape(m.group(1))
    bound = re.search(rf"\b{ident}\b\s*(?:As\s+String\s*)?=\s*\"([^\"]*)\"", text) \
        or re.search(rf"<Variable\b(?=[^>]*\bName=\"{ident}\")[^>]*\bDefault=\"([^\"]*)\"", text)
    return argument + " " + (bound.group(1) if bound else "")


def asset_name_arguments(path: Path) -> list[str]:
    """The asset-name argument of every asset read in one workflow or code file."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() == ".xaml":
        found = [a or b for m in XAML_ASSET_READ.finditer(text) for a, b in XAML_ASSET_NAME.findall(m.group(0))]
    else:
        found = CODE_ASSET_READ.findall(text)
    return [resolve_name(arg, text) for arg in found]


def assets_sheet_cells(path: Path) -> list[str]:
    """Every cell value on a workbook's Assets sheet (the REFramework configuration names the assets it reads there)."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        book = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        shared = ["".join(t.text or "" for t in si.iter(f"{SHEET_NS}t"))
                  for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{SHEET_NS}si")] \
            if "xl/sharedStrings.xml" in names else []
        cells = []
        for sheet in book.iter(f"{SHEET_NS}sheet"):
            if sheet.get("name", "").strip().lower() != "assets":
                continue
            target = rels.get(sheet.get(f"{REL_NS}id"), "")
            target = target.lstrip("/") if target.startswith("/") else "xl/" + target
            for c in ET.fromstring(z.read(target)).iter(f"{SHEET_NS}c"):
                v = c.find(f"{SHEET_NS}v")
                if c.get("t") == "s" and v is not None:
                    cells.append(shared[int(v.text)])
                elif c.get("t") == "inlineStr":
                    cells.append("".join(t.text or "" for t in c.iter(f"{SHEET_NS}t")))
                elif v is not None:
                    cells.append(v.text or "")
        return cells


def setting_reads(project: Path) -> tuple[list[str], list[str]]:
    """(asset-name arguments of the workflow and code files, cells of the workbooks' Assets sheets)."""
    arguments, cells = [], []
    for dirpath, dirnames, filenames in os.walk(project):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            suffix = path.suffix.lower()
            try:
                if suffix in {".xaml", ".cs", ".vb"}:
                    arguments += asset_name_arguments(path)
                elif suffix == ".xlsx":
                    cells += assets_sheet_cells(path)
            except (OSError, KeyError, ValueError, IndexError, zipfile.BadZipFile, ET.ParseError) as e:
                print(f"skipped {path}: {e}")
    return arguments, cells


def cmd_settings(a: argparse.Namespace) -> int:
    """Each setting is read as an Orchestrator asset: its name is the asset-name argument of an asset read in a
    workflow or code file (directly, or through the one constant or variable that argument names), or a cell of a
    configuration workbook's Assets sheet. A name anywhere else — a Settings row, a literal, an unrelated call —
    does not count."""
    project = one_project()
    arguments, cells = setting_reads(project)
    missing = [n for n in a.expect if not any(n in arg for arg in arguments) and n not in {c.strip() for c in cells}]
    if missing:
        print(f"FAIL: {project.name} does not read these settings as Orchestrator assets: {', '.join(missing)}")
        return 1
    print(f"OK: {project.name} reads {', '.join(a.expect)} as Orchestrator assets")
    return 0


CONTEXT_FILES = {"agents.md", "claude.md"}


def handoff_candidates(projects: list[Path]) -> tuple[list[Path], list[Path]]:
    """(outside, inside): every Markdown file outside / inside the projects, the genome and agent
    context files excluded. The file name is the agent's choice; its content identifies it."""
    outside, inside = [], []
    for dirpath, dirnames, filenames in os.walk("."):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if not name.lower().endswith(".md") or name.lower().endswith("-genome.md") or name.lower() in CONTEXT_FILES:
                continue
            path = Path(dirpath, name).resolve()
            (inside if any(p in path.parents for p in projects) else outside).append(path)
    return outside, inside


OPEN_ITEMS_HEADING = re.compile(r"^# Open items\b", re.M | re.I)


def cmd_open_items(a: argparse.Namespace) -> int:
    """The engineer's open items: a Markdown file outside every project, whatever it is called, headed
    '# Open items' as the open-items guide's template is, that names every expected token — a run brief,
    ledger or report naming the same tokens does not count. --sections also requires the always-present
    section headings."""
    projects = rpa_projects(Path("."))
    outside, inside = handoff_candidates(projects)

    def names_all(path: Path) -> bool:
        text = path.read_text(encoding="utf-8", errors="ignore")
        return bool(OPEN_ITEMS_HEADING.search(text)) and all(t in text for t in a.expect)

    found = [p for p in outside if names_all(p)]
    if not found:
        misplaced = [p for p in inside if names_all(p)]
        if misplaced:
            print(f"FAIL: open items found only inside a project, where they ship in its package: {', '.join(map(str, misplaced))}")
        else:
            print(f"FAIL: no Markdown file outside the project is headed '# Open items' and names {', '.join(a.expect)}")
        return 1
    if a.sections:
        missing = {str(p): [s for s in SECTIONS if not any(l.strip() == s for l in p.read_text(encoding='utf-8', errors='ignore').splitlines())] for p in found}
        if all(missing.values()):
            for p, m in missing.items():
                print(f"FAIL: {Path(p).name} lacks {', '.join(m)}")
            return 1
    print(f"OK: open items in {', '.join(p.name for p in found)}")
    return 0


HANDOFF_SECTIONS = ["## Status", "## Configuration answers"]


def cmd_handoff(a: argparse.Namespace) -> int:
    """The engineer's hand-off: a folder named '<slug>-handoff' outside every project, whose README.md is the
    completion report with its Status and Configuration answers sections, as the execution guide's template
    has them. --open-items also requires a file headed '# Open items' inside that folder."""
    projects = rpa_projects(Path("."))
    folders = []
    for dirpath, dirnames, _ in os.walk("."):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        folders += [Path(dirpath, d).resolve() for d in dirnames if d.lower().endswith("-handoff")]
    inside = [f for f in folders if any(p == f or p in f.parents for p in projects)]
    folders = [f for f in folders if f not in inside]
    if not folders:
        print(f"FAIL: no '<slug>-handoff' folder outside the project{' (found inside: ' + ', '.join(map(str, inside)) + ')' if inside else ''}")
        return 1
    for folder in folders:
        readme = folder / "README.md"
        lines = {l.strip() for l in readme.read_text(encoding="utf-8", errors="ignore").splitlines()} if readme.is_file() else set()
        missing = [s for s in HANDOFF_SECTIONS if s not in lines]
        if not readme.is_file() or missing:
            print(f"FAIL: {folder.name}/README.md {'is missing' if not readme.is_file() else 'lacks ' + ', '.join(missing)}")
            continue
        if a.open_items and not any(OPEN_ITEMS_HEADING.search(p.read_text(encoding="utf-8", errors="ignore")) for p in folder.rglob("*.md")):
            print(f"FAIL: {folder.name} holds no file headed '# Open items'")
            continue
        print(f"OK: hand-off in {folder.name}")
        return 0
    return 1


STATUS_TABLE = re.compile(r"^\| Status \|.*\n(?:\|.*\n?)*", re.M)
DECIDED_ROW = re.compile(r"\|\s*D\d+\s*\|")
TABLE_HEAD = re.compile(r"\|\s*#\s*\|.*Decision|\|[\s:|-]+$")


def take_section(text: str, heading: str) -> tuple[str, str]:
    """(text without its `## heading` section, that section's body)."""
    m = re.search(rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return (text[:m.start()] + text[m.end():], m.group(1)) if m else (text, "")


def written_lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def genome_statements(path: str) -> tuple[list[str], list[str]]:
    """(the lines of a genome that a build leaves as they are, those of its Decided section), blank lines left out."""
    text = Path(path).read_text(encoding="utf-8-sig")
    start = re.search(r"^## ", text, re.M)
    at = start.start() if start else len(text)
    text = STATUS_TABLE.sub("", text[:at], count=1) + text[at:]
    text, _ = take_section(text, "Record of the Build")
    text, decided = take_section(text, "Decided")
    return written_lines(text), written_lines(decided)


def first_difference(found: list[str], expected: list[str]) -> str:
    at = next((i for i, (a, b) in enumerate(zip(found, expected)) if a != b), min(len(found), len(expected)))
    line = lambda lines: repr(lines[at][:160]) if at < len(lines) else "nothing"
    return f"{line(found)} where the reference has {line(expected)}"


def cmd_genome_unchanged(a: argparse.Namespace) -> int:
    """The genome says what the reference says. What the build writes is no difference: the Status table, the Record of
    the Build, and rows it adds to Decided, whose earlier rows stay."""
    if not Path(a.genome).is_file():
        print(f"FAIL: {a.genome} is missing")
        return 1
    (found, decided), (expected, decided_before) = genome_statements(a.genome), genome_statements(a.reference)
    kept = [line for line in decided if line in decided_before or not (DECIDED_ROW.match(line) or (not decided_before and TABLE_HEAD.match(line)))]
    for lines, reference, where in ((found, expected, ""), (kept, decided_before, " in Decided")):
        if lines != reference:
            print(f"FAIL: {a.genome} differs from the reference{where}: {first_difference(lines, reference)}")
            return 1
    print(f"OK: {a.genome} matches the reference")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("--all", action="store_true", help="build every RPA project, not exactly one")
    p.set_defaults(func=cmd_build)
    p = sub.add_parser("projects")
    p.add_argument("--expect", nargs="+", required=True)
    p.set_defaults(func=cmd_projects)
    p = sub.add_parser("settings")
    p.add_argument("--expect", nargs="*", default=[])
    p.set_defaults(func=cmd_settings)
    p = sub.add_parser("open-items")
    p.add_argument("--expect", nargs="*", default=[])
    p.add_argument("--sections", action="store_true", help="also require the always-present section headings")
    p.set_defaults(func=cmd_open_items)
    p = sub.add_parser("handoff")
    p.add_argument("--open-items", action="store_true", help="also require the open items inside the hand-off folder")
    p.set_defaults(func=cmd_handoff)
    p = sub.add_parser("genome-unchanged")
    p.add_argument("genome")
    p.add_argument("reference")
    p.set_defaults(func=cmd_genome_unchanged)
    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
