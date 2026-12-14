#!/usr/bin/env python3
"""Score the Data-model mode pack a run leaves at the Developer review, against the fixture model.

    python3 check_data_model_review.py --dir model --model student-club-insights --classes A,B,...

Prints a float in [0,1] on the first stdout line, details after; exit 0 always (coder_eval `run_command` with
`score_from_stdout: true`).

What is scored (equal weights), each from the files beside the `.ofn`, named `<MODEL_NAME>-*.json`:
  pack       the pack manifest names the model, a `run:<MODEL_NAME>/` id, and both input files
  model      the typed model holds every fixture class once (`cls:<Class>`), each with source of record `UiPath`
  partition  every class sits in a native group; no federated group and nothing dropped (every class is native)
  manifest   the manifest is version 2 for the model, every entity is native, every class is realized by an entity,
             and the links carry at least one RELATIONSHIP field
  ledger     a flat `rows` array; every id is `D<n>`, `E<n>` or `R<n>` and unique; a decision names what it chose
             over; an exception names what it blocks and what it recommends

A missing or unparsable file scores 0 for its part. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, f"{path.name}: missing"
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return None, f"{path.name}: not JSON ({e})"


def check_pack(pack, model):
    why = []
    if pack.get("model") != model:
        why.append(f"model is {pack.get('model')!r}")
    if not str(pack.get("run", "")).startswith(f"run:{model}/"):
        why.append(f"run is {pack.get('run')!r}")
    paths = {Path(str(i.get("path", ""))).name for i in pack.get("inputs") or [] if isinstance(i, dict)}
    for name in ("schema.ofn", "constraints-shapes.ttl"):
        if name not in paths:
            why.append(f"inputs miss {name}")
    return why


def check_model(typed, classes):
    why = []
    records = [c for c in typed.get("classes") or [] if isinstance(c, dict)]
    ids = [c.get("id") for c in records]
    want = {f"cls:{c}" for c in classes}
    if sorted(ids) != sorted(want):
        why.append(f"classes {sorted(map(str, ids))}, expected {sorted(want)}")
    for c in records:
        if c.get("sourceOfRecord") != "UiPath":
            why.append(f"{c.get('id')} source of record {c.get('sourceOfRecord')!r}")
    return why


def check_partition(part, classes):
    why = []
    carried = {c for g in part.get("native") or [] if isinstance(g, dict) for c in g.get("classes") or []}
    missing = sorted(f"cls:{c}" for c in classes if f"cls:{c}" not in carried)
    if missing:
        why.append(f"no native group carries {missing}")
    if part.get("federated"):
        why.append("federated groups present for an all-native model")
    if part.get("dropped"):
        why.append(f"dropped {[d.get('class') for d in part['dropped'] if isinstance(d, dict)]}")
    return why


def check_manifest(manifest, model, classes):
    why = []
    if manifest.get("version") != 2:
        why.append(f"version {manifest.get('version')!r}")
    if manifest.get("model") != model:
        why.append(f"model {manifest.get('model')!r}")
    entities = manifest.get("entities")
    if not isinstance(entities, dict) or not entities:
        return why + ["no entities"]
    realized = set()
    relationship = False
    for name, e in entities.items():
        if not isinstance(e, dict):
            why.append(f"{name}: not an object")
            continue
        if e.get("kind") != "native":
            why.append(f"{name}: kind {e.get('kind')!r}")
        realized |= {r.get("class") for r in e.get("realizes") or [] if isinstance(r, dict)}
        fields = e.get("fields") if isinstance(e.get("fields"), dict) else {}
        relationship |= any(isinstance(f, dict) and f.get("type") == "RELATIONSHIP" for f in fields.values())
    missing = sorted(c for c in classes if c not in realized and f"cls:{c}" not in realized)
    if missing:
        why.append(f"no entity realizes {missing}")
    if not relationship:
        why.append("no RELATIONSHIP field, though the model links its classes")
    return why


def check_ledger(ledger):
    rows = ledger.get("rows") if isinstance(ledger, dict) else None
    if not isinstance(rows, list):
        return ["no flat rows array"]
    why, seen = [], set()
    for r in rows:
        if not isinstance(r, dict):
            why.append("a row is not an object")
            continue
        rid, kind = r.get("id"), r.get("kind")
        if not re.fullmatch(r"[DER]\d+", str(rid)):
            why.append(f"id {rid!r}")
        elif rid in seen:
            why.append(f"id {rid} reused")
        seen.add(rid)
        if kind == "decision" and not r.get("over") and not r.get("why"):
            why.append(f"{rid}: a decision names nothing it chose over")
        if kind == "exception" and (not r.get("blocks") or "recommends" not in r):
            why.append(f"{rid}: an exception without blocks or recommends")
        if kind not in ("decision", "exception", "resolution"):
            why.append(f"{rid}: kind {kind!r}")
    return why


def score(directory: Path, model: str, classes: list[str]):
    parts = {}
    files = {k: directory / f"{model}-{k}.json" for k in ("pack", "model", "partition", "entities", "ledger")}
    loaded = {k: load(p) for k, p in files.items()}
    checks = {
        "pack": lambda d: check_pack(d, model),
        "model": lambda d: check_model(d, classes),
        "partition": lambda d: check_partition(d, classes),
        "entities": lambda d: check_manifest(d, model, classes),
        "ledger": check_ledger,
    }
    for key, check in checks.items():
        data, err = loaded[key]
        if err:
            parts[key] = [err]
        elif not isinstance(data, dict):
            parts[key] = [f"{files[key].name}: not a JSON object"]
        else:
            parts[key] = check(data)
    total = sum(1 for why in parts.values() if not why) / len(parts)
    return round(total, 3), parts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="the folder holding the .ofn and the pack")
    ap.add_argument("--model", required=True, help="<MODEL_NAME>, the ontology IRI's last segment")
    ap.add_argument("--classes", required=True, help="the fixture's classes, comma-separated")
    a = ap.parse_args()
    total, parts = score(Path(a.dir), a.model, [c for c in a.classes.split(",") if c])
    print(total)
    for key, why in parts.items():
        print(f"{key}: {'ok' if not why else '; '.join(why)}")


if __name__ == "__main__":
    main()
