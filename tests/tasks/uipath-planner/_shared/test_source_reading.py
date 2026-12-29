"""Guard: uipath-planner's source-reading.mjs numbers every line of a source that states behaviour, masks its secrets,
and tells which of those lines a genome has no statement for.

    python3 -m pytest tests/tasks/uipath-planner/_shared/test_source_reading.py
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCRIPTS = REPO / "skills" / "uipath-planner" / "scripts"
READING, CHECKER = SCRIPTS / "source-reading.mjs", SCRIPTS / "check-genome.mjs"
EXAMPLES = Path(__file__).resolve().parent / "genome-examples"

XMLNS = ('xmlns="http://schemas.microsoft.com/netfx/2009/xaml/activities" xmlns:ui="http://schemas.uipath.com/workflow/activities" '
         'xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" xmlns:sap2010="http://schemas.microsoft.com/netfx/2010/xaml/activities/presentation"')
MAIN = f"""<Activity x:Class="Main" {XMLNS}>
  <Sequence DisplayName="Main" sap2010:WorkflowViewState.IdRef="Sequence_1">
    <ui:LogMessage DisplayName="Log start" Level="Info" Message="[&quot;Run started&quot;]" sap2010:WorkflowViewState.IdRef="LogMessage_1" />
    <If Condition="[amount &gt; 500]" DisplayName="Large?">
      <If.Then>
        <Throw DisplayName="Reject" Exception="[New BusinessRuleException(&quot;Amount above the limit&quot;)]" />
      </If.Then>
    </If>
    <ui:CommentOut DisplayName="Old mail"><ui:CommentOut.Body><Sequence DisplayName="Send the old mail" /></ui:CommentOut.Body></ui:CommentOut>
    <ui:InvokeWorkflowFile DisplayName="Post it" WorkflowFileName="Steps\\Post.xaml" UnSafe="False">
      <ui:InvokeWorkflowFile.Arguments>
        <InArgument x:TypeArguments="x:Double" x:Key="in_Amount">[amount]</InArgument>
      </ui:InvokeWorkflowFile.Arguments>
    </ui:InvokeWorkflowFile>
    <ui:InvokeWorkflowFile DisplayName="Post the rest" WorkflowFileName="Steps\\Post.xaml" UnSafe="False">
      <ui:InvokeWorkflowFile.Arguments>
        <InArgument x:TypeArguments="x:Double" x:Key="in_Amount">[amount - 500]</InArgument>
      </ui:InvokeWorkflowFile.Arguments>
    </ui:InvokeWorkflowFile>
  </Sequence>
</Activity>"""
POST = f"""<Activity x:Class="Post" {XMLNS}>
  <Sequence DisplayName="Post">
    <ui:NetHttpRequest DisplayName="Tell the channel" RequestUrl="https://acme.webhook.office.com/webhookb2/abc/IncomingWebhook/xyz" Password="hunter2" />
  </Sequence>
</Activity>"""
UNUSED = f"""<Activity x:Class="Unused" {XMLNS}>
  <Sequence DisplayName="Unused"><ui:LogMessage DisplayName="Never" Level="Info" Message="[&quot;Never logged&quot;]" /></Sequence>
</Activity>"""


def run(*args, ok=True):
    r = subprocess.run(["node", str(READING), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    assert not ok or r.returncode == 0, r.stdout + r.stderr
    return r


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "Invoices"
    (root / "Steps").mkdir(parents=True)
    (root / "project.json").write_text(json.dumps({
        "name": "Invoices", "main": "Main.xaml", "dependencies": {"UiPath.System.Activities": "[26.10.2]"},
        "entryPoints": [{"filePath": "Main.xaml"}], "designOptions": {"outputType": "Process"}}), encoding="utf-8")
    (root / "Main.xaml").write_text(MAIN, encoding="utf-8")
    (root / "Steps" / "Post.xaml").write_text(POST, encoding="utf-8")
    (root / "Unused.xaml").write_text(UNUSED, encoding="utf-8")
    return root


@pytest.fixture
def reading(project, tmp_path):
    work = tmp_path / "work"
    printed = run("read", project, "--out", work).stdout
    return work, printed, (work / "Invoices.txt").read_text(encoding="utf-8")


def numbered(text):
    return {int(m[1]): m[2].strip() for m in re.finditer(r"^(\d+) (.*)$", text, re.M)}


def test_every_behaviour_line_has_a_number_and_context_has_none(reading):
    _, _, text = reading
    lines = numbered(text)
    assert list(lines) == list(range(1, len(lines) + 1))
    said = "\n".join(lines.values())
    for expected in ("Run started", "amount > 500", "Amount above the limit", "in_Amount <- [amount - 500]"):
        assert expected in said
    assert "Post it" in text and "Post it" not in said  # a call that only hands variables over is structure
    assert "HintSize" not in text and "IdRef" not in text and "UiPath.System.Activities" not in said


def test_inventory_names_entry_points_and_unreached_workflows_in_call_order(reading):
    _, printed, text = reading
    assert "entry points: Main.xaml" in printed
    assert "no entry point reaches: Unused.xaml" in printed
    assert text.index("## Main.xaml") < text.index("## Steps/Post.xaml") < text.index("## Unused.xaml")


def test_coded_files_are_reached_through_the_classes_they_name(tmp_path):
    root = tmp_path / "Coded"
    root.mkdir()
    (root / "project.json").write_text(json.dumps({"name": "Coded", "main": "Main.cs", "entryPoints": [{"filePath": "Main.cs"}],
                                                   "designOptions": {"outputType": "Process"}}), encoding="utf-8")
    (root / "Main.cs").write_text("namespace Coded\n{\n    // OldLimits held these before\n    public class Main : CodedWorkflow\n    {\n"
                                  "        public void Execute() { \n        using var limits = new Limits();\n Log(limits.Top.ToString()); }\n    }\n}\n", encoding="utf-8")
    for name in ("Limits", "OldLimits"):
        (root / f"{name}.cs").write_text(f"namespace Coded\n{{\n    public class {name} {{ public int Top = 500; }}\n}}\n", encoding="utf-8")
    out = run("read", root, "--out", tmp_path / "work").stdout
    assert re.search(r"no entry point reaches: OldLimits\.cs$", out, re.M), out


def functions(tmp_path, files):
    root = tmp_path / "Rates"
    for name, text in {"package.json": '{"name": "rates"}', **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def test_unit_tests_beside_the_code_are_counted_and_not_read(tmp_path):
    root = functions(tmp_path, {"src/rate.ts": "export const limit = 500;\n", "src/rate.test.ts": "expect(limit).toBe(501);\n", "src/latest.ts": "export const latest = 7;\n",
                                "test/helpers.ts": "export const fake = 502;\n", "py/test_rate.py": "assert limit == 503\n", "py/contest.py": "winner = 8\n"})
    out = run("read", root, "--out", tmp_path / "work").stdout
    text = "".join(f.read_text(encoding="utf-8") for f in (tmp_path / "work").glob("*.txt"))
    assert "unit tests not read: 3 files" in out and "Unit tests not read: 3 files" in text, out
    assert all(there in text for there in ("limit = 500", "latest = 7", "winner = 8")) and not re.search(r"50[123]", text), text


def test_a_decision_table_is_read_with_its_rules(tmp_path):
    table = '<definitions name="Limits"><decision id="d1" name="Limit"><decisionTable hitPolicy="FIRST"><rule id="r1"><inputEntry><text>&gt; 500</text></inputEntry></rule></decisionTable></decision></definitions>'
    root = functions(tmp_path, {"src/rate.ts": "export const limit = 500;\n", "rules/limits.dmn": table})
    run("read", root, "--out", tmp_path / "work")
    text = "".join(f.read_text(encoding="utf-8") for f in (tmp_path / "work").glob("*.txt"))
    assert 'hitPolicy="FIRST"' in text and "Files not read" not in text, text


def test_a_designed_file_reads_as_one_line_per_object_with_names_for_generated_ids(tmp_path):
    root = tmp_path / "Dispute"
    root.mkdir()
    (root / "project.uiproj").write_text('{"Name": "Dispute", "ProjectType": "CaseManagement"}', encoding="utf-8")
    stage = lambda ident, label, extra: {"id": ident, "type": "case-management:Stage", "data": {"label": label, "isPendingParent": False, **extra}}
    (root / "caseplan.case").write_text(json.dumps({"name": "Dispute", "nodes": [
        stage("Stage_rq7XtQ", "Intake", {}),
        stage("Stage_5NmAyc", "Investigation", {"entryConditions": [{"id": "Condition_x7Kp2Q", "rules": [[{"rule": "selected-stage-completed", "selectedStageIds": ["Stage_rq7XtQ"]}]]}]})]}), encoding="utf-8")
    run("read", root, "--out", tmp_path / "work")
    text = (tmp_path / "work" / "Dispute.txt").read_text(encoding="utf-8")
    assert "selectedStageIds=[Intake]" in text and "Stage_rq7XtQ" not in text and "Condition_x7Kp2Q" not in text
    assert "isPendingParent" not in text


def test_a_flow_gives_its_edges_and_leaves_out_what_every_node_has(tmp_path):
    root = tmp_path / "Intake"
    root.mkdir()
    (root / "project.uiproj").write_text('{"Name": "Intake", "ProjectType": "Flow"}', encoding="utf-8")
    script = {"id": "pick", "type": "core.action.script", "inputs": {"script": "return $vars.start.output.amount > 500;"}, "position": {"x": 1, "y": 2},
              "outputs": {"output": {"type": "boolean", "source": "=result.response", "var": "output"}, "error": {"type": "object", "source": "=result.Error"}}}
    (root / "Intake.flow").write_text(json.dumps({"nodes": [{"id": "start", "type": "core.trigger.manual"}, script], "edges": [
        {"id": "e1", "sourceNodeId": "start", "sourcePort": "output", "targetNodeId": "pick", "targetPort": "input"},
        {"id": "e2", "sourceNodeId": "pick", "sourcePort": "error", "targetNodeId": "start", "targetPort": "input"}]}), encoding="utf-8")
    run("read", root, "--out", tmp_path / "work")
    text = (tmp_path / "work" / "Intake.txt").read_text(encoding="utf-8")
    assert "start → pick" in text and "pick:error → start" in text and "amount > 500" in text
    assert "result.response" not in text and "position" not in text


def test_a_setting_named_like_a_layout_key_stays_and_a_long_prompt_is_printed_whole(tmp_path):
    root, prompt = tmp_path / "Draft", "Write the mail. " * 400
    root.mkdir()
    (root / "project.uiproj").write_text('{"Name": "Draft", "ProjectType": "Flow"}', encoding="utf-8")
    node = {"id": "ask", "type": "core.action.agent", "position": {"x": 1, "y": 2}, "display": {"label": "Ask", "icon": "bolt"},
            "inputs": {"size": "A4", "position": "top right", "prompt": f"{prompt}Sign it."}}
    (root / "Draft.flow").write_text(json.dumps({"nodes": [node], "edges": []}), encoding="utf-8")
    run("read", root, "--out", tmp_path / "work")
    text = (tmp_path / "work" / "Draft.txt").read_text(encoding="utf-8")
    assert "A4" in text and "top right" in text and "bolt" not in text and "Sign it." in text


def test_an_empty_value_and_a_variable_s_own_name_are_printed(tmp_path):
    root = tmp_path / "Case"
    root.mkdir()
    (root / "project.uiproj").write_text('{"Name": "Case", "ProjectType": "CaseManagement"}', encoding="utf-8")
    task = {"id": "Task_rq7XtQ", "displayName": "Send the mail", "outputs": [
        {"name": "hitlTask", "id": "hitlTask2", "var": "hitlTask2", "value": "hitlTask2"}, {"name": "sentOn", "id": "sentOn", "var": "sentOn", "value": "sentOn"}]}
    (root / "caseplan.case").write_text(json.dumps({"variables": {"inputs": [{"name": "rejectReason", "type": "string", "default": ""}]}, "nodes": [task],
        "rules": [{"selectedTasksIds": ["Task_rq7XtQ"]}]}), encoding="utf-8")
    (root / "entry-points.json").write_text(json.dumps({"input": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": []}}), encoding="utf-8")
    run("read", root, "--out", tmp_path / "work")
    text = (tmp_path / "work" / "Case.txt").read_text(encoding="utf-8")
    assert "var=hitlTask2" in text and "var=sentOn" in text and 'default=""' in text and "(none required)" in text
    assert "Task_rq7XtQ" not in text and "Send the mail" in text.split("rules", 1)[1]


def test_a_package_outside_the_common_ones_a_runtime_option_turned_off_and_a_global_handler_are_told(project, tmp_path):
    manifest = json.loads((project / "project.json").read_text(encoding="utf-8"))
    manifest |= {"globalHandler": "Unused.xaml", "runtimeOptions": {"requiresUserInteraction": False, "excludedLoggedData": []}}
    (project / "project.json").write_text(json.dumps(manifest), encoding="utf-8")
    mail = 'xmlns:m="clr-namespace:UiPath.MicrosoftOffice365.Activities.Mail;assembly=UiPath.MicrosoftOffice365.Activities"'
    body = '<m:SendMail DisplayName="Tell finance" Subject="Done" /><ForEach DisplayName="Each invoice" /><ui:AddQueueItem DisplayName="Queue it" QueueType="Invoices" />'
    (project / "Steps" / "Post.xaml").write_text(f'<Activity x:Class="Post" {XMLNS} {mail}><Sequence DisplayName="Post">{body}</Sequence></Activity>', encoding="utf-8")
    out = run("read", project, "--out", tmp_path / "work").stdout
    text = (tmp_path / "work" / "Invoices.txt").read_text(encoding="utf-8")
    assert 'SendMail [MicrosoftOffice365] "Tell finance"' in text and 'AddQueueItem "Queue it"' in text
    lines = numbered(text).values()
    assert "runtime: requiresUserInteraction=false" in lines and "global handler: Unused.xaml" in lines
    assert "no entry point reaches" not in out and "adds queue items in Steps/Post.xaml" in out


def test_disabled_code_is_listed_by_name_without_a_number(reading):
    _, _, text = reading
    assert "Send the old mail" in text
    assert not any("Send the old mail" in line for line in numbered(text).values())


def test_secrets_are_masked_in_the_reading_and_in_show(reading):
    work, _, text = reading
    n = next(k for k, v in numbered(text).items() if "Tell the channel" in v)
    shown = run("show", work, n).stdout
    for out in (text, shown):
        assert "hunter2" not in out and "webhookb2" not in out and "secret, not shown" in out


def sheet_xml(rows):
    return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' +
            "".join(f"<row>{''.join(cells)}</row>" for cells in rows) + "</sheetData></worksheet>")


def test_workbook_cells_read_as_a_person_sees_them(project, tmp_path):
    with zipfile.ZipFile(project / "Config.xlsx", "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns:r="r"><sheets><sheet name="Settings" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/styles.xml", '<styleSheet><numFmts><numFmt numFmtId="170" formatCode="dd\\.mm\\.yyyy"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="170"/></cellXfs></styleSheet>')
        text = lambda v: f'<c t="inlineStr"><is><t>{v}</t></is></c>'
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml([
            [text("Name"), text("Value")], [text("MarkFaulted"), '<c t="b"><v>0</v></c>'],
            [text("GoLive"), '<c s="1"><v>45934</v></c>'], [text("Limit"), "<c><v>45934</v></c>"], [text("ApiToken"), text("abc123")]]))
    run("read", project, "--out", tmp_path / "w2")
    said = "\n".join(numbered((tmp_path / "w2" / "Invoices.txt").read_text(encoding="utf-8")).values())
    for expected in ("MarkFaulted | FALSE", "GoLive | 2025-10-04", "Limit | 45934"):
        assert expected in said
    assert "abc123" not in said


def test_a_project_file_that_is_no_template_copy_is_never_folded(reading):
    assert "as in the template" not in reading[2]


def test_what_the_framework_does_as_shipped_is_numbered_once_and_only_in_a_framework_project(project, tmp_path):
    (project / "Framework").mkdir()
    (project / "Framework" / "SetTransactionStatus.xaml").write_text(POST.replace('x:Class="Post"', 'x:Class="SetTransactionStatus"'), encoding="utf-8")
    (project / "Main.xaml").write_text(MAIN.replace('<ui:CommentOut DisplayName="Old mail">', '<StateMachine DisplayName="States" /><ui:CommentOut DisplayName="Old mail">'), encoding="utf-8")
    (project / "Steps" / "Extra.xaml").write_text(UNUSED.replace("Never logged", "Extra logged"), encoding="utf-8")
    run("read", project, "--out", tmp_path / "work")
    text = (tmp_path / "work" / "Invoices.txt").read_text(encoding="utf-8")
    shipped = json.loads((SCRIPTS.parent / "assets" / "reframework-template.json").read_text(encoding="utf-8"))["behaviour"]
    assert text.count("The framework as shipped") == 1
    assert text.index("The framework as shipped") < text.index("## Main.xaml")
    assert all(re.search(rf"^\d+ {re.escape(line)}$", text, re.M) for line in shipped)


def test_a_project_that_declares_no_resource_says_so_only_when_it_uses_one(project, tmp_path):
    (project / "bindings_v2.json").write_text('{"version": "2.0", "resources": []}', encoding="utf-8")
    run("read", project, "--out", tmp_path / "none")
    assert "no resource is declared" not in (tmp_path / "none" / "Invoices.txt").read_text(encoding="utf-8")
    (project / "Steps" / "Post.xaml").write_text(POST.replace("<ui:NetHttpRequest", '<ui:AddQueueItem DisplayName="Queue it" QueueType="[queue]" /><ui:NetHttpRequest'), encoding="utf-8")
    run("read", project, "--out", tmp_path / "some")
    assert re.search(r"^\d+ no resource is declared", (tmp_path / "some" / "Invoices.txt").read_text(encoding="utf-8"), re.M)


GENOME = """# Notes

3. **Check the amount**: log `Run started`. {@1}
   a. Above 500 the invoice is rejected with `Amount above the limit`. {@2-3}
"""


def test_trace_names_open_lines_and_accepts_a_reason(reading, tmp_path):
    work, _, text = reading
    total = len(numbered(text))
    notes = tmp_path / "part-notes.md"
    notes.write_text(GENOME, encoding="utf-8")
    first = run("trace", work, notes, "--lines", f"1-{total}", ok=False)
    assert first.returncode == 1 and f"3 of {total} source lines have a statement" in first.stdout
    assert "OPEN in Steps/Post.xaml" in first.stdout and "CHECK " not in first.stdout.replace("No CHECK file yet", "")
    assert not list(work.glob("*-check-*.txt")), "a reader gets nothing while a line is open"
    (work / "left-out.txt").write_text(f"4-{total}: not built\n", encoding="utf-8")
    second = run("trace", work, notes, "--lines", f"1-{total}")
    assert "0 are open" in second.stdout and f"{total - 3} are left out with a reason" in second.stdout


def test_trace_flags_a_text_the_genome_paraphrases(reading, tmp_path):
    work = reading[0]
    notes = tmp_path / "part-notes.md"
    notes.write_text(GENOME.replace("Amount above the limit", "the amount is too high"), encoding="utf-8")
    out = run("trace", work, notes, "--lines", "1-3", ok=False).stdout
    assert "Amount above the limit" in out.split("TEXT", 1)[1]


SAID = "The run logs `Run started`. {@1}\nAbove 500 it ends with `Amount above the limit`. {@2-3}"


APPLICATIONS = "## Target Applications"  # a section every example has, none of those that say what the automation does


def stating(example, statements):
    """The example genome, its steps from Main.xaml, with STATEMENTS before its Target Applications."""
    text = with_steps(example, "`Main.xaml`").read_text(encoding="utf-8")
    example.write_text(text.replace(APPLICATIONS, f"{statements}\n\n{APPLICATIONS}", 1), encoding="utf-8")
    return example


def test_a_second_round_asks_only_about_changed_statements(reading, example):
    work, before = reading[0], example.read_text(encoding="utf-8")
    assert "3 lines to judge: 1-3" in run("trace", work, stating(example, SAID), "--lines", "1-3").stdout
    assert "nothing changed" in run("trace", work, example, "--lines", "1-3").stdout
    example.write_text(before, encoding="utf-8")
    third = run("trace", work, stating(example, SAID.replace("`Run started`", "`Run started` at Info")), "--lines", "1-3").stdout
    changed = re.search(r"^CHANGED (.*-changed-3-1\.txt)$", third, re.M)
    assert changed and "CHECK " not in third, "the lead agent judges its own fixes; no reader starts again"
    assert "at Info" in Path(changed[1]).read_text(encoding="utf-8")


def test_a_check_file_gives_a_statement_as_the_genome_spells_it(reading, example):
    table = "\n\n| Pattern | Use |\n|---|---|\n| `(lei\\|ron)` | the currency {@1} |"
    out = run("trace", reading[0], stating(example, SAID + table), "--lines", "1-3").stdout
    assert "Pattern: `(lei|ron)`" in Path(re.search(r"^CHECK (.+)$", out, re.M)[1]).read_text(encoding="utf-8")


def test_a_large_round_is_split_into_files_a_reader_can_hold(tmp_path, example):
    root = functions(tmp_path, {f"src/part{k}.ts": "".join(f"export const rate{k}x{n} = base{k} * {n} + offset{k} * {n} - discount{k} * {n};\n" for n in range(1500)) for k in range(10)})
    printed = run("read", root, "--out", tmp_path / "work").stdout
    last = int(re.search(r"^(\d+) numbered lines", printed, re.M)[1])
    said = "\n".join(f"- The rates of part {k} follow its base {{@{k * 1500 + 1}-{(k + 1) * 1500}}}" for k in range(10))
    genome = stating(example, said)
    genome.write_text(genome.read_text(encoding="utf-8").replace("Main.xaml", "src/part0.ts"), encoding="utf-8")
    out = run("trace", tmp_path / "work", genome, "--lines", f"1-{last}").stdout
    checks = [Path(f) for f in re.findall(r"^CHECK (.+)$", out, re.M)]
    assert len(checks) > 2 and max(f.stat().st_size for f in checks) < 600_000, out[-1500:]
    assert all("start no other agent" in f.read_text(encoding="utf-8") for f in checks)


def test_lines_only_a_part_s_notes_state_are_still_judged_in_the_genome_written_from_them(reading, tmp_path, example):
    work, notes = reading[0], tmp_path / "part-notes.md"
    notes.write_text(GENOME, encoding="utf-8")
    part = run("trace", work, notes, "--lines", "1-3").stdout
    assert " 0 are open" in part and "lines to judge" not in part and not list(work.glob("*-check-*.txt"))
    merged = run("trace", work, stating(example, SAID), "--lines", "1-3").stdout
    assert re.search(r"^CHECK ", merged, re.M) and "CHANGED" not in merged, merged


def test_a_genome_without_its_marker_is_neither_traced_whole_nor_closed(reading, example):
    marked = stating(example, SAID).read_text(encoding="utf-8")
    text = re.sub(r"^.*UIPATH-AUTOMATION-GENOME.*\n", "", marked, count=1, flags=re.M)
    assert text != marked
    example.write_text(text, encoding="utf-8")
    traced = run("trace", reading[0], example, ok=False)
    assert traced.returncode == 1 and "no `UIPATH-AUTOMATION-GENOME` line" in traced.stdout
    closed = run("close", example, ok=False)
    assert closed.returncode == 1 and "FAIL" in closed.stdout and example.read_text(encoding="utf-8") == text


@pytest.fixture
def example(tmp_path):
    source = next(p for p in sorted(EXAMPLES.rglob("*-genome.md")) if "UIPATH-AUTOMATION-GENOME: component" in p.read_text(encoding="utf-8"))
    folder = tmp_path / "genome"
    shutil.copytree(source.parent, folder)
    return folder / source.name


def strict(genome, *flags):
    return subprocess.run(["node", str(CHECKER), "component", str(genome), "--profile", "strict", *flags], capture_output=True, text=True, encoding="utf-8")


def test_references_fail_the_strict_check_until_close_removes_them(example):
    before = example.read_text(encoding="utf-8")
    assert strict(example).returncode == 0, strict(example).stdout
    lines = before.split("\n")
    i = next(k for k, line in enumerate(lines) if re.match(r"\d+\. \*\*", line))
    lines[i] += " {@1-3,7}"
    example.write_text("\n".join(lines), encoding="utf-8")
    assert strict(example).returncode == 1 and "references to its source reading" in strict(example).stdout
    assert strict(example, "--source-references").returncode == 0
    closed = run("close", example)
    assert "1 source references removed. Strict check: OK" in closed.stdout
    assert example.read_text(encoding="utf-8") == before


def test_a_document_is_numbered_by_paragraph_item_and_row(tmp_path):
    doc = tmp_path / "design.md"
    doc.write_text("# Design\n\nThe robot runs\nevery Monday.\n\n- signs in\n- reads the list\n\n| Name | Value |\n|---|---|\n| Limit | 500 |\n\n<!-- hidden -->\n", encoding="utf-8")
    run("read", "--document", doc, "--out", tmp_path / "work")
    assert numbered((tmp_path / "work" / "design.txt").read_text(encoding="utf-8")) == {
        1: "The robot runs every Monday.", 2: "- signs in", 3: "- reads the list", 4: "| Limit | 500 |"}


def test_a_document_s_pictures_are_counted_for_the_reader(tmp_path):
    doc = tmp_path / "design.md"
    doc.write_text("The robot signs in.\n\n![The sign-in page](signin.png)\n", encoding="utf-8")
    assert "1 picture(s) it cannot hold" in run("read", "--document", doc, "--out", tmp_path / "work").stdout


def test_a_word_document_is_read_with_its_tables(tmp_path):
    doc = tmp_path / "design.docx"
    p = lambda t, style="": f'<w:p>{f"""<w:pPr><w:pStyle w:val="{style}"/></w:pPr>""" if style else ""}<w:r><w:t>{t}</w:t></w:r></w:p>'
    row = lambda *cells: "<w:tr>" + "".join(f"<w:tc>{p(c)}</w:tc>" for c in cells) + "</w:tr>"
    with zipfile.ZipFile(doc, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{p("Scope", "Heading1")}{p("Runs weekly.")}<w:tbl>{row("Name", "Value")}{row("Limit", "500")}</w:tbl></w:body></w:document>')
    run("read", "--document", doc, "--out", tmp_path / "work")
    assert numbered((tmp_path / "work" / "design.txt").read_text(encoding="utf-8")) == {1: "Runs weekly.", 2: "Limit | 500"}


LAID_OUT = """Exceptions

Exception              Handling
                       Retried twice, 30
Portal unreachable     seconds apart
Workbook locked        Stops the run
Mail refused           Logged

The robot signs in once.
"""


def test_a_table_laid_out_on_a_page_keeps_its_lines_together():
    script = (f"import {{ readPlain }} from {json.dumps(READING.as_uri())};"
              f"process.stdout.write(JSON.stringify(readPlain({json.dumps(LAID_OUT)})));")
    lines = json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    assert {line.get("table") for line in lines if "  " in line["text"].strip()} == {1}
    assert [line["text"] for line in lines if "table" not in line] == ["Exceptions", "The robot signs in once."]


# --- Sources of every kind ----------------------------------------------------------------------

def write(root, files):
    """FILES, text or bytes by their path, under ROOT."""
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def make(root, files, name="Bot", **manifest):
    """A UiPath project folder: its manifest and FILES."""
    write(root, {"project.json": json.dumps({"name": name, "main": "Main.xaml", "entryPoints": [{"filePath": "Main.xaml"}],
                                             "designOptions": {"outputType": "Process"}, **manifest}), **files})
    return root


def xaml(body, name="Main", more="", members=""):
    return f'<Activity x:Class="{name}" {XMLNS} {more}>{members}<Sequence DisplayName="{name}">{body}</Sequence></Activity>'


def says(message):
    """A workflow that logs MESSAGE."""
    return xaml(f'<ui:LogMessage DisplayName="Log" Message="[&quot;{message}&quot;]" />')


def read(root, work, *flags):
    """What `read` printed, and each reading's text by its file name without .txt."""
    out = run("read", root, "--out", work, *flags).stdout
    return out, {p.stem: p.read_text(encoding="utf-8") for p in work.glob("*.txt")}


def number_of(text, part):
    return next(n for n, line in numbered(text).items() if part in line)


def workbook(rows):
    """The bytes of a workbook whose one sheet holds ROWS, each {column letter: text}."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns:r="r"><sheets><sheet name="Settings" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        cell = lambda ref, value: f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'
        z.writestr("xl/worksheets/sheet1.xml", "<worksheet><sheetData>" + "".join(
            f'<row r="{i}">{"".join(cell(f"{column}{i}", v) for column, v in row.items())}</row>' for i, row in enumerate(rows, 1)) + "</sheetData></worksheet>")
    return data.getvalue()


def assign(to, value):
    return ('<Assign DisplayName="Set it"><Assign.To><OutArgument x:TypeArguments="x:String">' + to + '</OutArgument></Assign.To>'
            '<Assign.Value><InArgument x:TypeArguments="x:String">' + value + '</InArgument></Assign.Value></Assign>')


def variable(attributes, inside=""):
    return f'<Sequence.Variables><Variable x:TypeArguments="x:String" {attributes}>{inside}</Variable></Sequence.Variables>'


MEMBERS = '<x:Members><x:Property Name="in_Password" Type="InArgument(x:String)" /></x:Members>'
THIS = 'xmlns:this="clr-namespace:"'
SECRETS = {
    "argument default": {"Main.xaml": xaml("", more=f'{THIS} this:Main.in_Password="SECRET-1"', members=MEMBERS)},
    "argument default as an element": {"Main.xaml": xaml("", more=THIS, members=f'{MEMBERS}<this:Main.in_Password><InArgument x:TypeArguments="x:String">SECRET-1</InArgument></this:Main.in_Password>')},
    "variable default": {"Main.xaml": xaml(variable('Name="dbPassword" Default="SECRET-2"'))},
    "variable default as an element": {"Main.xaml": xaml(variable('Name="dbPassword"', '<Variable.Default><Literal x:TypeArguments="x:String">SECRET-2</Literal></Variable.Default>'))},
    "assignment": {"Main.xaml": xaml(assign("[dbPassword]", "SECRET-3"))},
    "assignment of a quoted text": {"Main.xaml": xaml(assign("[dbPassword]", '["SECRET-3"]'))},
    "assignment to a dictionary key": {"Main.xaml": xaml(assign('[config("DbPassword")]', "SECRET-3"))},
    "property as an element": {"Main.xaml": xaml('<ui:GetToken DisplayName="Element"><ui:GetToken.Password><InArgument x:TypeArguments="x:String">SECRET-4</InArgument></ui:GetToken.Password></ui:GetToken>')},
    "quoted property": {"Main.xaml": xaml('<ui:GetToken DisplayName="Element" Password="[&quot;SECRET-4&quot;]" />')},
    "argument of a called workflow": {"Main.xaml": xaml('<ui:InvokeWorkflowFile DisplayName="Call" WorkflowFileName="A.xaml"><ui:InvokeWorkflowFile.Arguments><InArgument x:TypeArguments="x:String" x:Key="in_Password">SECRET-4</InArgument></ui:InvokeWorkflowFile.Arguments></ui:InvokeWorkflowFile>')},
    "last password of a connection string": {"Main.xaml": xaml('<ui:Connect DisplayName="Db" ConnectionString="Server=db1;User Id=sa;Password=SECRET-5" ProviderName="System.Data" />')},
    "form body": {"Main.xaml": xaml('<ui:Post DisplayName="Ask" Body="grant_type=client_credentials&amp;client_id=app&amp;client_secret=SECRET-6" />')},
    "user of an address": {"Main.xaml": xaml('<ui:Post DisplayName="Ask" EndPoint="https://svc:SECRET-7@api.example.com/v1" />')},
    "code in a property": {"Main.xaml": xaml('<ui:InvokeCode DisplayName="Code" Code="Dim dbPassword As String = &quot;SECRET-7&quot;" />')},
    "JSON": {"config.json": json.dumps({"clientSecret": "SECRET-8abc=", "password": "SECRET-9$x"})},
    "JSON list, named value, schema default": {"config.json": json.dumps({"tokens": ["SECRET-8", "SECRET-9"], "variables": [{"name": "dbPassword", "value": "SECRET-10"}],
                                                                           "schema": {"type": "object", "properties": {"apiKey": {"type": "string", "default": "SECRET-11"}}}})},
    "configuration file": {"app.config": '<configuration><appSettings>\n<add key="DbPassword" value="SECRET-10" />\n</appSettings>\n<setting name="ApiToken">\n<value>SECRET-11</value></setting>\n<password>SECRET-12</password></configuration>'},
    "C#": {"Main.cs": 'public class Main {\n  string password = "SECRET-11";\n  public string Token { get; set; } = "SECRET-12";\n'
                      '  void Go() {\n    map["DbPassword"] = "SECRET-13";\n    Connect(user: "sa", password: "SECRET-14");\n    dbPassword = new NetworkCredential("sa", "SECRET-15").SecurePassword;\n  }\n}\n'},
    "Python and YAML": {"tools.py": "password = 'SECRET-17'\nAPI_KEY: str = 'SECRET-18'\n", "conf.yaml": "db:\n  password: SECRET-19\n"},
    "column of a workbook": {"Users.xlsx": workbook([{"A": "User", "B": "Password"}, {"A": "alice", "B": "SECRET-12"}])},
    "column of a CSV file": {"users.csv": "User;Password\nalice;SECRET-13\n"},
    "value column that is not the next one": {"Data.xlsx": workbook([{"A": "Data", "B": "Used in", "C": "Value"}, {"A": "Wrong password", "B": "TC2", "C": "SECRET-16"}])},
    "table of a page": {"page.html": "<table>\n<tr><th>Name</th><th>Used by</th><th>Value</th></tr>\n<tr><td>WrongPassword</td><td>TC2</td><td><b>SECRET-17</b></td></tr>\n</table>\n"},
    "table and line of a readme": {"README.md": "| User | Password |\n|---|---|\n| alice | SECRET-14 |\n\nPassword: SECRET-15\n"},
    "text typed into a password's control": {"Main.xaml": xaml('<ui:TypeInto DisplayName="Type Into \'INPUT\'" Text="[&quot;SECRET-20&quot;]"><ui:TypeInto.Target>'
        '<ui:Target Selector="&lt;html title=\'Portal\' /&gt;&lt;webctrl id=\'password\' tag=\'INPUT\' /&gt;" /></ui:TypeInto.Target></ui:TypeInto>')},
    "secure text": {"Main.xaml": xaml('<ui:TypeSecureText DisplayName="Type it" SecureText="[New System.Net.NetworkCredential(&quot;&quot;, &quot;SECRET-21&quot;).SecurePassword]" />')},
    "password of a credential": {"Main.cs": 'public class Main { object Go(string user) { return new NetworkCredential(user, "SECRET-22"); } }\n'},
    "annotation": {"Main.xaml": xaml('<ui:LogMessage DisplayName="Log" Message="Hi" sap2010:Annotation.AnnotationText="Test user: robot1, password: SECRET-23&#xA;Ask finance" />')},
    "annotation as an element": {"Main.xaml": xaml('<ui:LogMessage DisplayName="Log" Message="Hi"><sap2010:Annotation.AnnotationText>password: SECRET-23</sap2010:Annotation.AnnotationText></ui:LogMessage>')},
    "comment of C#": {"Main.cs": "public class Main {\n  // test login password: SECRET-24\n  /* or\n     password = SECRET-25 */\n}\n"},
    "comment of a configuration file": {"app.config": '<configuration>\n<!-- <add key="Password" value="SECRET-26" /> -->\n<!-- password: SECRET-27 -->\n</configuration>'},
    "comment of Python and YAML": {"tools.py": "# password = SECRET-28\n", "conf.yaml": "# password: SECRET-29\ndb: 1\n"},
    "names in other languages": {"Main.xaml": xaml(assign("[kennwort]", '["SECRET-30"]') + assign("[passwort]", '["SECRET-31"]') + assign("[contraseña]", '["SECRET-32"]')
                                                   + assign("[motDePasse]", '["SECRET-33"]') + assign("[parolă]", '["SECRET-34"]') + assign("[wachtwoord]", '["SECRET-35"]'))},
    "name of many words": {"config.json": json.dumps({"variables": [{"name": "Orders database admin user password", "value": "SECRET-36"}]}),
                           "settings.csv": "Name;Value\nDatabase admin user account password;SECRET-37\n", "conf.yaml": "orders database admin user password: SECRET-38\n",
                           "README.md": "| Name | Value |\n|---|---|\n| Database admin user account password | SECRET-39 |\n"},
    "name and value on lines of their own": {"conf.yaml": "env:\n  - name: DB_PASSWORD\n    value: SECRET-40\n"},
    "sentence in a text": {"Main.cs": 'public class Main { void Go() { Log("Sign in as robot1, password: SECRET-41"); } }\n', "note.json": json.dumps({"description": "Login: password: SECRET-42"}),
                           "Users.xlsx": workbook([{"A": "Case", "B": "Notes"}, {"A": "TC1", "B": "Test user: robot1, password: SECRET-43"}])},
    "table under a title": {"Users.xlsx": workbook([{"A": "Test users"}, {"A": "User", "B": "Password"}, {"A": "alice", "B": "SECRET-44"}])},
    "PowerShell": {"login.ps1": '$p = ConvertTo-SecureString "SECRET-45" -AsPlainText -Force\n<# password: SECRET-46 #>\n'},
    "description element": {"app.config": "<configuration><description>Test user robot1, password: SECRET-47</description></configuration>"},
    "number": {"config.json": '{"password": 9123874650}'},
    "lines below a YAML key": {"conf.yaml": "db:\n  password: |\n    SECRET-48\n\n    SECRET-49\n  token: >-\n    SECRET-50\npasswords:\n- SECRET-51\npwd: first\n  SECRET-52\n"
                                            "env:\n  - name: DB_PASSWORD\n    value: |\n      SECRET-53\n"},
    "YAML value with a mark in it": {"conf.yaml": "password: a#SECRET-54\nsecret: $SECRET-55\ntoken: !!str SECRET-56\napi_key: &k SECRET-57\n"},
    "YAML text over several lines": {"conf.yaml": "password: \"first\n  note: SECRET-58\n\n  end\"\ndb:\n  passphrase: 'it''s\n    SECRET-59'\ntoken: plain\n  looks: SECRET-60\n"
                                                  "passwords:\n- |\n  SECRET-61\n\n  host: SECRET-62\n- 'a\n  SECRET-63'\n"},
    "YAML value under the name of a secret": {"conf.yaml": "password:\n  value: SECRET-64\napiKey:\n  type: string\n  default: SECRET-65\nenv:\n- name: DB_PASSWORD\n  from: vault\n  value: SECRET-66\n"
                                                           "- name: |-\n    apiToken\n  value: SECRET-67\n"},
    "YAML on one line": {"conf.yaml": "passwords: [SECRET-68, 'SECRET # 69']\ndb: {password: SECRET-70, host: x}\npwd: {value: SECRET-71}\nitems: [{name: api_key, value: 'SECRET-72'}]\nuser: {token: 'SECRET-73\n    SECRET-74'}\n"},
    "YAML value before its name": {"conf.yaml": "env:\n- value: SECRET-75\n  name: DB_PASSWORD\n- id: apiToken\n  key: prod\n  default: |\n    SECRET-76\nmore: [{name: HOST, value: h}, {value: SECRET-77, name: DB_PASSWORD}]\n"},
    "YAML pair at the top": {"conf.yaml": "value: SECRET-78\ntype: text\nname: |-\n  DB_PASSWORD\n"},
    "YAML value for each environment": {"conf.yaml": "db_password:\n  prod: SECRET-79\n  dev: SECRET-80\nenvironment:\n  - DB_PASSWORD=SECRET-81\n"},
    "YAML inside an inline collection": {"conf.yaml": "x: {db: {passwords: [SECRET-82, SECRET-83]}}\ny: {apiKey: {type: string, default: SECRET-84}}\nz: {value: SECRET-85,\n  name: DB_PASSWORD}\nargs: [--password, SECRET-86]\n"},
    "YAML reference with more than a name": {"conf.yaml": "password: ${X}SECRET-87\ntoken: ${X:-SECRET-88}\nsecret: $SECRET.x89\naws:secret_key: SECRET-90\n"},
    "name that ends in pass": {"conf.yaml": "smtp:\n  pass: SECRET-91\n  port: 25\n# db_pass: SECRET-92 for the test\n", "conn.py": 'db_pass = "SECRET-93"\nport = 1\n',
                               "more.yaml": "connection_pass: SECRET-99\nproductionPass: SECRET-100\nthe name of the orders database password: SECRET-101\n"},
    "YAML command": {"conf.yaml": "args:\n- --password=SECRET-94\nrun: docker run -e DB_USER=a -e DB_PASSWORD=SECRET-95 app\ndeploy: tool deploy --token SECRET-96 --api-key 'SECRET 102'\nenv:\n- DB_PASSWORD=${DB_PASSWORD:-SECRET-97}\n"},
    "YAML value the line before announces": {"conf.yaml": "args:\n- --api-key\n- SECRET-105\n- run\napi_tokens:\n  github: SECRET-106\n--- {password: !!str 'SECRET,107'}\n"},
    "private key of a JSON file and a text": {"config.json": json.dumps({"cert": "-----BEGIN PRIVATE KEY-----\nSECRET-103\n-----END PRIVATE KEY-----\n"}), "note.txt": "-----BEGIN PGP PRIVATE KEY BLOCK-----\nSECRET-104\n-----END PGP PRIVATE KEY BLOCK-----\n"},
    "private key": {"conf.yaml": "tls:\n  key: |\n    -----BEGIN PRIVATE KEY-----\n    SECRET-98\n    -----END PRIVATE KEY-----\n"},
}
SECRETS |= {f"{where}, Windows line ends": {name: text.replace("\n", "\r\n").encode() for name, text in files.items()} for where, files in SECRETS.items() if "YAML" in where}


@pytest.mark.parametrize("where", list(SECRETS))
def test_a_secret_is_masked_wherever_a_source_holds_it(tmp_path, where):
    root, work = make(tmp_path / "Bot", SECRETS[where]), tmp_path / "work"
    text, stored = read(root, work)[1]["Bot"], (work / "lines.json").read_text(encoding="utf-8")
    total = len(json.loads(stored)["lines"])
    shown = run("show", work, f"1-{total}").stdout if total else ""
    (work / "left-out.txt").write_text(f"1-{total}: not built\n" if total else "", encoding="utf-8")
    notes = tmp_path / "part-notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    run("trace", work, notes, ok=False)
    checks = "".join(p.read_text(encoding="utf-8") for p in work.glob("*-check-*.txt"))
    for place in (text, stored, shown, checks):
        assert "SECRET-" not in place and "9123874650" not in place, place
    assert "(secret, not shown)" in text


def test_what_only_names_or_computes_a_secret_is_printed(tmp_path):
    body = ('<ui:GetToken DisplayName="Sign in" Password="[pw]" UseToken="True" />' + assign("[dbPassword]", '[in_Config("DbPassword").ToString]')
            + '<ui:LogMessage DisplayName="Tell" Message="[&quot;Token read&quot;]" />')
    root = make(tmp_path / "Bot", {"Main.xaml": xaml(body), "Get.cs": 'var token = system.GetAsset("ApiToken", "Shared");\n',
                                   "get.py": 'api_key = sdk.assets.retrieve("api-key", folder_path="Finance")\nsecrets = {"scope": "SECRET-1"}\nhelp = "https://docs.uipath.com/webhooks/setup"\n',
                                   "Data.xlsx": workbook([{"A": "Data", "B": "Used in", "C": "Value"}, {"A": "Wrong password", "B": "TC2", "C": "SECRET-2"}]),
                                   "values.json": json.dumps({"password": "=js:vars.pw", "secret": "{{vault.key}}", "token": "$vars.token"})})
    text = read(root, tmp_path / "work")[1]["Bot"]
    for kept in ("Password=[pw]", "UseToken=True", 'in_Config("DbPassword")', "Token read", 'GetAsset("ApiToken", "Shared")', "=js:vars.pw", "{{vault.key}}", "$vars.token",
                 'folder_path="Finance"', '{"scope": "(secret, not shown)"}', "https://docs.uipath.com/webhooks/setup", "Wrong password | TC2 | (secret, not shown)"):
        assert kept in text, text


def test_yaml_beside_a_secret_is_printed(tmp_path):
    root = make(tmp_path / "Bot", {"Main.cs": "public class Main { }\n", "conf.yaml": "db:\n  password: |\n    SECRET-1\n  host: db1\nsecrets:\n  scope: finance\npassword: ${DB_PASSWORD}\ntoken: $vars.token\n"
                                                                                       "secret: SECRET-2 # rotated monthly\nnote: |\n  the second line\nservices:\n  token-service:\n    image: app1\n"
                                                                                       "api_key: ${{ secrets.A || secrets.B }}\nstep: login --username bob\n"})
    text = read(root, tmp_path / "work")[1]["Bot"]
    for kept in ("host: db1", "scope: finance", "${DB_PASSWORD}", "$vars.token", "# rotated monthly", "the second line", "image: app1", "secrets.B", "--username bob"):
        assert kept in text, text


def test_masking_a_long_line_takes_no_time(tmp_path):
    lines = ["password" + " " * 60_000 + "!", "password: a" + " " * 60_000 + "b", "-   " * 60 + "!", "{" + "a: '" * 9_000, "password: " + "a #" * 9_000,
             "name:" + " " * 6_000, "# token: " + "." * 60_000 + "x", "key: |\n" + "  some words in here\n" * 15_000]
    root = make(tmp_path / "Bot", {"Main.cs": "public class Main { }\n", "conf.yaml": "\n".join(lines)})
    subprocess.run(["node", str(READING), "read", str(root), "--out", str(tmp_path / "work")], capture_output=True, check=True, timeout=60)


def test_an_archive_that_unpacks_to_too_much_is_named_and_not_read(tmp_path):
    root = make(tmp_path / "Bot", {"Main.cs": "public class Main { }\n"})
    with zipfile.ZipFile(root / "Data.xlsx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<workbook/>")
        with z.open("xl/sharedStrings.xml", "w") as part:
            for _ in range(257):
                part.write(b" " * (1 << 20))
    assert re.search(r"Data\.xlsx \(\d+ KB\): .*unpacks to more than 256 MB", read(root, tmp_path / "work")[1]["Bot"])


def test_the_project_context_is_not_read_through_a_link(tmp_path):
    root, outside = make(tmp_path / "Bot", {"Main.cs": "public class Main { }\n", ".claude/settings.json": "{}"}), make(tmp_path / "Other", {"project-context.md": "Of another folder.\n"})
    link = root / ".claude" / "rules"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:  # Windows without the right to make one: a junction needs none
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
    printed, texts = read(root, tmp_path / "work")
    assert "Of another folder" not in texts["Bot"] and "project-context.md (a link)" in printed


@pytest.mark.skipif(not shutil.which("whoami.exe"), reason="Windows looks for a program in the working folder")
def test_a_program_beside_the_document_is_not_run(tmp_path):
    shutil.copy(shutil.which("whoami.exe"), tmp_path / "pdftotext.exe")
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    env = {k: v for k, v in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
    r = subprocess.run(["node", str(READING), "read", "--document", "a.pdf", "--out", str(tmp_path / "work")], cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert "is not installed" in r.stdout + r.stderr or "xref" in r.stdout + r.stderr


def test_what_stands_beside_a_secret_or_only_speaks_of_one_is_printed(tmp_path):
    typed = ('<ui:TypeInto DisplayName="Type Into \'INPUT\'" Text="[&quot;clerk one&quot;]"><ui:TypeInto.Target><ui:Target Selector="&lt;html title=\'Change password\' /&gt;&lt;webctrl id=\'username\' /&gt;" />'
             '</ui:TypeInto.Target></ui:TypeInto><ui:LogMessage DisplayName="Log" Message="Hi" sap2010:Annotation.AnnotationText="Test user: robot1, password: SECRET-1&#xA;Ask finance" />')
    root = make(tmp_path / "Bot", {"Main.xaml": xaml(typed), "texts.json": json.dumps({"Your password has expired.": "Ihr Kennwort ist abgelaufen."}),
                                   "app.config": '<configuration>\n<add assembly="System.Data, PublicKeyToken=b77a5c561934e089" />\n<!-- retries: 3, password: SECRET-2 -->\n</configuration>',
                                   "Get.cs": "// the password is read by GetSecret1()\nvar limit = 500; // password: SECRET-3\nvar name = config.PasswordAssetName;\n"})
    text = read(root, tmp_path / "work")[1]["Bot"]
    for kept in ("clerk one", "Test user: robot1, password: (secret, not shown)", "Ask finance", "Ihr Kennwort ist abgelaufen.", "PublicKeyToken=b77a5c561934e089", "retries: 3",
                 "read by GetSecret1()", "var limit = 500; // password: (secret, not shown)", "config.PasswordAssetName"):
        assert kept in text, text


def test_show_masks_a_comment_between_the_activities(tmp_path):
    body = '\n<If DisplayName="Large?" Condition="[amount &gt; 5]">\n<!-- <add key="Password" value="SECRET-1" /> -->\n</If>\n'
    root, work = make(tmp_path / "Bot", {"Main.xaml": xaml(body)}), tmp_path / "work"
    text = read(root, work)[1]["Bot"]
    shown = run("show", work, number_of(text, "Large?")).stdout
    assert '<add key="Password" value="(secret, not shown)" />' in shown and "SECRET-1" not in shown, shown


def plain(text):
    """readPlain's lines of TEXT."""
    script = f"import {{ readPlain }} from {json.dumps(READING.as_uri())};process.stdout.write(JSON.stringify(readPlain({json.dumps(text)})));"
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True, encoding="utf-8").stdout)


def test_a_step_a_document_repeats_or_sets_apart_keeps_its_line_and_number():
    steps = ["1. Open the vendor form", "2. Click the Save button", "3. Enter the bank account", "4. Click the Save button", "5. Enter the tax number",
             "6. Click the Save button", "7. Close the form"]
    lines = plain("Steps in the vendor portal\n\n" + "\n\n".join(steps) + "\n")
    assert [line["text"] for line in lines if line["must"]] == steps
    apart = plain("Scope\n\n2. Reject invoices above 500 EUR\n\n2.1 Check the total\n")
    assert [line["text"] for line in apart if line["must"]] == ["2. Reject invoices above 500 EUR", "2.1 Check the total"]


def test_only_a_line_at_the_edge_of_several_pages_is_their_header_or_footer():
    page = lambda n: f"ACME vendor onboarding\n\nThe robot reads list {n}.\n\nThe list is long.\n\nClick the Save button\n\nThe list is saved.\n\nThe robot closes list {n}.\n\nConfidential, page {n} of 4\n"
    lines = plain("\f".join(page(n) for n in range(1, 5)))
    texts, edges = [line["text"] for line in lines if line["depth"] == 0], [line["text"] for line in lines if line["depth"] == 1]
    assert not [t for t in texts if "ACME" in t or "Confidential" in t]
    assert edges == ["ACME vendor onboarding", "Confidential, page 1 of 4"] and not [line for line in lines if line["depth"] and line["must"]]
    assert texts.count("Click the Save button") == 4 and "The robot reads list 3." in texts


@pytest.mark.parametrize("first, second", [("請求処理", "経費精算"), ("BlankProcess", "BlankProcess"), ("Mailer", "mailer"), ("solution", "Other")])
def test_every_project_has_a_reading_file_of_its_own(tmp_path, first, second):
    for folder, name in (("A", first), ("B", second)):
        make(tmp_path / "src" / folder, {"Main.xaml": says(f"From {folder}")}, name=name)
    write(tmp_path / "src", {"shared.txt": "Both projects read this file.\n" * 20})
    work = tmp_path / "work"
    _, texts = read(tmp_path / "src", work)
    readings = json.loads((work / "lines.json").read_text(encoding="utf-8"))["readings"]
    assert len({r.lower() for r in readings}) == 3, readings
    for said in ("From A", "From B", "Both projects read"):
        assert any(said in t for t in texts.values()), (said, list(texts))
    assert first == "solution" or first in texts


def test_renderings_with_one_file_name_keep_a_reading_each(tmp_path):
    write(tmp_path, {"a/Login.txt": "Sign in to the portal\n", "b/Login.txt": "Sign in to the mailbox\n"})
    run("read", "--rendering", tmp_path / "a" / "Login.txt", tmp_path / "b" / "Login.txt", "--out", tmp_path / "work")
    readings = json.loads((tmp_path / "work" / "lines.json").read_text(encoding="utf-8"))["readings"]
    assert ["portal" in (tmp_path / "work" / r).read_text(encoding="utf-8") for r in readings] == [True, False]


def test_a_cell_stays_in_its_column_when_the_one_before_it_is_empty(tmp_path):
    book = workbook([{"A": "Name", "B": "Value", "C": "Description"}, {"A": "ArchiveFolder", "C": "Leave empty to skip archiving"}])
    text = read(make(tmp_path / "Bot", {"Config.xlsx": book}), tmp_path / "work")[1]["Bot"]
    assert "ArchiveFolder | (empty) | Leave empty to skip archiving" in text


REFX = REPO / "tests" / "tasks" / "uipath-review" / "rpa" / "e2e-reframework-process" / "fixture" / "RefxFull"


def test_a_rewired_framework_transition_is_told(tmp_path):
    main = (REFX / "Main.xaml").read_text(encoding="utf-8")
    ident = {name: re.search(rf'<State (?=[^>]*DisplayName="{name}")[^>]*x:Name="(\w+)"', main)[1] for name in ("Get Transaction Data", "End Process")}
    shipped, wired = (f"<x:Reference>{ident[name]}</x:Reference>" for name in ("Get Transaction Data", "End Process"))
    at = main.index(shipped, main.index('DisplayName="Success"'))
    told = []
    for name, text in (("Shipped", main), ("Rewired", main[:at] + wired + main[at + len(shipped):])):
        shutil.copytree(REFX, tmp_path / name)
        (tmp_path / name / "Main.xaml").write_text(text, encoding="utf-8")
        reading = next(iter(read(tmp_path / name, tmp_path / f"work-{name}")[1].values()))
        told.append([line for line in numbered(reading).values() if line.startswith("Transition ")])
    assert told[0] == [] and len(told[1]) == 1 and 'Transition "Success"' in told[1][0] and '"End Process"' in told[1][0], told


def test_a_framework_step_moved_to_another_branch_is_told(tmp_path):
    main = (REFX / "Main.xaml").read_text(encoding="utf-8")
    call = re.search(r'<ui:InvokeWorkflowFile (?=[^>]*InitAllApplications)[^>]*?(?:/>|>.*?</ui:InvokeWorkflowFile>)', main, re.S)[0]
    first = re.search(r'<Sequence (?=[^>]*DisplayName="First [Rr]un[^"]*")[^>]*>', main)[0]
    moved = main.replace(call, "", 1).replace(first, first + call, 1)
    assert moved != main
    told = []
    for name, text in (("Shipped", main), ("Moved", moved)):
        shutil.copytree(REFX, tmp_path / name)
        (tmp_path / name / "Main.xaml").write_text(text, encoding="utf-8")
        reading = next(iter(read(tmp_path / name, tmp_path / f"work-{name}")[1].values()))
        told.append([line for line in numbered(reading).values() if "InitAllApplications" in line and line.startswith("InvokeWorkflowFile")])
    assert len(told[1]) == len(told[0]) + 1, told


def framework_reading(tmp_path, name, text):
    shutil.copytree(REFX, tmp_path / name)
    (tmp_path / name / "Main.xaml").write_text(text, encoding="utf-8")
    return next(iter(read(tmp_path / name, tmp_path / f"work-{name}")[1].values()))


def test_a_framework_step_moved_out_of_its_branch_is_told(tmp_path):
    main = (REFX / "Main.xaml").read_text(encoding="utf-8")
    call = re.search(r'<ui:InvokeWorkflowFile (?=[^>]*KillAllProcesses)[^>]*?(?:/>|>.*?</ui:InvokeWorkflowFile>)', main, re.S)[0]
    at = main.index(call)
    end = main.index("</If>", at) + len("</If>")
    moved = main[:at] + main[at + len(call):end] + call + main[end:]
    told = [[line for line in numbered(framework_reading(tmp_path, name, text)).values() if "KillAllProcesses" in line and line.startswith("InvokeWorkflowFile")]
            for name, text in (("Shipped", main), ("Out", moved))]
    assert len(told[1]) == len(told[0]) + 1, told


def test_a_password_in_a_table_without_headings_is_masked(tmp_path):
    book = workbook([{"A": "InputFolder", "B": "C:\\RPA\\InputFolder"}, {"A": "SapUser", "B": "robot1"}, {"A": "SapPassword", "B": "Welcome1!"}])
    text = "\n".join(read(make(tmp_path / "Bot", {"Config.xlsx": book, "Data/logins.csv": "LoginUrl;https://erp.example.test/login/url\nSapPassword;Welcome1!\n"}), tmp_path / "work")[1].values())
    assert "robot1" in text and "Welcome1!" not in text, text


DECISION = """<Flowchart DisplayName="Post"><Flowchart.StartNode><FlowDecision x:Name="__ReferenceID0" DisplayName="Already posted?" Condition="[posted]">
<FlowDecision.False><FlowStep x:Name="__ReferenceID1"><ui:LogMessage DisplayName="Post it" Message="[&quot;Post&quot;]" /></FlowStep></FlowDecision.False></FlowDecision></Flowchart.StartNode></Flowchart>
<ui:RetryScope DisplayName="Until it is there"><ui:RetryScope.ActivityBody><ActivityAction><ui:LogMessage DisplayName="Look" Message="[&quot;Look&quot;]" /></ActivityAction></ui:RetryScope.ActivityBody>
<ui:RetryScope.Condition><ActivityFunc x:TypeArguments="x:Boolean"><ui:IsTrue DisplayName="Found" Expression="[found]" /></ActivityFunc></ui:RetryScope.Condition></ui:RetryScope>"""


def test_the_branch_a_step_stands_in_is_told(tmp_path):
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(DECISION)}), tmp_path / "work")[1]["Bot"]
    lines = [line.strip() for line in text.splitlines()]
    at = lambda part: next(i for i, line in enumerate(lines) if part in line)
    assert any(line.endswith("False:") for line in lines[at("Already posted?"):at('"Post it"')]), text
    assert any(line.endswith("Condition:") for line in lines[at('"Look"'):at('"Found"')]), text


SWITCHES = """<Switch x:TypeArguments="x:String" DisplayName="By country" Expression="[country]"><Switch.Default><ui:LogMessage DisplayName="Other" Message="[&quot;Other country&quot;]" /></Switch.Default>
<x:Null x:Key="CH" /><ui:LogMessage x:Key="DE" DisplayName="German" Message="[&quot;German invoice&quot;]" /></Switch>
<Flowchart DisplayName="Route"><Flowchart.StartNode><FlowSwitch x:TypeArguments="x:String" x:Name="__ReferenceID0" DisplayName="By status" Expression="[status]">
<FlowStep x:Name="__ReferenceID1"><x:Key>Open</x:Key><ui:LogMessage DisplayName="Work it" Message="[&quot;Working&quot;]" /></FlowStep>
<x:Reference>__ReferenceID1<x:Key>Reopened</x:Key></x:Reference></FlowSwitch></Flowchart.StartNode></Flowchart>
<ui:LogMessage DisplayName="Done" Message="[&quot;Done&quot;]"><sap2010:Annotation.AnnotationText>Told to finance
every evening</sap2010:Annotation.AnnotationText></ui:LogMessage>"""


def test_every_case_of_a_switch_and_an_annotation_written_as_an_element_are_told(tmp_path):
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(SWITCHES)}), tmp_path / "work")[1]["Bot"]
    said = list(numbered(text).values())
    assert "case CH: (nothing)" in said and "case DE:" in said and "case Open:" in said and "Default:" in text, text
    assert 'case Reopened: → #__ReferenceID1 "Work it"' in said, text
    assert 'note="Told to finance ⏎ every evening"' in text


HIDDEN = "(secret, not shown)"
OTHER_NUMBERS = "The source does not read as it did before: the references {@…} a genome being written already holds are the earlier reading's numbers"


def test_a_second_reading_of_the_same_source_keeps_what_was_judged(project, tmp_path, example):
    work = tmp_path / "work"
    assert OTHER_NUMBERS not in read(project, work)[0], "the first reading has none before it"
    genome = stating(example, SAID)
    assert "3 lines to judge: 1-3" in run("trace", work, genome, "--lines", "1-3").stdout
    write(work, {"left-out.txt": "4-6: not built\n"})
    kept = {p.name: p.read_text(encoding="utf-8") for p in work.iterdir()}
    assert {"left-out.txt", "lines.json"} < set(kept) and any("-check-1-" in name for name in kept) and any(name.endswith("-trace.json") for name in kept)
    out = read(project, work)[0]
    assert "no longer applies" not in out and OTHER_NUMBERS not in out
    assert {p.name: p.read_text(encoding="utf-8") for p in work.iterdir()} == kept
    assert "nothing changed" in run("trace", work, genome, "--lines", "1-3").stdout


def test_reasons_given_for_an_earlier_reading_no_longer_count(project, tmp_path):
    work = tmp_path / "work"
    read(project, work)
    write(work, {"left-out.txt": "1-6: not built\n", "part1-left-out.txt": "1-6: not built\n", "x-changed-2-1.txt": "old"})
    (project / "Main.xaml").write_text(MAIN.replace("Run started", "The run started"), encoding="utf-8")
    out = read(project, work)[0]
    assert "left-out.txt" in out and "no longer applies" in out and out.count(OTHER_NUMBERS) == 1
    assert (work / "left-out.txt.old").exists() and (work / "part1-left-out.txt.old").exists() and not (work / "x-changed-2-1.txt").exists()
    notes = tmp_path / "part-notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    assert " 0 are left out with a reason" in run("trace", work, notes, ok=False).stdout


def with_steps(example, objects, data="none"):
    """The example genome with a Source Map whose steps each name OBJECTS and the data sets DATA."""
    text = example.read_text(encoding="utf-8").split("\n## Source Map")[0].rstrip()
    steps = re.findall(r"^(\d+)\. \*\*", text.split("\n## Workflow\n", 1)[1].split("\n## ", 1)[0], re.M)
    example.write_text(f"{text}\n\n## Source Map\n\n| Row | Value |\n|---|---|\n| Source framework | UiPath |\n\n### Steps\n\n"
                       "| Step | Source objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n"
                       + "".join(f"| {n} | {objects} | {data} | 0 | |\n" for n in steps), encoding="utf-8")
    return example


@pytest.fixture
def two_projects(tmp_path):
    """The working folder and the readings of a solution whose projects A and B both start at Main.xaml."""
    for folder in "AB":
        make(tmp_path / "src" / folder, {"Main.xaml": says(f"From {folder}")}, name=folder)
    return tmp_path / "two", read(tmp_path / "src", tmp_path / "two")[1]


def test_an_entry_point_is_named_by_its_own_path_when_projects_share_the_file_name(two_projects, example):
    out = run("trace", two_projects[0], with_steps(example, "`A/Main.xaml`"), ok=False).stdout
    assert re.search(r"^ENTRY no Source Map names: B/Main\.xaml$", out, re.M), out
    out = run("trace", two_projects[0], with_steps(example, "`A/Main.xaml`, `B/Main.xaml`"), ok=False).stdout
    assert "ENTRY" not in out, out


def test_an_entry_point_is_not_named_by_a_file_of_that_name_in_another_folder(tmp_path, example):
    read(make(tmp_path / "Bot", {"Main.xaml": says("One"), "Old/Main.xaml": says("Two")}), tmp_path / "work")
    out = run("trace", tmp_path / "work", with_steps(example, "`Old/Main.xaml`"), ok=False).stdout
    assert re.search(r"^ENTRY no Source Map names: Main\.xaml$", out, re.M), out


def test_a_part_s_trace_checks_the_paths_of_its_own_sources(two_projects, example):
    work, texts = two_projects
    lines = ["--lines", number_of(texts["B"], "From B")]
    out = run("trace", work, with_steps(example, "`B/Mian.xaml`"), *lines, ok=False).stdout
    assert "STEP TABLE names no file of the source: B/Mian.xaml" in out and "ENTRY no Source Map names: B/Main.xaml\n" in out, out
    out = run("trace", work, with_steps(example, "`B/Main.xaml`"), *lines, ok=False).stdout
    assert "STEP TABLE" not in out and "ENTRY" not in out, out


def test_what_only_reconciliation_settles_does_not_keep_a_part_from_its_readers(reading, tmp_path, example):
    text = with_steps(example, "`Main.xaml`").read_text(encoding="utf-8")
    text = re.sub(r" \(BR-01\)\n"," {@1-3}\n", text, count=1).replace(APPLICATIONS, f"The mail goes out in {{{{ref:Notify.Send}}}}.\n\n{APPLICATIONS}", 1)
    example.write_text(text, encoding="utf-8")
    part = run("trace", reading[0], example, "--lines", "1-3", ok=False).stdout
    assert re.search(r"^CHECK ", part, re.M) and "business rule without its ID" in part and "{{ref:Notify.Send}}" in part, part
    whole = run("trace", reading[0], example, ok=False).stdout
    assert "FAIL: " in whole and "business rule without its ID" in whole and "No CHECK file yet" in whole


@pytest.mark.parametrize("name, content, reason", [
    ("project.json", '{"name": "Bot",', "JSON"),
    ("Config.xlsx", b"this is no archive at all, though it is named like a workbook", "workbook"),
    ("Empty.xlsx", b"PK\x05\x06" + b"\0" * 18, "workbook"),
])
def test_a_file_that_cannot_be_read_is_listed_and_the_rest_is_read(tmp_path, name, content, reason):
    root = make(tmp_path / "Bot", {"Main.xaml": MAIN, "empty.json": "null"})
    write(root, {name: content})
    text = read(root, tmp_path / "work")[1]["Bot"]
    unread = text.split("## Files not read here", 1)[1]
    assert name in unread and reason in unread and "Run started" in text


def test_a_file_too_large_to_hold_as_text_is_listed_and_the_rest_is_read(tmp_path):
    root = make(tmp_path / "Bot", {"Main.xaml": MAIN})
    for name in ("export.json", "video.mp4"):
        with open(root / name, "wb") as f:
            f.truncate(600 * 1024 * 1024)
    text = read(root, tmp_path / "work")[1]["Bot"]
    unread = text.split("## Files not read here", 1)[1]
    assert "export.json" in unread and "video.mp4" in unread and "Run started" in text


def test_a_file_in_another_encoding_is_read_and_says_so(tmp_path):
    root = make(tmp_path / "Bot", {"Main.xaml": b"\xff\xfe" + MAIN.encode("utf-16-le"), "countries.csv": "Land;Regel\nÖsterreich;Prüfen\n".encode("cp1252")})
    text = read(root, tmp_path / "work")[1]["Bot"]
    assert "Run started" in text and "Österreich;Prüfen" in text
    assert re.search(r"^## countries\.csv \(.*windows-1252", text, re.M), text


def test_a_package_file_above_uipath_projects_does_not_merge_them(tmp_path):
    for name in ("Dispatcher", "Performer"):
        make(tmp_path / "repo" / name, {"Main.xaml": says(name)}, name=name)
    write(tmp_path / "repo", {"package.json": '{"name": "tooling"}', "scripts/pack.js": "pack('all the projects')\n"})
    texts = read(tmp_path / "repo", tmp_path / "work")[1]
    assert {"Dispatcher", "Performer"} <= set(texts) and '["Dispatcher"]' in texts["Dispatcher"]
    everything = "".join(texts.values())
    assert everything.count('["Dispatcher"]') == 1 and "pack('all the projects')" in everything


def test_a_package_file_inside_a_uipath_project_belongs_to_it(tmp_path):
    write(tmp_path / "src", {"review/project.uiproj": '{"Name": "review", "ProjectType": "AppV2"}', "review/source/package.json": '{"name": "web"}',
                             "review/source/src/App.tsx": "export const App = () => <h1>Review it</h1>;\n"})
    texts = read(tmp_path / "src", tmp_path / "work")[1]
    assert list(texts) == ["review"] and "Review it" in texts["review"]


def test_a_solution_s_projects_are_the_ones_it_lists_and_every_uipath_project(tmp_path):
    root = tmp_path / "repo"
    make(root / "Sol" / "Bot", {"Main.xaml": says("In the solution")}, name="Bot")
    make(root / "Tools" / "Spare", {"Main.xaml": says("Beside it")}, name="Spare")
    listed = [{"Type": "Process", "ProjectRelativePath": "Bot/project.json"}, {"Type": "Agent", "ProjectRelativePath": "agent/pyproject.toml"},
              {"Type": "Process", "ProjectRelativePath": "Gone/project.json"}]
    write(root, {"package.json": '{"name": "tooling"}', "web/package.json": '{"name": "web"}', "web/index.js": "start('the web part')\n",
                 "Sol/agent/pyproject.toml": '[project]\nname = "agent"\n', "Sol/agent/main.py": "ask('the model')\n",
                 "Sol/Sol.uipx": json.dumps({"SolutionId": "s", "Projects": listed})})
    out, texts = read(root, tmp_path / "work")
    assert set(texts) == {"Bot", "Spare", "agent", "solution"}, set(texts)
    assert "the web part" in texts["solution"] and "tooling" in texts["solution"] and "ask('the model')" in texts["agent"]
    assert "Gone/project.json" in out


def test_a_folder_left_out_is_named_with_its_files_and_mocks_are_read(tmp_path):
    root = make(tmp_path / "Bot", {"Main.xaml": MAIN, "Mocks/Rates.xaml": says("A mocked rate"), "dist/a.js": "a", "dist/sub/b.js": "b", "bin/x.dll": "x",
                                   ".claude/rules/project-context.md": "# Context\n\nThe clerk reads the summary.\n", ".claude/settings.json": "{}"})
    out, texts = read(root, tmp_path / "work")
    assert "A mocked rate" in texts["Bot"] and "The clerk reads the summary." in texts["Bot"]
    left = next(line for line in out.splitlines() if "olders not read" in line)
    assert "dist (2" in left and ".claude (1" in left and "bin" not in left, out


def test_show_prints_the_whole_activity(tmp_path):
    mail = lambda n: f'<ui:SendMail DisplayName="Mail {n}" Body="Dear customer,\n' + "\n".join(f"line {n}-{i}" for i in range(1, 52)) + '" />'
    root, work = make(tmp_path / "Bot", {"Main.xaml": xaml(f"\n{mail(1)}\n{mail(2)}\n")}), tmp_path / "work"
    text = read(root, work)[1]["Bot"]
    for n in (1, 2):
        shown = run("show", work, number_of(text, f"Mail {n}")).stdout
        assert f"line {n}-1\n" in shown and f"line {n}-51" in shown and f"line {3 - n}-" not in shown


def test_show_says_what_it_leaves_out(tmp_path):
    body = ('\n<If DisplayName="Large?" Condition="[amount &gt; 5]">\n<If.Then>\n<ui:LogMessage DisplayName="Tell"\nMessage="Big" />\n</If.Then>\n</If>\n'
            '<ui:SendMail DisplayName="Long mail" Body="' + "\n".join(f"line {i}" for i in range(1, 700)) + '" />\n')
    root, work = make(tmp_path / "Bot", {"Main.xaml": xaml(body)}), tmp_path / "work"
    text = read(root, work)[1]["Bot"]
    shown = run("show", work, number_of(text, "Large?")).stdout
    assert "amount &gt; 5" in shown and "</If>" in shown and "Big" not in shown, shown
    assert re.search(rf"2 lines: number {number_of(text, chr(34) + 'Tell')}\b", shown), shown
    shown = run("show", work, number_of(text, "Long mail")).stdout
    assert int(re.search(r"(\d+) more lines", shown)[1]) == 699 - len(re.findall(r": .*line \d+\"?", shown)), shown


def test_show_gives_the_source_behind_a_json_line_and_a_workbook_row(tmp_path):
    flow = {"nodes": [{"id": "ask", "type": "core.action.script", "position": {"x": 1}, "inputs": {"script": "return 1;"},
                       "outputs": {"output": {"type": "object", "source": "=result.response", "var": "output"}}}], "edges": [{"id": "e1", "sourceNodeId": "ask", "targetNodeId": "end"}]}
    root, work = tmp_path / "Bot", tmp_path / "work"
    write(root, {"project.uiproj": '{"Name": "Bot", "ProjectType": "Flow"}', "Bot.flow": json.dumps(flow),
                 "Data.xlsx": workbook([{"A": "Name", "C": "Text"}, {"A": "Mail", "C": "A text of its own. " * 300}])})
    text = read(root, work)[1]["Bot"]
    shown = run("show", work, number_of(text, "return 1;")).stdout
    assert "nodes[0]" in shown and '"source": "=result.response"' in shown and '"position"' in shown, shown
    shown = run("show", work, number_of(text, "ask → end")).stdout
    assert "edges" in shown and '"sourceNodeId": "ask"' in shown, shown
    shown = run("show", work, number_of(text, "Mail |")).stdout
    assert "A2: Mail" in shown and "C2: " in shown and shown.count("A text of its own.") == 300


def test_a_rendering_is_shown_as_one_and_its_loops_are_work_per_item(tmp_path):
    write(tmp_path, {"in/Login.txt": "Sign in to the portal\nFor each invoice\n"})
    out = run("read", "--rendering", tmp_path / "in" / "Login.txt", "--out", tmp_path / "work").stdout
    assert re.search(r"work per item: loops .* 2$", out, re.M), out
    assert "the rendering, not the source" in run("show", tmp_path / "work", 1).stdout


RATES = "Country        Rate\nGermany        19 percent\nAustria        20 percent\nFrance         21 percent\nItaly          22 percent\n"


def test_a_table_row_nobody_names_beside_one_that_is_named_is_asked_about(tmp_path):
    lines = [{"file": "rates.pdf", "line": 0, "text": line["text"], "name": "rates.pdf", "table": f"rates.pdf {line['table']}"} for line in plain(RATES)]
    write(tmp_path / "work", {"lines.json": json.dumps({"readings": [], "sources": [], "document": True, "lines": lines})})
    notes = tmp_path / "part-notes.md"
    notes.write_text("# Notes\n\nThe rates {@1}, Austria 20 percent {@3}, Italy 22 percent {@5}.\n", encoding="utf-8")
    out = run("trace", tmp_path / "work", notes, "--lines", "1-5").stdout
    asked =out.split("no statement names; confirm each", 1)[1]
    assert "2 Germany" in asked and "4 France" in asked and " 0 are open" in out


def test_a_line_break_in_a_name_or_a_description_starts_no_line(tmp_path):
    body = '<ui:LogMessage DisplayName="Log&#xA;7 times" Message="Hi" /><Switch x:TypeArguments="x:String" DisplayName="S"><ui:LogMessage x:Key="a&#xA;8 b" DisplayName="K" Message="Ho" /></Switch>'
    root = make(tmp_path / "Bot", {"Main.xaml": xaml(body)}, description="Runs daily:\n1 reads the mailbox\n2 pays the invoice")
    text = read(root, tmp_path / "work")[1]["Bot"]
    starts = [int(n) for n in re.findall(r"^(\d+) ", text, re.M)]
    assert starts == list(range(1, len(starts) + 1)) and "1 reads the mailbox" in text, text


def test_every_loop_is_work_per_item_whatever_its_prefix(tmp_path):
    files = {f"{n}.xaml": xaml(f'<{tag} DisplayName="L" />', name=n) for n, tag in (("Main", "While"), ("Two", "DoWhile"), ("Three", 'ForEach x:TypeArguments="x:String"'), ("Four", "ui:ForEachRow"))}
    out = read(make(tmp_path / "Bot", files), tmp_path / "work")[0]
    line = next(line for line in out.splitlines() if "work per item" in line)
    assert all(f in line for f in files), out


def test_a_node_s_own_error_output_is_told_and_the_usual_one_is_not(tmp_path):
    usual = {"type": "object", "description": "Error information if the node fails", "source": "=Error", "var": "error"}
    own = {"type": "string", "source": "=result.reason", "var": "rejectedBecause"}
    node = lambda ident, error: {"id": ident, "type": "core.action.script", "inputs": {"script": "return 1;"}, "outputs": {"error": error}}
    write(tmp_path / "Bot", {"project.uiproj": '{"Name": "Bot", "ProjectType": "Flow"}', "Bot.flow": json.dumps({"nodes": [node("one", usual), node("two", own)], "edges": []})})
    text = read(tmp_path / "Bot", tmp_path / "work")[1]["Bot"]
    assert "rejectedBecause" in text and "Error information" not in text


TEXTS = {
    "single-quoted and backtick": ("tools.js", "send('Invoice was rejected');\nsend(`Hello ${name}, your invoice is late`);\n", ["Invoice was rejected", ", your invoice is late"]),
    "over several lines": ("tools.py", 'BODY = """Dear customer,\nplease send the form again.\n"""\n', ["Dear customer,", "please send the form again."]),
    "JSX": ("App.tsx", 'export const App = () => (\n  <main title="Open cases">\n    <p>Approve the invoice</p>\n    <b>Total of {count} rows</b>\n  </main>\n);\n', ["Open cases", "Approve the invoice", "Total of"]),
    "literal attribute": ("Steps.xaml", xaml('<ui:SendMail DisplayName="Mail it out" Subject="Invoice rejected today" Selector="&lt;html title=\'Big page\' /&gt;" />'), ["Invoice rejected today"]),
    "JSON prompt": ("agent.json", json.dumps({"type": "lowCode", "messages": [{"role": "system", "content": "You check invoices for {{company}}.\nNever invent a number."}]}), ["You check invoices for", "Never invent a number."]),
}


@pytest.mark.parametrize("kind", list(TEXTS))
def test_trace_asks_for_every_form_of_text(tmp_path, kind):
    name, content, expected = TEXTS[kind]
    root, work = make(tmp_path / "Bot", {"Main.xaml": MAIN, name: content}), tmp_path / "work"
    text = read(root, work)[1]["Bot"]
    notes = tmp_path / "part-notes.md"
    notes.write_text(f"# Notes\n\nDoes it all. {{@1-{len(numbered(text))}}}\n", encoding="utf-8")
    asked = run("trace", work, notes, ok=False).stdout.split("TEXT ", 1)[1].split("Strict check", 1)[0]
    for piece in expected:
        assert f'"{piece}"' in asked, asked
    assert not re.search("Mail it out|Big page|Send the old mail", asked)


# --- Which workflows are called -----------------------------------------------------------------

def call(name):
    return f'<ui:InvokeWorkflowFile DisplayName="Call" WorkflowFileName="{name}" />'


def test_a_workflow_whose_name_starts_like_a_licence_file_s_is_read(tmp_path):
    files = {"Main.xaml": xaml(call("LicenseCheck.xaml") + call("LicensePlateLookup.xaml")), "LicenseCheck.xaml": says("Licence is valid"),
             "LicensePlateLookup.xaml": says("Plate found"), "LICENSE": "Terms of use\n", "LICENSE.txt": "Terms of use\n"}
    out, texts = read(make(tmp_path / "Bot", files), tmp_path / "work")
    assert "Licence is valid" in texts["Bot"] and "Plate found" in texts["Bot"] and "Terms of use" not in texts["Bot"]
    assert "3 workflows" in out and "not among" not in out


@pytest.mark.parametrize("off", ["<ui:CommentOut DisplayName=\"Off\"><ui:CommentOut.Body><Sequence>{}</Sequence></ui:CommentOut.Body></ui:CommentOut>", "<!-- {} -->"])
def test_a_workflow_only_switched_off_code_calls_is_reached_by_no_entry_point(tmp_path, off):
    body = off.format(call("Old.xaml") + '<ui:AddQueueItem DisplayName="Queue it" QueueType="Invoices" />') + call("New.xaml")
    out = read(make(tmp_path / "Bot", {"Main.xaml": xaml(body), "Old.xaml": says("Old way"), "New.xaml": says("New way")}), tmp_path / "work")[0]
    assert re.search(r"no entry point reaches: Old\.xaml$", out, re.M) and "queue items" not in out, out


def test_a_coded_call_counts_unless_it_is_a_comment(tmp_path):
    code = 'public class Main : CodedWorkflow {\n  public void Execute() {\n    // workflows.Old();\n    /* RunWorkflow("Older.xaml"); */\n    RunWorkflow("Steps/New.xaml");\n    workflows.Prüfen();\n  }\n}\n'
    files = {"Main.cs": code, "Old.xaml": says("a"), "Older.xaml": says("b"), "Steps/New.xaml": says("c"), "Prüfen.xaml": says("d")}
    out = read(make(tmp_path / "Bot", files, main="Main.cs", entryPoints=[{"filePath": "Main.cs"}]), tmp_path / "work")[0]
    assert re.search(r"no entry point reaches: Old\.xaml, Older\.xaml$", out, re.M), out


@pytest.mark.parametrize("spelling", [".\\Sub Ordner\\Prüfen.xaml", "Sub Ordner/Prüfen.xaml", "Sub Ordner\\.\\Prüfen.xaml", "[&quot;Sub Ordner\\Prüfen.xaml&quot;]", "SUB ORDNER\\prüfen.XAML"])
def test_a_called_workflow_is_found_however_its_path_is_spelled(tmp_path, spelling):
    out = read(make(tmp_path / "Bot", {"Main.xaml": xaml(call(spelling)), "Sub Ordner/Prüfen.xaml": says("Checked")}), tmp_path / "work")[0]
    assert "no entry point reaches" not in out and "not among" not in out, out


def test_a_call_written_as_an_element_is_followed(tmp_path):
    element = ('<ui:InvokeWorkflowFile DisplayName="Call"><ui:InvokeWorkflowFile.WorkflowFileName><InArgument x:TypeArguments="x:String">{}</InArgument>'
               '</ui:InvokeWorkflowFile.WorkflowFileName></ui:InvokeWorkflowFile>')
    code = '<CSharpValue x:TypeArguments="x:String">"Two.xaml"</CSharpValue>'
    out = read(make(tmp_path / "Bot", {"Main.xaml": xaml(element.format("One.xaml") + element.format(code)), "One.xaml": says("1"), "Two.xaml": says("2")}), tmp_path / "work")[0]
    assert "no entry point reaches" not in out and "invoked" not in out, out


def test_a_name_with_a_composed_letter_finds_the_file_with_a_decomposed_one(tmp_path):
    composed, decomposed = "Pr\u00fcfung.xaml", "Pru\u0308fung.xaml"
    root = make(tmp_path / "Bot", {decomposed: xaml(call("\u00c4ndern.xaml")), "A\u0308ndern.xaml": says("Changed")}, main=composed, entryPoints=[{"filePath": composed}])
    out = read(root, tmp_path / "work")[0]
    assert "none declared" not in out and "no entry point reaches" not in out and "not here" not in out, out


def test_a_call_that_finds_no_file_and_one_computed_at_run_time_are_told_with_their_line(tmp_path):
    body = "\n" + call("Gone.xaml") + "\n" + call("[in_Handler]") + "\n"
    out, texts = read(make(tmp_path / "Bot", {"Main.xaml": xaml(body), "Handlers/Mail.xaml": says("Mailed")}), tmp_path / "work")
    assert re.search(r"not among the project's files: Gone\.xaml \(Main\.xaml line 2\)$", out, re.M), out
    assert re.search(r"by a name computed at run time: in_Handler \(Main\.xaml line 3\)$", out, re.M), out
    assert "no entry point reaches by name: Handlers/Mail.xaml. Any of them may be what a computed call above runs" in out
    assert "## Handlers/Mail.xaml (no entry point reaches it by its name)" in texts["Bot"]


def test_an_entry_point_that_is_not_there_is_told(tmp_path):
    out = read(make(tmp_path / "Bot", {"Main.xaml": says("Hi")}, entryPoints=[{"filePath": "Main.xaml"}, {"filePath": "Nightly.xaml"}]), tmp_path / "work")[0]
    assert re.search(r"entry points the manifest names that are not here: Nightly\.xaml$", out, re.M), out


# --- What is read -------------------------------------------------------------------------------

def test_each_project_says_for_itself_that_it_declares_no_resource(tmp_path):
    queue = xaml('<ui:AddQueueItem DisplayName="Queue it" QueueType="Invoices" />')
    settings = json.dumps({"UiPath.UiAutomation.Activities.Browser.BrowserType": "Edge"})
    for name, body in (("A", says("No queue here")), ("B", queue), ("C", queue)):
        make(tmp_path / "src" / name, {"Main.xaml": body, "bindings_v2.json": '{"version": "2.0", "resources": []}', ".settings/Release/settings-1.json": settings}, name=name)
    make(tmp_path / "src" / "D", {"Main.xaml": xaml('<ui:OpenBrowser DisplayName="Open" Url="x" />'), ".settings/Release/settings-1.json": settings}, name="D")
    texts = read(tmp_path / "src", tmp_path / "work")[1]
    assert [name for name in "ABCD" if re.search(r"^\d+ no resource is declared", texts[name], re.M)] == ["B", "C"]
    assert "BrowserType=Edge" in texts["D"] and "BrowserType=Edge" not in texts["B"]


def test_a_solution_s_project_outside_the_source_is_named_and_not_read(tmp_path):
    make(tmp_path / "all" / "Sol" / "Bot", {"Main.xaml": says("Inside")})
    write(tmp_path / "all", {"private/project.json": '{"name": "Private"}', "private/notes.json": '{"note": "Not for the reading"}',
                             "Sol/Sol.uipx": json.dumps({"Projects": [{"Type": "Process", "ProjectRelativePath": p} for p in ("Bot/project.json", "../private/notes.json")]})})
    out, texts = read(tmp_path / "all" / "Sol", tmp_path / "work")
    assert "Not for the reading" not in "".join(texts.values()) and "Inside" in texts["Bot"]
    assert "outside the source folder, not read: ../private/notes.json" in out and out.split("holds them all: ")[1].splitlines()[0].endswith("/all"), out


def test_nodes_that_share_a_name_are_told_apart_where_one_is_referred_to(tmp_path):
    node = lambda ident, label: {"id": ident, "type": "core.action.script", "display": {"label": label}, "inputs": {"script": "return 1;"}}
    flow = {"nodes": [node("Script_a1B2c3", "Check"), node("Script_d4E5f6", "Check"), node("Script_g7H8i9", "Pay")],
            "edges": [{"sourceNodeId": "Script_a1B2c3", "targetNodeId": "Script_g7H8i9"}, {"sourceNodeId": "Script_g7H8i9", "targetNodeId": "Script_d4E5f6"}]}
    write(tmp_path / "Bot", {"project.uiproj": '{"Name": "Bot", "ProjectType": "Flow"}', "Bot.flow": json.dumps(flow)})
    text = read(tmp_path / "Bot", tmp_path / "work")[1]["Bot"]
    assert "Check (Script_a1B2c3) → Pay" in text and "Pay → Check (Script_d4E5f6)" in text and "Script_g7H8i9" not in text, text
    assert text.count("Script_a1B2c3") == 2, "the node itself says which of the two it is"


def test_a_workflow_file_alone_is_a_project_of_one_file(tmp_path):
    root = make(tmp_path / "Bot", {"Main.xaml": xaml(call("Steps\\Post.xaml")), "Steps/Post.xaml": says("Posted")})
    out, texts = read(root / "Main.xaml", tmp_path / "work")
    assert list(texts) == ["Main"] and "entry points: Main.xaml" in out and "Posted" not in texts["Main"]
    assert "not among the project's files: Steps/Post.xaml (Main.xaml line 1)" in out.replace("\\", "/"), out


@pytest.mark.parametrize("source, flags, told", [("empty", [], "Nothing in"), ("gone", [], "does not exist"), ("Bot", ["--project", "Bto"], "No project is named Bto. The projects here: Bot"),
                                                 ("Bot/picture.png", [], "Nothing in")])
def test_a_reading_of_nothing_fails(tmp_path, source, flags, told):
    make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "picture.png": b"\x89PNG"})
    (tmp_path / "empty").mkdir()
    done = run("read", tmp_path / source, "--out", tmp_path / "work", *flags, ok=False)
    assert done.returncode == 2 and told in done.stderr and not list((tmp_path / "work").glob("*.txt")), done.stdout + done.stderr


def test_a_project_is_picked_by_its_name(tmp_path):
    for name in "AB":
        make(tmp_path / "src" / name, {"Main.xaml": says(f"From {name}")}, name=name)
    assert list(read(tmp_path / "src", tmp_path / "work", "--project", "B")[1]) == ["B"]


@pytest.mark.parametrize("where", ["readings", "docs/readings"])
def test_the_folder_of_the_readings_is_no_source(tmp_path, where):
    root = make(tmp_path / "Bot", {"Main.xaml": says("Hi")})
    first = read(root, root / where)[1]
    out, second = read(root, root / where)
    assert first == second and "the --out folder" in out
    into = run("read", root, "--out", root, ok=False)
    assert into.returncode == 2 and "source folder itself" in into.stderr and not (root / "lines.json").exists()


@pytest.mark.parametrize("cut", ["</Sequence></Activity>", "</Activity>", 'Message="[&quot;Second'])
def test_a_workflow_cut_short_is_listed_as_damaged(tmp_path, cut):
    whole = xaml('<ui:LogMessage DisplayName="One" Message="[&quot;First&quot;]" /><ui:LogMessage DisplayName="Two" Message="[&quot;Second&quot;]" />')
    text = read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "Cut.xaml": whole[:whole.index(cut)]}), tmp_path / "work")[1]["Bot"]
    unread = text.split("## Files not read here", 1)[1]
    assert re.search(r"Cut\.xaml \(.*\): damaged: <\w+> is never closed", unread) and "First" not in text and "Hi" in text


# --- Values and documents -----------------------------------------------------------------------

def test_a_number_is_printed_with_the_digits_the_source_gives_it(tmp_path):
    source = '{"id": 9007199254740993, "account": 12345678901234567890, "rate": 1.10, "limit": 500, "text": "1.10", "all": [1.50, 2]}'
    root, work = make(tmp_path / "Bot", {"config.json": source}), tmp_path / "work"
    text = read(root, work)[1]["Bot"]
    for kept in ("id: 9007199254740993", "account: 12345678901234567890", "rate: 1.10", "limit: 500", "1.50, 2"):
        assert kept in text, text
    assert run("show", work, number_of(text, "rate: ")).stdout.rstrip().endswith("1.10")


STYLES = ('<styleSheet><numFmts><numFmt numFmtId="170" formatCode="yyyy\\-mm\\-dd"/><numFmt numFmtId="171" formatCode="hh:mm"/></numFmts>'
          '<cellXfs><xf numFmtId="0"/><xf numFmtId="170"/><xf numFmtId="171"/><xf numFmtId="22"/></cellXfs></styleSheet>')


def raw_workbook(cells, properties=""):
    """A workbook of one sheet whose cells, by their address, are XML: (style, what the cell holds)."""
    rows = {}
    for at, (style, inside) in cells.items():
        rows.setdefault(int(re.sub(r"\D", "", at)), []).append(f'<c r="{at}" s="{style}">{inside}</c>')
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns:r="r">{properties}<sheets><sheet name="S" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/styles.xml", STYLES)
        z.writestr("xl/worksheets/sheet1.xml", "<worksheet><sheetData>" + "".join(f'<row r="{n}">{"".join(row)}</row>' for n, row in rows.items()) + "</sheetData></worksheet>")
    return data.getvalue()


def test_a_time_and_a_date_read_as_the_workbook_shows_them(tmp_path):
    cells = {"A1": (0, "<v>1</v>"), "A2": (2, "<v>0.375</v>"), "A3": (1, "<v>43000</v>"), "A4": (3, "<v>43000.5</v>"), "A5": (1, "<v>1</v>"), "A6": (2, "<v>0</v>")}
    root = make(tmp_path / "Bot", {"Since1900.xlsx": raw_workbook(cells), "Since1904.xlsx": raw_workbook(cells, '<workbookPr date1904="1"/>')})
    text = read(root, tmp_path / "work")[1]["Bot"]
    first, second = text.split("## Since1900.xlsx")[1].split("## Since1904.xlsx")
    assert re.findall(r"^\d+\s+(.*)$", first, re.M) == ["1", "09:00", "2017-09-22", "2017-09-22 12:00:00", "1900-01-01", "00:00"], first
    assert "2021-09-23\n" in second and "2021-09-23 12:00:00" in second and "09:00" in second, second


def test_a_cell_that_shares_a_formula_says_where_it_stands(tmp_path):
    shared = lambda text="": f'<f t="shared" si="0"{" ref=" + chr(34) + "B2:B4" + chr(34) if text else ""}>{text}</f>'
    cells = {"A1": (0, "<v>1</v>"), "B2": (0, f"{shared('A2*2')}<v>2</v>"), "B3": (0, f"{shared()}<v>4</v>"), "B4": (0, f"{shared()}<v>6</v>"),
             "C5": (0, '<f t="array" ref="C5:C6">TRIM(A1:A2)</f><v>8</v>'), "C6": (0, "<v>9</v>")}
    text = read(make(tmp_path / "Bot", {"Sums.xlsx": raw_workbook(cells)}), tmp_path / "work")[1]["Bot"]
    for said in ("2 (formula A2*2)", "4 (formula shared with B2)", "6 (formula shared with B2)", "9 (formula shared with C5)"):
        assert said in text, text


def test_what_a_content_control_holds_of_a_word_table_is_read(tmp_path):
    p = lambda t: f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>"
    cell, control = lambda t: f"<w:tc>{p(t)}</w:tc>", lambda inside: f"<w:sdt><w:sdtPr/><w:sdtContent>{inside}</w:sdtContent></w:sdt>"
    row = lambda *cells: f"<w:tr>{''.join(cells)}</w:tr>"
    table = row(cell("Rule"), cell("Value")) + row(cell("Approve above"), control(cell("5000 EUR"))) + control(row(cell("Reject above"), cell("90000 EUR")))
    with zipfile.ZipFile(tmp_path / "design.docx", "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{control(p("Runs weekly."))}<w:tbl>{table}</w:tbl></w:body></w:document>')
    run("read", "--document", tmp_path / "design.docx", "--out", tmp_path / "work")
    assert numbered((tmp_path / "work" / "design.txt").read_text(encoding="utf-8")) == {1: "Runs weekly.", 2: "Approve above | 5000 EUR", 3: "Reject above | 90000 EUR"}


def test_a_fence_on_one_line_opens_no_block_of_code(tmp_path):
    (tmp_path / "design.md").write_text("Run this:\n\n```SELECT id FROM invoices```\n\nReject the invoice\nwhen it is over 5000.\n\n````sql\nSELECT 1\n```\nSELECT 2\n````\n\nThe end\nof it.\n", encoding="utf-8")
    run("read", "--document", tmp_path / "design.md", "--out", tmp_path / "work")
    said = list(numbered((tmp_path / "work" / "design.txt").read_text(encoding="utf-8")).values())
    assert said == ["Run this:", "```SELECT id FROM invoices```", "Reject the invoice when it is over 5000.", "SELECT 1", "```", "SELECT 2", "The end of it."], said


def test_a_data_set_s_path_is_looked_for_in_the_source(tmp_path, example):
    read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), ".variations/Login.json": "[]", "Data/Users.xlsx": workbook([{"A": "User"}, {"A": "alice"}])}), tmp_path / "work")
    found = "`.variations/Login.json`, `Data\\Users.xlsx`, table `dbo.Users`, `C:\\Temp\\in.csv`"
    assert "STEP TABLE" not in run("trace", tmp_path / "work", with_steps(example, "`Main.xaml`", found), ok=False).stdout
    out = run("trace", tmp_path / "work", with_steps(example, "`Main.xaml`", f"{found}, `.variations/Sign-in.json`"), ok=False).stdout
    assert re.search(r"^STEP TABLE names no file of the source: \.variations/Sign-in\.json$", out, re.M), out


def test_a_case_task_s_error_output_is_printed_with_the_variable_it_fills(tmp_path):
    root = tmp_path / "Case"
    outputs = [{"name": "answer", "type": "string", "var": "answer", "id": "answer", "value": "answer", "source": "=answer", "target": "=answer"},
               {"name": "Error", "type": "jsonSchema", "var": "error2", "id": "error2", "value": "error2", "source": "=Error", "target": "=error2"}]
    write(root, {"caseplan.case": json.dumps({"name": "Dispute", "nodes": [{"id": "Review", "type": "stage", "data": {"label": "Review", "tasks": [[
        {"id": "Ask", "displayName": "Ask the reviewer", "type": "action", "data": {"outputs": outputs}}]]}}]})})
    _, texts = read(root, tmp_path / "work")
    assert "name=Error; var=error2" in "\n".join(texts.values())


def test_what_a_flow_returns_is_told(tmp_path):
    ends = {"id": "returnRejection", "type": "core.control.end", "outputs": {"summary": {"source": "=js:'No mail was drafted'"}, "error": {"source": "=Error"}}}
    calls = {"id": "ask", "type": "core.action.script", "outputs": {"output": {"source": "=result.response"}}}
    write(tmp_path / "Bot", {"project.uiproj": '{"Name": "Bot", "ProjectType": "Flow"}', "Bot.flow": json.dumps({"nodes": [ends, calls], "edges": []})})
    text = read(tmp_path / "Bot", tmp_path / "work")[1]["Bot"]
    assert any("No mail was drafted" in line for line in numbered(text).values()), text
    assert "=result.response" not in text


def test_the_allowed_values_of_a_list_are_told(tmp_path):
    tags = {"type": "array", "title": "Labels", "items": {"type": "string", "enum": ["refund", "complaint"], "description": "never more than one refund"}}
    rows = {"type": "array", "items": {"type": "object", "properties": {"no": {"type": "string"}}, "description": "one line each"}}
    agent = {"type": "lowCode", "outputSchema": {"type": "object", "properties": {"tags": tags, "rows": rows}}}
    write(tmp_path / "Bot", {"project.uiproj": '{"Name": "Bot", "ProjectType": "Agent"}', "agent.json": json.dumps(agent)})
    text = read(tmp_path / "Bot", tmp_path / "work")[1]["Bot"]
    for part in ("refund", "complaint", "never more than one refund", "one line each"):
        assert part in text, (part, text)


def test_a_prompt_in_markdown_is_numbered_and_a_readme_is_not(tmp_path):
    write(tmp_path / "Bot", {"pyproject.toml": '[project]\nname = "Bot"\n', "main.py": "print(1)\n", "prompts/system.md": "Refuse a refund above 500 EUR.\n", "prompts/claude-system.md": "Offer a voucher first.\n", "README.md": "How to install it.\n"})
    lines = [line for text in read(tmp_path / "Bot", tmp_path / "work")[1].values() for line in numbered(text).values()]
    assert all(any(said in line for line in lines) for said in ("Refuse a refund", "Offer a voucher")) and not any("How to install" in line for line in lines), lines


def test_a_row_that_names_a_password_s_asset_keeps_the_name(tmp_path):
    book = workbook([{"A": "Name", "B": "Asset", "C": "Folder"}, {"A": "SapPassword", "B": "SAP_Password_Asset", "C": "Finance"}])
    assert "SAP_Password_Asset" in read(make(tmp_path / "Bot", {"Config.xlsx": book}), tmp_path / "work")[1]["Bot"]


def test_a_word_document_s_notes_are_told_and_its_text_boxes_once(tmp_path):
    w, p = 'xmlns:w="w" xmlns:mc="mc"', lambda text: f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
    with zipfile.ZipFile(tmp_path / "design.docx", "w") as z:
        z.writestr("word/document.xml", f"<w:document {w}><w:body>{p('The robot approves small invoices.')}<w:p><w:r><mc:AlternateContent><mc:Choice>{p('Boxed')}{p('twice')}</mc:Choice><mc:Fallback>{p('Boxed')}{p('twice')}</mc:Fallback></mc:AlternateContent></w:r></w:p></w:body></w:document>")
        z.writestr("word/footnotes.xml", f'<w:footnotes {w}><w:footnote w:type="separator">{p("-")}</w:footnote><w:footnote>{p("The limit is 5000 EUR.")}</w:footnote></w:footnotes>')
        z.writestr("word/comments.xml", f"<w:comments {w}><w:comment>{p('also reject blocked vendors')}</w:comment></w:comments>")
    run("read", "--document", tmp_path / "design.docx", "--out", tmp_path / "work")
    text = "\n".join(f.read_text(encoding="utf-8") for f in (tmp_path / "work").glob("*.txt"))
    assert text.count("Boxed twice") == 1 and "Comment: also reject blocked vendors" in text, text
    assert any("Footnote: The limit is 5000 EUR." in line for line in numbered(text).values()), text


def test_a_decision_table_s_drawing_is_left_out(tmp_path):
    dmn = '<definitions xmlns:dmndi="d" xmlns:dc="c"><decision id="price" name="Price"><literalExpression><text>amount * 2</text></literalExpression></decision><dmndi:DMNDI><dmndi:DMNDiagram><dc:Bounds x="1" y="2" /></dmndi:DMNDiagram></dmndi:DMNDI></definitions>'
    write(tmp_path / "Bot", {"project.uiproj": '{"Name": "Bot", "ProjectType": "ProcessOrchestration"}', "Price.dmn": dmn})
    text = "\n".join(read(tmp_path / "Bot", tmp_path / "work")[1].values())
    assert "amount * 2" in text and "Bounds" not in text, text


def invoke_post(arguments, wrap=lambda inside: inside):
    return ('<ui:InvokeWorkflowFile DisplayName="Call" WorkflowFileName="Post.xaml"><ui:InvokeWorkflowFile.Arguments>'
            f'{wrap(arguments)}</ui:InvokeWorkflowFile.Arguments></ui:InvokeWorkflowFile>')


def handed(name, value, kind="In", of="x:String"):
    return f'<{kind}Argument x:TypeArguments="{of}" x:Key="{name}">{value}</{kind}Argument>'


@pytest.mark.parametrize("value, printed", [
    ("Production", 'in_Env <- "Production"'), ("in_Env", 'in_Env <- "in_Env"'),
    ('<Literal x:TypeArguments="x:String" Value=" | " />', 'in_Env <- " | "'), ('<Literal x:TypeArguments="x:String" Value="" />', 'in_Env <- ""'),
    ('<CSharpValue x:TypeArguments="x:String">"A" + env</CSharpValue>', 'in_Env <- "A" + env')])
def test_a_text_or_an_expression_handed_to_a_workflow_is_numbered_as_what_it_is(tmp_path, value, printed):
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(invoke_post(handed("in_Env", value))), "Post.xaml": says("Hi")}), tmp_path / "work")[1]["Bot"]
    assert any(printed in line for line in numbered(text).values()), text


@pytest.mark.parametrize("value, printed", [("[env]", "in_Env <- [env]"), ("[out_Env]", "in_Env <- [out_Env]"), ("[in_Env]", "Arguments(in_Env)"), ("", "in_Env <- (not set)"),
                                             ('<CSharpValue x:TypeArguments="x:String">env</CSharpValue>', "in_Env <- env")])
def test_a_call_that_only_hands_variables_over_has_no_number(tmp_path, value, printed):
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(invoke_post(handed("in_Env", value))), "Post.xaml": says("Hi")}), tmp_path / "work")[1]["Bot"]
    assert printed in text and not any('"Call"' in line for line in numbered(text).values()), text


def test_an_empty_text_an_unset_value_and_a_variable_are_told_apart(tmp_path):
    body = assign("[a]", '<Literal x:TypeArguments="x:String" Value="" />') + assign("[b]", "") + assign("[c]", "customer") + assign("[d]", '<CSharpValue x:TypeArguments="x:String">customer</CSharpValue>')
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(body)}), tmp_path / "work")[1]["Bot"]
    for line in ('[a] := ""', "[b] := (not set)", '[c] := "customer"', "[d] := customer"):
        assert line in text, (line, text)


def test_arguments_an_older_file_wraps_keep_their_names_and_directions(tmp_path):
    inside = handed("in_Amount", "[1250.00]", of="x:Double") + handed("out_IsValid", "[isValid]", "Out", "x:Boolean")
    wrapped = invoke_post(inside, lambda a: f'<scg:Dictionary xmlns:scg="g" x:TypeArguments="x:String, Argument">{a}</scg:Dictionary>')
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(wrapped), "Post.xaml": says("Hi")}), tmp_path / "work")[1]["Bot"]
    assert "Arguments(in_Amount <- [1250.00]; out_IsValid -> [isValid])" in text, text


UIX = 'xmlns:uix="http://schemas.uipath.com/workflow/activities/uix"'


def test_what_a_click_verifies_and_the_only_selector_of_a_target_are_told(tmp_path):
    target = lambda more: f'<uix:TargetAnchorable {more} Guid="g1" ContentHash="h1" />'
    click = (f'<uix:NClick {UIX} DisplayName="Save"><uix:NClick.Target>{target("""SearchSteps="FuzzySelector" FuzzySelectorArgument="&lt;webctrl aaname='Save' /&gt;" """)}</uix:NClick.Target>'
             '<uix:NClick.VerifyOptions><uix:VerifyExecutionOptions Mode="Appears" Retry="True" Timeout="12" Version="V2"><uix:VerifyExecutionOptions.Target>'
             f'{target("""SearchSteps="Selector" FullSelectorArgument="&lt;webctrl id='saved' /&gt;" FuzzySelectorArgument="&lt;webctrl id='other' /&gt;" """)}</uix:VerifyExecutionOptions.Target></uix:VerifyExecutionOptions></uix:NClick.VerifyOptions></uix:NClick>')
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(click)}), tmp_path / "work")[1]["Bot"]
    line = next(line for line in numbered(text).values() if "NClick" in line)
    for part in ("Mode=Appears", "Retry=True", "Timeout=12", "id='saved'", "aaname='Save'"):
        assert part in line, (part, line)
    assert "id='other'" not in line and "V2" not in line and "h1" not in line


def test_a_condition_in_a_text_element_of_its_own_is_told(tmp_path):
    inside = ('<CSharpValue x:TypeArguments="x:Boolean"><CSharpValue.Result><OutArgument x:TypeArguments="x:Boolean" /></CSharpValue.Result>'
              '<x:String xml:space="preserve">total &gt; 500 &amp;&amp;\n  open</x:String></CSharpValue>')
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(invoke_post(handed("in_Big", inside, of="x:Boolean"))), "Post.xaml": says("Hi")}), tmp_path / "work")[1]["Bot"]
    assert any("in_Big <- total > 500 && ⏎ open" in line for line in numbered(text).values()), text


def test_a_value_in_a_form_no_line_knows_is_told_on_its_activity_s_line(tmp_path):
    body = '<ui:Send DisplayName="Send it"><ui:Send.Policy><ui:Policy Mode="Strict"><ui:Policy.Limits><ui:Limit Top="7" /></ui:Policy.Limits></ui:Policy></ui:Send.Policy></ui:Send>'
    text = read(make(tmp_path / "Bot", {"Main.xaml": xaml(body)}), tmp_path / "work")[1]["Bot"]
    assert "Mode=Strict" in text and "Top=7" in text, text


# What a change to a value of a workflow does to its reading, each kind of value (element and property) once.
MUTATE = """
const { readXaml, parseXml } = await import(process.argv[1]); const { readFileSync } = await import("node:fs");
const lines = (s) => readXaml(s).map((l) => `${l.must} ${l.depth} ${l.text}`).join("\\n"), seen = new Set(), silent = {}; let tried = 0;
const other = (v) => /^(True|False)$/.test(v) ? (v === "True" ? "False" : "True") : /^\\[[^]*\\]$/.test(v) ? `${v.slice(0, -1)}Qz]` : /^\\{x:/.test(v) || !v.trim() ? null : /^\\d+$/.test(v) ? `${v}7` : `${v}Qz`;
for (const file of process.argv.slice(2)) {
  const source = readFileSync(file, "utf8"), before = lines(source);
  const change = (kind, from, to, value) => { const next = other(source.slice(from, to)); if (next === null || seen.has(kind)) return; seen.add(kind); tried++; if (lines(source.slice(0, from) + next + source.slice(to)) === before) silent[kind] = value.slice(0, 60); };
  const walk = (node) => { if (/CommentOut$/.test(node.name)) return;
    for (const [name, value, from, to] of node.attrs) change(`${node.name} @${name}`, from, to, value);
    if (node.text.trim() && node.pieces.length === 1 && !/[<&]/.test(source.slice(...node.pieces[0]))) change(`${node.name} text`, ...node.pieces[0], node.text.trim());
    node.children.forEach(walk); };
  walk(parseXml(source));
}
console.log(JSON.stringify({ tried, silent }));
"""
# The kinds that say nothing about behaviour. Another one is either printed or belongs here with a reason.
LET_GO = [r"@(xmlns|sap|sap2010|mc|mva)(:|$)", r"@x:(Class|Name)$", r"^(sap|sap2010|av|mva):", r"^(scg|sco):\w+ @",  # namespaces, the designer's own data and ids, lists
          r"@x:TypeArguments$", r"^x:(Boolean|Double|Int32|String) @x:Key$", r"^x:(Boolean|Double|Int32) ", r"^(x:String|AssemblyReference) text$", r"@xml:space$", r":BackupSlot @", r"@DisplayName$",  # types; view state; imported namespaces; what the designer keeps of a mode not chosen; names of settings objects
          r"@(ScopeGuid|ScopeIdentifier|Guid|ContentHash|Reference|Version|DesignTime\w+|HealingAgentBehavior|InformativeScreenshot|FuzzySelectorArgument|IconBase64|BrowserURL|TextMethod)$",  # the recording
          r"^uix?:Target\w* @Id$", r"^x:Property @sap2010:"]


def test_a_change_to_any_value_of_a_workflow_shows_in_its_reading():
    folders = ["uipath-troubleshoot", "uipath-review", "uipath-activity-migrator"]
    files = [p for f in folders for p in sorted((REPO / "tests" / "tasks" / f).rglob("*.xaml")) if 2_000 < p.stat().st_size < 60_000][::2][:140]
    r = subprocess.run(["node", "--input-type=module", "-e", MUTATE, READING.as_uri(), *map(str, files)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    told = json.loads(r.stdout)
    unseen = {k: v for k, v in told["silent"].items() if not any(re.search(p, k) for p in LET_GO)}
    assert told["tried"] > 500 and not unseen, (told["tried"], unseen)


def test_a_note_the_project_wrote_on_a_framework_line_is_told(tmp_path):
    main = (REFX / "Main.xaml").read_text(encoding="utf-8")
    note = re.search(r'Annotation\.AnnotationText="([^"]{40,})"', main)[1]
    noted = main.replace(note, "Invoices above 5000 EUR wait for the controller", 1)
    told = [read_project_with(tmp_path / name, text) for name, text in (("Shipped", main), ("Noted", noted))]
    assert "wait for the controller" in told[1] and "wait for the controller" not in told[0]


def read_project_with(root, main):
    shutil.copytree(REFX, root)
    (root / "Main.xaml").write_text(main, encoding="utf-8")
    return "\n".join(read(root, root.parent / f"{root.name}-work")[1].values())


def test_a_library_s_private_workflow_is_no_entry_and_one_left_out_of_the_package_is_told(tmp_path, example):
    options = {"outputType": "Library", "libraryOptions": {"privateWorkflows": ["Helper.xaml"]}, "processOptions": {"ignoredFiles": ["Old.xaml"]}}
    root = make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "Helper.xaml": says("Help"), "Old.xaml": says("Old")}, designOptions=options)
    out, texts = read(root, tmp_path / "work")
    assert "## Helper.xaml (private workflow)" in texts["Bot"] and "## Old.xaml (left out of the package)" in texts["Bot"] and "## Main.xaml (entry point)" in texts["Bot"]
    assert "each of its 1 public workflows" in out and "private: Helper.xaml" in out and "left out of the package: Old.xaml" in out, out
    traced = run("trace", tmp_path / "work", with_steps(example, "`Main.xaml`"), ok=False).stdout
    assert "ENTRY" not in traced, traced


def test_a_file_that_could_not_be_read_is_told_by_the_inventory_and_by_trace(tmp_path, example):
    out = read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "Post.xaml": says("Post")[:-30]}), tmp_path / "work")[0]
    assert re.search(r"not read, open each yourself: Post\.xaml \(\d+ KB\): damaged", out), out
    assert "NOT READ by this script" in run("trace", tmp_path / "work", with_steps(example, "`Main.xaml`"), ok=False).stdout


@pytest.mark.parametrize("lines", [["1-999"], ["3-1"], ["one"], []])
def test_a_part_s_lines_the_source_does_not_have_are_an_error(reading, tmp_path, lines):
    notes = tmp_path / "part-notes.md"
    notes.write_text(GENOME, encoding="utf-8")
    done = run("trace", reading[0], notes, "--lines", *lines, ok=False)
    assert done.returncode == 2 and "0 are open" not in done.stdout, done.stdout + done.stderr


@pytest.mark.parametrize("reference", ["{@L1-3}", "{@ line 2}", "{@1-3 and 7}", "{@1"])
def test_a_misspelt_reference_is_told_by_trace_and_fails_close(reading, example, reference):
    genome = stating(example, SAID.replace("{@1}", reference))
    out = run("trace", reading[0], genome, "--lines", "1-3", ok=False).stdout
    assert "REFERENCE that names no line" in out and reference in out and "No CHECK file yet" in out, out
    closed = run("close", genome, ok=False)
    assert closed.returncode == 1 and "misspelt" in closed.stdout, closed.stdout


def test_a_reference_beside_no_statement_counts_for_nothing(reading, example):
    out = run("trace", reading[0], stating(example, SAID.replace("{@2-3}", "\n\n{@2-3}")), "--lines", "1-3", ok=False).stdout
    assert "a reference beside no statement" in out and "2 are open" in out, out


def test_lines_only_a_wide_statement_names_are_told_once(tmp_path, example):
    root = make(tmp_path / "Bot", {"Main.xaml": xaml("".join(f'<ui:LogMessage DisplayName="L{n}" Message="[text{n}]" />' for n in range(1, 31)))})
    read(root, tmp_path / "work")
    genome = stating(with_steps(example, "`Main.xaml`"), "- The run logs each text. {@1-30}\n- The third is the total. {@3}")
    first = run("trace", tmp_path / "work", genome).stdout
    assert re.search(r"^WIDE: .*\n  1-2,4-30 under .*The run logs each text", first, re.M) and "CHECK " in first, first
    assert "WIDE" not in run("trace", tmp_path / "work", genome).stdout


TELLING = """## Workflow

1. **Trigger**: every morning. {@1}
2. **Check the amount** (input: the invoice; output: a verdict):
   a. Above 500 it is rejected. {@2-3}
   b. The clerk is told by phone.
   c. The limit is asked again each year (D1).
3. Withdrawn: step 2 does it.

## Business Rules

### Step 2: Check the amount
- An invoice in another currency is converted first. (BR-01)
- A credit note is never rejected *[Inferred: D2]*. (BR-02)
- Withdrawn: merged into BR-01. (BR-03)

| Category | Route |
|---|---|
| Travel | the clerk |

## Messages, Files and Reports

- **Mail:** to the clerk, every evening.

## Error Handling

### Step 1: Trigger
- The portal is down: the run stops.

### Global
- The mail is refused: the run goes on. {@4}

*Stub: "None."*

## Acceptance Criteria

1. Given an invoice of 600, it is rejected.
"""
UNSOURCED = "UNSOURCED: statements that name no source line"


def told_unsourced(out):
    """The statements a trace names as resting on no source line, by their line in the file."""
    said = out.split(f"{UNSOURCED}\n", 1)[1] if UNSOURCED in out else ""
    return [int(m[1]) for m in map(re.compile(r"  part-notes\.md line (\d+): \[").match, said.splitlines()) if m]


def test_trace_names_the_statements_no_source_line_stands_behind(reading, tmp_path):
    notes = tmp_path / "part-notes.md"
    notes.write_text(TELLING, encoding="utf-8")
    out = run("trace", reading[0], notes, ok=False).stdout
    line = lambda part: next(i for i, text in enumerate(TELLING.splitlines(), 1) if part in text)
    assert out.count(UNSOURCED) == 1
    assert told_unsourced(out) == [line(part) for part in ("2. **Check", "by phone", "another currency", "| Travel", "**Mail:**", "portal is down")], out
    assert "Category: Travel; Route: the clerk" in out, "a table row says its columns"
    notes.write_text(TELLING.split("2. **Check")[0], encoding="utf-8")
    assert UNSOURCED not in run("trace", reading[0], notes, "--lines", "1").stdout


def test_a_pass_over_some_lines_names_only_what_stands_beside_them(reading, tmp_path):
    notes = tmp_path / "part-notes.md"
    notes.write_text(TELLING, encoding="utf-8")
    said = told_unsourced(run("trace", reading[0], notes, "--lines", "2-3").stdout)
    assert [TELLING.splitlines()[n - 1].strip()[:12] for n in said] == ["2. **Check t", "b. The clerk"], "the rules and handlers rest on other lines"


def test_a_rendering_s_unsourced_statements_are_named_and_a_document_s_are_not(tmp_path):
    write(tmp_path, {"in/Login.txt": "Sign in to the portal\nCheck the amount\nReject it\nMail it\n", "part-notes.md": TELLING})
    for kind, named in (("--rendering", True), ("--document", False)):
        run("read", kind, tmp_path / "in" / "Login.txt", "--out", tmp_path / kind[2:])
        assert bool(told_unsourced(run("trace", tmp_path / kind[2:], tmp_path / "part-notes.md", ok=False).stdout)) == named


def test_the_last_check_file_asks_about_the_unsourced_statements(tmp_path, example):
    root = functions(tmp_path, {"src/rates.ts": "".join(f"export const rate{n} = base * {n} + offset * {n} - discount * {n};\n" for n in range(600))})
    run("read", root, "--out", tmp_path / "work")
    genome = stating(example, "- The rates follow their base {@1-600}")
    genome.write_text(genome.read_text(encoding="utf-8").replace("Main.xaml", "src/rates.ts"), encoding="utf-8")
    out = run("trace", tmp_path / "work", genome).stdout
    *others, last = [Path(f).read_text(encoding="utf-8") for f in re.findall(r"^CHECK (.+)$", out, re.M)]
    heading, asks = "## Statements that name no source line", "whether\nthe source says it, says otherwise or says nothing"
    assert others and heading in last and asks in last and not any(heading in f or asks in f for f in others)
    listed = last.split(heading, 1)[1]
    assert "[Workflow] 6. **Filter duplicates**" in listed and "A reported event ID is never re-sent" in listed and "The rates follow" not in listed
    genome.write_text(genome.read_text(encoding="utf-8").replace("their base", "the base"), encoding="utf-8")
    again = run("trace", tmp_path / "work", genome).stdout
    assert heading not in Path(re.search(r"^CHANGED (.+)$", again, re.M)[1]).read_text(encoding="utf-8") and UNSOURCED not in again, "judged in the round before"
    genome.write_text(genome.read_text(encoding="utf-8").replace("## Business Rules\n", "## Business Rules\n\n### General\n- A credit note above 900 is paid twice. (BR-99)\n", 1), encoding="utf-8")
    third = run("trace", tmp_path / "work", genome, ok=False).stdout
    told = Path(re.search(r"^CHANGED (.+)$", third, re.M)[1]).read_text(encoding="utf-8") if "CHANGED" in third else third
    assert "paid twice" in third.split(UNSOURCED, 1)[1] and "Filter duplicates" not in third.split(UNSOURCED, 1)[1].split("Strict check")[0]
    assert heading in told and "paid twice" in told and "1 statement without a source line to judge" in third, third


def test_parts_traced_side_by_side_keep_what_each_had_judged(reading, tmp_path, example):
    work, other = reading[0], tmp_path / "genome" / "other-genome.md"
    shutil.copy(example, other)
    first, second = SAID.split("\n")
    parts = [(stating(example, first), "1"), (stating(other, second), "2-3")]
    assert all("CHECK " in run("trace", work, genome, "--lines", lines).stdout for genome, lines in parts)
    assert len(list(work.glob("*-trace.json"))) == 2
    assert all("nothing changed" in run("trace", work, genome, "--lines", lines).stdout for genome, lines in parts)


def test_a_state_or_an_index_cut_short_is_no_crash(reading, tmp_path, example):
    work, genome = reading[0], stating(example, SAID)
    run("trace", work, genome, "--lines", "1-3")
    state = next(work.glob("*-trace.json"))
    state.write_text('{"round": 1,', encoding="utf-8")
    assert "Round 1:" in run("trace", work, genome, "--lines", "1-3").stdout
    (work / "lines.json").write_text('{"lines": [', encoding="utf-8")
    broken = run("trace", work, genome, ok=False)
    assert broken.returncode == 2 and "run `read` again" in broken.stderr


def test_a_damaged_template_of_the_skill_is_not_blamed_on_the_source(tmp_path):
    skill = tmp_path / "skill"
    shutil.copytree(SCRIPTS, skill / "scripts")
    (skill / "assets").mkdir()
    (skill / "assets" / "reframework-template.json").write_text('{"lines": [', encoding="utf-8")
    broken = subprocess.run(["node", str(skill / "scripts" / READING.name), "read", str(REFX), "--out", str(tmp_path / "work")],
                            capture_output=True, text=True, encoding="utf-8")
    assert broken.returncode == 2 and "install the skill again" in broken.stderr and "NOT READ" not in broken.stdout, broken.stdout + broken.stderr


def test_a_secret_below_a_secret_s_key_or_spelled_out_in_a_sentence_is_masked(tmp_path):
    held = {"DbPassword": {"prod": "SECRET-1aB", "test": "SECRET-2aB"}, "secrets": {"smtp": "SECRET-3aB"}}
    note = ("The password is SECRET-4aB. The password for SAP is SECRET-5aB, and the user bob has the password `SECRET-6aB`.\n"
            "Password - SECRET-7aB\nSign in with the password SECRET-8aB today.\n")
    text = "\n".join(read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "cfg.json": json.dumps(held), "SOP.md": note}), tmp_path / "work")[1].values())
    assert "SECRET-" not in text, text


def test_a_word_about_a_secret_and_what_is_compared_with_one_stay(tmp_path):
    note = "The password is case-sensitive, expires after 90 days and has 12 characters. A token is needed.\n"
    code = 'public class A { bool Old => passwordStatus == "Expired" || token != "none given"; string tokenStatus = "Active"; string ClaveProdServ = "84111506"; string qcPass = "Yes"; }\n'
    files = {"Main.xaml": xaml('<If DisplayName="Old?" Condition="[passwordState = &quot;Expired&quot;]" />'), "A.cs": code, "SOP.md": note}
    text = "\n".join(read(make(tmp_path / "Bot", files), tmp_path / "work")[1].values())
    assert "(secret, not shown)" not in text, text


def word(path, body, **parts):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{body}</w:body></w:document>')
        for name, inside in parts.items():
            z.writestr(f"word/{name}.xml", inside)


def test_what_word_writes_as_an_element_and_shows_as_a_character_is_read(tmp_path):
    body = ('<w:p><w:r><w:t>Answer within 3</w:t><w:noBreakHyphen/><w:t>5 days</w:t><w:cr/><w:t>when the amount is </w:t><w:sym w:font="Symbol" w:char="F0B3"/><w:t> 500.</w:t></w:r></w:p>'
            '<w:moveFrom><w:p><w:r><w:t>Moved text.</w:t></w:r></w:p></w:moveFrom><w:moveTo><w:p><w:r><w:t>Moved text.</w:t></w:r></w:p></w:moveTo>')
    word(tmp_path / "sla.docx", body, header1='<w:hdr xmlns:w="w"><w:p><w:r><w:t>Draft 3</w:t></w:r></w:p></w:hdr>')
    run("read", "--document", tmp_path / "sla.docx", "--out", tmp_path / "work")
    text = (tmp_path / "work" / "sla.txt").read_text(encoding="utf-8")
    assert numbered(text) == {1: "Answer within 3-5 days when the amount is ≥ 500.", 2: "Moved text."} and "Draft 3" in text, text


def test_the_numbers_word_counts_for_a_list_are_told(tmp_path):
    level = lambda n, fmt, text: f'<w:lvl w:ilvl="{n}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/></w:lvl>'
    numbering = (f'<w:numbering xmlns:w="w"><w:abstractNum w:abstractNumId="0">{level(0, "decimal", "%1.")}{level(1, "lowerLetter", "%1%2)")}</w:abstractNum><w:abstractNum w:abstractNumId="1">{level(0, "bullet", "o")}</w:abstractNum>'
                 '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num><w:num w:numId="3"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num></w:numbering>')
    item = lambda text, num, at=0: f'<w:p><w:pPr><w:numPr><w:ilvl w:val="{at}"/><w:numId w:val="{num}"/></w:numPr></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'
    word(tmp_path / "sop.docx", item("Open", 1) + item("Look", 1, 1) + item("Close", 1, 1) + item("Go back to step 1", 1) + item("a note", 2) + item("Start anew", 3), numbering=numbering)
    run("read", "--document", tmp_path / "sop.docx", "--out", tmp_path / "work")
    said = list(numbered((tmp_path / "work" / "sop.txt").read_text(encoding="utf-8")).values())
    assert said == ["1. Open", "1a) Look", "1b) Close", "2. Go back to step 1", "- a note", "1. Start anew"], said


def test_an_input_a_flow_s_node_leaves_unset_is_told_with_its_default(tmp_path):
    flow = {"nodes": [{"id": "search", "type": "index.sop", "inputs": {"query": "=vars.q"}}], "edges": [],
            "definitions": [{"nodeType": "index.sop", "inputDefaults": {"query": "", "indexName": "Dispute SOP", "resultCount": 3}}]}
    text = "\n".join(read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "F.flow": json.dumps(flow)}), tmp_path / "work")[1].values())
    assert any("indexName=Dispute SOP" in line and "resultCount=3" in line for line in numbered(text).values()), text


def test_a_solution_s_records_give_what_a_project_does_not_say(tmp_path):
    record = lambda kind, name, **spec: json.dumps({"resource": {"kind": kind, "name": name, "spec": {"name": name, **spec}}})
    entity = json.dumps({"Name": "Order", "Fields": [{"Name": "status", "SqlType": {"Name": "INT", "MaxValue": 9}, "FieldDisplayType": "ChoiceSetSingle", "ReferenceChoiceSet": {"Name": "OrderStatus"}}]})
    files = {"Main.xaml": says("Hi"), "resources/solution_folder/index/a.json": record("index", "SOP index", storageBucketReference={"name": "SOP bucket", "key": "k1"}),
             "resources/solution_folder/process/b.json": record("process", "Bot", jobPriority="High", retentionPeriod=30), "resources/solution_folder/entity/c.json": record("entity", "Order", resourceJson=entity)}
    text = "\n".join(read(make(tmp_path / "Bot", files), tmp_path / "work")[1].values())
    for part in ("storageBucketReference.name=SOP bucket", 'process "Bot" as deployed: jobPriority=High', "OrderStatus", "MaxValue=9"):
        assert part in text, (part, text)
    assert "retentionPeriod" not in text and "k1" not in text


def test_the_first_row_of_a_table_without_headings_is_numbered(tmp_path):
    book, headed = workbook([{"A": "InputFolder", "B": "C:\\RPA\\In"}, {"A": "Limit", "B": "500"}]), workbook([{"A": "Name", "B": "Value"}, {"A": "Limit", "B": "500"}])
    lines = numbered(read(make(tmp_path / "Bot", {"Main.xaml": says("Hi"), "Bare.xlsx": book, "Config.xlsx": headed, "One.xlsx": workbook([{"A": "Only row"}])}), tmp_path / "work")[1]["Bot"]).values()
    assert "InputFolder | C:\\RPA\\In" in lines and "Only row" in lines and "Name | Value" not in lines, lines


def test_a_manifest_that_is_a_link_gives_nothing_of_the_file_it_leads_to(tmp_path):
    (tmp_path / "elsewhere.json").write_text(json.dumps({"name": "Elsewhere", "description": "Of another folder"}), encoding="utf-8")
    write(tmp_path / "Bot", {"Main.xaml": says("Hi")})
    try:
        os.symlink(tmp_path / "elsewhere.json", tmp_path / "Bot" / "project.json")
    except OSError:
        pytest.skip("this machine makes no links to files")
    out, texts = read(tmp_path / "Bot", tmp_path / "work")
    assert list(texts) == ["Bot"] and "Hi" in texts["Bot"] and "lsewhere" not in out + texts["Bot"] and "another folder" not in texts["Bot"], out


@pytest.mark.parametrize("said, kept", [
    ("Server=sql01;User Id=svc;Password=Abc123!x;Database=Orders;Encrypt=True", ";Database=Orders;Encrypt=True"),
    ("Password=Abc123!x; Initial Catalog=Orders", "; Initial Catalog=Orders"),
    ("Password=Abc123!x;Persist Security Info=True", ";Persist Security Info=True"),
    ("https://portal.example/open?token=abc123DEF&customer=77&page=2", "&customer=77&page=2"),
    ("https://portal.example/open?a=1&token=abc123DEF&page=2#top", "&page=2#top")])
def test_masking_a_secret_keeps_what_follows_it(tmp_path, said, kept):
    write(tmp_path, {"in/a.txt": f"Connect with {said}\n", "in/b.json": json.dumps({"db": said}), "in/c.xml": f"<add value=\"{said.replace('&', '&amp;')}\" />\n"})
    for name in ("a.txt", "b.json", "c.xml"):
        run("read", "--rendering", tmp_path / "in" / name, "--out", tmp_path / name[0])
        text = next((tmp_path / name[0]).glob("*.txt")).read_text(encoding="utf-8").replace("&amp;", "&")
        assert HIDDEN + kept in text and "Abc123" not in text and "abc123" not in text, text


def test_a_secret_that_holds_an_ampersand_or_a_semicolon_goes_whole(tmp_path):
    write(tmp_path, {"a.txt": "Password=Abc1&cd=12 at night\nPassword=\"Ab1;x=3\";Database=Orders\n"})
    run("read", "--rendering", tmp_path / "a.txt", "--out", tmp_path / "w")
    text = (tmp_path / "w" / "a.txt").read_text(encoding="utf-8")
    assert "cd=12" not in text and "x=3" not in text and "Database=Orders" in text, text
    write(tmp_path, {"b.xml": "<add value=\"Password=Abc1&amp;cd=12xy\" />\n<add value=\"Password=Ab&lt;c9=77x;Database=Orders\" />\n"})
    run("read", "--rendering", tmp_path / "b.xml", "--out", tmp_path / "wx")
    text = (tmp_path / "wx" / "b.txt").read_text(encoding="utf-8")
    assert "12xy" not in text and "77x" not in text and "Database=Orders" in text, text


def test_pw_and_pin_are_names_of_secrets_at_the_end_of_a_name_alone(tmp_path):
    write(tmp_path, {"a.json": json.dumps({"SapPw": "Kx81m!", "user_pin": "4711a", "Spin": "left9", "PinColor": "red1"})})
    run("read", "--rendering", tmp_path / "a.json", "--out", tmp_path / "w")
    text = (tmp_path / "w" / "a.txt").read_text(encoding="utf-8")
    assert "Kx81m" not in text and "4711a" not in text and "left9" in text and "red1" in text, text


def test_a_folder_of_renderings_is_read_in_the_order_of_its_names(tmp_path):
    write(tmp_path, {f"in/Task {n}.txt": f"Step of task {n}\n" for n in (1, 2, 10)})
    out = run("read", "--rendering", tmp_path / "in", "--out", tmp_path / "in" / "work").stdout
    assert re.findall(r"Task-(\d+)\.txt: lines", out) == ["1", "2", "10"], out
    again = run("read", "--rendering", tmp_path / "in", "--out", tmp_path / "in" / "work").stdout
    assert "work" not in "".join(re.findall(r"^(.*)not read", again, re.M)) and again.count(": lines") == 3, "its own readings are none of the renderings"
    (tmp_path / "none").mkdir()
    assert "holds no file" in run("read", "--rendering", tmp_path / "none", "--out", tmp_path / "w2", ok=False).stderr


def test_a_file_two_projects_hold_is_named_for_both(tmp_path, example):
    root = tmp_path / "both"
    for name in ("A", "B"):
        make(root / name, {"Main.xaml": MAIN.replace("Run started", f"Run {name} started"), "Steps/Post.xaml": POST}, name=name)
    out, _ = read(root, tmp_path / "work")
    assert "numbered once, the same file standing elsewhere: Steps/Post.xaml (A)" in out, out
    told = run("trace", tmp_path / "work", example, ok=False).stdout
    assert "TWICE" in told and "Steps/Post.xaml (A, B)" in told and "project.json" not in told.split("TWICE", 1)[1].splitlines()[0]


def test_show_names_a_file_that_changed_since_it_was_read(project, tmp_path):
    read(project, tmp_path / "work")
    assert "CHANGED" not in run("show", tmp_path / "work", "1").stdout
    (project / "Main.xaml").write_text(MAIN.replace("<Activity", "<!-- a note -->\n<Activity", 1), encoding="utf-8")
    text = (tmp_path / "work" / "Invoices.txt").read_text(encoding="utf-8")
    assert "CHANGED since it was read" in run("show", tmp_path / "work", number_of(text, "Run started")).stdout


def test_an_empty_secret_hides_nothing_beside_it(tmp_path):
    write(tmp_path, {"a.txt": "Server=sql01;Pwd=;Database=Orders1\nhttps://p.example/open?token=&customer=77\n"})
    run("read", "--rendering", tmp_path / "a.txt", "--out", tmp_path / "w")
    text = (tmp_path / "w" / "a.txt").read_text(encoding="utf-8")
    assert "Database=Orders1" in text and "customer=77" in text, text


def test_a_folder_given_is_read_whole(tmp_path):
    write(tmp_path, {"in/bin/Task 1.txt": "Step one\n", "in/a/Task 1.txt": "Step two\n", "in/Placeholder.txt": "Step three\n", "in/LICENSE.txt": "Step four\n"})
    out = run("read", "--rendering", tmp_path / "in", tmp_path / "in" / "LICENSE.txt", "--out", tmp_path / "w").stdout
    assert out.count(": lines") == 4 and "(a/Task 1.txt)" in out and "(bin/Task 1.txt)" in out, out


def test_a_changed_framework_file_two_projects_hold_is_named(tmp_path):
    root = tmp_path / "both"
    for name in ("A", "B"):
        make(root / name, {"Main.xaml": MAIN.replace("Run started", f"Run {name} started"), "Framework/SetTransactionStatus.xaml": POST, "Framework/KillAllProcesses.xaml": POST.replace("Post", "Kill ledger"),
                           "Tests/Sample.xaml": POST, "Rates.dmn": "<definitions><decision name='r'/></definitions>"}, name=name)
    out, _ = read(root, tmp_path / "work")
    said = next(line for line in out.splitlines() if "numbered once" in line)
    assert "Framework/KillAllProcesses.xaml (A)" in said and "Rates.dmn (A)" in said and "project.json" not in said, said


def test_a_file_that_stands_twice_in_one_project_is_not_said_to_be_another_s(tmp_path, example):
    make(tmp_path / "A", {"Main.xaml": MAIN, "One/Post.xaml": POST, "Two/Post.xaml": POST}, name="A")
    out, _ = read(tmp_path / "A", tmp_path / "work")
    assert "(in this project)" in out and "TWICE" not in run("trace", tmp_path / "work", example, ok=False).stdout, out


def test_masking_a_long_line_does_not_read_its_rest_for_every_name(tmp_path):
    write(tmp_path, {"a.txt": json.dumps([{"token": f"Kx81m!{n}", "order": n} for n in range(20000)])})
    began = time.monotonic()
    run("read", "--rendering", tmp_path / "a.txt", "--out", tmp_path / "w")
    assert time.monotonic() - began < 5 and "Kx81m" not in (tmp_path / "w" / "a.txt").read_text(encoding="utf-8")


def test_the_readings_never_go_into_the_folder_they_read(tmp_path):
    write(tmp_path, {"in/Task 1.txt": "Do 1\n", "in/Task-1.txt": "Do 2\n", "in/.git/config": "[core]\n", "in/node_modules/x/readme.md": "Text\n"})
    refused = run("read", "--rendering", tmp_path / "in", "--out", tmp_path / "in", ok=False)
    assert refused.returncode == 2 and (tmp_path / "in" / "Task-1.txt").read_text(encoding="utf-8") == "Do 2\n", refused.stdout + refused.stderr
    out = run("read", "--rendering", tmp_path / "in", "--out", tmp_path / "in" / "w").stdout
    assert out.count(": lines") == 2 and "in/.git" in out and "in/node_modules" in out, out


def test_two_projects_of_one_name_are_told_apart_by_their_folders(tmp_path, example):
    root = tmp_path / "both"
    for folder in ("Dispatcher", "Performer"):
        make(root / folder, {"Main.xaml": MAIN.replace("Run started", f"Run {folder} started"), "Login.xaml": POST}, name="BlankProcess")
    out, _ = read(root, tmp_path / "work")
    assert "Login.xaml (BlankProcess (Dispatcher))" in out, out
    assert "Login.xaml (BlankProcess (Dispatcher), BlankProcess (Performer))" in run("trace", tmp_path / "work", example, ok=False).stdout


def test_a_reference_that_lost_its_commas_is_named_in_a_pass_over_some_lines_too(reading, tmp_path):
    notes = tmp_path / "part-notes.md"
    notes.write_text("## Workflow\n\n1. **Trigger**: every morning. {@12-184060100}\n", encoding="utf-8")
    assert "No such lines 12-184060100" in run("trace", reading[0], notes, "--lines", "1", ok=False).stdout


def test_a_file_named_alone_is_not_read_into_its_own_folder(tmp_path):
    write(tmp_path, {"docs/sdd.md": "Text one.\n", "docs/sdd.txt": "Mine\n"})
    refused = run("read", "--document", tmp_path / "docs" / "sdd.md", "--out", tmp_path / "docs", ok=False)
    assert refused.returncode == 2 and (tmp_path / "docs" / "sdd.txt").read_text(encoding="utf-8") == "Mine\n", refused.stderr


def test_a_reading_named_outside_the_working_folder_is_not_opened(reading, tmp_path, example):
    index = json.loads((reading[0] / "lines.json").read_text(encoding="utf-8"))
    (tmp_path / "outside.txt").write_text("1 the password of somebody else\n", encoding="utf-8")
    index["readings"].append("../outside.txt")
    (reading[0] / "lines.json").write_text(json.dumps(index), encoding="utf-8")
    run("trace", reading[0], stating(example, SAID), "--lines", "1-3", ok=False)
    assert not any("somebody else" in f.read_text(encoding="utf-8") for f in reading[0].glob("*.txt"))


@pytest.mark.skipif(sys.platform != "win32", reason="short folder names are a Windows form")
def test_a_folder_s_short_name_is_the_same_folder(tmp_path):
    import ctypes
    write(tmp_path, {"a long folder name/Task 1.txt": "Do 1\n", "a long folder name/Task-1.txt": "Do 2\n"})
    held = ctypes.create_unicode_buffer(500)
    ctypes.windll.kernel32.GetShortPathNameW(str(tmp_path / "a long folder name"), held, 500)
    if "~" not in Path(held.value).name:
        pytest.skip("this drive keeps no short names")
    for given in ([tmp_path / "a long folder name"], [tmp_path / "a long folder name" / "Task 1.txt"]):
        assert run("read", "--rendering", *given, "--out", held.value, ok=False).returncode == 2
    assert (tmp_path / "a long folder name" / "Task-1.txt").read_text(encoding="utf-8") == "Do 2\n"
