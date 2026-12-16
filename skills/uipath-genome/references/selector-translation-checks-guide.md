# Selector Translation Checks Guide — reading target definitions back

How a migration reads its target definitions back against [selector-translation-guide.md](selector-translation-guide.md) before any live pass. A rule number below is a rule of that guide's § Rules.

## Checking a definition

Most of the rules of [selector-translation-guide.md § Rules](selector-translation-guide.md) are decidable from a definition file alone; the rest need one live command. Read a batch of definitions back by hand, or with a throwaway script written for the run when there are hundreds. A passing structural check proves shape, not that anything matches the screen.

A throwaway checker has to encode each rule's **scope**, or it reports that guide's own prescribed shapes as violations and the build "fixes" correct selectors. The two that bite: the content-attribute ban is on the **acting leaf** — an ancestor that scopes by a stable field label or row key is the prescribed shape (rule 4, last sentence) — and the `DIV` ban is on an **assumed** tag, not on one the source recorded or a known node role vouches for (rule 14). A finding count that jumps into the hundreds is the checker being wrong, not the batch.

| Check | Decide by | Rule |
|---|---|---|
| Content attribute on a Type Into / Get Text target — `value`, `text`, `visibleinnertext`, `innertext`; `aaname` unless the source recorded a label for that control | `.xaml.metadata` `ActivityType` + the tag's attributes | 4 |
| State attribute on a Check target; selection attribute on a Select Item target | same | 4 |
| A caption the source recorded beside the control (`aaname`, `visibleinnertext`, `aria-label`) sits on the acting tag instead of on a tag a `<nav>` path starts from | attributes + the source capture | 6 |
| A tag after `<nav up>` in a container that may hold several such controls; a `<nav>` path no recorded relation or documented anatomy supports | attributes + the source capture + the framework pack | 6 |
| `idx` on a control whose source capture recorded an identifier or name; `idx` bound to a workflow constant | attributes + the source capture | 7 |
| A strict target whose only attribute is a `tag` the screen repeats (`NAV`, `FORM`, `TABLE`, `P`, `BUTTON`, …): the last step's tag of a positional path the source recorded (the path belongs on it — on the web one `css-selector`), or a control the source recorded nothing positional for (a no-selector outcome: the semantic step alone where the user asked for it, a live-checks row otherwise) | attributes + the source capture | 7, 13 |
| A window selector without the stable part of a title the source recorded for that window; a title kept whole where part of it varies | definition + the titles the source recorded | 9 |
| `SemanticSelector` in `SearchSteps` where the user did not ask for the semantic step | definition | 12 |
| A Find Elements with no Target over elements the step reads by position | the definition + the workflow | [composite-interactions-guide.md](composite-interactions-guide.md), collect matching elements; desktop: [selector-translation-desktop-guide.md § Rule 8](selector-translation-desktop-guide.md) |
| A target scoped to the window a click came from, on an activity that acts after that click opened another window | the workflow + the target spec | 9; desktop: [selector-translation-desktop-guide.md § Rule 9](selector-translation-desktop-guide.md) |
| `SearchSteps` has `FuzzySelector` and `Anchors` is empty; a definition authored without a live capture carries `Anchors` | definition | 12 |
| `matching:<a>='fuzzy'` without `fuzzylevel:<a>` | attributes | the Selector Reference's matching semantics |
| A `matching:<a>='regex'` pattern carried from a source regex that searched, without the `[\s\S]*…[\s\S]*` wrap; an exact caption the source compared whitespace-normalised, written verbatim on an attribute the live listing shows padded | attributes + the source criterion + one live attribute listing | 2 |
| A target carrying only the locator's text, where the source's finder skipped hidden elements, entered frames or shadow roots, or chose by place on screen | attributes + the finder | 17 |
| Any attribute the node does not expose | live selector evaluator (rejects the selector outright) | 15 |
| Uniqueness, including invisible twins | live selector evaluator | 15 |
| The node a `<nav>` path lands on | target validation against the live application | 6, 15 |
| The shape the driver would have chosen | live driver default on one instance per family | 15 |

Each technology guide's § Checks ([selector-translation-web-guide.md](selector-translation-web-guide.md), [selector-translation-sap-guide.md](selector-translation-sap-guide.md)) adds the checks of its tags.
