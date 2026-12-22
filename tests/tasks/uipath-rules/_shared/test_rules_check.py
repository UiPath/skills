"""Unit tests for rules_check.py. Run with ``pytest`` from any directory.

The uipath-rules graders evaluate the agent's decision table themselves, so
what these pin is that evaluator: the FEEL unary tests, the hit policies, the
decision-keyed contract, and the DMN profile checks. A regression here passes
a wrong table or fails a right one in every task that imports it.
"""

import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import graph_check as gc  # noqa: E402
import rules_check as rc  # noqa: E402

TASKS = Path(__file__).resolve().parent.parent
FIXTURE = TASKS / "diagnose" / "wrong_output" / "fixtures" / "RiskRulesSolution" / "RiskRules"


def table(hit_policy, rows, inputs=("creditScore",), outputs=("riskBand",)):
    """A decisionTable element; each row is (input cells, output cells)."""
    policy = f' hitPolicy="{hit_policy}"' if hit_policy else ""
    xml = [f'<decisionTable xmlns="{rc.DMN_NS}"{policy}>']
    xml += [f"<input><inputExpression><text>{name}</text></inputExpression></input>" for name in inputs]
    xml += [f'<output name="{name}"/>' for name in outputs]
    for cells, values in rows:
        xml.append("<rule>")
        xml += [f"<inputEntry><text>{escape(cell)}</text></inputEntry>" for cell in cells]
        xml += [f"<outputEntry><text>{escape(value)}</text></outputEntry>" for value in values]
        xml.append("</rule>")
    xml.append("</decisionTable>")
    return ET.fromstring("".join(xml))


class TestUnaryTest:
    @pytest.mark.parametrize("cell, value, expected", [
        ("-", 1, True),
        ("", "anything", True),
        ("< 580", 579, True),
        ("< 580", 580, False),
        ("<= 580", 580, True),
        (">= 700", 700, True),
        ("> 700", 700, False),
        ("700", 700, True),
        ("= 700", 701, False),
        ("-5.5", -5.5, True),
        ("[580..700)", 580, True),
        ("[580..700)", 700, False),
        ("(580..700]", 580, False),
        ("(580..700]", 700, True),
        ("]580..700[", 650, True),
        ("< 10, > 90", 95, True),
        ("< 10, > 90", 50, False),
        ("true", True, True),
        ("false", True, False),
        ('"EU"', "EU", True),
        ('"EU"', "US", False),
    ])
    def test_evaluates(self, cell, value, expected):
        assert rc.unary_test(cell, value) is expected

    def test_boolean_is_not_a_number(self):
        with pytest.raises(SystemExit):
            rc.unary_test("< 5", True)

    def test_unsupported_expression_fails_loudly(self):
        with pytest.raises(SystemExit):
            rc.unary_test('starts with("a")', 5)

    @pytest.mark.parametrize("cell, value, expected", [
        ('"High", "Medium"', "Medium", True),
        ('"High","Medium"', "Low", False),
        ('"a,b"', "a,b", True),
        ('not("High")', "Low", True),
        ('not("High", "Medium")', "Medium", False),
        ("not(< 10)", 5, False),
        ('"High"', None, False),
        ("< 10", None, False),
        ("-", None, True),
    ])
    def test_lists_negation_and_null(self, cell, value, expected):
        assert rc.unary_test(cell, value) is expected

    @pytest.mark.parametrize("cell, value, expected", [
        ('< date("2026-01-31")', date(2026, 1, 30), True),
        ('< date("2026-01-31")', date(2026, 1, 31), False),
        ('>= date( "2026-01-31" )', date(2026, 1, 31), True),
        ('date("2026-01-31")', date(2026, 1, 31), True),
        ('[date("2026-01-01")..date("2026-02-01"))', date(2026, 1, 1), True),
        ('[date("2026-01-01")..date("2026-02-01"))', date(2026, 2, 1), False),
        ('(date("2026-01-01")..date("2026-02-01")]', date(2026, 2, 1), True),
        ('< date("2026-01-01"), > date("2026-12-31")', date(2027, 1, 1), True),
        ('not(< date("2026-01-01"))', date(2025, 12, 31), False),
        ('< date("2026-01-01")', None, False),
    ])
    def test_compares_dates(self, cell, value, expected):
        assert rc.unary_test(cell, value) is expected

    @pytest.mark.parametrize("cell, value", [
        ('< date("2026-01-31")', 5),
        ('< date("2026-01-31")', "2026-01-01"),
        ('< date("2026-01-31")', datetime(2026, 1, 1, 12, 0)),
        ("< 5", date(2026, 1, 1)),
        ('[0..date("2026-01-01"))', date(2025, 1, 1)),
        ('< date("2026-02-30")', date(2026, 1, 1)),
        # Compact and week forms: Python 3.11+ fromisoformat takes them, 3.9 does not.
        ('< date("20260131")', date(2026, 1, 1)),
        ('< date("2026-W05-6")', date(2026, 1, 1)),
    ])
    def test_date_mismatches_fail_loudly(self, cell, value):
        with pytest.raises(SystemExit):
            rc.unary_test(cell, value)


class TestLiteral:
    @pytest.mark.parametrize("text, expected", [
        ('"High"', "High"), ("42", 42.0), ("-1.5", -1.5), ("true", True), ("false", False), ("null", "null"),
    ])
    def test_parses(self, text, expected):
        assert rc.literal(text) == expected


class TestEvaluate:
    ROWS = [(["< 580"], ['"High"']), (["< 700"], ['"Medium"']), (["-"], ['"Low"'])]

    def test_first_takes_the_first_matching_row(self):
        assert rc.evaluate(table("FIRST", self.ROWS), {"creditScore": 500}) == {"riskBand": "High"}
        assert rc.evaluate(table("FIRST", self.ROWS), {"creditScore": 650}) == {"riskBand": "Medium"}
        assert rc.evaluate(table("FIRST", self.ROWS), {"creditScore": 800}) == {"riskBand": "Low"}

    def test_no_match_is_none(self):
        assert rc.evaluate(table("FIRST", [(["< 580"], ['"High"'])]), {"creditScore": 600}) is None

    def test_default_policy_is_unique(self):
        with pytest.raises(SystemExit):
            rc.evaluate(table("UNIQUE", self.ROWS), {"creditScore": 500})
        with pytest.raises(SystemExit):
            rc.evaluate(table(None, self.ROWS), {"creditScore": 500})

    def test_unique_without_overlap_passes(self):
        rows = [(["< 580"], ['"High"']), (["[580..700)"], ['"Medium"']), ([">= 700"], ['"Low"'])]
        assert rc.evaluate(table("UNIQUE", rows), {"creditScore": 700}) == {"riskBand": "Low"}

    def test_any_requires_agreeing_outputs(self):
        agreeing = [(["< 580"], ['"High"']), (["< 600"], ['"High"'])]
        assert rc.evaluate(table("ANY", agreeing), {"creditScore": 500}) == {"riskBand": "High"}
        with pytest.raises(SystemExit):
            rc.evaluate(table("ANY", self.ROWS), {"creditScore": 500})

    @pytest.mark.parametrize("policy", ["PRIORITY", "RULE ORDER", "OUTPUT ORDER"])
    def test_unsupported_multi_result_policies_are_rejected(self, policy):
        with pytest.raises(SystemExit):
            rc.evaluate(table(policy, self.ROWS), {"creditScore": 500})

    def test_collect_returns_every_matching_row_per_output(self):
        rows = [(["< 580"], ['"High"', "10"]), (["< 700"], ['"Medium"', "20"]), ([">= 700"], ['"Low"', "30"])]
        collect = table("COLLECT", rows, outputs=("riskBand", "fee"))
        assert rc.evaluate(collect, {"creditScore": 500}) == {"riskBand": ["High", "Medium"], "fee": [10.0, 20.0]}
        assert rc.evaluate(collect, {"creditScore": 800}) == {"riskBand": ["Low"], "fee": [30.0]}

    def test_collect_with_no_match_is_empty_lists(self):
        assert rc.evaluate(table("COLLECT", [(["< 580"], ['"High"'])]), {"creditScore": 600}) == {"riskBand": []}

    def test_collect_with_an_unreadable_row_is_unevaluable(self):
        rows = [(["< 580"], ['"High"']), (["< 700"], ["scoreModel(1)"])]
        assert rc.evaluate(table("COLLECT", rows), {"creditScore": 500}) == {"riskBand": rc.UNEVALUABLE}

    def test_collect_with_aggregation_is_rejected(self):
        collect = table("COLLECT", self.ROWS)
        collect.set("aggregation", "SUM")
        with pytest.raises(SystemExit):
            rc.evaluate(collect, {"creditScore": 500})

    def test_check_cases_compares_collected_lists(self):
        rows = [(["< 580"], ['"High"']), (["< 700"], ['"Medium"'])]
        rc.check_cases(table("COLLECT", rows), "riskBand", [({"creditScore": 500}, ["High", "Medium"])])
        rc.check_cases(table("COLLECT", rows), "riskBand", [({"creditScore": 500}, ["Medium", "High"])])
        with pytest.raises(SystemExit):
            rc.check_cases(table("COLLECT", rows), "riskBand", [({"creditScore": 500}, ["High"])])

    def test_row_with_wrong_cell_count_fails(self):
        with pytest.raises(SystemExit):
            rc.evaluate(table("FIRST", [(["< 580", "-"], ['"High"'])]), {"creditScore": 500})

    def test_check_cases_reports_the_wrong_band(self):
        rc.check_cases(table("FIRST", self.ROWS), "riskBand", [({"creditScore": 500}, "High")])
        with pytest.raises(SystemExit):
            rc.check_cases(table("FIRST", self.ROWS), "riskBand", [({"creditScore": 500}, "Low")])


class TestOutputProperties:
    def test_flat_schema(self):
        schema = {"properties": {"riskBand": {"type": "string"}}}
        assert rc.output_properties(schema) == {"riskBand": {"type": "string"}}

    def test_decision_keyed_schema_is_flattened(self):
        schema = {
            "x-uipath-decision-keyed": True,
            "properties": {"decision1": {"type": "object", "properties": {"riskBand": {"type": "string"}}}},
        }
        assert rc.output_properties(schema) == {"riskBand": {"type": "string"}}


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A copy of the RiskRules fixture with the sandbox as the working directory."""
    shutil.copytree(FIXTURE, tmp_path / "RiskRules")
    monkeypatch.chdir(tmp_path)
    return tmp_path / "RiskRules"


def dmn_of(project):
    return next(project.glob("*.dmn"))


class TestProject:
    def test_finds_the_project_by_name(self, project):
        assert rc.find_project().resolve() == project.resolve()

    def test_missing_project_fails(self, project):
        with pytest.raises(SystemExit):
            rc.find_project("OtherRules")

    def test_fixture_passes_the_profile_and_contract(self, project):
        dmn_file, root = rc.load_rule(project)
        rc.check_input_data(root, rc.POLICY_INPUTS)
        entry = rc.check_contract(project, dmn_file, root, rc.POLICY_INPUTS, rc.POLICY_OUTPUTS)
        assert entry["filePath"].startswith(f"/{dmn_file.name}#")

    @pytest.mark.parametrize("injected", [
        "<!-- note -->",
        "<?pi data?>",
    ])
    def test_rejects_comments_and_processing_instructions(self, project, injected):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("<extensionElements>", injected + "<extensionElements>", 1), encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.load_rule(project)

    def test_rejects_a_second_dmn(self, project):
        shutil.copy(dmn_of(project), project / "Copy.dmn")
        with pytest.raises(SystemExit):
            rc.load_rule(project)

    def test_rejects_a_second_decision(self, project):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("</definitions>", '<decision id="d2" name="d2"/></definitions>'), encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.load_rule(project)

    def test_accepts_a_business_knowledge_model(self, project):
        # Supported since the profile widened; a model is graded by check_knowledge_models. Only
        # the canvas draws a model, so adding one to a single-table rule also moves it to the
        # graph surface — `check_authoring_surface` refuses the pair that disagree.
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8").replace(
            "</definitions>", '<businessKnowledgeModel id="b" name="b"/></definitions>').replace(
            f'surface="{rc.TABLE_SURFACE}"', f'surface="{rc.GRAPH_SURFACE}"')
        path.write_text(text, encoding="utf-8")
        rc.load_rule(project)

    def test_accepts_a_knowledge_source(self, project):
        # Supported since the profile widened; a citation is graded by its own task. Only the
        # canvas draws a source, so the rule moves to the graph surface with it.
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8").replace(
            "</definitions>", '<knowledgeSource id="k" name="k"/></definitions>').replace(
            f'surface="{rc.TABLE_SURFACE}"', f'surface="{rc.GRAPH_SURFACE}"')
        path.write_text(text, encoding="utf-8")
        rc.load_rule(project)

    def test_rejects_a_decision_service(self, project):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("</definitions>", '<decisionService id="s" name="s"/></definitions>'), encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.load_rule(project)

    def test_accepts_a_decision_whose_logic_is_a_literal_expression(self, project):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        table_start = text.index("<decisionTable")
        table_end = text.index("</decisionTable>") + len("</decisionTable>")
        literal = '<literalExpression id="le" typeRef="number"><text>1</text></literalExpression>'
        path.write_text(text[:table_start] + literal + text[table_end:], encoding="utf-8")
        rc.load_rule(project)

    def test_rejects_a_decision_with_no_logic_at_all(self, project):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        table_start = text.index("<decisionTable")
        table_end = text.index("</decisionTable>") + len("</decisionTable>")
        path.write_text(text[:table_start] + text[table_end:], encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.load_rule(project)

    def test_the_designers_type_constructors_are_literals(self):
        # Critical Rule 5 offers these as column types, so a cell spelling one is not a call.
        for cell in ('date("2026-01-01")', 'time("09:30:00")', 'date and time("2026-01-01T09:30:00")',
                     'duration("P30D")', 'duration("P1Y2M")'):
            assert rc.literal(cell) == cell

    def test_a_dotted_upstream_field_resolves_instead_of_grading_as_text(self):
        names = {"risk": {"riskBand": "High", "score": 7.0}, "fee": 12.5}
        assert rc.read_name(names, "risk.riskBand") == (True, "High")
        assert rc.read_name(names, " risk.score ") == (True, 7.0)
        assert rc.read_name(names, "fee") == (True, 12.5)
        assert rc.read_name(names, "risk.missing") == (False, None)
        assert rc.read_name(names, "fee.anything") == (False, None)
        assert rc.read_name(names, "notAName") == (False, None)

    def test_a_call_in_an_output_cell_is_not_read_as_a_string(self):
        # Returning the raw source would grade a correct rule wrong; the engine grades calls. It
        # answers unevaluable rather than aborting, so a cell no case asks about cannot kill the
        # whole grade — the caller decides what an unevaluable cell means for it.
        assert rc.literal("scoreModel(1)") is rc.UNEVALUABLE
        assert rc.literal("base * 1.1") is rc.UNEVALUABLE
        assert rc.literal('"High"') == "High"
        assert rc.literal("12.5") == 12.5
        assert rc.literal("-3") == -3.0
        assert rc.literal("true") is True

    def test_a_single_decision_case_still_fails_loudly_on_a_call(self):
        model = 'xmlns="https://www.omg.org/spec/DMN/20230324/MODEL/"'
        table = ET.fromstring(f'''<decisionTable {model} hitPolicy="UNIQUE">
          <input><inputExpression typeRef="number"><text>amount</text></inputExpression></input>
          <output name="fee" typeRef="number"/>
          <rule><inputEntry><text>-</text></inputEntry><outputEntry><text>scoreModel(amount)</text></outputEntry></rule>
        </decisionTable>''')

        with pytest.raises(SystemExit):
            rc.check_cases(table, "fee", [({"amount": 1}, 1.0)])

    def test_renamed_decision_id_breaks_the_contract(self, project):
        dmn_file, root = rc.load_rule(project)
        rc.decision_of(root).set("id", "decision_renamed")
        with pytest.raises(SystemExit):
            rc.check_contract(project, dmn_file, root, rc.POLICY_INPUTS, rc.POLICY_OUTPUTS)

    def test_contract_missing_an_input_fails(self, project):
        dmn_file, root = rc.load_rule(project)
        with pytest.raises(SystemExit):
            rc.check_contract(project, dmn_file, root, {**rc.POLICY_INPUTS, "age": "number"}, rc.POLICY_OUTPUTS)

    def test_missing_input_data_fails(self, project):
        _, root = rc.load_rule(project)
        with pytest.raises(SystemExit):
            rc.check_input_data(root, {"age": "number"})

    def test_fixture_rules_are_named(self, project):
        _, root = rc.load_rule(project)
        rc.check_named_rules(rc.table_of(root))

    @pytest.mark.parametrize("annotation", ["<annotationEntry><text>  </text></annotationEntry>", ""])
    def test_unnamed_rule_fails(self, project, annotation):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        start = text.index("<annotationEntry>")
        end = text.index("</annotationEntry>", start) + len("</annotationEntry>")
        path.write_text(text[:start] + annotation + text[end:], encoding="utf-8")
        _, root = rc.load_rule(project)
        with pytest.raises(SystemExit):
            rc.check_named_rules(rc.table_of(root))

    @pytest.mark.parametrize("entry", ["inputEntry", "outputEntry"])
    def test_rule_missing_an_entry_fails(self, project, entry):
        path = dmn_of(project)
        text = path.read_text(encoding="utf-8")
        start = text.index(f"<{entry}")
        end = text.index(f"</{entry}>", start) + len(f"</{entry}>")
        path.write_text(text[:start] + text[end:], encoding="utf-8")
        _, root = rc.load_rule(project)
        with pytest.raises(SystemExit):
            rc.check_named_rules(rc.table_of(root))

    def test_annotation_entries_without_a_column_fail(self, project):
        path = dmn_of(project)
        path.write_text(path.read_text(encoding="utf-8").replace('<annotation name="Annotation" />', ""), encoding="utf-8")
        _, root = rc.load_rule(project)
        with pytest.raises(SystemExit):
            rc.check_named_rules(rc.table_of(root))


def test_first_stops_at_its_first_match():
    """A FIRST table never evaluates the rows below the one that answers."""
    # With `literal()` refusing a call, reading every matching row let an unused fallback row
    # abort grading on an expression the engine would never have looked at.
    model = 'xmlns="https://www.omg.org/spec/DMN/20230324/MODEL/"'
    table = ET.fromstring(f'''<decisionTable {model} hitPolicy="FIRST">
      <input><inputExpression typeRef="number"><text>amount</text></inputExpression></input>
      <output name="fee" typeRef="number"/>
      <rule><inputEntry><text>&gt; 5</text></inputEntry><outputEntry><text>1</text></outputEntry></rule>
      <rule><inputEntry><text>-</text></inputEntry><outputEntry><text>scoreModel(amount)</text></outputEntry></rule>
    </decisionTable>''')

    assert rc.evaluate(table, {"amount": 10}) == {"fee": 1}


class TestFormatCheck:
    """`run_format_check` with `uip` stubbed, so these run without the CLI."""

    @staticmethod
    def stub(monkeypatch, project, files, returncode=0):
        def run(command, **_):
            assert Path(command[3]) != project  # formats a copy, never the agent's files
            body = json.dumps({"Data": {"Files": files}})
            return subprocess.CompletedProcess(command, returncode, stdout=body, stderr="")
        monkeypatch.setattr(rc.subprocess, "run", run)

    def test_passes_when_nothing_changes(self, project, monkeypatch):
        self.stub(monkeypatch, project, [{"File": "rule.dmn", "Changed": False}])
        rc.run_format_check(project)

    @pytest.mark.parametrize("files, returncode", [([{"File": "rule.dmn", "Changed": True}], 0), ([], 1)])
    def test_fails_on_a_change_or_a_failed_run(self, project, monkeypatch, files, returncode):
        self.stub(monkeypatch, project, files, returncode)
        with pytest.raises(SystemExit):
            rc.run_format_check(project)


class TestAuthoringSurface:
    """The surface decides which editor the designer opens, and `validate` reports neither value.

    Nothing graded it, so a rule authored with the wrong surface passed every task in the suite
    while opening in the wrong editor. Agents reached for `decision-graph` on single-table rules
    because the skill documented no other value — `uip rules init` scaffolds `decision-table`, and
    the skill never mentioned it.
    """

    @staticmethod
    def _dmn(body: str, surface: str | None, uipath_ns: str = rc.UIPATH_NS) -> ET.Element:
        marker = (f'<extensionElements><uipath:authoring surface="{surface}" /></extensionElements>'
                  if surface is not None else "")
        return ET.fromstring(
            f'<definitions xmlns="{rc.DMN_NS}" xmlns:uipath="{uipath_ns}" id="d" name="R" '
            f'namespace="urn:r">{marker}{body}</definitions>')

    TABLE = ('<decision id="d1" name="d1"><decisionTable id="t1" hitPolicy="FIRST">'
             '<input id="i1"><inputExpression id="ie1" typeRef="number"><text>a</text>'
             '</inputExpression></input><output id="o1" name="out" typeRef="string"/>'
             '<annotation name="Annotation"/><rule id="r1"><inputEntry><text>-</text></inputEntry>'
             '<outputEntry><text>"x"</text></outputEntry><annotationEntry><text>Any</text>'
             '</annotationEntry></rule></decisionTable></decision>')
    SECOND = (TABLE.replace('"d1"', '"d2"').replace('"t1"', '"t2"').replace('"i1"', '"i2"')
                   .replace('"ie1"', '"ie2"').replace('"o1"', '"o2"').replace('"r1"', '"r2"')
                   .replace('name="out"', 'name="out2"'))
    MODEL = ('<businessKnowledgeModel id="b1" name="b1"><variable id="vb" name="b1"/>'
             '<encapsulatedLogic/></businessKnowledgeModel>')
    NOTE = '<textAnnotation id="n1"><text>Owned by Finance</text></textAnnotation>'

    def test_one_table_on_the_table_surface_is_accepted(self):
        rc.check_authoring_surface(Path("r.dmn"), self._dmn(self.TABLE, rc.TABLE_SURFACE))

    def test_one_table_on_the_graph_surface_is_refused(self, capsys):
        # The reported defect: a single decision table authored as a DRD. It opens on the canvas
        # instead of the table editor, and nothing in `validate` says so.
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"), self._dmn(self.TABLE, rc.GRAPH_SURFACE))
        printed = capsys.readouterr().out
        assert "one decision table and nothing else" in printed
        assert "leave it as it is" in printed

    def test_two_decisions_on_the_table_surface_are_refused(self, capsys):
        # The other direction: a graph that opens as a bare table hides its requirement edges.
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"),
                                       self._dmn(self.TABLE + self.SECOND, rc.TABLE_SURFACE))
        assert "holds several decisions" in capsys.readouterr().out

    @pytest.mark.parametrize("extra", ["MODEL", "NOTE"])
    def test_an_element_only_the_canvas_draws_needs_the_graph_surface(self, extra, capsys):
        body = self.TABLE + getattr(self, extra)
        rc.check_authoring_surface(Path("r.dmn"), self._dmn(body, rc.GRAPH_SURFACE))
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"), self._dmn(body, rc.TABLE_SURFACE))
        assert "only the canvas draws" in capsys.readouterr().out

    def test_the_studio_web_template_namespace_is_read_like_the_cli_one(self, capsys):
        # Rules created in Studio Web bind `uipath` to the older authoring URI; current CLI builds
        # bind the extensions URI. The marker is read under either, and the surface rules still
        # apply to both.
        old = "http://uipath.com/schema/1.0/dmn/authoring"
        rc.check_authoring_surface(Path("r.dmn"), self._dmn(self.TABLE, rc.TABLE_SURFACE, old))
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"), self._dmn(self.TABLE, rc.GRAPH_SURFACE, old))
        assert "one decision table and nothing else" in capsys.readouterr().out

    def test_a_missing_marker_is_refused(self, capsys):
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"), self._dmn(self.TABLE, None))
        assert "declares no <uipath:authoring" in capsys.readouterr().out

    def test_a_marker_in_another_namespace_is_refused(self, capsys):
        # The designer reads `authoring` only in the schema's namespace, so a prefix bound to another URI is no marker.
        dmn = self._dmn(self.TABLE, rc.TABLE_SURFACE)
        for el in dmn.iter():
            if el.tag.endswith("}authoring"):
                el.tag = "{urn:not-the-schema}authoring"
        with pytest.raises(SystemExit):
            rc.check_authoring_surface(Path("r.dmn"), dmn)
        assert "declares no <uipath:authoring" in capsys.readouterr().out

    def test_a_single_literal_expression_decision_is_left_alone(self):
        # `editor` is per-decision, and which surface the designer wants for a file whose one
        # decision is a formula is not something this suite can evidence. Asserted on neither
        # value rather than guessed at.
        body = ('<decision id="d1" name="d1"><literalExpression id="le" typeRef="number">'
                '<text>a * 2</text></literalExpression></decision>')
        for surface in (rc.TABLE_SURFACE, rc.GRAPH_SURFACE):
            rc.check_authoring_surface(Path("r.dmn"), self._dmn(body, surface))

    def test_every_grader_goes_through_it(self, project):
        # Wired into `load_graph`, so no task can opt out. Without that an agent could author the
        # wrong surface and pass every criterion in the suite, which is what happened.
        path = dmn_of(project)
        path.write_text(path.read_text(encoding="utf-8").replace(
            f'surface="{rc.TABLE_SURFACE}"', f'surface="{rc.GRAPH_SURFACE}"'), encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.load_rule(project)


POLICY_FIXTURE = TASKS / "edit" / "templates" / "initial_table" / "RiskRulesSolution" / "RiskRules"


def data_point(name, inputs, band, copies=("exact-1",)):
    expected = {"decision1": {"riskBand": band}}
    return {"id": name, "name": name, "inputs": inputs, "expectedOutput": expected,
            "evaluationCriterias": {c: {"expectedOutput": expected} for c in copies}}


def write_evals(project, points, evaluator_type=rc.EXACT_MATCH):
    """The files `uip rules eval` writes: one evaluator and one set, in the shapes the CLI saves."""
    root = project / "evals" / "rule"
    (root / "evaluators").mkdir(parents=True, exist_ok=True)
    (root / "eval-sets").mkdir(parents=True, exist_ok=True)
    (root / "evaluators" / "exact-1.json").write_text(json.dumps({
        "version": "1.0", "id": "exact-1", "name": "exact", "evaluatorTypeId": evaluator_type,
        "evaluatorConfig": {"name": "exact", "targetOutputKey": "*"}}), encoding="utf-8")
    (root / "eval-sets" / "evaluation-set-smoke.json").write_text(json.dumps({
        "version": "1.0", "id": "set-1", "name": "Smoke", "evaluatorRefs": ["exact-1"],
        "evaluations": points}), encoding="utf-8")


@pytest.fixture
def policy_project(tmp_path, monkeypatch):
    shutil.copytree(POLICY_FIXTURE, tmp_path / "RiskRules")
    monkeypatch.chdir(tmp_path)
    return tmp_path / "RiskRules"




def smoke(project):
    return rc.find_eval_set(project, "Smoke")


def grade(project):
    eval_set = smoke(project)
    refs = rc.check_scored_by_exact_match(project, eval_set)
    gc.check_graph_data_points(eval_set, rc.load_rule(project)[1], refs)
    return refs


class TestEvals:
    def test_right_data_points_pass(self, policy_project):
        write_evals(policy_project, [data_point("a", {"creditScore": 550, "income": 90000}, "High"),
                                     data_point("b", {"creditScore": 700, "income": 0}, "Low")])
        assert grade(policy_project) == ["exact-1"]
        assert rc.data_point_inputs(smoke(policy_project))[1] == {"creditScore": 700, "income": 0}
        assert [e["id"] for e in rc.check_exact_match_only(policy_project)] == ["exact-1"]

    def test_wrong_band_fails(self, policy_project):
        write_evals(policy_project, [data_point("a", {"creditScore": 720, "income": 30000}, "Medium")])
        with pytest.raises(SystemExit):
            grade(policy_project)

    def test_stale_evaluator_copy_fails(self, policy_project):
        point = data_point("a", {"creditScore": 720, "income": 30000}, "Low")
        point["evaluationCriterias"]["exact-1"]["expectedOutput"] = {"decision1": {"riskBand": "Medium"}}
        write_evals(policy_project, [point])
        with pytest.raises(SystemExit):
            grade(policy_project)

    @pytest.mark.parametrize("criterias", [{}, {"exact-1": None}, {"exact-1": {}}])
    def test_missing_evaluator_copy_fails(self, policy_project, criterias):
        """A hand-written data point without the copy the run scores against."""
        point = data_point("a", {"creditScore": 720, "income": 30000}, "Low")
        point["evaluationCriterias"] = criterias
        write_evals(policy_project, [point])
        with pytest.raises(SystemExit):
            grade(policy_project)

    @pytest.mark.parametrize("expected", [{}, {"Decision": {"riskBand": "Low"}}, {"decision1": {}},
                                          {"decision1": {"riskBand": "Low"}, "extra": {"riskBand": "Low"}},
                                          {"decision1": {"riskBand": "Low", "score": 1}}])
    def test_expected_not_every_output_of_the_decision_fails(self, policy_project, expected):
        point = data_point("a", {"creditScore": 720, "income": 30000}, "Low")
        point["expectedOutput"] = expected
        point["evaluationCriterias"]["exact-1"]["expectedOutput"] = expected
        write_evals(policy_project, [point])
        with pytest.raises(SystemExit):
            grade(policy_project)

    @pytest.mark.parametrize("inputs", [{"creditScore": 650}, {}, {"creditScore": 650, "income": 1, "age": 3}])
    def test_inputs_other_than_the_rules_fail(self, policy_project, inputs):
        """The engine reads a left-out input as null; {"creditScore": 650} would return High, not Medium."""
        write_evals(policy_project, [data_point("a", inputs, "Medium")])
        with pytest.raises(SystemExit):
            grade(policy_project)

    def test_empty_set_fails(self, policy_project):
        write_evals(policy_project, [])
        with pytest.raises(SystemExit):
            grade(policy_project)

    @pytest.mark.parametrize("refs", [[], ["missing"]])
    def test_set_not_linked_to_an_evaluator_on_disk_fails(self, policy_project, refs):
        write_evals(policy_project, [data_point("a", {"creditScore": 700, "income": 0}, "Low")])
        path = policy_project / "evals" / "rule" / "eval-sets" / "evaluation-set-smoke.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**doc, "evaluatorRefs": refs}), encoding="utf-8")
        with pytest.raises(SystemExit):
            grade(policy_project)

    def test_other_evaluator_type_fails(self, policy_project):
        write_evals(policy_project, [], evaluator_type="uipath-llm-judge-output-semantic-similarity")
        with pytest.raises(SystemExit):
            rc.check_exact_match_only(policy_project)
        with pytest.raises(SystemExit):
            rc.check_scored_by_exact_match(policy_project, smoke(policy_project))

    def test_no_evaluators_fails(self, policy_project):
        with pytest.raises(SystemExit):
            rc.check_exact_match_only(policy_project)

    def test_missing_set_fails(self, policy_project):
        with pytest.raises(SystemExit):
            smoke(policy_project)

    def test_two_sets_of_one_name_fail(self, policy_project):
        write_evals(policy_project, [])
        sets = policy_project / "evals" / "rule" / "eval-sets"
        (sets / "evaluation-set-copy.json").write_text((sets / "evaluation-set-smoke.json").read_text())
        with pytest.raises(SystemExit):
            smoke(policy_project)

    def test_invalid_json_fails(self, policy_project):
        write_evals(policy_project, [])
        (policy_project / "evals" / "rule" / "eval-sets" / "broken.json").write_text("{", encoding="utf-8")
        with pytest.raises(SystemExit):
            rc.eval_sets(policy_project)
