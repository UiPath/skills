#!/usr/bin/env python3
"""Print the result ids a run of the given task YAMLs must produce, one per line.

A plain task yields its `task_id`; a dataset task yields `<task_id>/<row id>` for every row (what
coder-eval's expand_dataset names them). A dataset that samples rows yields `<task_id>!sampled`:
which rows run is not knowable here, so the publication scrub treats it as inconclusive.
A task whose `skip` is true yields nothing: coder-eval skips it unless the run passes
`--include-skipped`, which run-coder-eval.yml never does, so it produces no result to expect.
`skip` is read the way coder-eval's `skip: bool` (a lax Pydantic v2 field) reads it, so a
quoted `"false"` still runs; a value Pydantic would reject fails here, naming the file.
"""

from __future__ import annotations

import json
import pathlib
import sys

import yaml

# Pydantic v2's lax str -> bool table (case-insensitive, no whitespace stripping).
_TRUE = {"1", "on", "t", "true", "y", "yes"}
_FALSE = {"0", "off", "f", "false", "n", "no"}


def parse_skip(value: object, path: pathlib.Path) -> bool:
    """`skip` as coder-eval's `skip: bool` field parses it; ValueError where it would refuse."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, bytes):  # YAML `!!binary`; Pydantic decodes it as UTF-8, then reads it as a str
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"{path}: `skip: {value!r}` is not a boolean coder-eval accepts") from None
    if isinstance(value, str) and value.lower() in _TRUE | _FALSE:
        return value.lower() in _TRUE
    raise ValueError(f"{path}: `skip: {value!r}` is not a boolean coder-eval accepts")


def ids_for(path: pathlib.Path) -> list[str]:
    task = yaml.safe_load(path.read_text(encoding="utf-8"))
    task_id = str(task["task_id"])
    if parse_skip(task.get("skip", False), path):
        return []
    dataset = task.get("dataset")
    if dataset is None:
        return [task_id]
    if dataset.get("sample_per_stratum") is not None:
        return [f"{task_id}!sampled"]
    if dataset.get("rows") is not None:
        rows = list(dataset["rows"])
    else:
        rows = []
        for rel in dataset["paths"]:
            lines = (path.parent / rel).read_text(encoding="utf-8").splitlines()
            rows.extend(json.loads(line) for line in lines if line.strip())
    field = dataset.get("id_field", "id")
    return [f"{task_id}/{row[field]}" for row in rows]


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        ids = ids_for(pathlib.Path(arg))
        if ids:
            print("\n".join(ids))
