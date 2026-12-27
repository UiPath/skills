"""TEST ONLY, not for main: prints the log of the skill's scripts, and always fails so that it is kept."""
import sys
from pathlib import Path

log = Path("/tmp/one-loop-rounds.jsonl")
for line in log.read_text(encoding="utf-8").splitlines() if log.is_file() else []:
    print(f"ROUNDLOG change-{sys.argv[1]} {line[:1500]}")
print("stderr: MADE change-" + sys.argv[1])
sys.exit(1)
