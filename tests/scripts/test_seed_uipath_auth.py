"""seed-uipath-auth.sh: each container gets a private copy of the login, never the host's own."""

from __future__ import annotations

import base64
import json
import os
import pathlib
import stat
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "tests/docker/seed-uipath-auth.sh"
LOGIN = "UIPATH_ACCESS_TOKEN=not-a-real-token\nUIPATH_URL=https://x\n"


def _host(tmp_path):
    src = tmp_path / "host" / ".uipath"
    src.mkdir(parents=True)
    (src / ".auth").write_text(LOGIN, encoding="utf-8")
    (src / "config.json").write_text("{}", encoding="utf-8")
    src.chmod(0o755)
    return src


def _run(*args, sync_seconds="0", home=None):
    env = {**os.environ, "SEED_UIPATH_AUTH_SYNC_SECONDS": sync_seconds}
    if home is not None:
        env["HOME"] = str(home)
    return subprocess.run(["sh", str(SCRIPT), *map(str, args)], capture_output=True, text=True, timeout=30, env=env)


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def test_copies_the_login_owner_only(tmp_path):
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    assert _run(src, dst).returncode == 0
    assert (dst / ".auth").read_text(encoding="utf-8") == LOGIN
    assert (dst / "config.json").exists()
    assert _mode(dst) == 0o700 and _mode(dst / ".auth") & 0o077 == 0


def test_default_destination_is_the_home_login(tmp_path):
    """uip refuses a walked-up .uipath/.auth it did not save (CA-296), so the copy must be the home login."""
    src, home = _host(tmp_path), tmp_path / "home"
    home.mkdir()
    assert _run(src, home=home).returncode == 0
    assert (home / ".uipath" / ".auth").read_text(encoding="utf-8") == LOGIN


def test_changing_the_copy_leaves_the_host_login_alone(tmp_path):
    # What the CLI does on a credentials save: tighten the directory and rewrite .auth.
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    assert _run(src, dst).returncode == 0
    (dst / ".auth").write_text("UIPATH_ACCESS_TOKEN=rotated\n", encoding="utf-8")
    dst.chmod(0o700)
    assert _mode(src) == 0o755
    assert (src / ".auth").read_text(encoding="utf-8") == LOGIN


def test_a_missing_login_fails_and_creates_nothing(tmp_path):
    src, dst = tmp_path / "empty", tmp_path / "container" / ".uipath"
    src.mkdir()
    result = _run(src, dst)
    assert result.returncode == 1 and "no login" in result.stderr
    assert not dst.exists()


def test_an_existing_destination_is_not_overwritten(tmp_path):
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    dst.mkdir(parents=True)
    (dst / ".auth").write_text("UIPATH_ACCESS_TOKEN=other\n", encoding="utf-8")
    assert _run(src, dst).returncode == 1
    assert (dst / ".auth").read_text(encoding="utf-8") == "UIPATH_ACCESS_TOKEN=other\n"


def test_an_existing_home_without_a_login_is_seeded(tmp_path):
    # The image build runs uip as root, so /root/.uipath holds a cache but no login.
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    (dst / "cache").mkdir(parents=True)
    (dst / "cache" / "library").write_text("kept", encoding="utf-8")
    dst.chmod(0o755)
    assert _run(src, dst).returncode == 0
    assert (dst / ".auth").read_text(encoding="utf-8") == LOGIN
    assert (dst / "cache" / "library").read_text(encoding="utf-8") == "kept"
    assert _mode(dst) == 0o700 and _mode(dst / ".auth") & 0o077 == 0


def test_a_linked_destination_is_refused(tmp_path):
    # Following the link would put the login in a directory this container may not own.
    src, shared, dst = _host(tmp_path), tmp_path / "shared", tmp_path / "home.uipath"
    shared.mkdir()
    dst.symlink_to(shared, target_is_directory=True)
    assert _run(src, dst).returncode == 1
    assert not any(shared.iterdir())


def test_the_script_is_executable_in_git():
    # The image installs it with COPY --chmod=0755; the bit here keeps a local run working too.
    assert os.access(SCRIPT, os.X_OK)


def _jwt(name: str) -> str:
    claims = base64.urlsafe_b64encode(json.dumps({"exp": time.time() + 3600, "n": name}).encode()).decode().rstrip("=")
    return f"h.{claims}.s"


def _login(token: str, tenant: str = "t1") -> str:
    return (
        f"UIPATH_ACCESS_TOKEN={token}\nUIPATH_REFRESH_TOKEN=refresh-{token}\nUIPATH_URL=https://x\n"
        f"UIPATH_ORGANIZATION_NAME=o\nUIPATH_ORGANIZATION_ID=oid\nUIPATH_TENANT_NAME=tn\nUIPATH_TENANT_ID={tenant}\n"
    )


def _seeded(tmp_path, token):
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    (src / ".auth").write_text(_login(token), encoding="utf-8")
    assert _run(src, dst).returncode == 0
    return src, dst


def _value(path, key):
    lines = path.read_text(encoding="utf-8").splitlines()
    return next((line.partition("=")[2] for line in lines if line.startswith(key + "=")), None)


def test_no_refresh_token(tmp_path):
    # Without one, `uip` in the container cannot mint a token the host's issued-tokens record lacks.
    _, dst = _seeded(tmp_path, "first")
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") == "first"
    assert _value(dst / ".auth", "UIPATH_REFRESH_TOKEN") is None


def test_sync_access_token_only(tmp_path):
    src, dst = _seeded(tmp_path, "first")
    with (dst / ".auth").open("a", encoding="utf-8") as handle:
        handle.write("UIPATH_LOCAL_ONLY=kept\n")
    (src / ".auth").write_text(_login("second"), encoding="utf-8")
    assert _run("--sync-once", src, dst).returncode == 0
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") == "second"
    assert _value(dst / ".auth", "UIPATH_REFRESH_TOKEN") is None
    assert _value(dst / ".auth", "UIPATH_LOCAL_ONLY") == "kept"
    assert _mode(dst / ".auth") & 0o077 == 0


def test_sync_skips_tenant_logout(tmp_path):
    src, dst = _seeded(tmp_path, "first")
    (src / ".auth").write_text(_login("second", tenant="t2"), encoding="utf-8")
    assert _run("--sync-once", src, dst).returncode == 0
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") == "first"

    (dst / ".auth").write_text("UIPATH_URL=https://x\nUIPATH_TENANT_ID=t2\n", encoding="utf-8")
    assert _run("--sync-once", src, dst).returncode == 0
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") is None


def test_sync_waits_for_cli_lock(tmp_path):
    # `uip logout` holds .auth.lock while it removes .auth. A sync in that window must not
    # restore the old login, neither while the lock is held nor after logout releases it.
    src, dst = _seeded(tmp_path, "first")
    (src / ".auth").write_text(_login("second"), encoding="utf-8")
    lock = dst / ".auth.lock"
    lock.write_text("cli-owner", encoding="utf-8")
    assert _run("--sync-once", src, dst).returncode == 0
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") == "first"
    assert lock.read_text(encoding="utf-8") == "cli-owner"

    (dst / ".auth").unlink()
    lock.unlink()
    assert _run("--sync-once", src, dst).returncode == 0
    assert not (dst / ".auth").exists() and not lock.exists()


def test_sync_reclaims_stale_lock(tmp_path):
    # A `uip` killed while it held the lock stops touching it; after 15s it is abandoned.
    src, dst = _seeded(tmp_path, "first")
    (src / ".auth").write_text(_login("second"), encoding="utf-8")
    lock = dst / ".auth.lock"
    lock.write_text("dead-cli-owner", encoding="utf-8")
    os.utime(lock, (time.time() - 16, time.time() - 16))
    assert _run("--sync-once", src, dst).returncode == 0
    assert _value(dst / ".auth", "UIPATH_ACCESS_TOKEN") == "second"
    assert not lock.exists()


def test_grader_token_rotation(tmp_path):
    sys.path.insert(0, str(REPO / "tests/tasks/uipath-maestro-bpmn/_shared"))
    import uip_auth

    first, second = _jwt("first"), _jwt("second")
    src, dst = _host(tmp_path), tmp_path / "container" / ".uipath"
    (src / ".auth").write_text(_login(first), encoding="utf-8")
    loop = _run(src, dst, sync_seconds="1")
    assert loop.returncode == 0
    try:
        read = lambda: uip_auth.grader_env({}, candidates=(str(dst / ".auth"),))["UIPATH_CLI_AUTH_TOKEN"]
        assert read() == first
        (src / ".auth").write_text(_login(second), encoding="utf-8")
        deadline = time.time() + 10
        while read() != second and time.time() < deadline:
            time.sleep(0.2)
        assert read() == second
    finally:
        # The loop ends once the copy is gone.
        for child in dst.iterdir():
            child.unlink()
        dst.rmdir()


WRAPPER = REPO / "tests/scripts/with-uipath-seed.py"


def test_host_seed_is_private_filtered_and_tracks_rotation(tmp_path):
    src = _host(tmp_path)
    src.chmod(0o700)
    auth = src / ".auth"
    auth.chmod(0o600)
    (src / ".auth.bak").write_text(_login("backup"), encoding="utf-8")

    def rotate(token):
        auth.write_text(_login(token) + "UIPATH_UNRELATED=private\n", encoding="utf-8")

    def filtered(token):
        return _login(token).replace(f"UIPATH_REFRESH_TOKEN=refresh-{token}\n", "")

    rotate("first")
    # Stand in for coder-eval. Report only the mount path and wait for EOF.
    child = "import os, sys; print(os.environ['UIPATH_AUTH_SEED'], flush=True); sys.stdin.read(); sys.exit(7)"
    with subprocess.Popen(
        [sys.executable, str(WRAPPER), sys.executable, "-c", child],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={**os.environ, "HOME": str(src.parent)}, umask=0o077,
    ) as process:
        try:
            line = process.stdout.readline().strip()
            assert line
            seed = pathlib.Path(line)
            assert _mode(seed.parent) == 0o700
            assert _mode(seed) == 0o755
            assert list(seed.iterdir()) == [seed / ".auth"]
            assert _mode(seed / ".auth") == 0o644
            assert (seed / ".auth").read_text(encoding="utf-8") == filtered("first")
            dst = tmp_path / "container" / ".uipath"
            assert _run(seed, dst).returncode == 0
            assert (dst / ".auth").read_text(encoding="utf-8") == filtered("first")

            rotate("second==")
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                assert list(seed.iterdir()) == [seed / ".auth"]
                content = (seed / ".auth").read_text(encoding="utf-8")
                if content == filtered("second=="):
                    break
                assert content == filtered("first")
                time.sleep(0.1)
            assert content == filtered("second==")
            assert _mode(seed / ".auth") == 0o644
            assert _run("--sync-once", seed, dst).returncode == 0
            assert (dst / ".auth").read_text(encoding="utf-8") == filtered("second==")
            assert _mode(src) == 0o700 and _mode(auth) == 0o600
            assert auth.read_text(encoding="utf-8") == _login("second==") + "UIPATH_UNRELATED=private\n"
        finally:
            stdout, stderr = process.communicate(timeout=10)
        assert stdout == stderr == ""
        assert process.returncode == 7
        assert not seed.parent.exists()


def test_host_seed_rejects_incomplete_login_without_running_or_logging(tmp_path):
    src = _host(tmp_path)
    result = subprocess.run(
        [sys.executable, str(WRAPPER), sys.executable, "-c", "print('unexpected launch')"],
        env={**os.environ, "HOME": str(src.parent)}, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert "No complete tenant login" in result.stderr
    assert "not-a-real-token" not in result.stderr
