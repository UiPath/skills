#!/usr/bin/env python3
"""Score the SDD's `### Data model` against a golden read from the PDD's data model and its ontology.

    python3 check_sdd_data_model.py --golden golden.json [--sdd <file>]

Prints a float in [0,1] on the first stdout line, details after; exit 0 always (coder_eval `run_command` with
`score_from_stdout: true`).

What is scored (weights):
  objects    0.30  golden business objects found as table rows (F1 on names)
  source     0.25  per golden object: a known source names the connector (`Database Hub`, with or without the
                   system in brackets) and none of the connection or table names the PDD gives; a pending source
                   reads `pending`
  short      0.10  the ontology ships, so the table has no Fields and no Links column: the listing holds them
  fields     0.25  per golden object, in its row of the `| Object | Fields | Links |` listing: half for the field
                   names (F1 against the ontology's data properties, a link named among them charged), half for
                   the share of the ontology's fields written with its type and its `required` bound and no other.
                   An object with no data properties scores 1 when the cell names none
  links      0.10  per golden link: the row's Links cell names the field and the target object, and says to-one

The listing is a copy of the model, so it is scored against the ontology alone: a bound only the PDD gives (a
required link) is not in it. Written by is not scored, and no blocking item is expected.

The table is the first one under a `### Data model` heading and the listing the one headed Object, Fields, Links,
both before the next heading of the section's level. Stdlib only.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path

W = {"objects": 0.30, "source": 0.25, "short": 0.10, "fields": 0.25, "links": 0.10}
HEADING = re.compile(r"^(#{2,4})\s+(?:[\d.]+\s+)?Data model\s*$", re.M | re.I)


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_sdd(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    found = [Path(p) for p in glob.glob("**/*-sdd*.md", recursive=True) if "node_modules" not in p]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def tables(text: str) -> list[list[list[str]]]:
    """Every table of the `### Data model` section, as rows of cells, the header row first."""
    m = HEADING.search(text)
    if not m:
        return []
    block = re.split(rf"^#{{1,{len(m.group(1))}}}\s", text[m.end():], maxsplit=1, flags=re.M)[0]
    out, rows = [], []
    for line in block.splitlines() + [""]:
        if line.strip().startswith("|"):
            rows.append(cells(line))
        elif rows:
            out.append(rows[:1] + rows[2:])
            rows = []
    return out


def parse_table(text: str) -> tuple[list[dict], bool]:
    """The first table's rows, and whether it has no Fields and no Links column."""
    found = tables(text)
    if not found or len(found[0]) < 2:
        return [], False
    header = [norm(c) for c in found[0][0]]

    def col(*names):
        return next((i for i, h in enumerate(header) if h in names), None)

    ix = {k: col(*v) for k, v in {
        "entity": ("entity", "businessobject", "object"), "source": ("sourceofrecord",)}.items()}
    out = []
    for c in found[0][1:]:
        get = lambda k: c[ix[k]] if ix[k] is not None and ix[k] < len(c) else ""
        out.append({k: get(k) for k in ix})
    return out, col("fields") is None and col("links") is None


def parse_listing(text: str) -> dict[str, dict]:
    """The `| Object | Fields | Links |` listing: {object: {"fields": [entry], "links": [entry]}}."""
    for table in tables(text):
        if [norm(c) for c in table[0]] == ["object", "fields", "links"]:
            return {norm(r[0].strip("`*")): {"fields": entries(r[1]), "links": entries(r[2])} for r in table[1:] if len(r) >= 3}
    return {}


def entries(cell: str) -> list[str]:
    """A listing cell's entries: split on the commas outside brackets."""
    cell = re.sub(r"<br\s*/?>", ",", cell).replace("`", "").strip()
    if norm(cell) == "":
        return []
    out, depth, at = [], 0, 0
    for i, ch in enumerate(cell):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and not depth:
            out.append(cell[at:i])
            at = i + 1
    return [e.strip() for e in out + [cell[at:]] if e.strip()]


def field(entry: str) -> tuple[str, str, bool]:
    """A field entry `name: type (bounds)` as (name, type, required), each normalized."""
    head, _, bounds = entry.partition("(")
    name, _, kind = head.partition(":")
    return norm(name), norm(kind), "required" in norm(bounds)


def f1(found: set, want: set) -> float:
    if not found or not want:
        return 0.0
    hit = len(found & want)
    if not hit:
        return 0.0
    p, r = hit / len(found), hit / len(want)
    return 2 * p * r / (p + r)


def score(sdd_text: str, golden: dict) -> tuple[float, list[str]]:
    rows, short = parse_table(sdd_text)
    notes = [f"rows parsed: {len(rows)}"]
    if not rows:
        return 0.0, notes + ["no `### Data model` table"]
    by_name = {norm(r["entity"].strip("`*")): r for r in rows if r["entity"]}
    want = {norm(o["name"]): o for o in golden["objects"]}
    found = {k: by_name[k] for k in want if k in by_name}
    parts = {"objects": f1(set(by_name), set(want))}

    src = golden["sourceOfRecord"]
    connector, pending = norm(src["connector"]), norm(src["pending"])
    banned = [norm(b) for b in src["mustNotName"]]

    def source_ok(k, r):
        cell = norm(r["source"])
        if norm(want[k]["sourceOfRecord"]) == pending:
            return pending in cell
        return connector in cell and not any(b in cell for b in banned)

    ok_source = [k for k, r in found.items() if source_ok(k, r)]
    parts["source"] = len(ok_source) / len(want)
    parts["short"] = 1.0 if short else 0.0

    listing = parse_listing(sdd_text)

    def fields_score(k):
        if k not in listing:
            return 0.0
        written = {name: (kind, required) for name, kind, required in map(field, listing[k]["fields"])}
        wanted = {norm(f["name"]): (norm(f["type"]), bool(f.get("required"))) for f in want[k]["fields"]}
        if not wanted:
            return 0.0 if written else 1.0
        return (f1(set(written), set(wanted)) + sum(written.get(n) == v for n, v in wanted.items()) / len(wanted)) / 2

    parts["fields"] = sum(fields_score(k) for k in want) / len(want)

    links = [(k, l) for k, o in want.items() for l in o["links"]]

    def link_ok(k, l):
        return any(norm(l["field"]) in norm(e) and norm(l["target"]) in norm(e) and norm(l["bound"]) in norm(e)
                   for e in listing.get(k, {}).get("links", []))

    parts["links"] = sum(link_ok(k, l) for k, l in links) / len(links) if links else 1.0

    total = sum(W[k] * v for k, v in parts.items())
    notes += [f"{k}: {v:.2f} (x{W[k]})" for k, v in parts.items()]
    missing = sorted(set(want) - set(found))
    if missing:
        notes.append(f"objects missing: {missing}")
    bad = sorted(set(found) - set(ok_source))
    if bad:
        notes.append(f"source of record not the connector, or not pending: {[found[k]['source'] for k in bad]}")
    if not short:
        notes.append("the table holds a Fields or Links column beside an ontology: the listing holds them")
    if not listing:
        notes.append("no `| Object | Fields | Links |` listing under the table")
    return round(total, 4), notes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", required=True)
    ap.add_argument("--sdd")
    a = ap.parse_args()
    golden = json.loads(Path(a.golden).read_text(encoding="utf-8"))
    sdd = find_sdd(a.sdd)
    if not sdd:
        print("0.0\nno SDD file found")
        return
    total, notes = score(sdd.read_text(encoding="utf-8"), golden)
    print(total)
    print("\n".join(notes))


if __name__ == "__main__":
    main()
