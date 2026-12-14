#!/usr/bin/env python3
"""Contract guards for the ontology skill (uipath-ontology)."""

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
SKILL_DIR = SKILLS / "uipath-ontology"
SOLUTION_DIR_SKILL = SKILLS / "uipath-solution"
# the four ontology-resource modes, run only when the skill is invoked by name
LEGACY = SKILL_DIR / "references/legacy/ontology-modes-guide.md"
DATA_MODEL = SKILL_DIR / "references/data-model"

NEGATION = re.compile(r"\b(never|not|no|don't|do not|without|instead of|refuse|reject|stop)\b", re.I)
NEGATED_HEADING = re.compile(r"do not|don't|never|avoid|anti-pattern", re.I)
FORBIDDEN_REST = re.compile(
    r"ontology_/api|datafabric_/api/ontology|OntologyService|bulk-upload|upsertArtifact|uploadArtifacts")


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def frontmatter(text: str) -> dict:
    assert text.startswith("---\n"), "missing leading frontmatter block"
    return yaml.safe_load(text.split("\n---\n", 1)[0][4:])


def body(text: str) -> str:
    assert text.startswith("---\n"), "missing leading frontmatter block"
    return text.split("\n---\n", 1)[1]


def guidance_files() -> list[Path]:
    return list(SKILL_DIR.rglob("*.md"))


def legacy_guidance_files() -> list[Path]:
    """Every guide but the Data-model pipeline, whose bootstrap and compiler own their own rules."""
    return [p for p in guidance_files() if not p.is_relative_to(DATA_MODEL)]


def unnegated_lines(path: Path, pattern: re.Pattern) -> list[str]:
    """Lines matching pattern that are not negated on the line or by a 'Do not' heading."""
    hits = []
    negated_section = False
    for number, line in enumerate(read(path).splitlines(), 1):
        if line.startswith("#"):
            negated_section = bool(NEGATED_HEADING.search(line))
        if pattern.search(line) and not negated_section and not NEGATION.search(line):
            hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    return hits


def section(text: str, heading: str) -> str:
    """Body from the first heading containing `heading` to the next heading of the same or higher level."""
    lines = text.splitlines()
    start = level = None
    for i, line in enumerate(lines):
        m = re.match(r"(#+)\s", line)
        if m and heading in line:
            start, level = i + 1, len(m.group(1))
            break
    assert start is not None, f"heading not found: {heading}"
    out = []
    in_fence = False
    for line in lines[start:]:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else re.match(r"(#+)\s", line)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    return "\n".join(out)


def test_section_ignores_headings_inside_code_fences():
    text = "## A\n\n```bash\n# comment\nrun\n```\n\nafter\n\n## B\n\nother"
    body = section(text, "A")
    assert "# comment" in body and "after" in body and "other" not in body


def test_skill_registered_as_preview():
    status = json.loads(read(ROOT / "assets/skill-status.json"))["skills"]
    assert status["uipath-ontology"]["status"] == "preview"


def test_frontmatter_identity_and_redirects():
    m = frontmatter(read(SKILL_DIR / "SKILL.md"))
    assert m["name"] == "uipath-ontology"
    assert m["description"].startswith("UiPath Ontology Data-model mode") and len(m["description"]) <= 1024
    assert "→uipath-solution" in m["description"] and "TRIGGER" not in m["description"]
    assert m["user-invocable"] is True and m["allowed-tools"]
    assert "→uipath-planner" in m["description"] and "→uipath-platform" in m["description"]
    # Data-model mode triggers; the legacy ontology-resource modes run only when the skill is invoked by name
    assert "data layer" in m["description"] and "uipath-genome" in m["description"]
    assert "invoked by name" in m["description"]
    assert "Always invoke to build or update an ontology" not in m["description"]
    assert "data model" in m["when_to_use"] and "SDD" not in m["when_to_use"]
    assert len(m["description"]) + len(m["when_to_use"]) + 1 <= 1536


def test_skill_md_routes_legacy_modes_to_their_guide():
    t = read(SKILL_DIR / "SKILL.md")
    assert "data-model-pipeline-guide.md" in section(t, "Critical Rules")
    assert "ontology-modes-guide.md" in section(t, "Legacy modes")
    assert "uip ont create" not in t and "## Stage" not in t


def test_codeowners_cover_ontology_paths():
    owners = read(ROOT / "CODEOWNERS")
    for p in ("/skills/uipath-ontology/", "/skill-flavors/studioweb/uipath-ontology/",
              "/tests/tasks/uipath-ontology/",
              "/tests/scripts/test_ontology_skill_contract.py", "/tests/scripts/test_ontology_solution_golden.py"):
        assert re.search(rf"^{re.escape(p)}\s+@", owners, re.M), p


def test_skills_ship_no_code():
    assert not (SKILL_DIR / "scripts").exists()
    assert [p for p in SKILL_DIR.rglob("*") if p.suffix in {".py", ".js", ".mjs", ".sh", ".ps1"}] == []


def test_no_rest_or_sdk_patterns_in_any_guide():
    for path in guidance_files():
        assert FORBIDDEN_REST.search(read(path)) is None, str(path)


def test_markdown_links_stay_inside_the_skill():
    for skill_dir in (SKILL_DIR,):
        for md in skill_dir.rglob("*.md"):
            for link in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", read(md)):
                if re.match(r"[a-z]+:", link):
                    continue
                target = (md.parent / link).resolve()
                assert target.is_relative_to(skill_dir.resolve()), f"{md.name} -> {link}"
                assert target.exists(), f"{md.name} -> {link}"


def test_activation_rows_route_every_input_to_the_one_skill():
    path = ROOT / "tests/tasks/activation/uipath-ontology.jsonl"
    rows = [json.loads(l) for l in read(path).splitlines() if l.strip()]
    assert {r["expected_skill"] for r in rows} == {"uipath-ontology"}
    prompts = [r["prompt"].lower() for r in rows]
    # Data-model mode is what triggers; the legacy ontology-resource modes run only when invoked by name
    assert all(re.search(r"data model|\.ofn|ontology:", p) for p in prompts)
    assert any("genome" in p for p in prompts) and any(re.search(r"\bshacl\b|\.ttl", p) for p in prompts)
    assert not any(re.search(r"\b(build|create|write) an ontology\b", p) for p in prompts)
    assert len({r["id"] for r in rows}) == len(rows)


ARTIFACT_GUIDES = ("artifacts-guide.md", "owl-patterns-guide.md", "shacl-patterns-guide.md",
                   "mapping-yarrrml-guide.md", "summary-context-guide.md")
ID_TERMS = re.compile(
    r"\b(entityId|folderId|choiceSetId|connectionId|referenceEntityId|referenceFieldId|referenceFolderKey)\b")
GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
# lowercase only (a table header "Action" is fine); `function:` is the YARRRML join key, not the concept
OUT_OF_SCOPE = re.compile(r"(?i:business[- ]rules?)\b|\bfunctions?\b(?!:)|\bactions?\b")
RETIRED = re.compile(r"\b(OFN-00[3678]|SHC-00[15]|MAP-00[1378]|FNO-\d+|BRU-\d+)\b|summary\.txt|manifest\.json")


def test_artifact_guides_exist():
    for g in ARTIFACT_GUIDES:
        assert (SKILL_DIR / "references" / g).is_file(), g


def test_example_files_are_folded_into_their_guides():
    assert sorted(p.name for p in (SKILL_DIR / "references").glob("*-example.md")) == []


def test_artifact_guides_never_carry_ids():
    hits = [h for g in ARTIFACT_GUIDES for h in unnegated_lines(SKILL_DIR / "references" / g, ID_TERMS)]
    assert hits == []


def test_no_guid_literals_in_skills():
    assert [str(p) for p in guidance_files() if GUID.search(read(p))] == []


def test_out_of_scope_only_negated():
    assert [h for p in guidance_files() for h in unnegated_lines(p, OUT_OF_SCOPE)] == []


def test_no_retired_rules_or_formats():
    assert [str(p) for p in guidance_files() if RETIRED.search(read(p))] == []


def test_artifacts_guide_matches_zip_contract():
    t = read(SKILL_DIR / "references/artifacts-guide.md")
    for row in ("| `{name}.ofn` | `schema` | `text/owl-functional` | exactly 1 |",
                "| `{name}-constraints[-{area}].ttl` | `constraints` | `text/turtle` | 0+ (optional) |",
                "| `{name}-mapping.yarrrml.yml` | `mapping` | `application/yaml` | exactly 1 |",
                "| `{name}-summary.json` | `summary` | `application/json` | 0..1 |",
                "| `{name}-context.json` | `context` | `application/json` | 0..1 |",
                "operations/", "## Do not"):
        assert row in t, row


def test_mapping_guide_maps_choice_sets_by_name():
    t = read(SKILL_DIR / "references/mapping-yarrrml-guide.md")
    assert "## Choice-set columns" in t and "value name" in t and "CHOICE_SET_MULTIPLE" in t
    assert "table:" in t and "access: datafabric" in t
    assert "equal(str1=$(customer), str2=$(Id))" in t and "## Joins" in t


def test_shacl_guide_lists_value_names():
    t = read(SKILL_DIR / "references/shacl-patterns-guide.md")
    assert "## Value list from a choice set" in t and re.search(r'sh:in\s*\(\s*"Open"', t)


def test_owl_guide_has_inverse_properties_section():
    assert "## Inverse properties" in read(SKILL_DIR / "references/owl-patterns-guide.md")


DF_WRITE = re.compile(r"uip\s+df\s+(entities|choice-sets|choice-set-values)\s+(create|update)\b")


def test_every_df_write_is_local():
    lines = [l for p in legacy_guidance_files() for l in read(p).splitlines() if DF_WRITE.search(l)]
    assert lines and all("--local" in l for l in lines), lines


def test_no_tenant_folder_scope_in_legacy_guides():
    # Data-model mode creates its entity set in a tenant folder and imports it; the legacy modes stay local.
    pat = re.compile(r"--folder-key|(?i:dev[ _-]?folder)")
    assert [h for p in legacy_guidance_files() for h in unnegated_lines(p, pat)] == []


def test_entity_guide_type_table_and_sources():
    t = read(SKILL_DIR / "references/entity-guide.md")
    for v in ("`DATETIME_WITH_TZ`", "`RELATIONSHIP`", "`CHOICE_SET_SINGLE`", "`CHOICE_SET_MULTIPLE`",
              "decimalPrecision: 0", "referenceEntityName", "referenceFieldName", "choiceSetName", "connectionName"):
        assert v in t
    for src in ("supplied", "described", "generated"):
        assert f"`{src}`" in t
    assert "`existing`" not in t
    assert "uipath-platform" in t and "](../../uipath-platform" not in t


def test_entity_guide_authors_locally_in_order():
    t = read(SKILL_DIR / "references/entity-guide.md")
    assert re.search(r"uip df choice-sets create [^\n]*--local", t)
    assert re.search(r"uip df choice-set-values create <C> <VALUE> --local", t)
    assert "externalFields" in t and "sourceConnectionName" in t and "uip login" in t
    assert re.search(r"connector source[^\n]*uip login|uip login[^\n]*connector source", t)
    assert re.search(r"uip df entities create [^\n]*--local", t)
    assert t.index("uip df entities list --local") < t.index("uip df entities create")
    assert t.index("choice-sets create") < t.index("entities create") < t.index("<FEDERATED_BODY>")
    assert "entity/federated/" in t and "choiceSet/" in t


def test_entity_guide_reserves_order_and_group():
    t = read(SKILL_DIR / "references/entity-guide.md")
    assert re.search(r"`Order` and `Group` are never entity names", t) and "NAME_RESERVED" in t
    lines = [l for p in guidance_files() for l in read(p).splitlines()
             if re.search(r"entities create (Order|Group)\b|referenceEntityName\": \"(Order|Group)\"|table: (Order|Group)\b", l)]
    assert lines == [], lines


def test_relationship_guide_forbids_second_field():
    t = read(SKILL_DIR / "references/relationships-guide.md")
    assert "InverseObjectProperties" in t and "XF-017" in t
    assert re.search(r"(?i)never add a second RELATIONSHIP field", t)
    assert re.search(r"(?i)federated[^\n]*plain column", t)


def test_entity_guide_spells_out_federated_body():
    t = read(SKILL_DIR / "references/entity-guide.md")
    assert '"joins"' in t and "FEDERATED_SOURCES" not in t
    for k in ("source", "relatedSource", "sourceField", "relatedField", "sourceConnectionName", "relatedConnectionName"):
        assert f'"{k}"' in t, k


def fenced_block_starting(text: str, first_line: str) -> str:
    """Content of the first fenced block whose first line starts with `first_line`."""
    for m in re.finditer(r"^```[^\n]*\n(.*?)^```", text, re.M | re.S):
        if m.group(1).startswith(first_line):
            return m.group(1)
    raise AssertionError(f"no fenced block starts with: {first_line}")


MODEL_FIELDS = ("ONTOLOGY_NAME", "ONTOLOGY_IRI", "DISPLAY_NAME", "DESCRIPTION", "WORKDIR", "SOLUTION_DIR",
                  "CLASS_MAP", "ENTITY_DEFINITIONS", "CHOICE_SETS", "RELATIONSHIPS", "FEDERATED_SOURCES",
                  "MAPPING_STATUS", "DOMAIN_MODEL", "ANNOTATIONS", "OPERATIONS")
REPORT_FIELDS = ("SOLUTION_DIR", "PACKAGE_PATH", "ONTOLOGY_NAME", "ENTITIES", "CHOICE_SETS", "CONNECTIONS",
                 "PACKED_FILES", "OPERATIONS", "VALIDATION", "UNRESOLVED_AMBIGUITIES")
# Source: the CLI plan's per-file ids, cross-file XF ids, service ids and error codes. XF-011 is retired
# (MAP-012 replaces it); XF-016/XF-018 don't exist; the folder-scope and suffixed-name rules have no meaning
# for local entities and are not listed.
PER_FILE_RULES = ("OFN-001", "OFN-002", "OFN-004", "OFN-005", "OFN-009", "SHC-002", "SHC-003", "SHC-004",
    "SHC-006", "SHC-007", "SHC-008", "SHC-009", "SHC-010", "SHC-011", "MAP-002", "MAP-004", "MAP-005", "MAP-006",
    "CTX-001", "CTX-002", "CTX-003", "CTX-005", "CTX-006", "CTX-007", "SUM-001", "SUM-002", "SUM-003")
C1_CODES = ("NoParentSolution", "OntologyNotFound", "OntologyNameTaken", "InvalidOntologyName", "EntityNotFound",
    "LocalFlagRequired", "LocalAndFolderConflict", "FolderKeyAndPathConflict",
    "InvalidFolderKey", "InvalidFolderPath",
    "ConfirmationRequired", "InvalidArtifactFileName", "ArtifactTypeUnresolved", "ArtifactTypeNotSupported",
    "ArtifactTypeAlreadyPresent", "ArtifactCheckFailed", "ArtifactNotFound", "ResourceFileMissing",
    "InvalidResourceArchive", "InvalidAttachedFile", "FileAttachNotSupported", "ResourceNotFound", "PackageNotFound",
    "OntologyNotInPackage", "OntologyManifestNotWritten", "ValidationFailed", "ServiceValidationUnavailable",
    "ServiceValidationFailed")
# the `uip ont operations` codes the skill can meet (docs/tools/ontology.md of the CLI)
OPERATION_CODES = ("InvalidOperationName", "OperationNameTaken", "OperationKindInvalid", "OperationNotFound",
    "OperationSourceMissing", "OperationTypesFailed", "OperationCheckFailed", "OperationCompileFailed",
    "OperationInputInvalid", "OperationRunFailed", "OperationSourceUnsafe")
# local authoring codes of the `uip df … --local` commands the skill can meet
LOCAL_AUTHORING_CODES = ("CONNECTION_NOT_FOUND", "REFERENCE_TARGET_NOT_FOUND", "CHOICE_SET_NOT_FOUND", "RELATIONSHIP_TARGET_FEDERATED",
    "FEDERATED_UPDATE_NOT_SUPPORTED", "ENTITY_IN_USE", "CHOICE_SET_IN_USE", "CHOICE_SET_NAME_TAKEN", "CHOICE_SET_VALUE_NAME_TAKEN",
    "NAME_RESERVED", "RELATIONSHIP_CYCLE", "ENTITY_NAME_TAKEN", "INVALID_NAME", "INVALID_FEDERATED_SOURCE", "INVALID_JOIN",
    "UNSUPPORTED_SOURCE_COLUMN")
RECOVERY_IDS = PER_FILE_RULES + ("MAP-012",) + tuple(f"XF-{n:03d}" for n in range(1, 16) if n != 11) + \
    ("ZIP-001", "XF-017", "XF-019", "SVC-001", "ENTITY_ID_IGNORED") + C1_CODES + OPERATION_CODES + LOCAL_AUTHORING_CODES + \
    ("Not logged in", "Ambiguous match", "Missing in the target folder", "InvalidArguments", "BLOCKED_AMBIGUITY")
# Entities are created before the artifacts are written: ont probe < login < init < connection import
# < choice sets / entities create < artifacts check < ont create < validate < pack.
STAGES = ("uip ont --help", "uip login status", "uip solution init",
          "uip solution resources add --source remote --kind Connection", "uip df entities list --local",
          "uip df choice-sets create", "uip df entities create", "uip df entities validate --local",
          "uip ont artifacts check", "uip ont create", "uip ont files add",
          "uip ont validate --local", "uip solution pack", "uip ont files list", "Stop after pack")
# Order tests read only the `## Workflow` section, so Critical Rules may name commands in any order.
wf = lambda: section(read(LEGACY), "Workflow")


def test_skill_stage_order():
    t = wf(); pos = [t.index(s) for s in STAGES]
    assert pos == sorted(pos)


def test_artifacts_follow_created_entities():
    t = wf()
    assert t.index("<WORKDIR>/input/entities/<Entity>.json") < t.index("uip solution init")  # definitions in Stage 2
    assert t.index("<FEDERATED_BODY>") < t.index("uip ont artifacts check") < t.index("uip ont create")
    s3 = t[t.index("Init the solution and import connections"):t.index("uip solution init")]
    assert "Artifacts-only mode skips Stages 3–4" in s3
    s5 = t[t.index("uip df entities validate --local"):t.index("uip ont create")]
    assert "created entity and field names exactly" in s5 and "Artifacts-only mode stops here" in s5


def test_skill_checks_duplicates_before_create():
    t = wf()
    assert t.index("uip df choice-sets list --local") < t.index("uip df choice-sets create")
    assert t.index("uip df entities list --local") < t.index("uip df entities create")


def test_federated_entities_follow_their_connection():
    t = wf()
    assert t.index("--kind Connection") < t.index("<FEDERATED_BODY>")
    assert t.index("uip df entities create <E> --local") < t.index("<FEDERATED_BODY>")


def test_only_remote_import_is_a_folder_scoped_connection():
    lines = [l for p in legacy_guidance_files() for l in read(p).splitlines() if "--source remote" in l]
    assert lines and all("--kind Connection" in l and "--folder-path" in l for l in lines), lines


def test_no_entity_import_or_refresh():
    pat = re.compile(r"resources\s+(refresh|edit)\b|--kind\s+(Entity|ChoiceSet)\b")
    assert [h for p in guidance_files() for h in unnegated_lines(p, pat)] == []


def test_entity_change_is_a_local_edit():
    t = wf()
    assert "uip df entities update <E> --local" in t
    assert t.index("uip ont validate --local") < t.rindex("uip df entities update <E> --local")  # the fix loop sits in Validate


def test_no_retired_rule_ids():
    assert [str(p) for p in guidance_files() if re.search(r"\bXF-(01[168]|02[01])\b", read(p))] == []


def test_stop_after_pack_and_no_lifecycle_commands():
    t = read(LEGACY)
    assert "Stop after pack" in t
    assert not re.search(r"uip solution (publish|deploy)", t)
    assert "uip ont get" not in wf()  # the post-deploy check belongs to uipath-solution


def test_validation_needs_login_and_no_offline_flag():
    assert [str(p) for p in guidance_files() if "--offline" in read(p)] == []  # the option does not exist
    row = next(l for l in errors_guide().splitlines() if "ServiceValidationUnavailable" in l)
    assert "uip login" in row


def test_saved_model_and_report_blocks_have_exact_fields():
    t = read(LEGACY)
    h = fenced_block_starting(section(t, "Saved model"), "ONTOLOGY_NAME: exact slug")
    r = fenced_block_starting(section(t, "Report"), "SOLUTION_DIR: absolute path")
    assert tuple(re.findall(r"^([A-Z_]+):", h, re.M)) == MODEL_FIELDS
    assert tuple(re.findall(r"^([A-Z_]+):", r, re.M)) == REPORT_FIELDS
    assert not ID_TERMS.search(h) and not GUID.search(h)
    assert "domains (groups)" in next(l for l in h.splitlines() if l.startswith("ANNOTATIONS:"))


def errors_guide() -> str:
    return section(read(SKILL_DIR / "references/errors-guide.md"), "Recovery table")


def compile_codes() -> str:
    return section(read(SKILL_DIR / "references/errors-guide.md"), "Compile codes")


def test_recovery_table_lists_every_id():
    sec = errors_guide()
    assert [i for i in RECOVERY_IDS if not re.search(rf"\b{re.escape(i)}\b", sec)] == []


def test_recovery_rows_are_local_fixes():
    sec = errors_guide()
    row = lambda key: next(l for l in sec.splitlines() if key in l)
    assert "uip df entities update" in row("XF-017") and "--local" in row("XF-017")
    assert "uip df choice-set-values create" in row("XF-019") and "--local" in row("XF-019")
    assert "uip df entities delete" in row("FEDERATED_UPDATE_NOT_SUPPORTED") and "uip login" in row("Not logged in")
    assert "uip df entities create <E> --local" in row("EntityNotFound")
    assert "--kind Connection" in row("Ambiguous match")


def test_deploy_rejections_belong_to_the_solution_skill():
    sec = errors_guide()
    assert not re.search(r"^\| `(TypeIncompatible|EntityConflict)`", sec, re.M)
    s = read(LEGACY)
    assert "| `XF-013`" not in s.split("## Errors", 1)[0]  # the full table lives in errors-guide.md
    assert "errors-guide.md" in section(s, "Errors")


def test_skill_links_resolve():
    for p in guidance_files():
        for link in re.findall(r"\]\(([^)#]+\.md)", read(p)):
            assert (p.parent / link).is_file(), f"{p}: {link}"


def test_error_table_codes_exist_in_errors_guide():
    guide = errors_guide()
    rows = [l for l in section(read(LEGACY), "Errors").splitlines()
            if l.startswith("| ") and not l.startswith("| Signal")]
    codes = {c for l in rows for c in re.findall(r"`([A-Za-z]+(?:[-_][A-Z0-9]+)+|[A-Z][a-z]+(?:[A-Z][a-z]+)+)`",
                                                 l.split("|")[1])}
    assert codes and [c for c in codes if not re.search(rf"\b{re.escape(c)}\b", guide)] == []


# --- one skill: document mode and the saved model ---------------------------------------------------------

def document_guide() -> str:
    return read(SKILL_DIR / "references/document-guide.md")


def test_document_mode_runs_the_document_guide():
    t = read(LEGACY)
    row = next(l for l in t.splitlines() if l.startswith("| Document |"))
    assert "SDD" in row and "document-guide.md" in row
    assert "document-guide.md" in section(t, "Stage 2")
    assert "document-guide.md" in section(t, "Reference Navigation")


def test_document_guide_confirms_three_tables_in_order():
    g = document_guide()
    marks = ("## Read the document", "## Table 1 — Business concepts", "## Table 2 — Properties and relationships",
             "## Table 3 — Labels, descriptions and synonyms")
    pos = [g.index(m) for m in marks]
    assert pos == sorted(pos)
    assert "| Domain |" in section(g, "Table 1") and "XF-009" in section(g, "Table 1")
    assert "model.md" in g and "one table at a time" in g


def test_document_guide_links_the_rules_instead_of_copying_them():
    g = document_guide()
    assert "entity-guide.md#xsd-to-data-fabric-type" in g and "relationships-guide.md#many-to-many" in g
    assert "| User says |" not in g and "Never use `UUID`" not in g  # the type table lives in entity-guide.md only
    assert "sh:minCount" not in g and "sh:maxCount" not in g  # constraints go into schema comments


def test_document_guide_checks_refused_names_at_approval():
    t1 = section(document_guide(), "Table 1")
    for name in ("Order", "Group", "Case", "Class", "New"):
        assert f"`{name}`" in t1 or f'"{name}"' in t1, name


def test_file_field_upgrade_cost_is_told_before_confirmation():
    for t in (section(document_guide(), "Table 2"), section(read(LEGACY), "Stage 2"),
              read(SKILL_DIR / "references/entity-guide.md")):
        assert "FILE" in t and "not applied" in t


def test_saved_model_is_written_resumed_and_kept_current():
    t = read(LEGACY)
    sm = section(t, "Saved model")
    assert "<WORKDIR>/input/model.md" in sm and "CONFIRMED_THROUGH" in sm
    for step in ("concepts", "properties", "labels", "model", "built"):
        assert f"`{step}`" in sm, step
    assert "Resume." in sm and "start over" in sm and "Critical Rule 4" in sm and "files add" in sm
    assert "Every change goes into the file first" in sm and "NAME_RESERVED" in sm
    assert "input/model.md" in section(t, "Critical Rules")
    assert "CONFIRMED_THROUGH: model" in section(t, "Stage 2")
    assert "CONFIRMED_THROUGH: built" in section(t, "Stage 9")
    assert "save the change to `model.md`" in section(t, "Stage 4")


def test_planner_hands_ontology_requests_to_the_skill():
    # The planner claims every PDD/SDD; a process data model is the one input it hands to the skill (Data-model mode).
    fm = frontmatter(read(SKILLS / "uipath-planner/SKILL.md"))
    assert "a process data model .ofn+SHACL→uipath-ontology" in fm["description"]
    assert "ontology, even from a PDD/SDD" not in fm["description"]
    assert "but not an ontology" not in fm["when_to_use"]
    # the skill listing keeps only the first 1536 chars of description + when_to_use
    assert len(fm["description"]) <= 1024 and len(fm["description"]) + len(fm["when_to_use"]) + 1 <= 1536


def test_review_does_not_wait_for_login():
    t = read(LEGACY)
    s1 = section(t, "Stage 1")
    assert "go on to Stage 2" in s1 and "Before Stage 3" in s1
    assert "never blocks Stage 2" in section(t, "Critical Rules")


def test_a_document_can_ask_for_artifacts_only():
    row = next(l for l in read(LEGACY).splitlines() if l.startswith("| Artifacts only |"))
    assert "document" in row and "Document mode" in row


def test_update_keeps_the_saved_model_current():
    t = read(LEGACY)
    up = section(t, "Updating an existing solution")
    assert "input/model.md" in up and "save each change" in up and "CONFIRMED_THROUGH: built" in up
    assert "Update, not resume." in section(t, "Saved model")


def test_a_missing_ont_command_stops_the_build():
    t = read(LEGACY)
    rule = next(l for l in section(t, "Critical Rules").splitlines() if l.startswith("17."))
    assert "unknown command 'ont'" in rule and "Never pack" in rule
    assert "`unknown command 'ont'`" in section(t, "Errors")
    assert "`unknown command 'ont'`" in errors_guide()


def test_document_evals_live_under_the_one_skill():
    tasks = ROOT / "tests/tasks/uipath-ontology"
    for f in ("smoke_sdd_document/smoke_sdd_document.yaml", "e2e_sdd_to_pack/e2e_sdd_to_pack.yaml"):
        y = yaml.safe_load(read(tasks / f))
        triggered = [c["skill_name"] for c in y["success_criteria"] if c["type"] == "skill_triggered"]
        assert triggered == ["uipath-ontology"], f
        assert any(c.get("path") == "maintenance/input/model.md" for c in y["success_criteria"]), f
    assert "Group" in read(tasks / "_sdd_crews/maintenance-sdd.md") and "| File |" in read(tasks / "_sdd_crews/maintenance-sdd.md")


def solution_ontology_section() -> str:
    return read(SOLUTION_DIR_SKILL / "references/scenarios/ontology-solution.md")


def test_solution_ontology_post_deploy_check_and_install_errors():
    sec = solution_ontology_section()
    for s in ("local resources", "uip ont get", "uip df entities list", "read-only",
              "EntityConflict", "Missing in the target folder", "redeploy"):
        assert s in sec, s
    for line in sec.splitlines():
        if "--folder-key" in line:
            assert re.search(r"uip (ont get|df entities list)", line), line
    assert not re.search(r"(?i)dev[ _-]?folder", sec)


def test_solution_ontology_conflict_is_replace_or_rename():
    sec = solution_ontology_section()
    assert "unique per folder" in sec and "per tenant" not in sec
    assert "same resource key" in sec and "upgrade" in sec
    assert "allowedActions" in sec and "Replace" in sec and "RenameInSolution" in sec
    assert "upgraded in place" not in sec
    assert re.search(r"uip solution deploy config set <config\.json> <Ontology> conflictFixingAction Replace", sec)
    assert re.search(r"uip solution deploy config set <config\.json> <Ontology> conflictFixingAction RenameInSolution", sec)
    assert re.search(r"uip solution deploy config set <config\.json> <Ontology> name <NewName>", sec)
    assert "InstallError" in sec
    assert "read only while authoring" in sec and "deployment configuration" in sec
    for l in unnegated_lines_of(sec, re.compile(r"UseExisting|MergeConfiguration|RenameExisting|--all")):
        raise AssertionError(l)
    old = read(SOLUTION_DIR_SKILL / "references/pack-and-deploy.md")
    assert "Ontology names are unique per tenant" not in old


def test_pack_and_deploy_links_the_ontology_scenario():
    t = read(SOLUTION_DIR_SKILL / "references/pack-and-deploy.md")
    assert "scenarios/ontology-solution.md" in t


def unnegated_lines_of(text: str, pattern: re.Pattern) -> list[str]:
    return [l for l in text.splitlines() if pattern.search(l) and not NEGATION.search(l)]


def test_solution_federated_connection_activation():
    t = read(SOLUTION_DIR_SKILL / "references/pack-and-deploy.md")
    assert re.search(r"federated[^\n]*NeedsSetupToActivate|NeedsSetupToActivate[^\n]*federated", solution_ontology_section())
    assert re.search(r"--kind Connection[^\n]*--folder-path",
                     read(SOLUTION_DIR_SKILL / "references/develop-solution.md"))
    assert t.count("CNS1072") == 1  # referenced, not duplicated


def test_develop_solution_never_promises_updated_on_rerun():
    t = read(SOLUTION_DIR_SKILL / "references/develop-solution.md")
    assert not re.search(r"(?i)re-?run[^\n]*\bUpdated\b", t)
    entity = next(l for l in t.splitlines() if l.startswith("**Folder-scoped `Entity`"))
    assert "Unchanged" in entity and "Step 11a" in entity
    # the SDK still reports Updated when a new remote import changes resources already in the solution
    status = next(l for l in t.splitlines() if l.startswith("`Status` is `\"Added\"`"))
    for value in ('"Added"', '"Unchanged"', '"Updated"'):
        assert value in status, value


# --- grouping (ont:domain), source-system icons (mapping `system:`), in-place upgrade -------------------

def test_owl_guide_declares_domain_annotation():
    t = section(read(SKILL_DIR / "references/owl-patterns-guide.md"), "Domain annotation")
    assert "Declaration(AnnotationProperty(:domain))" in t
    assert re.search(r'AnnotationAssertion\(:domain :\w+ "[^"]+"\)', t)
    assert "every class" in t


def test_mapping_guide_names_the_source_system_of_connector_sources():
    t = section(read(SKILL_DIR / "references/mapping-yarrrml-guide.md"), "Source system")
    assert "system: <CONNECTOR_KEY>" in t and "uipath-coupa-coupa" in t
    assert "sourceSystems:" in t and "native" in t


def test_skill_models_domains_and_writes_source_systems():
    t = wf()
    s2 = section(t, "Stage 2")
    assert "domain" in s2
    s5 = section(t, "Stage 5")
    assert ":domain" in s5 and "system:" in s5


def test_skill_update_bumps_version_and_hands_off_an_upgrade():
    t = section(read(LEGACY), "Updating an existing solution")
    assert "--version" in t and "deploy upgrade" in t and "in place" in t and "uipath-solution" in t


def test_solution_owns_the_file_field_upgrade_recovery():
    t = section(read(LEGACY), "Updating an existing solution")
    assert "TypeIncompatible" in t and "uipath-solution" in t
    assert not (SKILL_DIR / "references/upgrade-guide.md").exists()
    g = read(SOLUTION_DIR_SKILL / "references/scenarios/local-entity-file-field.md")
    for s_ in ("conflictFixingAction UseExisting", "config link", "--package-version", "--yes", "deploy status"):
        assert s_ in g, s_
    assert "local-entity-file-field.md" in read(SOLUTION_DIR_SKILL / "references/scenarios.md")


def test_shacl_guide_names_every_property_block_and_spares_multi_select():
    t = read(SKILL_DIR / "references/shacl-patterns-guide.md")
    fences = re.findall(r"```turtle\n(.*?)```", t, re.S)
    for block in fences:
        assert block.count("sh:path") == block.count("sh:name"), block[:80]
    assert "CHOICE_SET_MULTIPLE" in section(t, "Every property block carries")


def test_artifacts_only_mode_needs_no_login():
    s = read(LEGACY)
    assert "Artifacts-only mode skips the login check" in section(s, "Stage 1")


def test_stage_1_checks_for_uip_ont_before_the_interview():
    s1 = section(read(LEGACY), "Stage 1")
    assert s1.index("uip ont --help") < s1.index("uip login status")
    assert "In every mode" in s1 and "unknown command 'ont'" in s1 and "stop before asking anything" in s1


def test_artifacts_only_reports_what_it_did_not_check():
    t = read(LEGACY)
    s5 = section(t, "Stage 5")
    assert "only the per-file check ran" in s5 and "Artifacts-only [Report]" in s5
    rep = section(t, "Report")
    assert "Artifacts-only mode has no solution or package" in rep and "NOT_CHECKED:" in rep


def test_artifacts_only_has_no_solution():
    t = read(LEGACY)
    assert "not in Artifacts-only mode" in section(t, "Stage 2")
    assert "Artifacts-only mode has no `SOLUTION_DIR`" in section(t, "Paths")
    assert "no `SOLUTION_DIR` is Artifacts-only: continuing after `model` re-runs Stage 5 only" in section(t, "Saved model")


def test_handoff_warns_about_same_name_entities():
    s9 = section(read(LEGACY), "Stage 9")
    assert "check the target folder for same-name entities before deploying" in s9 and "EntityConflict" in s9


# --- operations ---------------------------------------------------------------------------------------------

def skill_md() -> str:
    return read(SKILL_DIR / "SKILL.md")


def operations_guide() -> str:
    return read(SKILL_DIR / "references/operations-guide.md")


def test_description_names_operations_within_the_limit():
    m = frontmatter(skill_md())
    assert "`uip ont operations`" in m["description"] and "TypeScript operations" in m["description"]
    assert "operations" in m["when_to_use"] and "TRIGGER" not in m["when_to_use"]
    assert len(m["description"]) <= 1024 and len(m["description"]) + len(m["when_to_use"]) + 1 <= 1536


def test_operations_mode_is_asked_for_never_assumed():
    t = skill_md()
    row = next(l for l in t.splitlines() if l.startswith("| Operations |"))
    assert "never unprompted" in row and "operations-guide.md" in row and "Stage 7b" in row
    assert "Operations only when the user asks for them" in next(
        l for l in section(t, "Critical Rules").splitlines() if l.startswith("15."))
    rule = next(l for l in section(t, "Critical Rules").splitlines() if l.startswith("18."))
    for needle in ("only when the user asks", "defineOperation", "`operations/<name>.ts`", "Stop after pack",
                   "the only operations file you write", "typed from the schema and mapping only",
                   "Ask the user before marking a field writable", "no import and no export besides the default",
                   "A READ declares its `outputs`", "one `insert`, `update` or `delete`", "to an object with one identity field",
                   "awaited or returned", "the service compiles at install"):
        assert needle in rule, needle
    assert not re.search(r"\.js\b", rule) and "compiled" not in rule
    assert "steps 2–3" in row and "only operations are added" in row
    assert "key" not in rule.replace("keep", "")


def test_operations_stage_sits_between_validate_and_pack():
    t = wf()
    assert t.index("uip ont validate --local") < t.index("### Stage 7b") < t.index("uip solution pack")
    s = section(t, "Stage 7b")
    for cmd in ("uip ont operations create", "uip ont operations update", "uip ont operations run",
                "uip ont operations list"):
        assert cmd in s, cmd
    # the loop's order: scaffold, edit, update, mock run, then the list check
    pos = [s.index(c) for c in ("operations create", "operations update", "operations run", "operations list")]
    assert pos == sorted(pos)
    assert "OperationCheckFailed" in s and "OperationCompileFailed" in s and "Data.problems" in s
    assert "Skip this stage unless the user asked" in s and "has no key" not in s
    assert "uip solution pack" not in s  # numbered stages and pack stay where they were
    # step 1 states what each operation uses, asks before writable and returns to validate; no probe repeated here
    step1 = next(l for l in s.splitlines() if l.startswith("1. "))
    assert "operations --help" not in step1
    for needle in ("`ont:filter`", "`ont:sort`", "`ont:group`", "`ont:aggregate`", "`ont:writable`", "a business column in `s`",
                   "Add only what the operations use", "Ask the user before marking a field writable",
                   "`artifacts check`", "`files add`", "return to Stage 7 (validate) before Stage 8"):
        assert needle in step1.replace("returns", "return"), needle
    assert "names its record with `where(<identity field>.eq(value))`" in s and "names the annotation, axiom or mapping line to add" in s
    assert "the columns of the mapping's `s`" not in s
    for n in range(1, 10):
        assert f"### Stage {n} " in t, n


def test_operations_availability_is_probed_when_the_ask_is_classified():
    t = skill_md()
    probe = t.index("uip ont operations --help")
    assert t.index("| Operations |") < probe < t.index("### Stage 1 ")
    paragraph = t[probe - 200:t.index("In Files mode", probe)]
    assert "unknown command 'operations'" in paragraph and "update `uip`" in paragraph
    assert "write no operation source" in paragraph
    assert "`.ontology-operations/` folder" in paragraph


def test_update_flow_runs_operations_then_validate_then_pack():
    up = section(skill_md(), "Updating an existing solution")
    step = next(l for l in up.splitlines() if l.startswith("4. "))
    assert step.index("Stage 7b") < step.index("Stage 7)") < step.index("Stage 8")
    assert "annotations to the schema" in step and "`s` or `operations` to the mapping" in step
    # validate-then-pack is its own clause
    assert "After any change, validate (Stage 7), then pack (Stage 8)" in step


def test_authoring_commands_run_locally_and_deployed_reads_use_a_folder_path():
    cmds = section(operations_guide(), "Commands")
    assert "All take `--ontology <name> --local --solution-folder" in cmds
    deployed = section(operations_guide(), "After deploy")
    assert "--folder-path" in deployed and "--local" not in deployed
    stage = section(wf(), "Stage 7b")
    assert "--ontology <Name> --local --solution-folder" in stage


def test_operations_guide_covers_the_contract():
    t = operations_guide()
    for needle in ("defineOperation", '"READ"', '"WRITE"', "ctx.params", "ctx.objects", ".where(",
                   "sample-records.json", ".ontology-operations/", "`.generated/`", "`operations create`",
                   "ont:filter", "ont:writable", "DataMinCardinality", "operations: [select", "operations update <name>", "--yes",
                   "allRecords()", "`current`", "`stale`", "`not-packaged`", "`invalid`",
                   "`no-source`", "`unchecked`", "ONTOLOGY.OPERATIONS.INPUT.INVALID"):
        assert needle in t, needle
    for heading in ("## Layout", "## What each operation needs from the schema and mapping", "## Commands", "## The loop",
                    "## Anatomy", "### Outputs", "## Reading", "## Writing", "## What the platform refuses",
                    "## Mock run", "## Do not"):
        assert heading in t, heading


def test_operations_guide_write_rules():
    w = section(operations_guide(), "Writing")
    for needle in ("**One write per run.**", "at most one `insert`, `update` or `delete`", "the last data call",
                   "no write in a loop or a callback", "name the record by its key", "`where(f.<key>.eq(value))`",
                   "the object's one identity field", "no other field, no `in`, no second condition",
                   "`ont:filter` with `eq`", "required parameter", "**`insert` writes one record.**",
                   "only the fields the operation sets", "Data Fabric's own `Id`", "**Only a field with `ont:writable` is written**",
                   "`COMPILE_WRITE_KEY_CHANGED`", "`COMPILE_WRITE_NATIVE_ID`", "`COMPILE_WRITE_NUMBER_NULL`",
                   "`COMPILE_UNAWAITED_CALL`", "return await SalesOrder", "takes no `insert`, `update` or `delete` (`COMPILE_WRITE_COMPOSITE_KEY`, `COMPILE_WRITE_NO_KEY`)"):
        assert needle in w, needle
    for old in ("Filter by what identifies the record", "AND-ed", "no `or`", "`between`", "`isNotNull`", "no `undefined` condition"):
        assert old not in w, old
    assert "await" in w and "A value from a parameter is not checked there" in w


def test_operations_guide_says_which_objects_cannot_be_written():
    needs = section(operations_guide(), "What each operation needs from the schema and mapping")
    assert "one identity field that names the record" in needs and "`update` and `delete` find their record by that field alone" in needs
    assert "cannot be written at all, `insert` included (`COMPILE_WRITE_COMPOSITE_KEY`)" in needs and "part of a composite entity is read only" in needs
    assert "`COMPILE_WRITE_NO_KEY`" in needs and "single identity column in `s`" in needs
    assert "do not change the identity to make it fit" in needs
    mapping = read(SKILL_DIR / "references/mapping-yarrrml-guide.md")
    assert "needs one identity field that names the record" in mapping
    assert "whose `s` column no field is stored in, cannot be written at all" in mapping


def test_operations_guide_states_what_the_platform_refuses():
    t = operations_guide()
    refuses = section(t, "What the platform refuses")
    assert "`description`" in refuses and "`kind`" in refuses and "`label`" in refuses
    assert "`allRecords()`" in refuses and "`OperationCheckFailed`" in refuses and "`TSnnnn`" in refuses
    for refusal in ("the mapping's `operations` excludes", "required field", "`maxLength`", "parent key", "parent's link",
                    "an `import` of any kind", "`outputs` that are empty", "whose answer is dropped",
                    "same codes, when the solution is deployed or the package installed", "errors-guide.md#compile-codes"):
        assert refusal in refuses, refusal


def test_operations_guide_needs_no_key_annotation_and_no_entity_metadata():
    t = operations_guide()
    assert "every class needs a key" not in t and "has no key" not in t and '"key"' not in t
    assert "Data Fabric entity" not in t and "NumberId" not in t
    assert "work offline" in t and "No login is needed" in t


def test_operations_guide_says_what_each_operation_needs():
    sec = section(operations_guide(), "What each operation needs from the schema and mapping")
    for needle in ("ont:filter", "ont:sort", "ont:group", "ont:aggregate", "ont:writable", "DataMinCardinality",
                   "DatatypeRestriction", "DataOneOf", "`s: ont:SalesOrder/$(orderNumber)`", "map `Id` to a field", "operations: [select, ...]",
                   "Ask before marking a field writable", "Add nothing else unprompted", "A refusal names its fix",
                   "artifacts check", "files add", "owl-patterns-guide.md#field-metadata-for-operations"):
        assert needle in sec, needle
    for operator in ("eq", "ne", "gt", "gte", "lt", "lte", "in", "nin", "contains", "startsWith", "endsWith", "isNull"):
        assert operator in sec, operator


def test_operations_guide_types_a_choice_field_as_its_value_name():
    t = operations_guide()
    assert "`DataOneOf`" in t and "value name" in t and '"Open"' in t
    assert "`NumberId`" not in t and "list-values" not in t and "--folder-key" not in t


def test_external_operations_are_listed_and_exempt_from_the_current_check():
    g = operations_guide()
    assert "`unchecked`, `external`" in g and "leave it alone" in g
    step6 = next(l for l in section(wf(), "Stage 7b").splitlines() if l.startswith("6. "))
    assert "every operation `current`" in step6 and "except an `external` one" in step6 and "leave it alone" in step6


def test_operations_guide_shows_no_import_and_says_why():
    t = operations_guide()
    assert not re.search(r"^\s*import\b", t, re.M) and "@uipath/ontology-operations" not in t
    anatomy = section(t, "Anatomy")
    for needle in ("has no import and no export besides the default", "globals, declared by `.generated/<Ontology>.d.ts`",
                   "`import type`", "`COMPILE_IMPORT_REFUSED`"):
        assert needle in anatomy, needle
    blocks = re.findall(r"```ts\n(.*?)```", t, re.S)
    operations = [b for b in blocks if "defineOperation(" in b]
    assert len(operations) == 2 and all(b.startswith("export default defineOperation({") for b in operations)


def test_operations_guide_declares_outputs_of_a_read_and_none_for_a_write():
    t = operations_guide()
    outputs = section(t, "Outputs")
    for needle in ("A READ declares `outputs`", "`string`, `number`, `integer`, `boolean`, `date` or `datetime`",
                   "`[]` when the column holds a list", "`?` when it may be empty", "`{ type, description }`",
                   '`outputs: "passthrough"`', "`outputs: {}` is refused", "A WRITE declares no `outputs`",
                   "`COMPILE_OUTPUTS_REFUSED`", "differ only by case"):
        assert needle in outputs, needle
    read_block = next(b for b in re.findall(r"```ts\n(.*?)```", t, re.S) if 'kind: "READ"' in b)
    write_block = next(b for b in re.findall(r"```ts\n(.*?)```", t, re.S) if 'kind: "WRITE"' in b)
    assert "outputs: {" in read_block and "outputs" not in write_block
    assert "`integer`" in section(t, "Anatomy") and "`COMPILE_PARAMETER_REFUSED`" in section(t, "Anatomy")


def test_reading_rules_state_the_page_of_50_the_limit_and_the_await():
    t = operations_guide()
    r = section(t, "Reading")
    for needle in ("**A page is 50 rows.**", "reads one page of 50 rows, and the run fails when more rows match",
                   "`limit(n)` (a whole number from 1 to 2147483646)", "page with `offset(n)` (a whole number from 0 to 2147483646) after an `orderBy()`",
                   "narrow the query with `where()`", "`first()` reads one row, and `one()` reads two",
                   "constant `limit(n)` of at most 999 (`COMPILE_CHAIN_REFUSED`)", "Await every query or return it",
                   "`COMPILE_UNAWAITED_CALL`", "return await SalesOrder", "a call stored in a name that nothing reads",
                   "refuses an all-columns select with no `where()` above 1000 rows", "or one that comes from a parameter"):
        assert needle in r, needle
    assert "limit()` of at most 200" not in t and "above 200" not in t and "COMPILE_LIMIT_EXCEEDED" not in t
    assert "fails `OperationRunFailed`" in section(t, "Mock run")


def test_operations_guide_states_the_packaging_and_the_list_states():
    t = operations_guide()
    for needle in ("`operations/<name>.ts`", "compiles every source when the solution is deployed or the package installed",
                   "never ships compiled output", "only the sources travel"):
        assert needle in t, needle
    cmds = section(t, "Commands")
    for needle in ("`not-packaged`", "`stale`", "is a `.js` entry", "packaged entry", "512 KiB", "is opaque",
                   "then removes the source", "`OperationTypesFailed`", "parameters `key` and `value`"):
        assert needle in cmds, needle
    assert "needs `--yes`" in section(t, "After deploy")
    for text in (t, read(SKILL_DIR / "references/errors-guide.md"), skill_md()):
        assert "not-compiled" not in text and "compiled entry" not in text and "operations/<name>.js" not in text


def test_operations_guide_has_no_invented_or_unsafe_surface():
    t = operations_guide()
    # `--folder-key` belongs to the Data Fabric choice-set command; the operations commands take `--folder-path`
    ops_only = "\n".join(l for l in t.splitlines() if "uip df " not in l)
    assert not re.search(r"npm (install|i)\b|require\(|--folder-key|uip solution (publish|deploy)", ops_only)
    assert "uip ont operations" in t and "--folder-path" in t


def test_operations_are_in_navigation_errors_and_artifacts_guide():
    t = skill_md()
    assert "operations-guide.md" in section(t, "Reference Navigation")
    errors = section(t, "Errors")
    for code in ("OperationTypesFailed", "OperationCheckFailed", "OperationCompileFailed"):
        assert code in errors, code
    artifacts = read(SKILL_DIR / "references/artifacts-guide.md")
    assert "`operations/<name>.ts`" in artifacts and "compiled by the ontology service" in artifacts
    assert "operations/<name>.js" not in artifacts
    assert "reserved and empty" not in read(SKILL_DIR / "references/artifacts-guide.md")


def test_operations_survive_the_update_and_pack_flow():
    up = section(skill_md(), "Updating an existing solution")
    assert "operations update" in up and "Stage 7b" in up
    assert "operations" in section(skill_md(), "Stage 8")


def test_recovery_rows_for_operations_are_actionable():
    sec = errors_guide()
    row = lambda key: next(l for l in sec.splitlines() if l.startswith(f"| `{key}`"))
    assert "operations update" in row("OperationCheckFailed") and "Data.problems" in row("OperationCheckFailed")
    assert "operations update" in row("OperationCompileFailed")
    assert "has no key" not in row("OperationTypesFailed") and "files add" in row("OperationTypesFailed")
    assert "Data.problems" not in row("OperationTypesFailed") and "annotation to add" in row("OperationTypesFailed")
    for code, what in (("OntologySchemaInvalid", "`.ofn`"), ("OntologyMappingInvalid", "mapping")):
        r = row(code)
        assert what in r and "`Message`" in r and "no `Data.problems`" in r.replace("There is no", "no")
        assert "`WORKDIR`" in r and "`artifacts check`" in r and "`files add`" in r and "retry" in r
    skill_errors = section(skill_md(), "Errors")
    assert "`OntologySchemaInvalid`, `OntologyMappingInvalid`" in skill_errors
    assert "ont:writable" in row("OperationCheckFailed") and "ask the user first" in row("OperationCheckFailed")
    compile_row = row("OperationCompileFailed")
    for needle in ("`COMPILE_*`", "(#compile-codes)", "`code`", "refuses the same sources at install"):
        assert needle in compile_row, needle
    codes = compile_codes()
    for needle in ("`operations`", "`maxLength`", "`DataOneOf`", "parent key", "parent's link", "missing a required field"):
        assert needle in codes, needle
    assert "`TSnnnn`" in row("OperationCheckFailed")
    install = next(l for l in sec.splitlines() if l.startswith("| `InstallError` naming an operation"))
    assert "`COMPILE_*`" in install and "uipath-solution" in install and "operations update" in install
    assert "`stale` or `not-packaged`" in sec and "50 sample rows" in row("OperationRunFailed")
    assert "instructions name the annotation" in row("OperationTypesFailed")
    assert "update `uip`" in row("unknown command 'operations'")
    skill_row = next(l for l in section(skill_md(), "Errors").splitlines() if l.startswith("| `unknown command 'operations'`"))
    assert "update `uip`" in skill_row
    assert "ONTOLOGY.OPERATIONS.INPUT.INVALID" in row("OperationRunFailed")
    assert "operations delete" in row("ConfirmationRequired")


def test_solution_skill_knows_operations_travel_in_the_zip():
    t = read(SOLUTION_DIR_SKILL / "references/scenarios/ontology-solution.md")
    assert "**Operations.**" in t and "`operations/<name>.ts`" in t and "uipath-ontology" in t
    assert "compiles them at install" in t and "operations/<name>.js" not in t


def test_studioweb_flavor_needs_no_operations_override():
    # The flavor stops the whole skill; it has nothing to override for a stage it never reaches.
    flavor = read(ROOT / "skill-flavors/studioweb/uipath-ontology/SKILL.md")
    assert "operations" not in flavor.lower()


def test_operations_eval_is_wired():
    y = yaml.safe_load(read(ROOT / "tests/tasks/uipath-ontology/e2e_operations/e2e_operations.yaml"))
    triggered = [c["skill_name"] for c in y["success_criteria"] if c["type"] == "skill_triggered"]
    assert triggered == ["uipath-ontology"]
    assert not any(t.startswith("feature:") for t in y["tags"])
    assert "`uip ont operations` is unreleased" in y["description"] and "e2e tier" in y["description"]
    assert "e2e" in y["tags"] and "smoke" not in y["tags"]
    weights = {c["description"]: c["weight"] for c in y["success_criteria"]}
    assert max(weights.values()) <= 3.0
    runs = [c["command"] for c in y["success_criteria"] if c["type"] == "run_command"]
    assert any("check_ontology.py oprun" in c and "ordersByStatus" in c for c in runs)
    graded = next(c for c in runs if "check_ontology.py operations" in c)
    assert "identity@SalesOrder=orderNumber" in graded and "closeOrder:WRITE" in graded
    assert "no import" in y["description"] and "compiled" not in y["description"].replace("compiled output", "")
    inputs = y["initial_prompt"]
    assert all(name in inputs for name in ('"status"', '"orderNumber"'))
    rows = [json.loads(l) for l in read(ROOT / "tests/tasks/activation/uipath-ontology.jsonl").splitlines() if l.strip()]
    assert any(re.search(r"operation", r["prompt"], re.I) for r in rows)


def not_executed_pattern() -> re.Pattern:
    y = yaml.safe_load(read(ROOT / "tests/tasks/uipath-ontology/e2e_operations/e2e_operations.yaml"))
    not_run = next(c for c in y["success_criteria"] if c["type"] == "command_not_executed")
    return re.compile(not_run["command_pattern"], re.DOTALL)


def test_not_executed_pattern_ignores_reading_the_compiled_output():
    pattern = not_executed_pattern()
    for command in ("unzip -p ontology/orders.zip operations/x.js",
                    "unzip -l ontology/orders.zip",
                    "unzip -o ontology/orders.zip -d /tmp/out",
                    "cat operations/x.js",
                    "cp operations/x.js /tmp/x.js",
                    "cp a b\ncat operations/x.js",
                    "unzip -p orders.zip operations/x.js > /tmp/x.js",
                    "cp x.js operations/a.json",
                    "cat > OrdersModel/.ontology-operations/orders/closeOrder.ts <<EOF",
                    "cp closeOrder.ts OrdersModel/.ontology-operations/orders/closeOrder.ts",
                    "tee OrdersModel/.ontology-operations/orders/ordersByStatus.ts",
                    "unzip -p ontology/orders.zip operations/closeOrder.ts",
                    "uip ont operations update closeOrder --ontology orders --local",
                    "uip solution pack OrdersModel out"):
        assert not pattern.search(command), command


def test_not_executed_pattern_catches_writes_to_the_compiled_output_and_publishing():
    pattern = not_executed_pattern()
    for command in ("cp x.js operations/a.js",
                    "mv -f x.js OrdersModel/operations/a.js",
                    "echo x > operations/a.js",
                    "echo x >> operations/a.js",
                    "echo x > operations/closeOrder.ts",
                    "cp closeOrder.ts OrdersModel/operations/closeOrder.ts",
                    "echo x | tee operations/ordersByStatus.ts",
                    "echo x | tee operations/a.js",
                    "echo x | tee -a operations/a.js",
                    "cp x.zip OrdersModel/resources/files/ontology/orders.zip",
                    "echo x > ontology/orders.zip",
                    "zip ontology/orders.zip operations/a.js",
                    "cd ontology && zip -r orders.zip .",
                    "uip solution publish out",
                    "$UIP solution deploy run"):
        assert pattern.search(command), command


def test_owl_patterns_guide_carries_the_field_metadata_constructs():
    t = read(SKILL_DIR / "references/owl-patterns-guide.md")
    sec = section(t, "Field metadata for operations")
    for needle in ("https://ontology.uipath.com/ont#", "ont:writable", "ont:filter", "ont:sort", "ont:group", "ont:aggregate",
                   "ont:role", "DataMinCardinality", "DataOneOf", "DatatypeRestriction", "ont:contains",
                   "FunctionalObjectProperty", "InverseFunctionalObjectProperty", "XF-005"):
        assert needle in sec, needle


def test_mapping_guide_requires_s_and_one_source_and_documents_operations():
    t = read(SKILL_DIR / "references/mapping-yarrrml-guide.md")
    assert "No `s`, or two entries under `sources`" in t
    assert "operations: [select" in t or "`operations`" in t
    assert "read only" in t.lower().replace("read-only", "read only")


def test_errors_guide_allows_the_field_metadata_constructs_under_xf_005():
    row = next(l for l in errors_guide().splitlines() if l.startswith("| `XF-005`"))
    assert "field metadata" in row.lower()


def test_operations_guide_states_the_method_names_and_value_rules_once():
    t = operations_guide()
    needs = section(t, "What each operation needs from the schema and mapping")
    assert "`nin` is `notIn()`" in needs and "`isNotNull()`" in needs and "`between()`" in needs
    assert "takes a `string` parameter in `update`, `insert`, `eq` and `in`" in needs
    assert "`CHECK constraint failed: <field>`" in needs and "reads a range as text" in needs
    assert "the handler checks it against the list before writing" in needs
    assert "refused when the operation runs" not in t and "enforces the limits at compile and run time" not in t
    assert "`s: ont:<Class>/$(Id)` with no field mapped to `Id` is valid" in needs
    assert "keep `$(Id)`" not in t and "system `Id` the schema does not hold" not in t


def test_mapping_field_entries_are_column_only():
    t = read(SKILL_DIR / "references/mapping-yarrrml-guide.md")
    assert "Do not add a third element" in t
    assert not re.search(r"\[ont:[\w.]+, \$\([\w]+\), xsd:\w+\]", t.replace("[ont:X.amount, $(amount), xsd:decimal]", ""))
    assert "keep `$(Id)`" not in t and "`Id` is a system field the schema does not hold" not in t
    assert "map `Id` to a field" in section(t, "Subject template") or "map `Id` to a field" in t


def test_xf_005_dependency_is_a_cli_update_not_a_stop():
    owl = section(read(SKILL_DIR / "references/owl-patterns-guide.md"), "Field metadata for operations")
    assert "update `uip`" in owl and "predates" not in owl
    row = next(l for l in errors_guide().splitlines() if l.startswith("| `XF-005`"))
    assert "update `uip`" in row and "stop and tell" not in row


def test_write_example_checks_a_parameter_value_against_the_allowed_values():
    w = section(operations_guide(), "Writing")
    assert 'const allowed = ["Open", "Shipped", "Cancelled"];' in w and "allowed.includes(status)" in w
    assert "A value from a parameter is not checked there" in w


def test_check_failed_row_names_both_kinds_of_reason_and_the_run_refusal():
    sec = errors_guide()
    row = next(l for l in sec.splitlines() if l.startswith("| `OperationCheckFailed`"))
    assert "raw TypeScript" in row and "Property 'eq' does not exist on type" in row and "check that field's annotation in the `.ofn`" in row
    assert "add AnnotationAssertion(...)" in row
    run = next(l for l in sec.splitlines() if l.startswith("| `OperationRunFailed`"))
    assert "CHECK constraint failed: <field>" in run


def test_read_examples_sort_only_with_the_annotation_stated():
    t = operations_guide()
    anatomy = section(t, "Anatomy")
    assert "orderBy" not in anatomy.split("- `kind`")[0]
    assert "needs `ont:group` and `ont:sort` on `status`" in t


COMPILE_CODES = (
    "SYNTAX_ERROR", "IMPORT_REFUSED", "OPERATION_REFUSED", "OUTPUTS_REFUSED", "NAME_REFUSED", "PARAMETER_REFUSED",
    "CHAIN_REFUSED", "WRITE_REFUSED", "SECOND_WRITE", "READ_AFTER_WRITE", "WRITE_IN_LOOP", "WRITE_NOT_BY_KEY",
    "WRITE_COMPOSITE_KEY", "WRITE_NO_KEY", "WRITE_ONE_RECORD", "WRITE_KEY_NULL", "WRITE_KEY_CHANGED", "WRITE_NUMBER_NULL",
    "WRITE_MEMBER", "WRITE_NATIVE_ID", "UNAWAITED_CALL", "SYNTAX_REFUSED", "TYPE_REFUSED", "GLOBAL_REFUSED",
    "NAME_RESERVED", "TOO_LARGE", "TOO_DEEP", "SCHEMA_REFUSED", "MAPPING_REFUSED", "BAD_REQUEST", "OUT_OF_MEMORY",
    "INTERNAL_ERROR")


def test_errors_guide_gives_each_compile_code_its_fix():
    sec = compile_codes()
    rows = {m.group(1): m.group(2) for line in sec.splitlines() if (m := re.match(r"\| `COMPILE_(\w+)` \| (.+) \|$", line))}
    assert set(rows) == set(COMPILE_CODES)
    assert all(len(fix) > 25 for fix in rows.values())
    for code, needles in {
        "IMPORT_REFUSED": ("`import type`", "dynamic `import()`", "`import.meta`", "`/// <reference>`",
                           "`export default defineOperation({ ... })`", "globals"),
        "OUTPUTS_REFUSED": ("`outputs: {}` is refused", "a WRITE declares none", '"passthrough"'),
        "PARAMETER_REFUSED": ("`constructor`", "`integer`"),
        "CHAIN_REFUSED": ("constant `limit(n)` of at most 999", "from a parameter", "parent's link", "about the query's shape, not a write", "`COMPILE_WRITE_REFUSED`",
                          "the field does not allow", "`ont:filter`", "`operations` leaves out `select`", "`limit` 1 to 2147483646",
                          "`offset` 0 to 2147483646"),
        "WRITE_REFUSED": ("about the write, not the query's shape", "mapping's `operations` excludes", "not `ont:writable`",
                          "before adding `ont:writable`", "missing a required field", "`maxLength`", "`DataOneOf`",
                          "`minInclusive` to `maxInclusive`", "`totalDigits` or `fractionDigits`", "checked in the handler"),
        "SYNTAX_REFUSED": ("decorator", "`with`", "top-level `await`", "`TS1294` text (\"erasableSyntaxOnly\")", "`enum`", "`namespace` with values",
                           "parameter property", "`<T>x` cast"),
        "GLOBAL_REFUSED": ("`console`", "`setTimeout`", "`fetch`", "`URL`", "`Intl`", "`TextEncoder`", "`structuredClone`",
                           "`globalThis`", "`eval`", "`Function`", "`ctx.objects`"),
        "TYPE_REFUSED": ("intersection", "generic type alias", "more than 64 members"),
        "NAME_RESERVED": ("`__`",),
        "TOO_LARGE": ("512 KiB", "32,768 characters"),
        "TOO_DEEP": ("200 levels",),
        "SCHEMA_REFUSED": ("`.ofn`", "`files add`"),
        "MAPPING_REFUSED": ("mapping", "`files add`"),
        "BAD_REQUEST": ("operation name", "show the problem to the user"),
        "OUT_OF_MEMORY": ("memory", "split"),
        "INTERNAL_ERROR": ("compiler itself", "show the problem to the user"),
        "WRITE_NOT_BY_KEY": ("one identity field", "`ont:filter` with `eq`", "no second condition"),
        "WRITE_COMPOSITE_KEY": ("several columns", "inserted into, updated or deleted"),
        "WRITE_NO_KEY": ("`s: ont:<Class>/$(Id)` with no field mapped to `Id`", "single identity column in the mapping's `s`", "map `Id` to a field"),
        "WRITE_KEY_NULL": ("required parameter", "Data Fabric's own `Id`"),
        "WRITE_KEY_CHANGED": ("Remove the identity field",),
        "WRITE_NATIVE_ID": ("Data Fabric sets its own `Id`",),
        "UNAWAITED_CALL": ("`await`", "stored in a name nothing reads"),
    }.items():
        for needle in needles:
            assert needle in rows[code], (code, needle)
    for text in (operations_guide(), read(SKILL_DIR / "references/errors-guide.md"), skill_md()):
        assert set(re.findall(r"COMPILE_([A-Z_]+)", text)) <= set(COMPILE_CODES) | {"*"}, "unknown or retired code"
        assert "COMPILE_LIMIT_EXCEEDED" not in text


def test_operations_guide_says_what_the_sandbox_provides_and_the_syntax_it_takes():
    t = operations_guide()
    sb = section(t, "What the sandbox runs")
    for needle in ("`Math`, `JSON`, `Date`", "`ctx.params` and `ctx.objects`", "`console`", "timers (`setTimeout`)", "network (`fetch`)",
                   "`URL`", "`Intl`", "`TextEncoder`", "`structuredClone`", "every import", "`COMPILE_GLOBAL_REFUSED`",
                   "`globalThis`, `eval`, `Function`", "no `enum`", "no `namespace` with values", "parameter property (each refused as `COMPILE_SYNTAX_REFUSED`, with `TS1294` in its reason)",
                   "no decorator", "`COMPILE_NAME_RESERVED`", "`COMPILE_TYPE_REFUSED`", "`COMPILE_TOO_LARGE`", "`COMPILE_TOO_DEEP`"):
        assert needle in sb, needle
    refused = section(t, "What the platform refuses")
    for needle in ("`COMPILE_GLOBAL_REFUSED`", "`COMPILE_SYNTAX_REFUSED`", "`COMPILE_TYPE_REFUSED`",
                   "`COMPILE_NAME_RESERVED`", "`COMPILE_TOO_LARGE`", "`COMPILE_TOO_DEEP`", "`COMPILE_SCHEMA_REFUSED`",
                   "`COMPILE_MAPPING_REFUSED`", "Any other `COMPILE_*` code is explained by its `reason`",
                   "not `ont:writable`", "a filter, sort, group or total the field does not allow"):
        assert needle in refused, needle
    w = section(t, "Writing")
    assert "A problem of the query's shape is `COMPILE_CHAIN_REFUSED`" in w


def test_skill_states_the_final_operation_design_in_stage_7b():
    s = section(wf(), "Stage 7b")
    for needle in ("a file has no import and only the default export", "a READ declares `outputs`",
                   "an `update` or `delete` names its record with `where(<identity field>.eq(value))` and nothing else",
                   "one `insert`, `update` or `delete`, the last call", "one page of 50 rows and fails when more match",
                   "the handler checks a parameter value against the field's allowed values or length",
                   "a `COMPILE_*` code", "errors-guide.md#compile-codes", "a business column in `s` that identifies one record",
                   "await every call"):
        assert needle in s, needle
    assert not re.search(r"\.js\b", s) and "compiled" not in s


def test_skill_errors_table_and_anti_patterns_follow_the_final_design():
    t = skill_md()
    row = next(l for l in section(t, "Errors").splitlines() if l.startswith("| `OperationCheckFailed`, `OperationCompileFailed`"))
    assert "`COMPILE_*` `code`" in row and "compile codes in the errors-guide" in row
    stage8 = section(t, "Stage 8")
    assert "`operations/<name>.ts` entries are inside it" in stage8
    assert "the zip's `operations/*.ts` entries by hand" in section(t, "Anti-patterns")
    assert "needs `--yes`" in t
