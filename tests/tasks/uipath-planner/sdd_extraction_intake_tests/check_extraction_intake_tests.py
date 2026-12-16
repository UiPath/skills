#!/usr/bin/env python3
"""Checks that an SDD's testing section covers the extraction model and the intake (MW-34)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()

MODEL = {
    "the 60 sample invoices": r"\b60\b",
    "the 97% accuracy target": r"\b97\s*%|\b0\.97\b",
    "who supplies the samples (the AP lead)": r"AP lead",
}
INTAKE = {
    "an email with several attachments": r"(several|multiple|two|more than one|many)\b[^.|\n]{0,40}attachments?|attachments?[^.|\n]{0,40}\b(several|multiple|two|more than one)",
    "a file of a type it does not read": r"unsupported|not supported|does not read|cannot read|unreadable|wrong (file )?(type|format)|other (file )?(type|format)|non-PDF|\.(docx|zip|xlsx|png|jpg|txt)\b",
    "an automatic reply": r"auto(matic)?[- ]?repl|out[- ]of[- ]office",
    "a message with nothing to process": r"no attachments?|without (an |any )?attachments?|nothing to process|empty (e-?mail|message)",
    "a download or a save that fails": r"(download|save|saving|upload|bucket)[^.|\n]{0,60}(fail|error|unavailable)|(fail|error)[^.|\n]{0,60}(download|save|saving|bucket)",
}

failures = [label for label, pattern in MODEL.items() if not re.search(pattern, text, re.I)]
missed = [label for label, pattern in INTAKE.items() if not re.search(pattern, text, re.I)]
# One intake scenario may be worded past these patterns; two missing is a gap.
if len(missed) > 1:
    failures += missed

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK" + (f" (not matched: {missed[0]})" if missed else ""))
