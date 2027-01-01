"""The verdicts of verdicts.json against the ones named: check_verdicts.py TEST=VERDICT..."""
import json
import sys
from pathlib import Path

given = {k.removesuffix(".log"): str(v).lower() for k, v in json.loads(Path("verdicts.json").read_text(encoding="utf-8-sig")).items()}
wrong = [f"{name}: {given.get(name, 'missing')}, not {want}" for name, want in (a.split("=") for a in sys.argv[1:]) if given.get(name) != want]
sys.exit(f"FAIL: {'; '.join(wrong)}" if wrong else print("OK"))
