# Composite Interactions Guide — one source step, several UiPath activities

Part of the UI target migration of [ui-target-migration-guide.md](ui-target-migration-guide.md); the § Object Repository identity, § Element Scope and § Verifying targets pointers below are that guide's.

## Rules — every part that builds UI steps

Test frameworks package multi-step interactions into one parameterised step: type-ahead pick, menu path, option list, find-row-then-act, keystrokes to the focused element. The genome substep carries the interaction contract ([genome-reading-guide.md § Workflow](genome-reading-guide.md)); the source guide's composite-actions table names the source actions and dictates wording; this section fixes how execution builds them. **Rule: build the pattern, never the nearest single activity.** Each naive mapping below validates, runs, and does the wrong thing: type-ahead as "type, then click the first popup entry", a custom list as a native select, a two-level menu as one click. This is the most expensive class of migration defect, because none of it shows up as an error — the project builds, the run completes, and the automation exercised nothing.

**Derived elements.** The catalog holds only the anchor control (input, menu root, table); the popup entries, menu items, option rows and matched cells the source clicked were never learned and must be derived. A derived element's selector is its tag and the matched text, with its semantic description — never an identifier the source did not record for it ([selector-translation-guide.md](selector-translation-guide.md) rule 13). Which attribute carries the matched text is the three-case test of [selector-translation-web-guide.md § Rule 5](selector-translation-web-guide.md) (form-ish tag → synthesised `aaname`; element with text of its own → `aaname`; container → `visibleinnertext` matched exactly); the tag is the one the node's role in the pattern implies, never a guessed `DIV` — a derived element has no recorded tag to draw on, so it is the one case where the role's implied tag is the best evidence there is (rule 14). Where the catalog does not say which node is which, the target is tag-only with the semantic description and owes a live pass (rule 13).

Before building any UI group of an extracted genome, read the per-control `actions` in the derived target catalog and the substep wording, classify every UI step against § Patterns, and read the owning skill's control-interaction guidance for the classified controls (option lists, date inputs, tables) as it mandates. Which patterns become workflows of their own follows the owning skill's rule on the groups it extracts; one that does is parametrised by field label and value (§ Object Repository identity rule 3), and the steps invoke it. A helper that pages through a list or grid to find what it acts on starts each call from the first page, or restores the page it found: otherwise a call that ends on another page, a miss the step tolerates included, starts the next call there. A row that builds a single activity — keystrokes, a coordinate click, set state, set versus type — is that activity at each call site, with its keys or state chosen at build time. Node roles named below (wrapper, label, form item, acting leaf, value display, popup list, popup entry) and their concrete shapes: [selector-translation-guide.md](selector-translation-guide.md) rule 16 and, on the web, [selector-translation-web-guide.md § Rule 16](selector-translation-web-guide.md).

## Patterns — the one each UI step classifies as

### Type-ahead pick

Type text, suggestion list appears, pick the entry matching a caption rule, optional confirm key.

- **Naive mapping that fails:** type + click "first item" (positional container element); type + Enter without checking what was accepted; **verifying on the option's text leaf**, which also exists in the still-open list and passes before anything was accepted
- **Build:** 1. Type the value into the field's *acting leaf* — the labelled input, never the widget wrapper — with key-event input (never set-value: the list opens only on key events). 2. Confirm as the source did (Enter) or pick: the entry is the popup's text leaf, scoped to the *popup labelled with the field*, caption as a selector variable under the source's criteria (contains / equals / nth). 3. Verify on the acting activity's `VerifyOptions` (`Appears`) against the field's **value display scoped to the field** ([ui-verification-guide.md](ui-verification-guide.md)) — the source's own verification becomes this acceptance check. The typed text is gone once the prompt accepts, so Type Into's target-less Auto/Expected-text verify does not apply to a prompt. 4. When the source itself had a fallback (Enter failed → click the entry), keep it as a Check with the click in the not-found branch; the verify still belongs on the acting activities
- **Derived elements:** popup entry (scoped to the labelled popup) and value display (scoped to the field) — one pair per widget type, parametrised by field label and value, or one pair per field; low confidence until seen live, `derived from <anchor control>`

### Option list

Choose an item by caption rule from a list, dropdown or combo.

- **Naive mapping that fails:** `SelectItem` on a custom (div/li/span) widget; positional `idx` on the item; verifying on the option text
- **Build:** Whether the control takes Select Item, and its `items`, come from the application notes' structures ([live-migration-guide.md § Exploring](live-migration-guide.md)), where exploration probed it as the owning skill's select-item guidance prescribes: read its `items`, and tried a select where `items` was empty. If the control takes Select Item, use `SelectItem` with the source's caption under the source's criterion: the caption for Is Equal To, `*value*` for Contains, `value*` for Starts With, where that guidance says the control takes a pattern. If the source ignores case, set `CaseInsensitive`. If the control does not take Select Item (custom lists expose `selecteditem` but not `items`), click the combobox open (the acting leaf, inside the form item pinned by its label), click the option under the *list labelled with the field*, and verify the field's displayed selection, scoped to the field. For a list the notes do not settle, a source step that selects from a combo or list box is `SelectItem` at its call site under the same rules, and a source that clicked the list open and then an entry keeps those two clicks; each such list is a row of the live checks, and a list the healing pass finds not taking Select Item gets the click-to-open form, noted per list. A numeric index in the source is positional: keep it as an index on the option element and flag it
- **Derived elements:** option entry (scoped to the labelled list), displayed selection; medium when the source caption is literal, low when variable-bound

### Segmented date entry

Source clicked a date field off-centre (its first segment) and typed the whole date.

- **Naive mapping that fails:** Type Into on the widget wrapper with the source's click offset; a bare-tag Check afterwards
- **Build:** Target the first segment by the field's label (only the first segment carries it), or scope on the form item (§ Element Scope) and type into each segment with the segment's expected text as the verify. Follow the owning skill's date-input guidance for the rendered format, `EmptyFieldMode` None and auto-advance. Verify against the widget's rendered value (a hidden "current value is …" leaf, or the segments) — never a bare `tag='DIV'`
- **Derived elements:** month/day/year segments under the field's form item; medium

### Menu / tree path

`A|B|C` from a menu root, levels revealed by hover or click.

- **Naive mapping that fails:** one click on the root, or on the leaf caption anywhere on the page
- **Build:** One click (or hover, as the application notes record) per level, each re-resolving its target after the previous level rendered; levels are separate activities, never one target with the leaf text. Each revealed level is usually a *new popup of the same type*, and a label can repeat across groups of one level, so a level entry is scoped to its own popup (the newest one) or to its group header, never matched page-wide by text. The last level gets a verify (the page or dialog the leaf opens). A desktop tree or tab control that takes `SelectItem` (settled as for an option list) selects a node by its caption, not by its path: a level whose caption is unique in the control is that select, any other stays a click. Menu roots that appear in several source windows reuse one element
- **Derived elements:** one element per level (text leaf under its own popup); medium for the root (mapped), low for levels

### Table row by content

Find the row whose cell(s) match, then click, read, type or verify in that row.

- **Naive mapping that fails:** store a row number and index into the table with it; assume the grid's markup without looking
- **Build:** Never carry a row integer. Choose the cell shape per [selector-translation-guide.md](selector-translation-guide.md) rule 8 from the one cell's attribute listing the application notes record for the grid (table attributes → row-anchored `TD` by `rowName`/`colName`; absent → the row reached from the cell that holds its key, the wanted cell as its descendant; key text repeated in its column → pin the row by the discriminating value); a grid the notes do not cover takes rule 8's offline shape and a row of the live checks. Alternatively extract the table, filter in code, then act through the pinned row. `Last` = last matching row. Multi-criteria finds and-combine the cell matches. Source "popup rendered as table" (suggestion popups) is an option pick, not a table op
- **Derived elements:** matched cell (anchor), target cell in the same row; medium

### Table cell

Act on the cell at (row rule, column caption or number).

- **Naive mapping that fails:** absolute `tableRow`/`tableCol`
- **Build:** Column by header caption (`colName='{caption}*'` where the application notes record it exposed; otherwise a row of the live checks, and the healing pass, which can anchor the cell to its header, decides), row by content rule from the preceding find; a literal row number in the source is positional and stays flagged; double-click and follow-up keystroke preserved. A prompt inside a cell (typed value + Enter) is a type-ahead pick inside the cell
- **Derived elements:** header cell, target cell; medium

### Read cell / row count / control text

- **Naive mapping that fails:** Get Text on the table element
- **Build:** Get Text or Get Attribute on the row-anchored cell after previewing what it extracts (owning skill's get-text guidance); row count via table extraction or a rows attribute, a row of the live checks until the notes or the healing pass confirm it
- **Derived elements:** as table cell

### Collect matching elements

The source gathers every element a locator matches (a find-all) and reads or acts on them by position.

- **Naive mapping that fails:** Find Elements with no target and the source's locator as its filter
- **Build:** Find Elements on the container the elements sit in (list, table, panel), its own element, with the children filtered by what they share, as the activity doc's targeting and filter rules prescribe. A missing container then fails the step, so an empty result means nothing to find. Elements the source reads in groups by position keep that arithmetic. Where an empty result is a valid business answer, a filter that matches nothing passes every run: a run row of the live checks tests the step on a record that has elements (§ Verifying targets)
- **No container recorded:** the element itself with `idx` as a selector variable, read in a loop from 1 until the next one is not there. What the source reads beside each match (its label, its field) is the same selector with `<nav>` steps from it, never a second collection paired by position
- **Derived elements:** container and the child filter; low until seen live

### Keystrokes

Keys sent to the window or the focused element.

- **Naive mapping that fails:** Keyboard Shortcuts to the page body; a Delay; a key after a focus move aimed at the element focus left
- **Build:** The first key targets the preceding step's element (Type Into with special-key tokens after typing; Keyboard Shortcuts otherwise). After a key that moves focus (Tab, a menu arrow, a key that opens a window), the next key targets the element focus moved to when the source names it, and otherwise has no target: Keyboard Shortcuts and Type Into without a target act on the element that has focus. One activity per chord the source sent, with the source's delay between keys and input mode; a click on the same element is the fallback when the source had one. Page-scrolling keys are dropped (UiPath scrolls the target into view); a browser refresh is the browser navigation activity; only keys the source sent
- **Derived elements:** none; the preceding step's element, or no target after a focus move

### Coordinate click

Click at pointer position or screen x/y.

- **Naive mapping that fails:** Click with an offset on the page
- **Build:** Where the source hovered a recorded element and clicks at an offset from it, keep the hover and click that element at the offset. Otherwise identify the intended element from surrounding steps (dismiss a popup, focus the page, an unmapped button) and target it; semantic description; flag `*[Inferred]*` in the README
- **Derived elements:** the hovered element; otherwise derived element, low

### Set state

Ensure checkbox/radio state.

- **Naive mapping that fails:** Click
- **Build:** Check/Uncheck with the state (idempotent); radio click plus verify selected
- **Derived elements:** none

### Input-method hint

Source switched to key-event input for the fields that follow.

- **Naive mapping that fails:** ignored
- **Build:** Carry into the affected activities' input mode (key events / hardware, per the owning skill's input-methods guidance); the type-ahead pattern needs it
- **Derived elements:** none

### Set versus type

The source either set a field's value (its previous content replaced, no key events) or typed key by key after the current content (optionally with a delay between keys).

- **Naive mapping that fails:** one Type Into default for both
- **Build:** Setting → the field is emptied first (`EmptyFieldMode` `SingleLine`, the default; `MultiLine` for a text area, which the default empties only in part) and the value entered; key events only where the page reacts to keys (a type-ahead, an input mask). Typing → key events, the field **not** emptied (`EmptyFieldMode` `None`), the source's delay between keys kept, and, where the field is checked, an Expected text that allows for what was there, since the default check expects the typed text alone. The source guide's step vocabulary says which source call is which
- **Derived elements:** none

## Derived elements — every part that derives one

Every derived element is named `derived from <anchor control> — <pattern>` in its description, labelled `INFERRED (low)` unless its pattern's Derived elements line says medium, and listed first among its screen's rows of the live checks (§ Verifying targets). The description names which attributes came from the source control; if it has to say an attribute was "taken from" another control, that attribute does not belong in the selector. Source match criteria carry over unchanged ([selector-translation-guide.md](selector-translation-guide.md) rule 2); confidence tiers and targeting method (strict selectors, a caption reached by a `<nav>` path, anchors only from a live capture, a semantic step only where the user asks for one) are rule 12 there, the semantic description rule 11 — a derived element with no control of its own stays **low**. Every type-ahead and menu-path step is a run row of the live checks, exercised by the first live run; a step that "passes" by clicking the wrong entry is the failure mode this section prevents, so the verify sub-step of each pattern is mandatory, not optional.

## Actions without a control — a step that opens, attaches, closes or acts on a window

Actions without a control map to target-less activities, not to invented elements. Each keeps its window-level scope from the catalog.

- **Open a browser at a URL:** the application card opens it, at the URL on its Object Repository screen. Not Start Process: the card starts the browser with flags that keep a minimised or covered window taking input and that suppress the first-run, search-engine and profile-picker prompts and the debugger banner.
- **Start a desktop application:** the application card opens it, with the file path, arguments and working directory on its screen. A path the source does not record stays empty, a row of the live checks; until it is set, the card only attaches.
- **Attach, or open when not open:** one card whose Open option opens the application only when no instance is open, its Close `Never` where later cards act in the application (the default closes an application the card opened when the card ends). An attach the source tries before a launch, a launch after a failed attach, and a test that chooses between them (whether the process runs, its window is open, the session is attached) are that card's work: no attempt in a Try/Catch, no test and no flag recording which way it went.
- **Attach before acting:** no step; the card the acting steps run in reaches the application, or acts on the window its caller passes. Only an attach whose result the process uses otherwise — reported, or deciding work other than a launch — is a check: Check App State on the window, its result the value the process tests. Attempts the source repeats before it gives up are that one check, their whole budget its timeout, never a Retry Scope around a card. Where the application may have no window open, the check stands outside any card: the activity needs none and answers that the window is not there, while a card that only attaches fails when its window is not open. A card is never the test, whatever swallows its failure (a Try/Catch, Continue on error).
- **Close the application where its work ends:** Close `Always` on the card around that work, at the point the source closes it.
- **Force-close a process:** Kill Process.
- **Bring a window to the front:** `ActivateBefore` on the Click, Type Into or Keyboard Shortcuts that next acts in it; before any other activity, Window Operation, as for a window maximised later.
- **Maximise the window the card opens:** the card's `WindowResize` `Maximize`.
- **Maximise a window later, give it the size the source starts it with, bring one to the front, or close one before its card's work ends:** Window Operation inside a card attached to a window-level screen (a screen with no elements); a size is its `Move` with `Width` and `Height`.
- **Desktop screenshot on error:** Take Screenshot with no target.
- **"The dialog appears within N seconds":** the first activity that targets the dialog, with N as its timeout. The click that opens it is verified on an element only the dialog has: a title only ranks an application's windows, so the next activity can otherwise act on a like-named control in the window behind it. Add a Check App State on the dialog's captured button or on the window-level screen only where the source branched on the dialog or no later step acts on it ([ui-verification-guide.md](ui-verification-guide.md)).

How the offline migration creates every definition without the application: [offline-definition-workarounds-guide.md](offline-definition-workarounds-guide.md).
