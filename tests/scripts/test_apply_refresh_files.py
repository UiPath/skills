"""scripts/apply-refresh-files.py: the refresh publish jobs' only way to take files from an untrusted build [CA-188]."""

import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("apply_refresh_files", REPO_ROOT / "scripts" / "apply-refresh-files.py")
apply = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(apply)

ALLOWED = ["assets/snap.json", "tests/scripts/ratchet.json"]


@pytest.fixture
def dirs(tmp_path):
    art, repo = tmp_path / "art", tmp_path / "repo"
    (repo / "assets").mkdir(parents=True)
    (repo / "assets" / "snap.json").write_text("old\n")
    art.mkdir()
    return art, repo


def _put(art, rel, text="new\n"):
    path = art / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _run(art, repo, *extra):
    argv = ["--from", str(art), "--repo", str(repo), *extra]
    for a in ALLOWED:
        argv += ["--allow", a]
    return apply.main(argv)


def test_allowed_files_are_copied_and_listed(dirs, capsys):
    art, repo = dirs
    _put(art, "assets/snap.json")
    _put(art, "tests/scripts/ratchet.json", "r\n")
    assert _run(art, repo) == 0
    assert capsys.readouterr().out.split() == sorted(ALLOWED)
    assert (repo / "assets/snap.json").read_text() == "new\n"
    assert (repo / "tests/scripts/ratchet.json").read_text() == "r\n"


def test_an_allowed_path_the_artifact_lacks_is_not_an_error(dirs, capsys):
    art, repo = dirs
    _put(art, "assets/snap.json")
    assert _run(art, repo) == 0
    assert capsys.readouterr().out.split() == ["assets/snap.json"]


@pytest.mark.parametrize("rel", ["hooks/session-start.mjs", ".github/workflows/x.yml", "assets/snap.json.bak", "snap.json"])
def test_any_other_path_fails_and_nothing_is_applied(dirs, capsys, rel):
    art, repo = dirs
    _put(art, "assets/snap.json")
    _put(art, rel)
    assert _run(art, repo) == 1
    assert "is not a path this refresh may write" in capsys.readouterr().err
    assert (repo / "assets/snap.json").read_text() == "old\n"
    assert not (repo / rel).exists()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_file_is_refused(dirs, tmp_path, capsys):
    art, repo = dirs
    secret = tmp_path / "secret"
    secret.write_text("key\n")
    (art / "assets").mkdir()
    (art / "assets" / "snap.json").symlink_to(secret)
    assert _run(art, repo) == 1
    assert "is a symlink" in capsys.readouterr().err
    assert (repo / "assets/snap.json").read_text() == "old\n"


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_directory_is_refused(dirs, tmp_path, capsys):
    art, repo = dirs
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "snap.json").write_text("new\n")
    (art / "assets").symlink_to(elsewhere, target_is_directory=True)
    assert _run(art, repo) == 1
    assert "is a symlink" in capsys.readouterr().err


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_target_that_is_a_symlink_is_refused(dirs, tmp_path, capsys):
    art, repo = dirs
    outside = tmp_path / "outside.json"
    outside.write_text("x\n")
    (repo / "assets" / "snap.json").unlink()
    (repo / "assets" / "snap.json").symlink_to(outside)
    _put(art, "assets/snap.json")
    assert _run(art, repo) == 1
    assert outside.read_text() == "x\n"


def test_a_missing_artifact_directory_fails(tmp_path, capsys):
    assert apply.main(["--from", str(tmp_path / "none"), "--repo", str(tmp_path), "--allow", "a"]) == 1


def test_the_allowlist_can_come_from_a_file(dirs, tmp_path, capsys):
    art, repo = dirs
    _put(art, "assets/snap.json")
    allow = tmp_path / "allow.txt"
    allow.write_text("assets/snap.json\n\n")
    assert apply.main(["--from", str(art), "--repo", str(repo), "--allow-file", str(allow)]) == 0
    assert capsys.readouterr().out.split() == ["assets/snap.json"]


def test_an_empty_allowlist_is_refused(dirs):
    art, repo = dirs
    with pytest.raises(SystemExit):
        apply.main(["--from", str(art), "--repo", str(repo)])


@pytest.mark.parametrize("change", ["invalid verb", "higher ceiling", "extra exception", "rekey"])
def test_catalog_refresh_checks_content_before_copying(dirs, change):
    art, repo = dirs
    catalog = "assets/uip-catalog-snapshot.json"
    ratchet = "tests/scripts/studioweb-browser-commands.json"
    snapshot = json.loads((REPO_ROOT / catalog).read_text())
    rule = {"allow": [], "ceiling": {"rpa": 1}}
    _put(repo, catalog, json.dumps(snapshot))
    _put(repo, ratchet, json.dumps({"skill": rule}))
    if change == "invalid verb":
        snapshot["verbs"].insert(0, "a\nverb")
    if change == "extra exception":
        rule["allow"].append({"file": "a.md", "command": "rpa", "reason": "new"})
    rule["ceiling"] = {"rpa pack": 2 if change == "higher ceiling" else 1}
    _put(art, catalog, json.dumps(snapshot))
    _put(art, ratchet, json.dumps({"skill": rule}))
    result = _run(art, repo, "--allow", catalog, "--allow", ratchet)
    assert result == (0 if change == "rekey" else 1)
    assert ("rpa pack" in (repo / ratchet).read_text()) == (change == "rekey")


@pytest.mark.parametrize("change", ["command", "extra field", "ceiling"])
def test_browser_refresh_cannot_reassign_existing_permissions(dirs, change):
    art, repo = dirs
    path = "tests/scripts/studioweb-browser-commands.json"
    entry = {"command": "login", "file": "a.md", "reason": "example"}
    rule = {"allow": [entry], "ceiling": {"rpa": 1}}
    original = _put(repo, path, json.dumps({"skill": rule})).read_text()
    if change == "ceiling":
        rule["ceiling"] = {"rpa build": 1}
    else:
        entry[change] = "rpa build"
    _put(art, path, json.dumps({"skill": rule}))
    assert _run(art, repo, "--allow", path) == 1
    assert (repo / path).read_text() == original
