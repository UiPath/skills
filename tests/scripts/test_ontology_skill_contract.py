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
# Resource mode's guide and its supporting guides
GUIDE_DIR = SKILL_DIR / "references/resource"
RESOURCE_GUIDE = GUIDE_DIR / "resource-mode-guide.md"
SAVED_MODEL = GUIDE_DIR / "saved-model-guide.md"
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


def resource_mode_guidance_files() -> list[Path]:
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
    assert m["description"].startswith("UiPath Ontology") and len(m["description"]) <= 1024
    assert "→uipath-solution" in m["description"] and "TRIGGER" not in m["description"]
    assert m["user-invocable"] is True and m["allowed-tools"]
    assert "→uipath-planner" in m["description"] and "→uipath-platform" in m["description"]
    # Both modes trigger: Data-model and Resource. A PDD or SDD is never modeled
    # directly: it goes to uipath-planner and its data model returns in Data-model mode
    assert "data layer" in m["description"] and "uipath-genome" in m["description"]
    assert "plain-language" in m["description"]
    # the planner owns every PDD and SDD at the trigger; this skill builds from one when it is invoked for it
    assert "An SDD or PDD becomes an ontology resource when this skill is invoked for it" in m["description"]
    assert "even from an SDD or PDD" not in m["description"]
    assert "plain language" in m["when_to_use"]
    assert "Always invoke to build or update an ontology" not in m["description"]
    assert "data model" in m["when_to_use"] and "SDD" not in m["when_to_use"]
    assert len(m["description"]) + len(m["when_to_use"]) + 1 <= 1536


def test_skill_md_routes_resource_mode_to_its_guide():
    t = read(SKILL_DIR / "SKILL.md")
    assert "data-model-pipeline-guide.md" in section(t, "Critical Rules")
    assert "resource-mode-guide.md" in section(t, "Resource mode")
    assert "resource-mode-guide.md" in section(t, "## Modes")
    assert "resource-mode-guide.md" in section(t, "Resource mode")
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
    # Both paths trigger. A PDD or SDD goes to uipath-planner, so no row asks for an ontology from one.
    assert any(re.search(r"data model|\.ofn|ontology:", p) for p in prompts)
    assert any("genome" in p for p in prompts) and any(re.search(r"\bshacl\b|\.ttl", p) for p in prompts)
    assert any(re.search(r"\b(build|create|model) (a|an|the)( \w+)? ontology\b", p) for p in prompts)
    # the planner claims every PDD and SDD, so no row tests this skill triggering on one
    assert not any(re.search(r"\b(sdd|pdd|design document)\b|-sdd\.md", p) for p in prompts)
    assert len({r["id"] for r in rows}) == len(rows)


ARTIFACT_GUIDES = ("artifacts-guide.md", "owl-patterns-guide.md", "shacl-patterns-guide.md",
                   "mapping-yarrrml-guide.md", "summary-context-guide.md")
ID_TERMS = re.compile(
    r"\b(entityId|folderId|choiceSetId|connectionId|referenceEntityId|referenceFieldId|referenceFolderKey)\b")
GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
# lowercase only (a table header "Action" is fine); `function:` is the YARRRML join key, not the concept
# An operation is written as `async function defineOperation`; that keyword is not an ontology function.
OUT_OF_SCOPE = re.compile(r"(?i:business[- ]rules?)\b|(?<!async )\bfunctions?\b(?!:)|\bactions?\b")
RETIRED = re.compile(r"\b(OFN-00[3678]|SHC-00[15]|MAP-00[1378]|FNO-\d+|BRU-\d+)\b|summary\.txt|manifest\.json")


def test_artifact_guides_exist():
    for g in ARTIFACT_GUIDES:
        assert (GUIDE_DIR / g).is_file(), g


def test_example_files_are_folded_into_their_guides():
    assert sorted(p.name for p in (SKILL_DIR / "references").glob("*-example.md")) == []


def test_artifact_guides_never_carry_ids():
    hits = [h for g in ARTIFACT_GUIDES for h in unnegated_lines(GUIDE_DIR / g, ID_TERMS)]
    assert hits == []


def test_no_guid_literals_in_skills():
    assert [str(p) for p in guidance_files() if GUID.search(read(p))] == []


def test_out_of_scope_only_negated():
    assert [h for p in guidance_files() for h in unnegated_lines(p, OUT_OF_SCOPE)] == []


def test_no_retired_rules_or_formats():
    assert [str(p) for p in guidance_files() if RETIRED.search(read(p))] == []


def test_artifacts_guide_matches_zip_contract():
    t = read(GUIDE_DIR / "artifacts-guide.md")
    for row in ("| `{name}.ofn` | `schema` | `text/owl-functional` | exactly 1 |",
                "| `{name}-constraints[-{area}].ttl` | `constraints` | `text/turtle` | 0+ (optional) |",
                "| `{name}-mapping.yarrrml.yml` | `mapping` | `application/yaml` | exactly 1 |",
                "| `{name}-summary.json` | `summary` | `application/json` | 0..1 |",
                "| `{name}-context.json` | `context` | `application/json` | 0..1 |",
                "operations/", "## Do not"):
        assert row in t, row


def test_mapping_guide_maps_choice_sets_by_name():
    t = read(GUIDE_DIR / "mapping-yarrrml-guide.md")
    assert "## Choice-set columns" in t and "xsd:string" in t and "CHOICE_SET_MULTIPLE" in t
    assert "table:" in t and "access: datafabric" in t
    assert "equal(str1=$(customer), str2=$(Id))" in t and "## Joins" in t


def test_shacl_guide_lists_value_names():
    t = read(GUIDE_DIR / "shacl-patterns-guide.md")
    assert "## Value list from a choice set" in t and re.search(r'sh:in\s*\(\s*"Open"', t)


def test_owl_guide_has_inverse_properties_section():
    assert "## Inverse properties" in read(GUIDE_DIR / "owl-patterns-guide.md")


DF_WRITE = re.compile(r"uip\s+df\s+(entities|choice-sets|choice-set-values)\s+(create|update)\b")


def test_every_df_write_is_local():
    lines = [l for p in resource_mode_guidance_files() for l in read(p).splitlines() if DF_WRITE.search(l)]
    assert lines and all("--local" in l for l in lines), lines


def test_no_tenant_folder_scope_in_resource_mode_guides():
    # Data-model mode creates its entity set in a tenant folder and imports it; Resource mode stays local.
    pat = re.compile(r"--folder-key|(?i:dev[ _-]?folder)")
    assert [h for p in resource_mode_guidance_files() for h in unnegated_lines(p, pat)] == []


def test_entity_guide_type_table_and_sources():
    t = read(GUIDE_DIR / "entity-guide.md")
    for v in ("`DATETIME_WITH_TZ`", "`RELATIONSHIP`", "`CHOICE_SET_SINGLE`", "`CHOICE_SET_MULTIPLE`",
              "decimalPrecision: 0", "referenceEntityName", "referenceFieldName", "choiceSetName", "connectionName"):
        assert v in t
    for src in ("supplied", "described", "generated"):
        assert f"`{src}`" in t
    assert "`existing`" not in t
    assert "uipath-platform" in t and "](../../uipath-platform" not in t


def test_entity_guide_authors_locally_in_order():
    t = read(GUIDE_DIR / "entity-guide.md")
    assert re.search(r"uip df choice-sets create [^\n]*--local", t)
    assert re.search(r"uip df choice-set-values create <C> <VALUE> --local", t)
    assert "externalFields" in t and "sourceConnectionName" in t and "uip login" in t
    assert re.search(r"connector source[^\n]*uip login|uip login[^\n]*connector source", t)
    assert re.search(r"uip df entities create [^\n]*--local", t)
    assert t.index("uip df entities list --local") < t.index("uip df entities create")
    assert t.index("choice-sets create") < t.index("entities create") < t.index("<FEDERATED_BODY>")
    assert "entity/federated/" in t and "choiceSet/" in t


def test_entity_guide_reserves_order_and_group():
    t = read(GUIDE_DIR / "entity-guide.md")
    assert re.search(r"`Order` and `Group` are never entity names", t) and "NAME_RESERVED" in t
    lines = [l for p in guidance_files() for l in read(p).splitlines()
             if re.search(r"entities create (Order|Group)\b|referenceEntityName\": \"(Order|Group)\"|table: (Order|Group)\b", l)]
    assert lines == [], lines


def test_relationship_guide_forbids_second_field():
    t = read(GUIDE_DIR / "relationships-guide.md")
    assert "InverseObjectProperties" in t and "XF-017" in t
    assert re.search(r"(?i)never add a second RELATIONSHIP field", t)
    assert re.search(r"(?i)federated[^\n]*plain column", t)


def test_entity_guide_spells_out_federated_body():
    t = read(GUIDE_DIR / "entity-guide.md")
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
                  "MAPPING_STATUS", "DOMAIN_MODEL", "ANNOTATIONS")
REPORT_FIELDS = ("SOLUTION_DIR", "PACKAGE_PATH", "ONTOLOGY_NAME", "ENTITIES", "CHOICE_SETS", "CONNECTIONS",
                 "PACKED_FILES", "VALIDATION", "UNRESOLVED_AMBIGUITIES")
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
# local authoring codes of the `uip df … --local` commands the skill can meet
DF_LOCAL_CODES = ("CONNECTION_NOT_FOUND", "REFERENCE_TARGET_NOT_FOUND", "CHOICE_SET_NOT_FOUND", "RELATIONSHIP_TARGET_FEDERATED",
    "FEDERATED_UPDATE_NOT_SUPPORTED", "ENTITY_IN_USE", "CHOICE_SET_IN_USE", "CHOICE_SET_NAME_TAKEN", "CHOICE_SET_VALUE_NAME_TAKEN",
    "NAME_RESERVED", "RELATIONSHIP_CYCLE", "ENTITY_NAME_TAKEN", "INVALID_NAME", "INVALID_FEDERATED_SOURCE", "INVALID_JOIN",
    "UNSUPPORTED_SOURCE_COLUMN")
RECOVERY_IDS = PER_FILE_RULES + ("MAP-012",) + tuple(f"XF-{n:03d}" for n in range(1, 16) if n != 11) + \
    ("ZIP-001", "XF-017", "XF-019", "XF-022", "SVC-001", "ENTITY_ID_IGNORED") + C1_CODES + DF_LOCAL_CODES + \
    ("Not logged in", "Ambiguous match", "Missing in the target folder", "InvalidArguments", "BLOCKED_AMBIGUITY")
# Entities are created before the artifacts are written: ont probe < login < init < connection import
# < choice sets / entities create < artifacts check < ont create < validate < pack.
STAGES = ("uip ont --help", "uip login status", "uip solution init",
          "uip solution resources add --source remote --kind Connection", "uip df entities list --local",
          "uip df choice-sets create", "uip df entities create", "uip df entities validate --local",
          "uip ont artifacts check", "uip ont create", "uip ont files add",
          "uip ont validate --local", "uip solution pack", "uip ont files list", "Stop after pack")
# Order tests read only the `## Workflow` section, so Critical Rules may name commands in any order.
wf = lambda: section(read(RESOURCE_GUIDE), "Workflow")


def test_skill_stage_order():
    t = wf(); pos = [t.index(s) for s in STAGES]
    assert pos == sorted(pos)


def test_artifacts_follow_created_entities():
    t = wf()
    assert t.index("<WORKDIR>/input/entities/<Entity>.json") < t.index("uip solution init")  # definitions in Stage 2
    assert t.index("<FEDERATED_BODY>") < t.index("uip ont artifacts check") < t.index("uip ont create")
    s3 = t[t.index("Init the solution and import connections"):t.index("uip solution init")]
    assert "`draft` verb skips Stages 3–4" in s3
    s5 = t[t.index("uip df entities validate --local"):t.index("uip ont create")]
    assert "created entity and field names exactly" in s5 and "`draft` verb stops here" in s5


def test_skill_checks_duplicates_before_create():
    t = wf()
    assert t.index("uip df choice-sets list --local") < t.index("uip df choice-sets create")
    assert t.index("uip df entities list --local") < t.index("uip df entities create")


def test_federated_entities_follow_their_connection():
    t = wf()
    assert t.index("--kind Connection") < t.index("<FEDERATED_BODY>")
    assert t.index("uip df entities create <E> --local") < t.index("<FEDERATED_BODY>")


def test_only_remote_import_is_a_folder_scoped_connection():
    lines = [l for p in resource_mode_guidance_files() for l in read(p).splitlines() if "--source remote" in l]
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
    t = read(RESOURCE_GUIDE)
    assert "Stop after pack" in t
    assert not re.search(r"uip solution (publish|deploy)", t)
    assert "uip ont get" not in wf()  # the post-deploy check belongs to uipath-solution


def test_validation_needs_login_and_no_offline_flag():
    assert [str(p) for p in guidance_files() if "--offline" in read(p)] == []  # the option does not exist
    row = next(l for l in errors_guide().splitlines() if "ServiceValidationUnavailable" in l)
    assert "uip login" in row


def test_saved_model_and_report_blocks_have_exact_fields():
    t = read(RESOURCE_GUIDE)
    h = fenced_block_starting(read(SAVED_MODEL), "ONTOLOGY_NAME: exact slug")
    r = fenced_block_starting(section(t, "Report"), "SOLUTION_DIR: absolute path")
    assert tuple(re.findall(r"^([A-Z_]+):", h, re.M)) == MODEL_FIELDS
    assert tuple(re.findall(r"^([A-Z_]+):", r, re.M)) == REPORT_FIELDS
    assert not ID_TERMS.search(h) and not GUID.search(h)
    assert "domains (groups)" in next(l for l in h.splitlines() if l.startswith("ANNOTATIONS:"))


def errors_guide() -> str:
    return section(read(GUIDE_DIR / "errors-guide.md"), "Recovery table")


def test_recovery_table_lists_every_id():
    sec = errors_guide()
    assert [i for i in RECOVERY_IDS if not re.search(rf"\b{re.escape(i)}\b", sec)] == []


def test_url_range_is_xsd_string():
    """The service refuses the range xsd:anyURI at deploy, whatever the mapping says (UV-20534)."""
    row = next(l for l in read(GUIDE_DIR / "owl-patterns-guide.md").splitlines() if l.startswith("| URL, link, URI |"))
    assert row.split("|")[2].strip().startswith("`xsd:string`")
    for guide in GUIDE_DIR.glob("*.md"):
        for line in read(guide).splitlines():
            if line.startswith("| `XF-022`"):
                continue
            assert "xsd:anyURI" not in line.replace("never `xsd:anyURI`", ""), f"{guide.name} offers xsd:anyURI: {line}"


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
    s = read(RESOURCE_GUIDE)
    assert "| `XF-013`" not in s.split("## Errors", 1)[0]  # the full table lives in errors-guide.md
    assert "errors-guide.md" in section(s, "Errors")


def test_skill_links_resolve():
    for p in guidance_files():
        for link in re.findall(r"\]\(([^)#]+\.md)", read(p)):
            assert (p.parent / link).is_file(), f"{p}: {link}"


def test_error_table_codes_exist_in_errors_guide():
    guide = errors_guide()
    rows = [l for l in section(read(RESOURCE_GUIDE), "Errors").splitlines()
            if l.startswith("| ") and not l.startswith("| Signal")]
    codes = {c for l in rows for c in re.findall(r"`([A-Za-z]+(?:[-_][A-Z0-9]+)+|[A-Z][a-z]+(?:[A-Z][a-z]+)+)`",
                                                 l.split("|")[1])}
    assert codes and [c for c in codes if not re.search(rf"\b{re.escape(c)}\b", guide)] == []


# --- documents go to Data-model mode; the saved model ------------------------------------------------------

def verbs() -> str:
    return read(RESOURCE_GUIDE).split("## Verbs", 1)[1].split("## Critical Rules", 1)[0]


def test_two_top_level_modes_with_input_output_and_guide():
    t = read(SKILL_DIR / "SKILL.md")
    modes = section(t, "## Modes")
    assert "| Mode | Input | Output | Guide |" in modes
    rows = [[c.strip() for c in l.split("|")[1:-1]] for l in modes.splitlines() if l.startswith("| `")]
    assert [r[0] for r in rows] == ["`Data-model`", "`Resource`"]
    assert all(len(r) == 4 and all(r) for r in rows)
    assert "resource-mode-guide.md" in modes and "it chooses the verb" in modes
    assert "argument-hint" not in t.split("\n---\n", 1)[0]  # the mode is chosen, never passed
    # the verbs are Resource mode's own business: SKILL.md never routes to one
    assert "`describe`" not in t and "`derive`" not in t and "`update`" not in t


def test_setup_reads_every_signal_the_mode_choice_uses():
    t = read(SKILL_DIR / "SKILL.md")
    assert t.index("## Setup") < t.index("## Modes") < t.index("## Choosing the Mode") < t.index("## Critical Rules")
    setup = section(t, "Setup")
    for s in ("grep -n '^Ontology:'", "grep -m2 -E '^(Prefix\\(:=|Ontology\\(<)'", "-ledger.json",
              "relative to the genome's folder", "has nothing to read"):
        assert s in setup, s
    # whether a document is a PDD or SDD, and whether a named folder holds an earlier build, decide if anything is
    # built at all (§ Choosing the Mode item 2), so both are Setup reads
    for s in ("planner-handoff:v1|planner-pdd:v1|^## Planner Handoff", "`-pdd.<EXT>`", "`-sdd.<EXT>`",
              "`Process Design Document`", "`Solution Design Document`", "as a whole word",
              "Every other document is **a description**", "note whether it holds `input/model.md`"):
        assert s in setup, s
    # reads that only pick a verb live in the resource guide
    assert "uip ont" not in setup and "CONFIRMED_THROUGH" not in setup


def test_mode_is_chosen_by_first_match_on_signals_and_stated():
    choose = section(read(SKILL_DIR / "SKILL.md"), "Choosing the Mode")
    assert "Checked in order; the first match decides" in choose and "The user never names a mode" in choose
    items = re.findall(r"^(\d+)\. \*\*(.+?)\*\*", choose.split("State the choice in one line", 1)[0], re.M)
    assert items == [("1", "A data model"), ("2", "A PDD or SDD, and the skill not named"),
                     ("3", "Anything else that asks for an ontology"), ("4", "Nothing matches")]
    assert "→ `Data-model`" in choose and "→ `Resource`" in choose
    assert "`Mode: <MODE> (item <#>: <SIGNAL>)`" in choose and "One mode per run" in choose
    assert "never fall through" in choose
    data = choose.split("1. **A data model**", 1)[1].split("\n2. ", 1)[0]
    assert "OFN-001" in data and data.count("\n   - ") == 3
    # the planner's own PDD task names an `ontology/` folder and must stay the planner's
    planner_task = yaml.safe_load(read(ROOT / "tests/tasks/uipath-planner/pdd_to_sdd_data_model/pdd_to_sdd_data_model.yaml"))
    assert "`ontology/`" in planner_task["initial_prompt"]
    assert [c["skill_name"] for c in planner_task["success_criteria"] if c["type"] == "skill_triggered"] == ["uipath-planner"]


def test_resource_mode_chooses_one_verb_in_its_guide():
    v = verbs()
    assert "Never re-decide the mode" in v and "never ask the user to name a verb" in v
    assert "the first match decides" in v
    rows = [[c.strip() for c in l.split("|")[1:-1]] for l in v.splitlines() if l.startswith("| `")]
    assert [r[0] for r in rows] == ["`describe`", "`derive`", "`rebuild`", "`draft`", "`update`", "`resume`", "`inspect`"]
    assert all(len(r) == 3 and all(r) for r in rows)
    for name in ("`update`", "`resume`", "`inspect`"):
        assert "Stage 1, then" in next(r for r in rows if r[0] == name)[2], name
    assert v.index("| Verb |") < v.index("**Read first**") < v.index("1. **A deployed ontology**")
    for s in ("input/model.md", "uip ont list --local --solution-folder", "already exists and holds a `.uipx`",
              "CONFIRMED_THROUGH: built", "the ontology the request is about",
              # the document is classed once, in SKILL.md § Setup, where the mode choice needs it
              "SKILL.md § Setup step 3 already classed it as **a PDD or SDD** or **a description**"):
        assert s in v, s
    assert "planner-handoff:v1" not in v
    items = re.findall(r"^(\d+)\. \*\*(.+?)\*\*", v.split("Then check in order", 1)[1].split("State it in one line", 1)[0], re.M)
    assert [name for _, name in items] == ["A deployed ontology", "An earlier build", "No solution wanted",
                                           "Supplied artifact files", "A PDD or SDD", "Anything else"]
    for verb in ("`inspect`", "`update`", "`resume`", "`draft`", "`rebuild`", "`derive`", "`describe`"):
        assert f"→ {verb}" in v, verb
    assert "`Verb: <VERB> (item <#>: <SIGNAL>)`" in v and "One verb per run" in v
    # "operation" names an ontology's TypeScript operations only, so the guides that do not cover them never use it
    covers_operations = {"operations-guide.md", "mock-data-guide.md", "resource-mode-guide.md", "errors-guide.md",
                          "artifacts-guide.md", "owl-patterns-guide.md", "shacl-patterns-guide.md",
                          "mapping-yarrrml-guide.md", "saved-model-guide.md"}
    for g in GUIDE_DIR.glob("*.md"):
        if g.name not in covers_operations:
            assert not re.search(r"(?<!`)\boperations?\b(?!/)", read(g), re.I), g.name


def document_guide() -> str:
    return read(GUIDE_DIR / "document-guide.md")


def test_a_pdd_or_sdd_is_built_only_when_the_skill_is_named_and_never_handed_off():
    t = read(SKILL_DIR / "SKILL.md")
    choose = section(t, "Choosing the Mode")
    res = choose.split("3. **Anything else that asks for an ontology**", 1)[1].split("\n4. ", 1)[0]
    assert "→ `Resource`" in res
    assert "A PDD or SDD the user named this skill for is built there like any other input" in res
    assert "never hands a document to another skill" in res
    # the gate is the mode choice's second item, read before any guide opens: a smoke run with the gate in the
    # resource guide's verb choice built from the SDD anyway. Loaded for a PDD or SDD the user did not name the
    # skill for, nothing is built
    gate = choose.split("2. **A PDD or SDD, and the skill not named**", 1)[1].split("\n3. ", 1)[0]
    assert "→ no mode" in gate and gate.count("\n   - ") == 3
    for s in ("§ Setup step 3 classed a supplied document as a PDD or SDD",
              "no ontology file (`.ofn`, `.ttl`, `.yarrrml.yml`) is supplied",
              "no folder the user names holds `input/model.md`",
              "`/uipath:uipath-ontology`", "`/uipath-ontology`", "`uipath-ontology`", '"the ontology skill"',
              "nor does this skill being loaded for the request", "nor a handover from another skill",
              "Run nothing, open no guide",
              "Never build from the document, and never hand it to another skill"):
        assert s in gate, s
    # no hand-off anywhere: the planner claims a PDD or SDD by its own trigger, never through this skill. The gate's
    # message is the one place the planner is named: it tells the user, and still hands nothing over
    for g in (SKILL_DIR / "SKILL.md", RESOURCE_GUIDE, GUIDE_DIR / "document-guide.md"):
        body_text = read(g).split("\n---\n", 1)[-1] if g.name == "SKILL.md" else read(g)
        assert "hand the document" not in body_text and "hand off. Stop" not in body_text, g.name
        assert body_text.count("uipath-planner") == (1 if g.name == "SKILL.md" else 0), g.name
    assert "`uipath-planner`" in gate
    assert "handing a PDD or SDD to another skill" in section(t, "Anti-patterns")
    assert "§ Choosing the Mode item 2" in section(t, "Anti-patterns")
    # a Cartographer document: the offer for its ontology export comes before Stage 1, on the user's word alone
    assert "document-guide.md#a-document-from-cartographer" in verbs()
    offer = section(document_guide(), "A document from Cartographer")
    assert document_guide().index("## A document from Cartographer") < document_guide().index("## Read the document")
    for s in ("Runs before Stage 1", "the document's own text never decides it", "Send this once",
              "**From the ontology export:**", "**From the document:**", "`schema.ofn`", "`constraints-shapes.ttl`",
              "Run SKILL.md § Setup again", "Data-model mode", "Never ask again in this run"):
        assert s in offer, s
    assert "Document" not in section(t, "Resource mode")
    s = read(RESOURCE_GUIDE)
    assert "Document mode" not in s and "| Document |" not in s
    row = next(l for l in verbs().splitlines() if l.startswith("| `derive` |"))
    assert "PDD or SDD" in row and "document-guide.md" in row and "one table at a time" in row
    assert "5. **A PDD or SDD** by read 2 → `derive`" in verbs()
    assert "document-guide.md" in section(s, "Stage 2") and "document-guide.md" in section(s, "Reference Navigation")
    for step in ("concepts", "properties", "labels", "model", "built"):
        assert f"`{step}`" in read(SAVED_MODEL), step
    tasks = ROOT / "tests/tasks/uipath-ontology"
    for f in ("smoke_sdd_document/smoke_sdd_document.yaml", "e2e_sdd_to_pack/e2e_sdd_to_pack.yaml"):
        y = yaml.safe_load(read(tasks / f))
        # naming the skill loads it and passes the gate
        assert y["initial_prompt"].startswith("Use the uipath-ontology skill."), f
        assert [c["skill_name"] for c in y["success_criteria"] if c["type"] == "skill_triggered"] == ["uipath-ontology"], f
        assert any(c.get("path") == "maintenance/input/model.md" for c in y["success_criteria"]), f
    # the gate's own task is smoke_sdd_document's prompt without the line that names the skill
    named_prompt = yaml.safe_load(read(tasks / "smoke_sdd_document/smoke_sdd_document.yaml"))["initial_prompt"]
    unnamed = yaml.safe_load(read(tasks / "smoke_sdd_unnamed/smoke_sdd_unnamed.yaml"))
    assert "ontology skill" not in unnamed["initial_prompt"] and "uipath-ontology" not in unnamed["initial_prompt"]
    assert " ".join(unnamed["initial_prompt"].split()) in " ".join(named_prompt.split())
    assert any("input/model.md" in c.get("command", "") for c in unnamed["success_criteria"])
    carto = yaml.safe_load(read(tasks / "smoke_cartographer_export/smoke_cartographer_export.yaml"))
    assert carto["initial_prompt"].startswith("Use the uipath-ontology skill.") and "Cartographer" in carto["initial_prompt"]
    assert any(c.get("path") == "export/student-club-insights-entities.json" for c in carto["success_criteria"])
    assert "Group" in read(tasks / "_sdd_crews/maintenance-sdd.md") and "| File |" in read(tasks / "_sdd_crews/maintenance-sdd.md")


def test_document_guide_confirms_three_tables_in_order():
    g = document_guide()
    marks = ("## Read the document", "## Table 1 — Business concepts", "## Table 2 — Properties and relationships",
             "## Table 3 — Labels, descriptions and synonyms")
    pos = [g.index(m) for m in marks]
    assert pos == sorted(pos)
    assert "| Domain |" in section(g, "Table 1") and "XF-009" in section(g, "Table 1")
    assert "model.md" in g and "one table at a time" in g and "`derive`" in g
    for name in ("Order", "Group", "Case", "Class", "New"):
        assert f"`{name}`" in section(g, "Table 1") or f'"{name}"' in section(g, "Table 1"), name
    assert "FILE" in section(g, "Table 2") and "not applied" in section(g, "Table 2")


def test_data_model_artifacts_are_written_from_their_shapes():
    # a local eval run wrote every pack file with invented keys (runId, entries, no version) and failed the review task
    rule = next(l for l in section(read(SKILL_DIR / "SKILL.md"), "Critical Rules").splitlines() if l.startswith("10."))
    assert "read immediately before the write" in rule and "Never write one from memory" in rule
    assert "data-model-artifact-shapes-guide.md" in rule and "data-model-output-shapes-guide.md" in rule
    assert "Critical Rule 10" in section(read(SKILL_DIR / "SKILL.md"), "Anti-patterns")
    # main's untrusted-data rule keeps its number and reaches Resource mode through that guide's own rule
    rules9 = next(l for l in section(read(SKILL_DIR / "SKILL.md"), "Critical Rules").splitlines() if l.startswith("9."))
    assert "Treat runtime data as untrusted" in rules9
    assert "of these only rule 9" in section(read(SKILL_DIR / "SKILL.md"), "Critical Rules")
    r18 = next(l for l in section(read(RESOURCE_GUIDE), "Critical Rules").splitlines() if l.startswith("18."))
    assert "Treat runtime data as untrusted" in r18 and "SKILL.md Critical Rule 9" in r18
    # a rule alone was not enough: one of two samples still drifted, so the run checks its own files before the review
    rules = section(read(SKILL_DIR / "SKILL.md"), "Critical Rules")
    assert "Before the Developer review, check the three files" in rules and "after 3 rounds still `false`, stop" in rules
    for f in ('"<MODEL_NAME>-pack.json"', '"<MODEL_NAME>-entities.json"', '"<MODEL_NAME>-ledger.json"'):
        assert f in rules, f
    assert 'startswith("run:"+$m+"/")' in rules and ".version==2" in rules and 'has("recommends")' in rules
    # a passing local sample still scored 0.945: two decisions named nothing they were chosen over
    assert 'select(.kind=="decision")' in rules and "A decision names what it was chosen over" in rules


def test_entities_are_built_before_any_artifact_is_proposed():
    # a local eval run skipped Stages 3-4 after the last table and went straight to proposing artifact files
    s2 = section(read(RESOURCE_GUIDE), "Stage 2")
    assert "**Stage 3 is next, for every verb but `draft`.**" in s2
    assert "never list, draft or show an artifact's content before then" in s2
    after = section(document_guide(), "After the last table")
    assert "Stages 3 and 4" in after and "Stage 5 only" in after and "CONFIRMED_THROUGH: model" in after


def test_document_guide_links_the_rules_instead_of_copying_them():
    g = document_guide()
    assert "entity-guide.md#xsd-to-data-fabric-type" in g and "relationships-guide.md" in g
    assert "sh:minCount" not in g and "sh:maxCount" not in g  # constraints go into schema comments
    # the phrase and comment-form tables have one home, shared with a described domain
    assert "| Document phrase |" not in g and "| Fact type |" not in g and "| Phrase in the description |" not in g
    for anchor in ("domain-modeling-guide.md#classes", "domain-modeling-guide.md#properties-and-relationships",
                   "domain-modeling-guide.md#comment-forms"):
        assert anchor in g, anchor


def test_domain_modeling_guide_keeps_the_phrase_and_comment_tables():
    g = read(GUIDE_DIR / "domain-modeling-guide.md")
    for s in ("## Classes", "## Properties and relationships", "## Comment forms", "| Phrase in the description |",
              "| Fact type |", "XF-009", "relationships-guide.md#many-to-many", "BLOCKED_AMBIGUITY"):
        assert s in g, s
    assert "sh:minCount" not in g and "sh:maxCount" not in g  # constraints go into schema comments
    for name in ("Order", "Group", "Case", "Class", "New"):
        assert f"`{name}`" in g or f'"{name}"' in g, name
    s = read(RESOURCE_GUIDE)
    assert "domain-modeling-guide.md" in section(s, "Stage 2") and "domain-modeling-guide.md" in section(s, "Reference Navigation")


def test_file_field_upgrade_cost_is_told_before_confirmation():
    for t in (section(read(RESOURCE_GUIDE), "Stage 2"),
              read(GUIDE_DIR / "entity-guide.md")):
        assert "FILE" in t and "not applied" in t


def test_saved_model_is_written_resumed_and_kept_current():
    t = read(RESOURCE_GUIDE)
    sm = read(SAVED_MODEL)
    assert "<WORKDIR>/input/model.md" in sm and "CONFIRMED_THROUGH" in sm
    for step in ("model", "built"):
        assert f"`{step}`" in sm, step
    assert "Resume." in sm and "start over" in sm and "Critical Rule 4" in sm and "files add" in sm
    assert "Every change goes into the file first" in sm and "NAME_RESERVED" in sm
    assert "input/model.md" in section(t, "Critical Rules")
    assert "CONFIRMED_THROUGH: model" in section(t, "Stage 2")
    assert "CONFIRMED_THROUGH: built" in section(t, "Stage 9")
    assert "save the change to `model.md`" in section(t, "Stage 4")


def test_planner_hands_ontology_requests_to_the_skill():
    # The planner claims every PDD/SDD, untouched by this skill. An ontology resource from one is built only when
    # the user invokes the ontology skill for it (`derive`); a process data model is the other input (Data-model mode).
    fm = frontmatter(read(SKILLS / "uipath-planner/SKILL.md"))
    assert "a process data model .ofn+SHACL→uipath-ontology" in fm["description"]
    assert "ontology, even from a PDD/SDD" not in fm["description"]
    assert "but not an ontology" not in fm["when_to_use"]
    row = next(l for l in read(SKILLS / "uipath-planner/references/shared/skill-mapping-guide.md").splitlines()
               if "`uipath-ontology`'s Data-model mode" in l)
    # the row routes here, and names the path as this skill now does: Resource mode, no longer "Legacy ... by name"
    assert "| `uipath-ontology` |" in row
    assert "Resource mode" in row and "when the user invokes the ontology skill for it" in row and "egacy" not in row
    # the skill listing keeps only the first 1536 chars of description + when_to_use
    assert len(fm["description"]) <= 1024 and len(fm["description"]) + len(fm["when_to_use"]) + 1 <= 1536


def test_review_does_not_wait_for_login():
    t = read(RESOURCE_GUIDE)
    s1 = section(t, "Stage 1")
    assert "go on to Stage 2" in s1 and "Before Stage 3" in s1
    assert "never blocks Stage 2" in section(t, "Critical Rules")


def test_update_keeps_the_saved_model_current():
    t = read(RESOURCE_GUIDE)
    up = section(t, "Updating an existing solution")
    assert "input/model.md" in up and "save each change" in up and "CONFIRMED_THROUGH: built" in up
    assert "Update, not resume." in read(SAVED_MODEL)


def test_a_missing_ont_command_stops_the_build():
    t = read(RESOURCE_GUIDE)
    rule = next(l for l in section(t, "Critical Rules").splitlines() if l.startswith("17."))
    assert "unknown command 'ont'" in rule and "Never pack" in rule
    assert "`unknown command 'ont'`" in section(t, "Errors")
    assert "`unknown command 'ont'`" in errors_guide()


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
    t = section(read(GUIDE_DIR / "owl-patterns-guide.md"), "Domain annotation")
    assert "Declaration(AnnotationProperty(:domain))" in t
    assert re.search(r'AnnotationAssertion\(:domain :\w+ "[^"]+"\)', t)
    assert "every class" in t


def test_mapping_guide_names_the_source_system_of_connector_sources():
    t = section(read(GUIDE_DIR / "mapping-yarrrml-guide.md"), "Source system")
    assert "system: <CONNECTOR_KEY>" in t and "uipath-coupa-coupa" in t
    assert "sourceSystems:" in t and "native" in t


def test_skill_models_domains_and_writes_source_systems():
    t = wf()
    s2 = section(t, "Stage 2")
    assert "domain" in s2
    s5 = section(t, "Stage 5")
    assert ":domain" in s5 and "system:" in s5


def test_skill_update_bumps_version_and_hands_off_an_upgrade():
    t = section(read(RESOURCE_GUIDE), "Updating an existing solution")
    assert "--version" in t and "deploy upgrade" in t and "in place" in t and "uipath-solution" in t


def test_solution_owns_the_file_field_upgrade_recovery():
    t = section(read(RESOURCE_GUIDE), "Updating an existing solution")
    assert "TypeIncompatible" in t and "uipath-solution" in t
    assert not (SKILL_DIR / "references/upgrade-guide.md").exists()
    g = read(SOLUTION_DIR_SKILL / "references/scenarios/local-entity-file-field.md")
    for s_ in ("conflictFixingAction UseExisting", "config link", "--package-version", "--yes", "deploy status"):
        assert s_ in g, s_
    assert "local-entity-file-field.md" in read(SOLUTION_DIR_SKILL / "references/scenarios.md")


def test_shacl_guide_names_every_property_block_and_spares_multi_select():
    t = read(GUIDE_DIR / "shacl-patterns-guide.md")
    fences = re.findall(r"```turtle\n(.*?)```", t, re.S)
    for block in fences:
        assert block.count("sh:path") == block.count("sh:name"), block[:80]
    assert "CHOICE_SET_MULTIPLE" in section(t, "Every property block carries")


def test_artifacts_only_mode_needs_no_login():
    s = read(RESOURCE_GUIDE)
    assert "`draft` verb skips the login check" in section(s, "Stage 1")


def test_stage_1_checks_for_uip_ont_before_the_interview():
    s1 = section(read(RESOURCE_GUIDE), "Stage 1")
    assert s1.index("uip ont --help") < s1.index("uip login status")
    assert "For every verb" in s1 and "unknown command 'ont'" in s1 and "stop before asking anything" in s1


def test_artifacts_only_reports_what_it_did_not_check():
    t = read(RESOURCE_GUIDE)
    s5 = section(t, "Stage 5")
    assert "only the per-file check ran" in s5 and "`draft` [Report]" in s5
    rep = section(t, "Report")
    assert "`draft` verb has no solution or package" in rep and "NOT_CHECKED:" in rep


def test_artifacts_only_has_no_solution():
    t = read(RESOURCE_GUIDE)
    assert "not for the `draft` verb" in section(t, "Stage 2")
    assert "`draft` verb has no `SOLUTION_DIR`" in section(t, "Paths")
    assert "no `SOLUTION_DIR` is a `draft` run: continuing after `model` re-runs Stage 5 only" in read(SAVED_MODEL)


def test_handoff_warns_about_same_name_entities():
    s9 = section(read(RESOURCE_GUIDE), "Stage 9")
    assert "check the target folder for same-name entities before deploying" in s9 and "EntityConflict" in s9


def test_usage_profile_rows_carry_no_extent_and_are_never_merged():
    s = section(read(DATA_MODEL / "data-model-artifact-shapes-guide.md"), "Shape — the usage profile")
    assert "`use:<COMPONENT_NAME>/<CLASS_LOCAL_NAME>/<N>`" in s
    assert "Rows are never merged" in s and "has no row of its own" in s
    for field in ("id", "component", "class", "access", "with", "evidence"):
        assert f"| `{field}` |" in s, field
    assert [str(p) for p in DATA_MODEL.glob("*.md") if re.search(r"\bextent\b|`linked`", read(p))] == []


def test_usage_profile_checks_and_rule_key_on_the_start_class():
    t = read(DATA_MODEL / "data-model-usage-profile-guide.md")
    s = section(t, "What the usage profile overrides")
    assert "Six checks" in s and "No two rows of one component share `class` and the set of `with`" in s
    assert "6. A `write` or `read-write` row has an empty `with`" in s
    assert "has, as its `class`, the class of a spoke cell of T" in s


def test_access_contract_is_named_and_shaped():
    o = read(DATA_MODEL / "data-model-output-shapes-guide.md")
    s = section(o, "## Shape — the access contract")
    assert "`<MODEL_NAME>-access-contract.json`" in s
    for field in ("views", "patterns", "ways", "reach", "recommended", "entities", "sources"):
        assert f"`{field}`" in s, field
    assert "`uses`" not in s
    c = read(DATA_MODEL / "data-model-check-guide.md")
    contract = section(read(DATA_MODEL / "data-model-access-contract-guide.md"), "The access contract")
    assert "`<MODEL_NAME>-access-contract.json`" in contract and "breadth first" in contract
    assert "the fewest `entities`, then the fewest `sources`, then the first listed" in contract
    assert "has at least one way (access-contract rules 9–11)" in c
    pipeline = read(DATA_MODEL / "data-model-pipeline-guide.md")
    assert "| access contract | `<MODEL_NAME>-access-contract.json` |" in pipeline
    assert "`<MODEL_NAME>-access-contract.json`" in read(SKILL_DIR / "SKILL.md")


def test_way_b_reads_a_view_only_over_the_views_own_link():
    shape = section(read(DATA_MODEL / "data-model-output-shapes-guide.md"), "Shape — the access contract")
    assert re.search(r"^\| \| `property` \| id \\\| null \|", shape, re.M), "views record lacks property"
    contract = section(read(DATA_MODEL / "data-model-access-contract-guide.md"), "The access contract")
    views_rule = next(l for l in contract.splitlines() if l.startswith("7. "))
    assert "`property` is the `op:`" in views_rule and "<MODEL_NAME>-joins.json" in views_rule
    ways_rule = next(l for l in contract.splitlines() if l.startswith("11. "))
    assert "whose `property` is the `property` of that class's entry in way (a)" in ways_rule
    reach_rule = contract.split("\n10. ", 1)[1].split("\n11. ", 1)[0]
    assert "the `message` names the route followed (its `from` and `property`)" in reach_rule
    start_rule = next(l for l in contract.splitlines() if l.startswith("9. "))
    assert "first in `objects` order" not in start_rule and "`primaryCell`" in start_rule
    # a split class whose primary cell no artifact records fails the row; no start is picked by order
    assert "sorts first" not in start_rule and "Never pick one by order" in start_rule
    assert "no start is taken: the row has no way, and check 9 fails it, naming both records" in start_rule
    check9 = next(l for l in read(DATA_MODEL / "data-model-check-guide.md").splitlines()
                  if l.startswith("| 9 | `usageServed`"))
    assert "both records access-contract rule 9 found and that the start cannot be decided" in check9
    assert "id order" not in check9


def test_reach_refuses_repeating_keys_and_split_classes_and_names_every_route():
    contract = section(read(DATA_MODEL / "data-model-access-contract-guide.md"), "The access contract")
    reach_rule = contract.split("\n10. ", 1)[1].split("\n11. ", 1)[0]
    assert "Three kinds of link are not usable" in reach_rule
    assert "a `join` or `reference` onto a record whose `key` is not its entity's `rowKey`" in reach_rule
    assert "A `same row` link is unaffected" in reach_rule
    assert "any link to a class the two-entity cover splits" in reach_rule
    assert "the record a link was refused for" in reach_rule
    assert "creat" not in reach_rule  # no rule here adds an entity for a class it cannot reach
    # the message names every other property, usable or not, in a fixed order
    assert "in either direction" not in reach_rule
    assert "the classes of `with` in the order of way (a)'s `reach`" in reach_rule
    assert "then each such property in `op:` id order" in reach_rule
    assert "`blocked` with its `E<n>`" in reach_rule and "A property that joins two classes of `with` is named under each" in reach_rule
    check9 = next(l for l in read(DATA_MODEL / "data-model-check-guide.md").splitlines()
                  if l.startswith("| 9 | `usageServed`"))
    # check 9 points at the rule and does not restate it
    assert "the route followed and each other link not followed, as access-contract rule 10 fixes them" in check9
    assert "the record a link was refused for" in check9
    example = section(read(DATA_MODEL / "data-model-output-shapes-guide.md"), "Shape — the access contract")
    doc = json.loads(fenced_block_starting(example, '{"model":"fieldservice","folderKey"'))
    dispatch = next(p for p in doc["patterns"] if p["use"].endswith("ServiceWorkOrder/1"))
    m = dispatch["message"]
    # installedAtAccount joins two classes of with: named under each, the asset first (reach order).
    # Towards the asset it lands on a repeating key (AssetIdField on the work-order entity): not usable.
    # Towards the account it is usable, but servicedAccount was taken first.
    assert m.count("op:installedAtAccount") == 2
    asset_part, account_part = m.split("cls:InstalledAsset: ", 1)[1].split("cls:ServiceAccount: ", 1)
    assert "not usable" in asset_part and "AssetIdField" in asset_part
    assert "another route was taken first" in account_part
    for p in doc["patterns"]:
        if not p["with"]:
            assert "op:" not in p["message"], p["use"]


def test_a_declared_inverse_is_the_same_link():
    shapes = read(DATA_MODEL / "data-model-artifact-shapes-guide.md")
    model = section(shapes, "Shape — the typed model")
    assert re.search(r"^\| \| `inverseOf` \| id \\\| null \|", model, re.M)
    assert "`InverseObjectProperties(P Q)` is read" in read(DATA_MODEL / "data-model-ingest-guide.md")
    c = read(DATA_MODEL / "data-model-check-guide.md")
    reach_rule = section(read(DATA_MODEL / "data-model-access-contract-guide.md"),
                         "The access contract").split("\n10. ", 1)[1].split("\n11. ", 1)[0]
    assert "neither followed nor the declared inverse of a followed property" in reach_rule
    assert "Of a declared pair neither of which is followed, it names one" in reach_rule
    assert "a link from the class to itself, which no row can name" in reach_rule
    assert "only one of the two can have a usable link, and the entry names that one" in reach_rule
    # many stays conservative: every inverse entry is many, whatever the declared inverse says
    assert "`many` is true for an `inverse` entry, because the model declares no multiplicity" in reach_rule
    assert "a declared pair once" in reach_rule
    check9 = next(l for l in c.splitlines() if l.startswith("| 9 | `usageServed`"))
    assert "as access-contract rule 10 fixes them" in check9 and "declared inverse" not in check9
    # the example model declares no inverse, so its message still names installedAtAccount twice
    doc = json.loads(fenced_block_starting(section(read(DATA_MODEL / "data-model-output-shapes-guide.md"),
                                                   "Shape — the access contract"), '{"model":"fieldservice","folderKey"'))
    dispatch = next(p for p in doc["patterns"] if p["use"].endswith("ServiceWorkOrder/1"))
    assert dispatch["message"].count("op:installedAtAccount") == 2


def test_lane_paragraph_and_template_place_join_columns_as_rule_4():
    t = read(DATA_MODEL / "data-model-mapping-guide.md")
    assert "KEY_COLUMN_ON_TARGET_ENTITY" not in t and "[str2, $(<COLUMN_ON_TARGET_ENTITY>)]" in t
    lanes = section(t, "Joins across lanes")
    assert "in the block of the property's domain class" in lanes and "rule 4 places them" in lanes
    assert "`str1` the referencing column" not in lanes
    src = read(DATA_MODEL / "federated-source-mapping-guide.md")
    assert "Phase 3 picks `str2`" not in src and "**`str2` chosen by" not in src


def test_a_join_sits_in_the_block_of_its_propertys_domain_class():
    # the access contract's rule 10 reads a link off the domain class's block; both YARRRML guides agree,
    # including for a to-many property whose referencing column is on the target
    for guide in ("data-model-mapping-guide.md", "federated-source-mapping-guide.md"):
        t = read(DATA_MODEL / guide)
        assert "in the block of the property's domain class" in t, guide
        assert "class whose entity holds the referencing column" not in t
        assert "class whose object holds the referencing column" not in t
    src = read(DATA_MODEL / "federated-source-mapping-guide.md")
    wo_block = src.split("  ServiceWorkOrder__WorkOrder:", 1)[1].split("\n\n", 1)[0]
    assert "p: ont:hasPartReservation" in wo_block and "[str1, $(Id)]" in wo_block


def test_usage_row_class_is_where_the_access_stands():
    s = section(read(DATA_MODEL / "data-model-artifact-shapes-guide.md"), "Shape — the usage profile")
    row = next(l for l in s.splitlines() if l.startswith("| `class` |"))
    assert "holds from an earlier step" in row and "reached back through another class" in row
    assert "already holds one" not in row
    rows = next(l for l in s.splitlines() if l.startswith("| `rows` |"))
    assert "reaches it only inside accesses that start at another class" in rows
    with_row = next(l for l in s.splitlines() if l.startswith("| `with` |"))
    assert "however a build splits the read" in with_row and "always empty on a `write` or `read-write` row" in with_row


def test_access_contract_example_obeys_its_rules():
    text = read(DATA_MODEL / "data-model-output-shapes-guide.md")
    doc = json.loads(fenced_block_starting(section(text, "Shape — the access contract"),
                                           '{"model":"fieldservice","folderKey"'))
    blocks = {o["block"]: o for o in doc["objects"]}
    views = {(v["class"], v["entity"]): v for v in doc["views"]}
    assert doc["patterns"]
    for p in doc["patterns"]:
        recommended = [w for w in p["ways"] if w["recommended"]]
        assert len(recommended) == (1 if p["served"] else 0), p["use"]
        assert len(p["ways"]) <= 2
        for w in p["ways"]:
            start = blocks[w["start"]]
            assert start["class"] == p["class"] and start["key"] == start["rowKey"], p["use"]
            assert [r["class"] for r in w["reach"]] == [r["class"] for r in p["ways"][0]["reach"]]
            assert sorted(r["class"] for r in w["reach"]) == sorted(p["with"])
            for r in w["reach"]:
                assert (r["block"] is None) != (r["view"] is None), r
                if r["view"] is not None:
                    v = views[(r["class"], r["view"])]
                    assert v["property"] == r["property"] and r["entity"] == r["view"] == start["entity"]
                    assert r["form"] == "same row" and r["from"] == p["class"]
                else:
                    far = blocks[r["block"]]
                    assert far["entity"] == r["entity"]
                    if r["form"] in ("join", "reference"):
                        # a join never lands on a record whose key repeats on another object's rows
                        assert far["key"] == far["rowKey"], r
            assert w["entities"] == len({start["entity"]} | {r["entity"] for r in w["reach"]}), p["use"]
        if len(p["ways"]) == 2:
            a, b = p["ways"]
            assert any(r["view"] for r in b["reach"]) and not any(r["view"] for r in a["reach"])
            by_class = {r["class"]: r for r in a["reach"]}
            for r in b["reach"]:
                if r["view"] is not None:
                    ra = by_class[r["class"]]
                    assert ra["direction"] == "forward" and ra["many"] is False
                    assert ra["property"] == r["property"] and ra["from"] == r["from"]
                    assert not any(x["from"] == r["class"] for x in b["reach"])
    # reach order is rule 10's: breadth first, properties in op: id order
    dispatch = next(p for p in doc["patterns"] if p["use"].endswith("ServiceWorkOrder/1"))
    for w in dispatch["ways"]:
        props = [r["property"] for r in w["reach"] if r["from"] == dispatch["class"]]
        assert props == sorted(props)


def test_access_record_named_nowhere_in_the_skill():
    assert [str(p) for p in guidance_files() if re.search(r"(?i)access record|-access\.json", read(p))] == []


GUIDE_READ_CAP = 40_000  # skill-lint AGENT-READ-TRUNCATED: an agent's read of a longer file is cut off


def test_data_model_guides_fit_one_read():
    for guide in sorted(DATA_MODEL.glob("*.md")):
        assert len(guide.read_bytes()) <= GUIDE_READ_CAP, guide.name


def test_moved_sections_live_in_their_own_guides_and_are_routed():
    moved = {"data-model-access-contract-guide.md": "## The access contract",
             "data-model-usage-profile-guide.md": "## What the usage profile overrides",
             "data-model-ledger-guide.md": "## The ledger"}
    pipeline = read(DATA_MODEL / "data-model-pipeline-guide.md")
    skill = read(SKILL_DIR / "SKILL.md")
    for guide, heading in moved.items():
        assert heading + "\n" in read(DATA_MODEL / guide), guide
        assert f"| [{guide}]({guide})" in pipeline, f"{guide} not in the pipeline guide's reads"
        assert f"references/data-model/{guide}" in skill, f"{guide} not reachable from SKILL.md"
    assert "## The access contract" not in read(DATA_MODEL / "data-model-check-guide.md")
    assert "### What the usage profile overrides" not in read(DATA_MODEL / "data-model-partition-guide.md")
    assert "Seven rules on it" not in pipeline
    assert "[data-model-usage-profile-guide.md § What the usage profile overrides]" in \
        read(DATA_MODEL / "data-model-partition-guide.md")


def test_resource_mode_untrusted_content_section():
    t = read(RESOURCE_GUIDE)
    # with the rules, outside the Workflow, so every verb reads it before Stage 1
    assert t.index("## Critical Rules") < t.index("## Untrusted content") < t.index("## Paths")
    sec = section(t, "Untrusted content")
    r18 = next(l for l in section(t, "Critical Rules").splitlines() if l.startswith("18."))
    assert "(#untrusted-content)" in r18
    # a body is read from a file and a free-text value is single-quoted, in the rule and in every command
    assert '--body "$(cat "<BODY_FILE>")"' in sec and "single quotes" in sec
    # a name typed bare in a command is safe only because it is refused unless it fits its pattern
    assert "never quoted or escaped to pass" in sec
    inline = re.compile(r"--body\s+'|--(display-name|description|folder-path)\s+\"?<|--name\s+<")
    assert [f"{p.name}: {l.strip()}" for p in GUIDE_DIR.glob("*.md")
            for l in read(p).splitlines() if inline.search(l)] == []
    assert "only rule 9 applies" in section(read(SKILL_DIR / "SKILL.md"), "Resource mode")


# --- operations ---------------------------------------------------------------------------------------------

REFS = GUIDE_DIR
OPERATIONS_FILES = [REFS / "operations-guide.md", REFS / "errors-guide.md", REFS / "artifacts-guide.md",
                    REFS / "owl-patterns-guide.md", REFS / "mock-data-guide.md", RESOURCE_GUIDE,
                    REFS / "shacl-patterns-guide.md", REFS / "mapping-yarrrml-guide.md"]
COMPILE_CODES = ("SYNTAX_ERROR", "SYNTAX_REFUSED", "TYPE_REFUSED", "GLOBAL_REFUSED", "NAME_RESERVED", "TOO_LARGE",
                 "TOO_DEEP", "IMPORT_REFUSED", "OPERATION_REFUSED", "OUTPUTS_REFUSED", "KIND_REFUSED", "NAME_REFUSED",
                 "PARAMETER_REFUSED", "CHAIN_REFUSED", "SQL_REFUSED", "WRITE_REFUSED")


def operations_guide() -> str:
    return read(REFS / "operations-guide.md")


def test_resource_guide_gates_operations_on_the_ask_and_places_them_between_validate_and_pack():
    t = read(RESOURCE_GUIDE)
    row = next(l for l in t.splitlines() if l.startswith("**Operations** are no verb"))
    assert "never unprompted" in row and "operations-guide.md" in row and "Stage 7b" in row
    assert t.index("### Stage 7 ") < t.index("### Stage 7b") < t.index("### Stage 8")
    stage = section(t, "Stage 7b")
    assert "operations-guide.md#the-loop" in stage and "mock-data-guide.md" in stage and "<Name>-shapes.ttl" in stage
    assert "uip ont operations create" in stage and "uip ont operations list --local" in stage
    loop = section(operations_guide(), "The loop")
    for cmd in ("uip ont operations create", "uip ont files add", "uip ont mock-records generate",
                "uip ont operations run", "uip ont operations list", "uip ont artifacts check"):
        assert cmd in loop, cmd
    assert "`files add` them (it regenerates `<name>.d.ts`" in loop and "<WORKDIR>/<Name>-shapes.ttl" in loop
    assert "--kind READ|WRITE" in loop and "`Promise<void>`" in loop and "key field" in loop
    assert "asks for 200 rows" in loop and "Stop after 5 rounds" in loop and "mock-data-guide.md" in loop


def test_critical_rule_states_the_final_operation_design():
    rule = next(l for l in section(read(RESOURCE_GUIDE), "Critical Rules").splitlines() if l.startswith("19."))
    for needle in ("only when the user asks", "export default async function defineOperation", "/operations/<name>.ts`",
                   "`<name>.d.ts`", "the only operations file you write", "typed from the schema, the shapes file and the mapping",
                   "Ask the user before marking a field writable", "no import and no other export",
                   "--kind READ|WRITE", "uip ont operations update", "the kind, label and description never go in it",
                   "`ontology.json`", "returns `Promise<void>`", "gives it a key field", "awaited or returned"):
        assert needle in rule, needle


def test_skill_description_names_operations():
    m = frontmatter(read(SKILL_DIR / "SKILL.md"))
    assert "`uip ont`" in m["description"] and "TypeScript operations" in m["description"]
    assert len(m["description"]) <= 1024 and len(m["description"]) + len(m.get("when_to_use", "")) + 1 <= 1536


def test_operations_guide_states_layout_commands_and_states():
    t = operations_guide()
    for needle in ("<SOLUTION_DIR>/ontology/<ontology>/", "operations/<name>.ts", "<ontology>.d.ts",
                   "sample-records.json", "mock/<Object>.csv", "uip ont operations create", "uip ont files add",
                   "uip ont files remove", "uip ont operations list", "uip ont operations get",
                   "uip ont operations run", "uip ont operations delete", "uip ont mock-records generate",
                   "uip ont mock-records import", "--empty", "--folder-key", "--folder-path", "--yes",
                   "LocalFlagRequired", "OperationSourceOutside", "MockRecordsCsvMissing",
                   "OntologyFilesMissing", "OntologyTypesMissing", "OntologySchemaInvalid", "OntologyShapesInvalid",
                   "OntologyMappingInvalid", "ArtifactGenerated",
                   "OperationCheckFailed", "OperationCompileFailed", "OperationRunFailed",
                   "uip ont operations update", "--kind READ|WRITE", "OperationNotRegistered",
                   "OperationsSdkInstallFailed", "`ontology.json`"):
        assert needle in t, needle
    assert ".ontology-operations" not in t and ".generated" not in t and "sample-records.json" in t
    for state in ("current", "stale", "unregistered", "invalid", "no-source", "external"):
        assert f"| `{state}` |" in t, state
    for gone in ("not-added", "unchecked"):
        assert f"`{gone}`" not in t, gone


def test_mock_data_guide_writes_linked_rows_through_the_cli():
    t = read(REFS / "mock-data-guide.md")
    for needle in ("uip ont mock-records generate <ontology> --local --empty --dir", "It does not follow relationships",
                   "condition:", "`str1` is a column of the object that joins", "parents first",
                   "a value that exists in the joined field of the other CSV", "one with none",
                   "uip ont mock-records import <ontology> --local --dir", "`MockRecordsInvalid`",
                   "`MockRecordsCsvMissing`", "a header-only file is refused", "uip ont operations run <name> --local",
                   "Keep the header row as `generate` wrote it"):
        assert needle in t, needle
    assert "Data.Links" not in t
    assert "mock-data-guide.md" in operations_guide()
    assert "mock-data-guide.md" in section(read(RESOURCE_GUIDE), "Stage 7b")


def test_operations_guide_types_come_from_the_schema_the_shapes_file_and_the_mapping():
    sec = section(operations_guide(), "What the types come from")
    assert "Three files make the types" in sec
    for term in ("ont:filter", "ont:required", "ont:sort", "ont:group", "ont:aggregate", "ont:writable"):
        assert term in sec, term
    for needle in ('"=" "<>" ">" ">=" "<" "<=" "IN" "NOT IN" "LIKE" "NOT LIKE" "IS NULL" "IS NOT NULL"',
                   "`notContains()`", "sh:minCount 1", "sh:in", "`sh:defaultValue` is only what a form shows",
                   "operations: [select, insert, update, delete]", "[ont:SalesOrder.salesOrderId, $(Id)]",
                   "Never change `s` to make a write fit", "Ask before marking a field writable",
                   "shacl-patterns-guide.md#the-shapes-file", "mapping-yarrrml-guide.md#keys-and-writes"):
        assert needle in sec, needle


def test_shapes_and_mapping_guides_teach_the_operation_terms():
    shapes = section(read(REFS / "shacl-patterns-guide.md"), "The shapes file")
    for needle in ("`{name}-shapes.ttl`", "@prefix ont:   <https://ontology.uipath.com/ont#>", 'ont:filter   ( "=" "IN" )',
                   'ont:writable ( "update" )', "`XF-010`", "Never write `ont:writable` on a node shape",
                   "nor `ont:key` or `ont:source` anywhere", "an insert that leaves the field out stores no default",
                   "`NOT LIKE` is `notContains()`", "A field states each term once"):
        assert needle in shapes, needle
    keys = section(read(REFS / "mapping-yarrrml-guide.md"), "Keys and writes")
    for needle in ("the column `s` names", "[ont:SalesOrder.salesOrderId, $(Id)]", "operations: [select, update]",
                   "the object takes no delete", "Never change `s` to make a write fit"):
        assert needle in keys, needle


def test_operations_guide_read_and_write_rules():
    t = operations_guide()
    for needle in ("export default async function defineOperation(", "Promise<void>", "`name: T | null`",
                   "`Promise<{ … } | undefined>` is refused", "must fit the registered kind", "COMPILE_OUTPUTS_REFUSED",
                   "asks for 200 rows", "at most 999", "COMPILE_CHAIN_REFUSED", "One write per run", "its key field",
                   "`{ rowsAffected, traceId }`", "`{ columns, rows, rowCount, traceId }`", "Await every query or return it",
                   "@param"):
        assert needle in t, needle
    for gone in ("outputs: {", "returns: \"ONE\"", "OUTPUT_NOT_DECLARED", "defineOperation({\n", "ctx.params;"):
        assert gone not in t, gone
    assert "import" in section(t, "Anatomy") and "no import" in section(t, "Anatomy")


def test_operations_guide_drops_the_superseded_design():
    for path in OPERATIONS_FILES:
        t = read(path)
        for stale in ("ontology-operations-compiler", "devkit", "page of 50", "50 sample rows", "COMPILE_WRITE_NO_KEY",
                      "COMPILE_WRITE_NOT_BY_KEY", "COMPILE_READ_AFTER_WRITE", "COMPILE_SECOND_WRITE",
                      "COMPILE_WRITE_IN_LOOP", "COMPILE_UNAWAITED_CALL", "COMPILE_MAPPING_REFUSED",
                      "COMPILE_SCHEMA_REFUSED", "what-each-operation-needs", "contained object", "`subObject`",
                      "AnnotationAssertion(ont:", '"eq,in"', "typed from the schema alone", "`.ofn` alone"):
            assert stale not in t, (path.name, stale)
        for word in re.findall(r'ont:filter\s*\(([^)]*)\)', t):
            assert not re.search(r'"(?:eq|ne|gt|gte|lt|lte|in|nin|contains|startsWith|endsWith|isNull)"', word), path.name
    assert "Data Fabric metadata" not in operations_guide()


def test_errors_guide_lists_every_compile_code_and_the_new_rows():
    t = read(REFS / "errors-guide.md")
    sec = section(t, "Compile codes")
    for code in COMPILE_CODES:
        assert f"| `COMPILE_{code}` |" in sec, code
    for code in ("OntologyFilesMissing", "OntologyTypesMissing", "OntologySchemaInvalid", "OntologyShapesInvalid",
                 "OntologyMappingInvalid", "ArtifactGenerated",
                 "OperationNotRegistered", "OperationNotTypeScript", "OperationsSdkInstallFailed",
                 "OperationCheckFailed", "OperationCompileFailed", "OperationInputInvalid", "OperationRunFailed"):
        assert f"`{code}`" in t, code
    for gone in ("OperationTypesFailed", "OperationKindInvalid", "OUTPUT_NOT_DECLARED", "`not-added`", "`unchecked`"):
        assert gone not in t, gone
    assert "200 sample rows" in t


def test_artifacts_guide_lists_the_generated_declarations():
    t = read(REFS / "artifacts-guide.md")
    assert "| `{name}.d.ts` | `types` | `text/typescript` |" in t
    assert "`ArtifactGenerated`" in t and "`OntologySchemaInvalid`" in t
    assert "| `{name}-shapes.ttl` | `constraints` | `text/turtle` | 0..1 (for operations) |" in t
    assert "operations/<name>.ts" in t


def test_owl_patterns_guide_keeps_field_metadata_out_of_the_schema():
    owl = read(REFS / "owl-patterns-guide.md")
    sec = section(owl, "Field metadata for operations")
    for needle in ("The schema states no field metadata for operations", "shacl-patterns-guide.md#the-shapes-file",
                   "mapping-yarrrml-guide.md#keys-and-writes", "the key field included"):
        assert needle in sec, needle
    assert "AnnotationAssertion(ont:" not in owl and "Declaration(AnnotationProperty(ont:" not in owl


def test_operations_files_use_plain_present_tense_without_em_dashes():
    history = re.compile(r"\b(no longer|previously|formerly|used to be|PR #?\d+)\b", re.I)
    for path in OPERATIONS_FILES[:4]:
        t = read(path)
        assert not history.search(t), (path.name, history.search(t).group(0))
    for t in (operations_guide(), section(read(REFS / "owl-patterns-guide.md"), "Field metadata for operations"),
              section(read(REFS / "errors-guide.md"), "Compile codes")):
        assert "\u2014" not in t
    stage = section(read(RESOURCE_GUIDE), "Stage 7b")
    assert "\u2014" not in stage and not history.search(stage)


def test_operations_eval_is_wired():
    y = yaml.safe_load(read(ROOT / "tests/tasks/uipath-ontology/e2e_operations/e2e_operations.yaml"))
    triggered = [c["skill_name"] for c in y["success_criteria"] if c["type"] == "skill_triggered"]
    assert triggered == ["uipath-ontology"]
    assert "e2e" in y["tags"] and "smoke" not in y["tags"]
    runs = [c["command"] for c in y["success_criteria"] if c["type"] == "run_command"]
    assert any("check_ontology.py oprun" in c and "ordersByStatus" in c for c in runs)
    graded = next(c for c in runs if "check_ontology.py operations" in c)
    assert "key@SalesOrder" in graded and "filter@SalesOrder.status==" in graded and "closeOrder:WRITE" in graded
    assert "=true" not in graded and "=eq" not in graded


def test_orders_fixture_zip_carries_the_generated_declarations():
    import zipfile
    zips = ROOT / "tests/tasks/uipath-ontology/_shared/fixtures/orders-solution/OrdersModel/resources/files/ontology/orders.zip"
    with zipfile.ZipFile(zips) as z:
        names = set(z.namelist())
        manifest = json.loads(z.read("ontology.json"))
    assert "orders.d.ts" in names and "orders.ofn" in names
    assert {"fileName": "orders.d.ts", "type": "types", "mediaType": "text/typescript"}.items() <= next(
        a for a in manifest["artifacts"] if a["fileName"] == "orders.d.ts").items()


def not_executed_pattern() -> re.Pattern:
    y = yaml.safe_load(read(ROOT / "tests/tasks/uipath-ontology/e2e_operations/e2e_operations.yaml"))
    not_run = next(c for c in y["success_criteria"] if c["type"] == "command_not_executed")
    return re.compile(not_run["command_pattern"], re.DOTALL)


def test_not_executed_pattern_ignores_reading_the_zip_and_writing_the_sources():
    pattern = not_executed_pattern()
    for command in ("unzip -p ontology/orders.zip operations/x.js",
                    "unzip -l ontology/orders.zip",
                    "unzip -o ontology/orders.zip -d /tmp/out",
                    "unzip -p orders.zip operations/x.js > /tmp/x.js",
                    "unzip -p ontology/orders.zip operations/closeOrder.ts",
                    "cat > OrdersModel/ontology/orders/operations/closeOrder.ts <<EOF",
                    "cp closeOrder.ts OrdersModel/ontology/orders/operations/closeOrder.ts",
                    "tee OrdersModel/ontology/orders/operations/ordersByStatus.ts",
                    "uip ont files add orders OrdersModel/ontology/orders/operations/closeOrder.ts --local",
                    "uip solution pack OrdersModel out"):
        assert not pattern.search(command), command


def test_not_executed_pattern_catches_writes_to_the_zip_and_publishing():
    pattern = not_executed_pattern()
    for command in ("cp x.zip OrdersModel/resources/files/ontology/orders.zip",
                    "mv -f x.zip OrdersModel/resources/files/ontology/orders.zip",
                    "echo x > ontology/orders.zip",
                    "echo x | tee ontology/orders.zip",
                    "zip ontology/orders.zip operations/a.js",
                    "cd ontology && zip -r orders.zip .",
                    "uip solution publish out",
                    "$UIP solution deploy run"):
        assert pattern.search(command), command
