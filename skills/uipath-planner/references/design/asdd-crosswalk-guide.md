# SDD / ASDD (Client Deliverable) Generation

The markdown SDD this skill writes is the **agent-first** artifact: implementation-oriented, the input to the genome. The official Word **SDD / ASDD** is the **client-facing** deliverable, in the customer's own section structure. Generate the client document only when the user asks for it (client doc, "official template", `.docx`). The markdown SDD already exists and stays as-is — do not restructure it.

## Procedure

1. **Ask for the template path. Warn the user first:**

   > To produce the official SDD/ASDD I need the path to your Word template — the exact version and section structure you want. Without it I will produce the SDD in this skill's default structure, not the official one.

   Stop and wait for the path. Do not assume or invent the official section layout.

2. **Read the template's section structure:**
   - `.docx` → run `node "<SKILL_DIR>/scripts/sdd-to-docx.mjs" --headings "<TEMPLATE>.docx"` and take the heading list it prints. `<SKILL_DIR>` is the folder holding planner's `SKILL.md`.
   - `.md` → read the headings directly.

   Match against the standard layout in the crosswalk below. The user's file wins on any naming or ordering difference — follow its sections.

3. **Match** each template section to its markdown-SDD source(s) per the crosswalk.

4. **Compute missing pieces.** For a template section with no direct SDD source, derive it from SDD data when present; when it needs information the SDD does not hold, write the literal marker `[SME REVIEW]` followed by what is needed, and add the item to a list the user must fill. Never fabricate.

   > Gap-marker rules, byte-for-byte carry-over of the source SDD's markers included: [gap-markers-guide.md](../shared/gap-markers-guide.md).

5. **Assemble** the matched + computed content into the template's section order, then convert:

   ```bash
   node "<SKILL_DIR>/scripts/sdd-to-docx.mjs" "<ASSEMBLED>.md" "<OUTPUT>.docx" --reference-doc "<TEMPLATE>.docx"
   ```

   Exit `2`: pandoc is not installed — keep the assembled `.md` and tell the user the conversion needs pandoc. Exit `3`: pandoc could not convert — keep the `.md` and report the error. Never hand-build a `.docx`. Mermaid blocks stay as code in the `.docx`; say so when the SDD has diagrams.

## Default crosswalk — standard UiPath SDD/ASDD template

RPA / Master-Project oriented. Left column = the template's sections; fill each from the markdown SDD (RPA template section numbers shown).

| Template section | Fill from the markdown SDD | Notes |
|---|---|---|
| Title page — *Project title* | Process / Master Project name (§1, Planner Handoff) | — |
| **1. PURPOSE** | §1 Solution Overview (objective, scope) | Keep the template's standard purpose/focus prose; inject the objective. |
| **2. AUTOMATED PROCESS DETAILS** — Master Project Name, Robot Type, Orchestrator used?, Scalable, UiPath version | §1 (name) + §11 Project Mode Decision (Attendance = robot type) + §11 Deployment Environment (Orchestrator, UiPath/Studio version) + §9 Scalability & Concurrency (Scalable) | Direct map. `[SME REVIEW]` carries through where §9 or §11 is unfilled. |
| **3.1 Architectural structure** (diagram) | §11 Master Project Architecture data-flow diagram; §3 Process Map for a single project | Place the Mermaid diagram (render separately if images are needed). |
| **3.2 Master Project Runtime Details** | Production environment→§11 Deployment Environment; Prerequisites to run→§11 Runtime Prerequisites; Input Data→§5 Data Definitions. Expected output→§1/§5; How to start→§11 Project Mode Decision (Initiation); Reporting→§9/§8. How is Orchestrator used→§11 Deployment Environment; Password/compliance→§11 Credentials & Assets + constraints; Stored credentials→§11 Credentials & Assets; List of queue names→§11 Queue Architecture; Schedule→§1 (Schedule row); Resolutions→§11 Robot & Runtime | Assemble one table from several SDD sections. |
| **3.3 Project name N** (per project) — dev environment, prerequisites, repository, configuration method, reused components, new reusable components | §11 Master Project Architecture / Project Structure per sub-project; prerequisites→§11 Runtime Prerequisites; configuration method→§11 Credentials & Assets / Project Structure; reused + new reusable components→§11 Packages / §11 Reusable Components (libraries) | One block per project in §11 Master Project Architecture / Project Structure. Repository→§11 Solution / Project Breakdown (GitHub Repository); dev-environment name→§11 Deployment Environment, usually `[SME REVIEW]` — carry the marker through verbatim. |
| **3.4 Project(s) workflows** — Workflow Name, Description (I/O params) | §3 Detailed Process Steps + §11 Project Structure (workflow list) | — |
| **3.5 Packages** — Package name, Description | §11 Packages | Direct map. |
| **3.6 Architectural structure** (2nd diagram) | §11 Queue Architecture diagram, or an alternate §11 Master Project Architecture view | May duplicate 3.1 in the template — emit the queue/running-order view here. |
| **4.1 Future improvements** | Out of Scope items + open `[SME REVIEW]` items | Compute candidates; else one `[SME REVIEW]` line for the user. |
| **4.2 Other remarks** | Assumptions / `[DEFAULT]` notes | One `[SME REVIEW]` line if none. |
| **5. GLOSSARY** | The template's standard term list | Reuse as-is; append process-specific terms only if the SDD defined any. |

## Section gaps

- **Template section with no SDD source** → compute from SDD data; if it needs engagement info the SDD lacks (dev-environment names, repository paths, commercials, timeline), write `[SME REVIEW]` plus what is needed. Every such section ends up carrying the literal `[SME REVIEW]` string — that is how the reviewer finds them.
- **SDD section with no template home** (e.g. §10 Testing and Acceptance, §4 Business Rules, §5 Value Mappings when the template omits them) → append under the nearest fit or an appendix; do not silently drop content.

## Non-RPA SDDs

The standard template is RPA / Master-Project oriented. For a Flow / Case / Agent / Coded App / API Workflow SDD, map that SDD's TOC onto the user's template sections the same way:

- name and runtime details into 1–2;
- architecture/diagram into 3.1/3.6;
- the buildable units into 3.3–3.5;
- fold product-specific sections into the nearest runtime or architecture section.
