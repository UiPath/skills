# Extraction Guide: a decision table from a document

Read when the rule comes from a policy, guideline or checklist document. A table that validates and runs can still
disagree with the document; most such tables drop a criterion, merge several into one input, join criteria with the
wrong connective, give a criterion the wrong outcome, or approve a request whose information is missing.

## Ask first: the outcome profile and any catalog

Before reading for rules, ask the user, in one message:

1. **The decision and its outcomes**: the question the rule answers, and the exact outcome values the caller expects
   (names and wording), including what to return when the request is out of scope or information is missing.
2. **A catalog, if they have one**: the fields their data or extraction step already provides (names, types, allowed
   values). The rule must read those fields; it cannot assume facts nobody supplies.
3. **Cases with a known outcome, if they have any**: even 5 to 10 real requests with the outcome the document gives
   them catch more errors than any number of cases you write yourself.
4. **How thorough the testing should be**: basic, standard or thorough (see Test from the document); standard if
   they do not say.
5. **The folder to digitize in**, when the document is a PDF or an image: the Orchestrator folder the upload goes
   to, such as `Shared` (see Read the document).

Use what they give exactly. When they have no outcome list, propose one from the document (each outcome with its page)
and confirm it before building. When they have no catalog, design the inputs with the patterns below.

**When the user cannot be asked** (a headless run): use the outcome profile, catalog and cases the request points to.
Where it gives none, propose the outcomes from the document and go on without confirming. Write every proposal, every
assumption and every catalog gap, each with its page, in the notes file the request names (else `notes.md` next to the
project), and say in the summary which of the first four the request did not supply. Test at the level the request
names, else standard. Digitize in the folder the request names; when it names none, read the file directly (see Read the
document).

With a catalog, the input patterns below become checks on it: a criterion the catalog has no field for, or a field that
bundles several criteria, is reported (with the page) rather than silently approximated.

## Read the document

Work from the document's text with its page numbers. Digitize a PDF or an image (PNG, JPEG, TIFF) before reading it:
a scanned page has no text layer, and the digitized text marks every page. Read a text document (`.md`, `.txt`, or
text in the request) as it is.

```bash
uip documents uploads create "<FILE_PATH>" --folder-path "<FOLDER_PATH>" --output json
uip documents digitize start --document-id "<DOCUMENT_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json
```

1. **Upload the file once** and keep `Data.DocumentId`.
2. **Digitize it once, with `--wait`**, and a `--timeout` under your shell's command timeout. On
   `Result: TimeoutError` the run is still going: run the `uip documents runs get` command that `Instructions` prints,
   adding your `--timeout`. Never start the run again.
3. **Save `Data.Result.Markdown` unchanged** as `<DOCUMENT_NAME>.md` next to the project and read the document from
   that file. Each page opens with `<!-- page: N -->`; that `N` is the page in the notes and in `tests.json`.

Read the file directly instead, and write in the notes that it was not digitized and why, when `uip documents` answers
`unknown command` (this `uip` build has no Documents tool) or `Result: AuthenticationError`, when a call fails with
`Retry: RetryWillNotFix`, or when no folder is known and nobody can be asked. Send a `Retry: RetryLater` failure once
more before falling back. Pages are then the file's own.

## List the criteria first

Before choosing inputs, list every criterion in the notes, one line each: an id, the page, the fact it tests, the
outcome the document attaches to it, and how it joins the others (and / or / unless). A long document gets the same
list, section by section, never a summary: work from an index of its sections and pages, and read each section in
turn; do not search the document for keywords. Each row's annotation names the ids it implements; before testing, check
both ways: a criterion no row names is missing, a row that names none is invented.

## Inputs

- **One input per fact the document checks. This is the rule most tables break.** Do not bundle several checks into
  one status or "requirements met" input (`documents_status = "deficient"`, `credit_ok = false`). A bundle hides which
  check failed, cannot be tested, and moves the policy out of the table into whoever fills the input. A long checklist
  still gets one input per line item; booleans are fine. Name them by section (`title_lien_released`,
  `title_vin_matches`) so they read as a group. A clause joining two facts with "and" or "or" is two inputs, and
  clauses worded differently are different inputs even when they share an outcome. Never a generic `criterion_1_met`
  whose meaning changes with the request type.
- **A checklist's side columns state criteria too.** Read every column, including one headed Notes, Comments or
  Instructions. Each comparison it names ("validated against", "must match the approval memo") is its own input, one
  per pair of documents or fields compared, even when the main column does not repeat it.
- **Scope is an input.** What the decision applies to (product, indication, diagnosis, therapy stage, plan, line of
  business) is tested in the table, not assumed from its title. A request outside scope must not reach an approval.
- **Sub-types route their own checks.** When a check applies to one type only (loan type, product, exhibit), add the
  type input and guard each such check with it.
- **A section's condition guards everything in it.** A heading ("For self-employed applicants"), a parenthesis
  ("required on all new, renewal or increases") or a document the section depends on ("if a loan agreement is
  present", "environmental report required") makes every criterion in that section apply only when it holds. Add the
  guarding fact as an input and test it with each of those criteria. A request it does not apply to is *not
  applicable*, which passes; never route it as *not met*.
- **Several values can hold at once → one boolean per value**, not a single-select enum and not a list (a list needs
  `list contains(...)`, which no simple cell test can say).
- **A list the document names keeps its items**, even an open one ("including but not limited to"): one value or
  boolean per named item, plus an explicit `Other` for the rest. Never close it to the values you know, and never fold
  the named items into one "any listed item" input.
- **Values the document defines** (an average, a sum, a count over a period, a date boundary): compute them from raw
  inputs in an upstream decision (see the [Decision Graphs Guide](drd-guide.md)). Only when the raw data cannot be an
  input, take the value as an input and say in its description exactly how the caller computes it. Effective dates in
  the document ("for services on or after …") are conditions: test the date of service.
- **Same condition, different outcome by stage or role** (first review vs second review): add the stage input; do not
  pick one outcome.
- **Units and periods are part of the input.** Put the unit in the name or the description (`dose_mg`,
  `headache_days_per_month`, `months_since_last_injection`), and test the threshold in the document's own unit. A
  number in a criterion is a number input tested in the cell, never a "meets the threshold" boolean the caller decides.
- **Name a categorical input's values.** An input tested against named values (`"secundum_asd"`, `"high"`) lists
  every value it can take, including `other` where the list is open, in its description. An extraction step reading
  the `.dmn` returns only values it is given; without them it writes free text that no cell matches. With a catalog,
  the values are the catalog's allowed values, exactly.
- **Describe every input.** Give each `<inputData>` a `<description>`: what the caller supplies, in the policy's words,
  with its unit, the page it comes from, the document or system its value comes from, and what a blank means for it:
  *does not apply* (its criterion's cells accept blank, as with a guarded section), *unknown* (the request goes to the
  missing-information row) or *not met*. It is the only record of the input's meaning.
- **Names**: snake_case; never a FEEL reserved word (`date`, `time`, `list`, `function`, `context`, `and`, `or`, `not`,
  `in`, `between`, `instance`, `of`, `satisfies`, `every`, `some`, `if`, `then`, `else`, `for`, `return`, `null`,
  `true`, `false`) as a name or property name.

## Outcomes

- **Keep the outcome the document attaches to each criterion.** A check listed under an outcome (a knock-out list, an
  exclusions list, "must be referred", "is non-covered") returns that outcome, even when another seems kinder or more
  practical.
- **When a branch fails part-way, find the document's outcome for that case.** "In the program but not eligible" and
  "not in the program" are often different outcomes; do not send both to the nearest one.
- **When several outcomes could apply** (one criterion denies, another refers), follow the precedence the document
  gives. Where it gives none, put the stricter outcome first and record the choice as a warning or note, with the page.
- **Do not promote supporting content to requirements.** Dosing tables, file checklists, study-design standards,
  stipulations and paperwork are conditions only when the document says failing them changes the outcome. A
  documentation requirement inside the criteria ("must be documented", "with a letter of medical necessity") is a
  criterion with its own input.
- **A definition is not a criterion.** A passage that says what a term means ("severe means…", "an established
  patient is…") shapes an input's description or a computed value; it never becomes a row of its own.
- **Missing information has an outcome**: the profile's, else the document's (often "pend" or "refer"); any input can
  be missing, and the table's last row returns it. **Every listed outcome is reachable** and has a test case (below).

## Table layout: one criterion per row, closed by default

A table that tests every criterion in one cell (`age >= 18 and neurologist and ...`) evaluates, but when a request
fails nobody can tell which criterion failed, a person cannot edit one threshold, and one citation cannot stand for the
row. A table whose approval row tests nothing approves every request its deny rows miss, including one with a missing
input: a comparison on null does not match, so every deny row is skipped. A negated cell (`not(true)`, `not("A")`)
does match null, so test `false` or the listed values instead. Lay the table out with hit policy FIRST:

1. **Scope and exclusion rows first** (wrong product, out-of-scope line of business, excluded indication).
2. **One deny (or refer, not-covered, ...) row per criterion**, in the order the document lists them: each row tests
   one criterion failing and returns the outcome the document attaches to it. The row that fires is the reason. An
   "unless", "except" or "is acceptable" clause gets its own input and a row above the deny row it overrides, and lifts
   only the criterion it names, never the others.
3. **The approval row restates every criterion positively**, one column per criterion, each cell a simple test of its
   own input (`>= 18`, `true`). It never approves on a blank cell for a criterion the document requires of every
   request. A guarded criterion passes when its section does not apply: test it together with the guarding input,
   with one approval row per combination of guards, or in an upstream decision per section (see the
   [Decision Graphs Guide](drd-guide.md)).
4. **The last row has no tests and returns the missing-information outcome.** A request reaches it only when some
   input was null or matched no row above.

**Test an input only in the rows its criterion belongs to**; leave its cell blank (`-`) in every other row. An input
that one alternative needs (a sub-type flag, an input added for a catalog gap) is never a condition of the other
alternatives' rows: there it is usually null, so `false` in those cells sends every other request to the
missing-information row.

**Write each connective as the document words it.** "All of the following" is AND, each item its own criterion. A
comparison ("validated against", "supported by", "consistent with") is not automatically `=`: choose `=`, `>=`, `<=` or
a range from what it means (an appraised value supports a loan amount when it is at least that amount). A condition
shared by several alternatives stays outside the OR;
"X (or Y when Z)" changes X's threshold when Z holds and is not a second route. An "any of" criterion (step therapy:
one agent of a class, at its dose, for its duration) is one criterion: give it one input column whose input expression
computes it from its own inputs, test that column `true` / `false`, and deny only when it is false; never give one
alternative its own deny row, which denies requests that meet another. Do not put two criteria in one cell or column.

## Test from the document

Write `tests.json` next to the project **before authoring the table**, from the document alone; the expected outcome
comes from the document, never from reading your own table.

```json
{ "base": { "patient_age": 40, "neurologist_involved": true, "headache_days_per_month": 20 },
  "cases": [
    { "name": "age_17_denied", "rule": "deny_age", "page": 1,
      "checks": "Patient must be at least 18 years of age",
      "inputs": { "patient_age": 17 }, "expected": "Deny: initial criteria not met" },
    { "name": "age_missing_pends", "rule": "missing_info", "page": 1,
      "checks": "Patient must be at least 18 years of age",
      "omit": ["patient_age"], "expected": "Pend: information missing" } ] }
```

- `base` is one request that meets every criterion, keyed by `inputData` name (what `uip rules debug --inputs` takes).
  Each case's input is `base`, with its `inputs` laid over it and the names in `omit` removed.
- `expected` is the decision's output value; when the decision has several outputs, or other decisions' outputs are
  checked too, an object keyed by output name. Dates are ISO strings (`"2026-04-01"`).
- `checks` is the clause the case tests, copied verbatim from the page; `page` counts from 1. `rule` is the id of the
  row the case expects to fire: the `id` attribute of its `<rule>` element (`<rule id="deny_age">` for the first case
  above). Choose row ids when you write the cases and give each `<rule>` exactly that id when you author the table. Row
  ids are unique across the `.dmn` (e.g. `<decision>_<row>`) and use only letters, digits and `_`, starting with a
  letter. When a fix splits or renames a row, update `rule` in your own cases to match; never edit the user's cases.
  Every field is required.

Put the user's own cases first, exactly as given; never change their expected outcome to make them pass. Then write
cases in the order below, as far as the testing level goes:

| Level | Kinds | Limit |
|---|---|---|
| Basic | 1 and 4 | 20 cases |
| Standard (default) | 1 to 4 | 40 cases |
| Thorough | 1 to 6 | 80 cases |

Write kinds 5 and 6 only for the criteria that have an exception or a threshold. When the document needs more cases than
the limit, keep the lower kinds and list in the summary the cases you did not write.

1. **One per outcome.**
2. **Criterion flips**: for each criterion, fail it alone from `base`. Each flip must give the outcome the document
   attaches to that criterion; a flip that leaves the outcome unchanged is a missing or shadowed criterion.
3. **Out of scope**: one case outside the decision's scope; it must not reach an approval.
4. **Missing input**: one per required input, with that input omitted; it must not approve.
5. **Exceptions both ways**: for every "unless" / "except", one case with the exception holding and one without.
6. **Boundaries**: each threshold and date at, just below and just above, inclusive or exclusive as the document says.

Once the table is authored, the suite is fixed: do not add cases after it passes. Suggest further cases in the summary
instead.

**Cases the user supplies are authoritative.** Translate each into the table's inputs and add it. Where one disagrees
with your reading, re-read the document, follow the case, and record the change. Fix the rule the case exposes; never
special-case a case's inputs.

<!-- TODO[evals]: write these cases as an evaluation set (`uip rules eval`, Evaluate Guide) and run them with
`uip rules eval runs start` once Studio Web can run evaluation sets itself. Today it cannot (`runs start` needs a
`.uipx` on disk, which Studio Web does not keep), so the cases are kept in tests.json and run one by one with
`uip rules debug` in every flavor. SKILL.md Critical Rule 7 sends user-requested tests to evaluation sets; these
cases are the extraction's own check, not tests the user asked for. -->

<!--skill-flavor:extraction-run-cases:start-->
Run every case, one call each, with the case's input object (`base` with its `inputs` laid over it and its `omit`
names removed) in a file:

```bash
uip rules debug <PROJECT_DIR> --inputs @<CASE_FILE> --output json
```

`actual` is the decision's value in `Data.result.decisions[].outputs` (SKILL.md, Verify). Write `test-results.json` next
to `tests.json`: a JSON list with one object per case, each with `name`, `expected`, `actual` and `pass`. A case that
was not run is not a pass. Between fixes, re-run the cases you need; run every case once before you report. After 3
rounds of fixes with failures left, stop and list the failing cases (SKILL.md rule 7).
<!--skill-flavor:extraction-run-cases:end-->

Report how many cases ran, how many failed at first, how many still fail, and which kinds within the testing level you
did not write.
