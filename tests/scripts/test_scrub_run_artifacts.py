"""scrub-run-artifacts.py publishes only allow-listed, token-free, structured results."""

from __future__ import annotations

import gzip
import importlib.util
import json
import os
import pathlib
import random
import re
import time
import zipfile

import pytest

SPEC = importlib.util.spec_from_file_location(
    "scrub", pathlib.Path(__file__).resolve().parents[2] / ".github/scripts/scrub-run-artifacts.py"
)
scrub_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scrub_mod)

TOKEN = "eyJsynthetic.token.value-0123456789abcdefgh"
NASTY = 'cred"<&>\\/-0123456789abcdefghijklmnop'  # needs JSON and HTML escaping


def _task(task_id="t", status="SUCCESS", **extra):
    base = {
        "task_id": task_id, "variant_id": "default", "final_status": status, "weighted_score": 1.0,
        "duration_seconds": 3.5, "iteration_count": 1,
        "success_criteria_results": [
            {"result_kind": "x", "criterion_type": "run_command", "description": "checks <b>it</b>", "score": 1.0,
             "details": f"stdout: {NASTY}", "error": NASTY, "evaluation_status": "ok", "pass_threshold": 1.0, "gating": True}
        ],
        "iterations": [{"agent_output": NASTY, "messages": [{"text": NASTY}]}],
        "pre_run_results": [{"stdout": NASTY}],
        "error_message": NASTY,
    }
    base.update(extra)
    return base


def _env(tmp_path, monkeypatch, issued=(TOKEN,)):
    runner = tmp_path / "runner"
    runner.mkdir()
    (runner / "issued-tokens").write_text("\n".join(issued), encoding="utf-8")
    monkeypatch.setenv("RUNNER_TEMP", str(runner))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    run = tmp_path / "runs"
    run.mkdir()
    (run / "run.json").write_text("{}", encoding="utf-8")
    return run


def _put_task(run, name="t", rep="00", **kw):
    d = run / "default" / name / rep
    d.mkdir(parents=True)
    (d / "task.json").write_text(json.dumps(_task(name, **kw)), encoding="utf-8")
    (d / "task.html").write_text(f"<pre>{NASTY}</pre>", encoding="utf-8")
    (d / "task.log").write_text("log", encoding="utf-8")
    return d


def _names(run):
    return sorted(p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file())


def test_only_the_allow_list_survives(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run)
    for rel in ("run.json", "run.md", "experiment.json", "default/variant.json"):
        (run / rel).write_text("{}", encoding="utf-8")
    (task / "artifacts").mkdir()
    (task / "artifacts" / "task.json").write_text("{}", encoding="utf-8")
    (task / "artifacts" / "env.txt").write_text(TOKEN, encoding="utf-8")
    (task / "transcript.jsonl").write_text("{}", encoding="utf-8")
    (task.parent / "xx").mkdir()
    (task.parent / "xx" / "task.json").write_text("{}", encoding="utf-8")  # non-numeric replicate
    (run / "default" / "x").mkdir()
    (run / "default" / "x" / "task.json").write_text("{}", encoding="utf-8")  # wrong depth
    (run / "notes.txt").write_text("x", encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids", "t"]) == 0
    assert _names(run) == sorted(
        ["run.json", "run.md", "experiment.json", "default/variant.json"]
        + [f"default/t/00/{n}" for n in ("task.json", "task.log", "task.html")]
    )


def test_task_reports_are_rebuilt_from_structured_fields(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run)
    assert scrub_mod.main(["x", str(run)]) == 0
    published = json.loads((task / "task.json").read_text(encoding="utf-8"))
    page = (task / "task.html").read_text(encoding="utf-8")
    assert published["final_status"] == "SUCCESS" and published["success_criteria_results"][0]["score"] == 1.0
    assert set(published["success_criteria_results"][0]) == set(scrub_mod._CRITERION_FIELDS)
    for forbidden in ("iterations", "pre_run_results", "error_message"):
        assert forbidden not in published
    blob = json.dumps(published) + page
    for form in (NASTY, json.dumps(NASTY)[1:-1], __import__("html").escape(NASTY)):
        assert form not in blob
    assert "&lt;b&gt;it&lt;/b&gt;" in page and "checks <b>" not in page  # rendered escaped


def test_issued_and_env_secrets_are_replaced_in_kept_files(tmp_path, monkeypatch):
    old = "eyJolder.rotated.token-0123456789abcdefghij"
    run = _env(tmp_path, monkeypatch, issued=(old, TOKEN))
    monkeypatch.setenv("UIPATH_BOT_PASSWORD", "hunter2-password")
    (run / "run.md").write_text(f"{old} {TOKEN} hunter2-password", encoding="utf-8")
    task = _put_task(run, description_token=1)
    (task / "task.log").write_text(f"{TOKEN}", encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 0
    assert (run / "run.md").read_text(encoding="utf-8") == "*** *** ***"
    assert (task / "task.log").read_text(encoding="utf-8") == "***"


def test_token_only_in_the_auth_file_is_replaced(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch, issued=("a" * 30,))
    auth = tmp_path / "home" / ".uipath"
    auth.mkdir(parents=True)
    refresh = "refresh-token-0123456789abcdefghijklmnop"
    (auth / ".auth").write_text(f"UIPATH_ACCESS_TOKEN={TOKEN}\nUIPATH_REFRESH_TOKEN={refresh}\n", encoding="utf-8")
    (run / "run.md").write_text(f"{TOKEN} {refresh}", encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 0
    assert (run / "run.md").read_text(encoding="utf-8") == "*** ***"


def test_non_text_optional_files_are_withheld(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    with zipfile.ZipFile(run / "experiment.html", "w") as z:
        z.writestr("a", TOKEN)
    (run / "run.md").write_bytes(b"\xff" + TOKEN.encode())
    (run / "experiment.md").write_bytes(b"\xff\xfe" + TOKEN.encode("utf-16-le"))
    (run / "experiment.log").write_bytes(gzip.compress(TOKEN.encode()))
    assert scrub_mod.main(["x", str(run)]) == 0
    assert _names(run) == ["run.json"]


@pytest.mark.parametrize("name", ["run.json", "task.json"])
def test_unreadable_required_result_makes_the_run_incomplete(tmp_path, monkeypatch, name):
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run)
    (run / "run.json").write_text("{}", encoding="utf-8")
    victim = run / name if name == "run.json" else task / name
    victim.write_bytes(gzip.compress(b"{}"))
    assert scrub_mod.main(["x", str(run), "--expect-ids", "t"]) == 1
    assert _names(run) == []


def _expect(tmp_path, monkeypatch, tasks, ids, variants=("default",)):
    tmp_path.mkdir(parents=True, exist_ok=True)
    run = _env(tmp_path, monkeypatch)
    for variant in variants:
        for name in tasks:  # a dataset row `a/1` lands at <variant>/a/1/00, as coder-eval lays it out
            d = run / variant / name / "00"
            d.mkdir(parents=True)
            (d / "task.json").write_text(json.dumps(_task(name)), encoding="utf-8")
    return scrub_mod.main(["x", str(run), "--expect-ids", ids]), run


def test_exact_task_identities_are_required(tmp_path, monkeypatch):
    rc, run = _expect(tmp_path / "a", monkeypatch, ["a-1", "a-2"], "a/1 b")  # not the scheduled row or task
    assert rc == 1 and _names(run) == []
    rc, run = _expect(tmp_path / "b", monkeypatch, ["a/1", "a/2", "b"], "a/1 a/2 b")  # dataset fan-out, every row
    assert rc == 0 and (run / "default/a/1/00/task.json").is_file()
    rc, _ = _expect(tmp_path / "c", monkeypatch, ["a", "b", "zzz"], "a b")  # a result nobody scheduled
    assert rc == 1
    rc, _ = _expect(tmp_path / "e", monkeypatch, ["a/1"], "a")  # a row of a task nobody scheduled as a dataset
    assert rc == 1


def test_a_partial_dataset_is_not_a_pass(tmp_path, monkeypatch):
    rc, run = _expect(tmp_path / "a", monkeypatch, ["a/1"], "a/1 a/2 a/3 a/4 a/5")  # 1 of 5 rows ran
    assert rc == 1 and _names(run) == []
    rc, _ = _expect(tmp_path / "b", monkeypatch, ["a/1", "a/2"], "a/1 a/2 a/3")
    assert rc == 1
    rc, _ = _expect(tmp_path / "c", monkeypatch, ["a/1", "a/2", "a/3", "a/4", "a/5"], "a/1 a/2 a/3 a/4 a/5")
    assert rc == 0


def test_a_sampled_dataset_is_inconclusive(tmp_path, monkeypatch):
    rc, run = _expect(tmp_path, monkeypatch, ["a/1", "a/2"], "a!sampled")
    assert rc == 1 and _names(run) == []


def test_every_variant_must_cover_every_task(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    assert scrub_mod.allowed(pathlib.PurePosixPath("default/s/row-1/00/task.json"))
    assert not scrub_mod.allowed(pathlib.PurePosixPath("default/s/row-1/x/00/task.json"))
    for bad in ("default/s/row/x/task.json", "default/artifacts/row/00/task.json", "default/s/row/00/x.json"):
        assert not scrub_mod.allowed(pathlib.PurePosixPath(bad)), bad
    for variant, names in (("v1", ["a", "b"]), ("v2", ["a"])):
        for name in names:
            d = run / variant / name / "00"
            d.mkdir(parents=True)
            (d / "task.json").write_text(json.dumps(_task(name)), encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids", "a b"]) == 1


@pytest.mark.parametrize("manifest", [None, "{not json", "[]", "null"])
def test_a_readable_run_manifest_is_required(tmp_path, monkeypatch, manifest):
    run = _env(tmp_path, monkeypatch)
    _put_task(run)
    if manifest is None:
        (run / "run.json").unlink()
    else:
        (run / "run.json").write_text(manifest, encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids", "t"]) == 1
    assert _names(run) == []


def test_secrets_are_redacted_before_json_and_html_escaping(tmp_path, monkeypatch):
    monkeypatch.setenv("UIPATH_BOT_PASSWORD", NASTY)
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run, description_token=1)
    raw = json.loads((task / "task.json").read_text(encoding="utf-8"))
    raw["success_criteria_results"][0]["description"] = f"password {NASTY}"
    raw["model_used"] = NASTY
    (task / "task.json").write_text(json.dumps(raw), encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids", "t"]) == 0
    blob = (task / "task.json").read_text(encoding="utf-8") + (task / "task.html").read_text(encoding="utf-8")
    for form in (NASTY, json.dumps(NASTY)[1:-1], __import__("html").escape(NASTY), __import__("html").escape(json.dumps(NASTY)[1:-1])):
        assert form not in blob
    assert "password ***" in blob


def test_bad_arguments_still_fail_with_the_fixed_message(tmp_path, monkeypatch, capsys):
    run = _env(tmp_path, monkeypatch)
    (run / "run.md").write_text("x", encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids"]) == 1
    assert list(run.iterdir()) == [] and "withheld" in capsys.readouterr().out


def test_incomplete_task_record_fails_closed(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run)
    (task / "task.json").write_text("{}", encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 1


def test_symlinks_and_fifos_are_removed_unopened(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    (tmp_path / "outside").mkdir()
    (run / "experiment.html").symlink_to(tmp_path / "outside")
    (run / "run.md").symlink_to(tmp_path / "nowhere")
    os.mkfifo(run / "experiment.json")
    assert scrub_mod.main(["x", str(run)]) == 0
    assert _names(run) == ["run.json"] and (tmp_path / "outside").is_dir() and not (run / "experiment.json").exists()


def test_error_wipes_everything_with_a_fixed_message(tmp_path, monkeypatch, capsys):
    run = _env(tmp_path, monkeypatch)
    (run / "run.json").write_text(TOKEN, encoding="utf-8")
    monkeypatch.setattr(scrub_mod, "scrub", lambda *_a: (_ for _ in ()).throw(OSError("disk /secret/path")))
    assert scrub_mod.main(["x", str(run)]) == 1
    assert list(run.iterdir()) == []
    out = capsys.readouterr().out
    assert TOKEN not in out and "/secret/path" not in out and "withheld" in out


def test_wipe_is_best_effort_and_still_prints_the_fixed_message(tmp_path, monkeypatch, capsys):
    run = _env(tmp_path, monkeypatch)
    (run / "run.json").write_text(TOKEN, encoding="utf-8")
    monkeypatch.setattr(scrub_mod, "scrub", lambda *_a: (_ for _ in ()).throw(OSError("x")))
    real = pathlib.Path.unlink

    def deny(self, *a, **k):
        raise PermissionError(str(self))

    monkeypatch.setattr(pathlib.Path, "unlink", deny)
    assert scrub_mod.main(["x", str(run)]) == 1
    monkeypatch.setattr(pathlib.Path, "unlink", real)
    assert "withheld" in capsys.readouterr().out


def test_survivor_is_caught_by_the_verify_pass(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    (run / "run.md").write_text(TOKEN, encoding="utf-8")
    monkeypatch.setattr(pathlib.Path, "write_bytes", lambda self, data: len(data))
    assert scrub_mod.main(["x", str(run)]) == 1
    assert list(run.iterdir()) == []


UNRECORDED_JWT = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJzeW50aGV0aWMifQ.c2lnbmF0dXJlLXZhbHVl"
EMAIL = "jane.doe@example.org"


def test_unrecorded_jwts_and_emails_are_masked_in_every_kept_file(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    (run / "run.md").write_text(f"token {UNRECORDED_JWT} owner {EMAIL}", encoding="utf-8")
    task = _put_task(run, success_criteria_results=[{"description": f"license for {EMAIL}", "score": 1.0}])
    (task / "task.log").write_text(
        f"no Enabled connection ({EMAIL}=Failed, john.roe@mail.example.com=Failed)\n"
        f'{{"loginStatus":{{"accessToken":"{UNRECORDED_JWT}"}}}}',
        encoding="utf-8",
    )
    assert scrub_mod.main(["x", str(run)]) == 0
    assert (run / "run.md").read_text(encoding="utf-8") == "token *** owner ***"
    assert (task / "task.log").read_text(encoding="utf-8") == (
        'no Enabled connection (***=Failed, ***=Failed)\n{"loginStatus":{"accessToken":"***"}}'
    )
    published = json.loads((task / "task.json").read_text(encoding="utf-8"))
    assert published["success_criteria_results"][0]["description"] == "license for ***"
    assert EMAIL not in (task / "task.html").read_text(encoding="utf-8")


def test_non_identifiers_with_an_at_sign_are_kept(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    text = "npm i @uipath/skills@1.209.0 and uip@1.2.3; header eyJ.only"
    (run / "run.md").write_text(text, encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 0
    assert (run / "run.md").read_text(encoding="utf-8") == text


@pytest.mark.parametrize("survivor", [UNRECORDED_JWT, EMAIL])
def test_a_jwt_or_email_survivor_is_caught_by_the_verify_pass(tmp_path, monkeypatch, survivor):
    run = _env(tmp_path, monkeypatch)
    (run / "run.md").write_text(survivor, encoding="utf-8")
    monkeypatch.setattr(pathlib.Path, "write_bytes", lambda self, data: len(data))
    assert scrub_mod.main(["x", str(run)]) == 1
    assert list(run.iterdir()) == []


# The shapes as plain patterns: what is masked, but quadratic to search on a long run.
_PLAIN_JWT = re.compile(rb"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*")
_PLAIN_EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}")


@pytest.mark.parametrize("text", [
    b"a@b.com.x@c.com",  # the second address starts inside the run the first one ended in
    b"\\neyJhbGciOiJSUzI1.eyJzdWIiOiJ4In0.sig",  # glued to an escaped newline
    b"eyJshort.eyJhbGciOiJSUzI1.eyJzdWIiOiJ4In0.sig",
    b"x eyJeyJhbGciOiJSUzI1.eyJzdWIiOiJ4In0.sig",
])
def test_masks_exactly_what_the_plain_shapes_match(text):
    expected = _PLAIN_EMAIL.sub(b"***", _PLAIN_JWT.sub(b"***", text))
    assert scrub_mod._replace(text, []) == expected
    assert not scrub_mod._has(scrub_mod._EMAIL, expected) and not scrub_mod._has(scrub_mod._JWT, expected)


def test_masks_exactly_what_the_plain_shapes_match_on_random_text():
    rnd = random.Random(0)
    alphabet = b"eyJab1.@-_ %+\nxcom"
    for _ in range(20000):
        text = bytes(rnd.choice(alphabet) for _ in range(rnd.randint(0, 60)))
        assert scrub_mod._replace(text, []) == _PLAIN_EMAIL.sub(b"***", _PLAIN_JWT.sub(b"***", text)), text


@pytest.mark.parametrize("unit", [b"a", b"eyJ", b"a@", b"a.", b"@a."])
def test_a_long_agent_written_run_is_scrubbed_in_linear_time(unit):
    # 2 MB of one of these took the plain shapes hours: each offset rescanned the run.
    text = unit * (2_000_000 // len(unit))
    started = time.monotonic()
    scrub_mod._replace(text, [])
    assert time.monotonic() - started < 10


@pytest.mark.parametrize("issued", [None, "", "\n"])
def test_ci_without_an_issued_token_fails_closed(tmp_path, monkeypatch, issued):
    run = _env(tmp_path, monkeypatch, issued=())
    record = pathlib.Path(os.environ["RUNNER_TEMP"]) / "issued-tokens"
    record.unlink() if issued is None else record.write_text(issued, encoding="utf-8")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    (run / "run.md").write_text("x", encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 1
    assert list(run.iterdir()) == []


def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("USERPROFILE", str(home))  # expanduser on Windows; HOME is set by _env
    return home


def test_no_uipath_login_needs_no_issued_record(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch, issued=())
    _home(tmp_path, monkeypatch)
    (pathlib.Path(os.environ["RUNNER_TEMP"]) / "issued-tokens").unlink()
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", TOKEN)
    _put_task(run)
    (run / "run.md").write_text(f"key {TOKEN}", encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--no-uipath-login"]) == 0
    assert TOKEN not in (run / "run.md").read_text(encoding="utf-8")


def test_no_uipath_login_is_refused_when_a_login_exists(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch, issued=())
    auth = _home(tmp_path, monkeypatch) / ".uipath" / ".auth"
    auth.parent.mkdir(parents=True)
    auth.write_text(f"UIPATH_ACCESS_TOKEN={TOKEN}\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _put_task(run)
    assert scrub_mod.main(["x", str(run), "--no-uipath-login"]) == 1
    assert list(run.iterdir()) == []


def test_publication_disabled_flag_fails_closed(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    (pathlib.Path(os.environ["RUNNER_TEMP"]) / "publication-disabled").write_text("", encoding="utf-8")
    (run / "run.md").write_text("x", encoding="utf-8")
    assert scrub_mod.main(["x", str(run)]) == 1
    assert list(run.iterdir()) == []


def test_a_task_json_must_sit_at_the_path_of_its_own_task_id(tmp_path, monkeypatch):
    run = _env(tmp_path, monkeypatch)
    d = run / "default" / "a" / "00"
    d.mkdir(parents=True)
    (d / "task.json").write_text(json.dumps(_task("a/1")), encoding="utf-8")  # claims to be a row of `a`
    assert scrub_mod.main(["x", str(run), "--expect-ids", "a/1"]) == 1
    assert _names(run) == []


def _spanning(prefix_len):
    return "x" * (scrub_mod._STR_CAP - prefix_len) + TOKEN  # the token straddles the 2000-character cut


@pytest.mark.parametrize("prefix_len", [1, 5, len(TOKEN) // 2, len(TOKEN) - 1])
def test_a_token_spanning_the_truncation_cut_is_redacted_whole(tmp_path, monkeypatch, prefix_len):
    run = _env(tmp_path, monkeypatch)
    task = _put_task(run)
    raw = json.loads((task / "task.json").read_text(encoding="utf-8"))
    raw["error_message"] = raw["model_used"] = _spanning(prefix_len)
    raw["success_criteria_results"][0]["description"] = _spanning(prefix_len)
    (task / "task.json").write_text(json.dumps(raw), encoding="utf-8")
    assert scrub_mod.main(["x", str(run), "--expect-ids", "t"]) == 0
    for name in ("task.json", "task.html"):
        blob = (task / name).read_text(encoding="utf-8")
        for n in range(6, len(TOKEN) + 1):  # no prefix of the token survives, not even a short one
            assert TOKEN[:n] not in blob, (name, n)


def test_no_text_is_cut_before_it_is_redacted():
    needles = [TOKEN.encode()]
    out = scrub_mod.sanitize_task(_task(model_used=_spanning(3)), needles)
    assert TOKEN[:4] not in out["model_used"] and "***" in out["model_used"]


EXPECTED = pathlib.Path(__file__).resolve().parents[2] / ".github/scripts/expected-task-ids.py"


def _expected(tmp_path, yaml_text, *files):
    import subprocess
    import sys

    (tmp_path / "t.yaml").write_text(yaml_text, encoding="utf-8")
    for name, body in files:
        (tmp_path / name).write_text(body, encoding="utf-8")
    out = subprocess.run([sys.executable, str(EXPECTED), str(tmp_path / "t.yaml")], capture_output=True, text=True, check=True)
    return out.stdout.split()


def test_expected_ids_expand_every_dataset_row(tmp_path):
    assert _expected(tmp_path, "task_id: plain\n") == ["plain"]
    rows = '{"id": "r1"}\n{"id": "r2"}\n\n{"id": "r3"}\n'
    assert _expected(tmp_path, "task_id: ds\ndataset:\n  paths: [rows.jsonl]\n", ("rows.jsonl", rows)) == ["ds/r1", "ds/r2", "ds/r3"]
    assert _expected(tmp_path, "task_id: ds\ndataset:\n  id_field: k\n  rows:\n    - {k: a}\n    - {k: b}\n") == ["ds/a", "ds/b"]
    sampled = "task_id: ds\ndataset:\n  sample_per_stratum: 2\n  paths: [rows.jsonl]\n"
    assert _expected(tmp_path, sampled, ("rows.jsonl", rows)) == ["ds!sampled"]
