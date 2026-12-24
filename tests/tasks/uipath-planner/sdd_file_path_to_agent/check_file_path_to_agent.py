#!/usr/bin/env python3
"""Checks that an agent SDD carries the files it reads to the agent (MW-228)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()


def section(title):
    match = re.search(rf"^#{{2,4}} {title}\s*$(.*?)(?=^#{{1,3}} |\Z)", text, re.M | re.S | re.I)
    return match.group(1) if match else None


inputs, tools, assumptions = section("Inputs"), section("Tools"), section("Build Assumptions")
FILE = r"\b(files?|attachments?|documents?|pdfs?)\b"
failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


def rows(body):
    return [line for line in (body or "").splitlines() if line.lstrip().startswith("|")]


need("an Inputs subsection", inputs is not None)
need("a Tools subsection", tools is not None)
need("a Build Assumptions subsection", assumptions is not None)
need("an input that is the files, not only the email's text", any(re.search(FILE, r, re.I) for r in rows(inputs)[2:]))
need("the file input as a list (one or more PDFs)", re.search(r"\b(list|array|collection|one or more|each|every|all)\b|\[\]", inputs or "", re.I))
need("a tool that reads the files", any(re.search(FILE, r, re.I) and re.search(r"\b(read|open|analy[sz]e|extract|load|download)", r, re.I) for r in rows(tools)[2:]))
need(
    "a Build Assumption that the agent's identity can open the saved file",
    any(re.search(FILE, r, re.I) and re.search(r"identity|robot account|runs as|permission|access|can (open|read)", r, re.I) for r in rows(assumptions)[2:]),
)
need(
    "a Build Assumption about the file's format (scanned PDF)",
    any(re.search(r"scan|pdf|format|image|ocr", r, re.I) for r in rows(assumptions)[2:]),
)

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
