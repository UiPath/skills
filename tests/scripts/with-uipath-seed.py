"""Run a local Docker experiment with a temporary, access-token-only login."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROUTING = (
    "UIPATH_URL",
    "UIPATH_ORGANIZATION_NAME",
    "UIPATH_ORGANIZATION_ID",
    "UIPATH_TENANT_NAME",
    "UIPATH_TENANT_ID",
)
FIELDS = ("UIPATH_ACCESS_TOKEN", *ROUTING)


def read_login(path: Path) -> dict[str, str] | None:
    login = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if key in FIELDS:
                if key in login or not sep or not value.strip():
                    return None
                login[key] = value
    except (OSError, UnicodeError):
        return None
    return login if len(login) == len(FIELDS) else None


def publish(seed: Path, login: dict[str, str]) -> None:
    # Stage outside the mount. Readers always see one complete .auth.
    pending = seed.parent / "pending"
    pending.write_text("".join(f"{key}={login[key]}\n" for key in FIELDS), encoding="utf-8")
    pending.chmod(0o644)
    pending.replace(seed / ".auth")


def run(command: list[str]) -> int:
    source = Path.home() / ".uipath" / ".auth"
    login = read_login(source)
    if not login:
        sys.exit("No complete tenant login in ~/.uipath/.auth. Run uip login on the host first.")

    # Docker VMs may not share /tmp. Put a 0700 parent under HOME. Only its child is
    # mounted, readable by container root without DAC_OVERRIDE or DAC_READ_SEARCH.
    with tempfile.TemporaryDirectory(prefix=".uipath-eval-", dir=Path.home()) as private:
        seed = Path(private) / "seed"
        seed.mkdir()
        seed.chmod(0o755)
        publish(seed, login)
        child = subprocess.Popen(command, env={**os.environ, "UIPATH_AUTH_SEED": str(seed)})
        try:
            while True:
                try:
                    return child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    current = read_login(source)
                    # Retry a missing or incomplete save. Never follow a tenant switch.
                    if current and current != login and all(current[k] == login[k] for k in ROUTING):
                        publish(seed, current)
                        login = current
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


def stop(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python3 with-uipath-seed.py COMMAND [ARG ...]")
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        sys.exit(run(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
