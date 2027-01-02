# Offline Target Definition Workarounds — TEMPORARY

Scope: the offline migration ([ui-target-migration-guide.md](ui-target-migration-guide.md) rule 4), which builds every definition from the target spec, whether or not the application is reachable. The offline migration creates each screen's and each element's definition with the definition commands' `create-definition`, from the spec entry's values and with no live application. An offline definition carries no anchor: a caption the source recorded beside a control becomes a `<nav>` path in the strict selector ([selector-translation-guide.md](selector-translation-guide.md) rules 6 and 12).

**Precedence.** The UIA package guide's rule stands — definitions are CLI-owned, never hand-edited — and it reserves `create-definition` for an application that cannot be captured, with selectors given rather than composed. Definitions created from the target spec are the documented exception, not general licence. An application automated without an export is captured with the owning skill's target-capture procedure instead, and the live healing pass captures a target live where its derived selector fails ([live-migration-guide.md § Live healing pass](live-migration-guide.md)).

## Definitions created offline

Each screen and each element is a definition file of its own in the working folder, outside every project, written by `create-definition` (§ Order of commands, offline). An element's strict selector is the **partial** selector, relative to its scope selector; the full selector is scope + partial, computed at run time.

An element the source found by an image the export carries is the exception: no definition command takes the image itself. Its definition starts from a file holding `{"content": "<uix:TargetAnchorable SearchSteps=\"Image\" ImageBase64=\"<the PNG as base64>\" Version=\"<version>\" />", "metadata": {}}`, `<version>` the one the CLI writes on the run's other element definitions, which `target-anchorable update-definition` fills (`--name --description --scope-selector --activity-type`), keeping the image. Its screen's window bounds the search: `<wnd app='explorer.exe' cls='Progman' />`, the desktop, searches the whole screen.

An offline definition is created, never copied from one resolved live: a copy keeps the capture's anchors, the launch settings of the application captured and the capture's screenshot, which registration stores with the screen or element.

## Screens — `TargetApp` definitions offline

A screen's definition is a `uix:TargetApp`, created by `uip rpa uia target-app create-definition`, then registered and linked (§ Order of commands, offline).

- `--selector` sets the window selector; a literal selector also sets `BrowserType`.
- Launch settings, which the card opens the application with: `--url` on a browser screen; `--file-path`, `--arguments` and `--working-directory` on a desktop one, a variable in any of them passed as the package's selector variables reference states for a definition file. After `create-screen`, read the screen back with `object-repository get-screen-xaml` to check that it holds them: `validate` cannot read a selector that holds a variable, so a screen left without its URL passes and the browser opens on an empty page.
- A variable launch setting must be in scope in every workflow with a card linked to the screen; where it is not, `link-screen` fails with `Failed to save the workflow after updating the activity.` and the file stays as it was.
- The input method the application notes record for the application ([live-migration-guide.md § Exploring](live-migration-guide.md)) is `--input-mode`, which `link-screen` applies to the card.
- `link-screen` writes the screen's launch settings into the card it links. A card linked before the screen changed keeps its copy until it is linked again.

## Order of commands, offline

The run's target tool ([ui-target-migration-guide.md § UI targets](ui-target-migration-guide.md)) runs these steps. A success line is not proof: a batch past the shell's length limit reports success for the part that arrived. After each `create-*` and `link-*`, look in the file it wrote to (the Object Repository file, the workflow) for every entry and every reference id that was sent or printed, and stop when one is missing. JSON that holds a regular expression goes in a file, each backslash written twice: inside double quotes a shell takes one of the two away.

1. A screen → `target-app create-definition --definition-file-path --name --description --selector`, with the launch options and `--input-mode` § Screens names, and `--screenshot-file-path` with the image the spec entry names for the window.
2. An element → one `target-anchorable create-definition --definition-file-path --name --description --scope-selector --activity-type --search-steps "{'strictSelector':{'value':'<selector>'}}"`, and `--screenshot-file-path` with the image the spec entry names for the control. Where the user asked for the semantic step ([selector-translation-guide.md](selector-translation-guide.md) rule 12), the same `--search-steps` carries `'semantic':{'value':'<semantic description>'}` beside the strict one. A registered element changes on its exported definition (`object-repository get-element-definition`) through `update-definition`, then `replace-elements`, which keeps its informative screenshot.

   An image file the CLI cannot find or read as an image fails the command, and no definition is written: create that definition again without `--screenshot-file-path`.
3. `object-repository create-app` → `create-screen` with the screen definition → `create-elements` with every new element definition of that screen in one call (`--parent-reference-id` the screen's, `--elements-file-path` a file listing them, which no shell length limit cuts). The ids the registry keeps come from what they print; what each prints, a refused entry included: the UIA package's Object Repository guide.
4. `link-screen` links one card per call. `link-elements` takes entries for several workflows in one call (`workflowFilePath` per entry, a long batch through `--elements-file-path`); what it prints per entry: the UIA package's Object Repository guide. After a `replace-elements`, every activity linked to that element is linked again, and every card of a replaced screen ([package-doc-errata-guide.md](package-doc-errata-guide.md) § Tools).

## CLI behaviour observed offline

- On Windows a script that starts `uip.cmd`, the shim other languages' process calls resolve `uip` to, passes its arguments through `cmd.exe`, which expands `%VAR%` and splits unquoted free text at `|`, `&`, `<` and `>`. A description quoting a source path (`1|1|$vRow$`) then fails with `'1' is not recognized as an internal or external command` and nothing is written. A script passes free text to the CLI from PowerShell 7 (`pwsh`), calling `uip` by name: the `uip.ps1` shim PowerShell resolves it to passes each argument byte for byte, double quotes included (checked). Windows PowerShell 5.1 drops embedded double quotes, and Git Bash rewrites an argument starting with `/` into a Windows path.
- To check what the store holds, read each element's `.metadata` under `.objects` (JSON: `Name`, `Description`, `Type`, `Reference`) instead of exporting each definition; the definition in its `.data` folder declares `utf-16` but is UTF-8.
- Per-file `validate` accepts a definition whose strict selector carries a literal `idx` above 2; `build` rejects it (`UI-REL-001`, an Error under the default analyzer configuration). What replaces the index, and how an index that stays is decided: [selector-translation-guide.md](selector-translation-guide.md) rule 7; a selector changed that way is written back with `target-anchorable update-definition` → `object-repository replace-elements`.
- A strict selector with a `<nav>` path passes `create-definition`, `update-definition`, `create-elements`, `link-elements`, per-file `validate` and `build`, and resolves at run time. `selector-intelligence evaluate` rejects it (one ref and the attributes per tag), so `target-anchorable validate --step Strict` checks it against the live application, and its screenshot shows the node the path landed on. `fuzzify` keeps the `<nav>` tag and writes `matching:` / `fuzzylevel:` on its count.
- Element metadata `ActivityType` may stay `None` on elements registered before their acting activity was known: it only tunes selector generation, which offline has already happened.

## What offline authoring cannot know

Structural validity is the easy half. A catalog cannot tell you these, and each has a correct offline answer that is *not* a guess:

| Unknown | Wrong answer | Right answer |
|---|---|---|
| Which node in the widget takes the action — the container carrying the developer identifier, or the focusable leaf carrying the caption | flatten both into one tag | two tags (container then leaf), or tag-only plus semantic description when the nesting is unknown ([selector-translation-guide.md](selector-translation-guide.md) rule 14) |
| Whether the element exposes `aaname` at all | write the caption onto `aaname` because the catalog recorded a label | apply the three-case test of [selector-translation-web-guide.md § Rule 5](selector-translation-web-guide.md); a container gets `visibleinnertext` matched exactly, or nothing |
| The element's real HTML tag | `tag='DIV'` as a neutral-looking default — or the tag the control *type* implies, overriding a tag the source actually recorded | strongest evidence first: a tag read out of recorded markup, then the node's role when a known role identifier names it, then the control type, then omit `tag` ([selector-translation-web-guide.md § Rule 14](selector-translation-web-guide.md), "Where the tag comes from"). A source's control type is a classification of the widget; a recorded tag is an observation of the node |
| Whether an attribute value is stable or generated | keep any id the catalog held | drop ids failing the volatility filters (a letter after a digit, hashes, GUIDs) |
| The window's identity on the web | derive a title wildcard per screen | one `url` scope per host with the title's stable part, authored once and reused by every target on that application (rule 9) |
| Which node shows the accepted value of a pick, and whether it shares attributes with the popup entry | verify on a text leaf matched page-wide by the value | verify on the field's value display scoped to the field; the entry is scoped to the popup labelled with the field (rule 16) |
| Whether `aaname` on the acting input is its label or its current value | drop it on every Type Into, or keep it on every one | keep it only when the catalog recorded a `label` for that control (the value is then the label) or the source's locator matches on that text; omit it otherwise (rule 4) |
| Whether the grid exposes `tableRow`/`colName`/`rowName` | assume either with no evidence | table tags in the recorded paths → the `rowName` / `colName` cell; other recorded markup → the row reached from the node that holds its key ([selector-translation-web-guide.md § Rule 6](selector-translation-web-guide.md)) and the cell inside it by what the source recorded; none → tag-only cell plus a description naming row rule and column; live, read one cell's attribute list (rule 8) |
| Where a caption recorded beside a control sits in the tree relative to it | an anchor with zero design-time rectangles, or the caption written onto the control | the caption leaf and the `<nav>` path the source recorded or the framework pack's widget anatomy documents; without one, the caption as the control's `aaname` where the source recorded it as a web `label` element ([selector-translation-web-guide.md § Rule 6](selector-translation-web-guide.md)), else a tag-only target (rule 13); live, target validation shows the node a path lands on (rule 6) |

Shared failure mode: all these wrong answers *look* like finished work and pass every structural check, while a tag-only target with a good semantic description looks unfinished and tells the live pass what to capture. Use the honest shape.

## Before shipping

An offline-authored definition is structurally valid but functionally unproven: `target-anchorable validate` (`--step Strict` isolates the strict step) probes a live application, so the definition stays owed a live pass and its element description says `offline-unverified`. Before that pass is possible, read the definitions back against [selector-translation-guide.md § Checking a definition](selector-translation-guide.md). Everything a structural check cannot see is what the live pass is for ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)).
