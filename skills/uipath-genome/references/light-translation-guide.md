# Light Translation Guide — source steps and targets in a light build

What each kind of source step becomes in UiPath, and how its screens and controls are registered from the export alone.

## 1. What each kind of source step becomes

Only the steps that act on a control or read one become UI activities. Waiting, attaching, polling and jumping are steps in the source and properties or structure in UiPath, so a build with one activity per source step comes out several times too large.

| The source | Build |
|---|---|
| Attaches to a window, launches the application when that fails, brings the window to the front, waits until a control shows or a page has loaded, scrolls | No step of its own. The card around the acting steps attaches (`OpenMode` `Never`) or opens when nothing is open (`IfNotOpen`), and each activity waits for its target. Set the activity's `Timeout` to the source's budget for that wait: the one on the step, else the one the source sets for the run, else its platform's documented default. |
| Makes the same check and lets the result decide other work (reports it, skips, goes another way) | Check App State on a control of that window, with the source's timeout. Where the application may have no window open, place it outside any card: a card that only attaches fails when its window is missing. |
| Checks before an action and raises a technical failure with its own text | The action's own failure. Where that text reaches a record, a mail, a log or a later test, catch the failure and raise it again with the source's text. A check that raises a business failure is a rule and stays. |
| Waits or checks after an action and fails when the outcome is missing | The action's `VerifyOptions`, with the outcome as target. The UI Automation guide asks for them when an action has a stated outcome, and such a wait in the source states one. Set `Timeout` to the source's wait and `Retry` to `False` unless the source repeats the action. |
| Waits until whichever of several things shows first | A Pick with one branch per thing, each trigger a Check App State with the whole wait as its timeout. Pick takes the first trigger to finish, so when two things already show, the winner varies between runs. Let a branch only record which thing was found; when its trigger timed out it records nothing, and nothing recorded is the source's time-out path. After the Pick, test the things the source lists before the recorded one, in its order, at timeout 0, and do the work of the first that holds. |
| Compares a control with an expected value | Read the control at run time, then compare. The source step names the control and the expected value together, and a translation that puts the expected value on both sides always passes. |
| Polls in a loop until something shows | The wait of the next activity, with the loop's whole budget as its timeout. |
| Repeats an action until it works, up to a count | A Retry Scope. `NumberOfRetries` is every attempt the source makes, the first included. The test of success is the scope's condition, and the source's pause is `RetryInterval`: set it to zero when the source has none, since the default is five seconds. |
| Repeats while work is left (another page, another window) | A loop, not a Retry Scope. |
| Maximises the window or gives it a size | Keep it: `WindowResize` `Maximize` on the card, or a Window Operation `Move` with the recorded width and height. Pages lay out by width, and a control can be missing at another one. |
| Pauses for a fixed time | Keep the length and put it where it acts: `RetryInterval` between attempts, added to the timeout before a wait, `DelayBefore` before a UI action, a Delay before a call or a file operation. |
| Jumps to a label, or resumes from a handler at an earlier step | A jump forward is a branch, and a jump back is a loop tested where the source tests it: a body that runs before its first test is a Do While. When nesting would write the same steps twice or need several flags to steer it, keep the source's graph as a Flowchart. |
| Sets a field's value, or types keys into it | Setting replaces the content. Type Into empties one line by default (`EmptyFieldMode` `SingleLine`); a text area needs `MultiLine`. Typing keys adds to the content: `EmptyFieldMode` `None`, the source's pause as `DelayBetweenKeys`, and an `ExpectedText` that allows for what was there, because the default check expects the typed text alone. |
| Sends keys to a window | The first key goes to the element of the step before. After a key that moves the focus, give the next Keyboard Shortcuts no target, so that it goes to whatever has the focus. |
| Types, waits for suggestions, picks one | Type Into with key events (`HardwareEvents`, or `DebuggerApi` in Chrome and Edge) on the field, since the list opens only on keys, then the source's Enter or a click on the entry inside the suggestion list. Verify on the part of the field that shows the accepted value. The entry's text is also in the open list, so a check on that text passes before anything was accepted. |
| Chooses from a list by text | Select Item with the source's criterion: the text, `*text*` for contains, `CaseInsensitive` when the source ignores case. Where the source clicks the list open and then clicks an entry, keep the two clicks. The export does not show whether the control takes Select Item, so each such step is one to check. |
| Follows a menu or tree path | One click per level. A level's entry is scoped to the popup that shows it, because captions repeat between menus. |
| Finds a row by its content, stores its number, acts on that row | The row's key in the selector. The search loop and the row number disappear. |
| Calls its own library of generic verbs (click, type, wait) with a locator as argument | The UI activity at the call, on the element that locator names. The verb library is not rebuilt. |
| Runs code for what an activity or one expression does | That activity or expression, when it gives the same result for every value the step can meet. Code stays for the part neither does. |
| Saves a picture of the screen | Take Screenshot at the same point, every one, under a name that says what it shows. |
| Writes a log line | A Log Message at the same point, with the source's wording and level. Levels below information become `Trace`, which reaches the job log only when the robot logs at that level: say so in the genome's Before the First Run. The engine's own record of every step it ran is not a log line. A log file the source writes becomes these messages; the file itself stays only when a step reads it or the person asks for it. Any other file a step writes is data, whatever the command is called. |
| Takes inputs when somebody or a schedule starts it | Arguments of `Main`, each also listed in the project's `project.json`, `entryPoints[].input`, with its name, type and whether it has a default. The package offers the inputs listed there, and neither `validate` nor `build` reports a missing one. |
| Holds a comment or a label nothing jumps to | An annotation, or nothing. |

A source action that contains only one or two of these is those activities at each call, not a workflow.

Keep the names the source's author gave to steps as display names. The second pass through the export then finds each step in the build.

### Contracts that validate and still go wrong

- **Comparisons.** Carry the operator, the case rule, the trimming and the pattern over unchanged. Do not loosen an equals to a contains, and copy a regular expression with its anchors and character classes instead of rewriting it: a slightly wider pattern accepts values the source rejects.
- **Computations.** Carry over the rounding with its tie rule, the sort with what decides among equals, and what an empty, missing or unparsable value becomes. .NET rounds a tie to the even digit unless told otherwise.
- **Empty settings.** Where an empty or malformed setting would change what the robot does without an error, such as an end time that then counts as reached, check it where the settings load and stop with its name, unless the source has a default for it.
- **Outputs.** Assign every output argument on every path, the not-found paths included. One left out reaches the caller as an empty value.
- **Failures handed back instead of thrown.** An activity that returns what it could not do (the refused rows of a bulk add, a flag, an empty result) fails nothing by itself. Test that output, and fail where the source's step fails.
- **A failure while recovering.** A restart or a clean-up inside a handler can fail too. It goes where it goes in the source, usually to the handler of the item, so that the run continues with the next one. Trace each such failure outwards in the source before you place it.
- **Values that travel as text.** A value written to a queue item, a settings file or a worksheet can come back as another type: text in ISO date form comes back from a queue item as a date, and a number or a phone number written to a cell can change its form. Choose what is stored together with how it is read back, one fixed format for both, and give a cell the type it has in the source's file.
- **Defaults of the activity.** A default can do more or less than the source's step: read visible rows only, look at every sheet, stop at a page of results. Read the defaults of each activity that reads a list, a sheet or a folder, and set those that differ from the source.
- **State between calls.** Data a source object keeps from one call to the next has to cross each call as an argument, because an invoked workflow starts with empty variables.
- **Order of what can fail.** A setting or a file the source reads before it opens the application is read before the card. Inside it, a missing value fails only once the application is open, on another path than in the source.
- **Who closes the application.** A card closes what it opened when it ends, unless `CloseMode` is `Never`. Set `Never` on the card that opens it when later workflows act in the same window, and `Always` on the card around the last work, where the source closes it.

## 2. UI targets without the application

Every control the source acts on becomes a UiPath selector, registered in the Object Repository and linked to its activity, wherever the source keeps the locator: in its code, in an object map or in a settings file. A locator in a settings file is a target like any other. Its row is left out of the configuration, and a request to keep the settings does not mean it; only a user who asks for the locators themselves to stay editable there does. A page script that evaluates the source's locator is no substitute for the selector.

The selectors you register are the source's locators, translated. The pack's selectors guide says which attribute each recorded field becomes, and the package's Selector Reference says how it matches. Add nothing the export does not hold: an invented attribute makes a target look finished and hides that it needs work.

### List the windows and controls first

Write one list from the output of the pack script's `targets` command before you run a command. You count the registered and linked targets against it later.

- A screen is a page or dialog a user would name. Source objects often record the same window several times; those records are one screen.
- An element is one node on one screen. A control that is clicked in one step and typed into in another, or that two source objects recorded, is one element used twice.
- Controls that differ only in a caption, a key or a counter are one element with a selector variable, `{{Caption}}`.
- Leave out what no step acts on, and add what a verification observes.

### Translate a locator

**One tag is one node.** Put two attributes on one tag only when the source read both from the same node. An identifier of a container and the caption of the field inside it are two tags, container first. Merged, they match nothing.

**Criteria carry over unchanged.**

| Source | Selector |
|---|---|
| equals | the value |
| starts with, ends with, contains | `value*`, `*value`, `*value*` |
| regular expression over the whole value | `matching:<attr>='regex'` and `(?:pattern)` |
| regular expression that searches in the value | `matching:<attr>='regex'` and `[\s\S]*(?:pattern)[\s\S]*`, because the engine compares the whole value |
| ignores case | `casesensitive:<attr>='false'` beside it |
| equals after trimming and collapsing spaces | a regex with `\s*` at both ends and `\s+` for each space, unless the attribute holds the text without padding |
| not equal, does not contain, not empty | nothing: drop it and say so in the element's description |
| XPath `following-sibling::div[n]`, `preceding-sibling::div[n]`, `..` | `<nav next='n' />`, `<nav prev='n' />`, `<nav up='1' />`. A step counts every sibling, the XPath only those of its tag |
| XPath `following::select[1]`, the next one in the page | The export does not record the tree between the two, so write no path: the tag with the caption as its `aaname` where the page may tie them, else the tag alone, inside the nearest container you can name. It goes on the list of what to check first |

**How many matches the source accepts.** A strict selector that matches two elements fails as ambiguous after its whole timeout. Where the export shows that the source meets several and takes the first, add `idx='1'`; where it takes the n-th, its number, counted from 1. An `idx` above 2 fails `build` (`UI-REL-001`), so look for another identity first.

**Position comes last.** A control the source found by its position often has an id, a name or a caption recorded beside it that the source did not match on. Use that. With nothing else recorded, write a web path as one `css-selector`, with the element's own tag beside it: `<webctrl tag='INPUT' css-selector='html>body>div:nth-of-type(3)>input:nth-of-type(1)' />`.

**A recorded caption is the control's neighbour, not its attribute.** It belongs on the control's own tag only when the page ties them together, as a `<label for>` or an accessible name does. Otherwise start from the caption and walk: `<webctrl tag='LABEL' aaname='Reference' /><nav up='1' /><webctrl tag='INPUT' />`. Write such a path only from a relation the export records, such as a sibling or parent step. A guessed step count lands on some other node and reports success.

**The element's purpose limits its tag.** On a field that is typed into or read, leave out the attributes that hold its content. The text recorded for an input field is usually the value it held that day.

**No identity recorded.** Take the tag alone, inside the nearest container you can name. When the screen has several such nodes, the run fails there instead of acting on a wrong one. A picture the export carries is the target in a Windows project: start the definition from a file holding `{"content": "<uix:TargetAnchorable SearchSteps=\"Image\" ImageBase64=\"<PNG_BASE64>\" Version=\"<VERSION>\" />", "metadata": {}}`, the version being that of the run's other definitions, and fill it with `target-anchorable update-definition`. For a control the source found by coordinates, or by a picture the export lacks, no command builds a target offline. Write the `semantic` step alone, a description a model resolves at run time, if the person you work for accepts that. Otherwise leave the activity without a target, start its display name with `TODO Indicate`, and report it.

### Bind the address to a setting

The address in the export is the environment somebody recorded on. Written into the selector, it stops every attach as soon as the setting points elsewhere.

- Give the window selector the host from the setting and a wildcard for the path: `<html app='chrome.exe' url='{{portalHost}}/*' title='*Contoso*' />`.
- Compute the host with `New Uri(portalAddress).GetLeftPart(UriPartial.Authority)`. This drops the path and a trailing slash and puts the host in lower case, as the browser shows it: `url` is case-sensitive.
- Give `--url "{{portalAddress}}"` to the screen whose card opens the browser. `validate` cannot read a selector that holds a variable, so it does not warn when such a screen has no URL, and the browser opens on an empty page.
- Declare a variable of exactly the selector variable's name in every workflow that has a card or an element of that screen, and set it from the workflow's argument. Without it, linking the screen fails with `Failed to save the workflow after updating the activity.`
- The pages of one host share one window selector, with the part of the title that every page shows, or without a title. A page the source looks up by its title is the exception: its screen keeps that title, with the source's wildcards. Pages that share a selector are still separate screens in the Object Repository, although its guide reuses a screen whose selector matches.
- A sign-in page on another host is a screen with a selector of its own.

### Commands in order

`$W` is a working folder outside the project, as an absolute `C:/` path. Put JSON and descriptions in files: a shell cuts a long batch and can change `%`, `|` and quotes in free text. In a JSON file a backslash, as in `\\s`, is written twice.

```bash
uip rpa uia target-app create-definition --definition-file-path "$W/orders.json" --name "Orders" \
  --selector "<html app='chrome.exe' url='{{portalHost}}/*' title='*Contoso*' />" \
  --url "{{portalAddress}}" --project-dir "$PROJECT_DIR"

uip rpa uia target-anchorable create-definition --definition-file-path "$W/orders-search.json" \
  --window-definition-file-path "$W/orders.json" --name "Order search" --activity-type TypeInto \
  --search-steps-file-path "$W/orders-search.steps.json" --project-dir "$PROJECT_DIR"

uip rpa uia object-repository create-app --name "Contoso portal" --project-dir "$PROJECT_DIR"
uip rpa uia object-repository create-screen --definition-file-path "$W/orders.json" \
  --app-reference-id "<APP_REF>" --project-dir "$PROJECT_DIR"
uip rpa uia object-repository create-elements --parent-reference-id "<SCREEN_REF>" \
  --elements-file-path "$W/orders.elements.json" --project-dir "$PROJECT_DIR"

uip rpa uia object-repository link-screen --workflow-file-path "$PROJECT_DIR/FindOrder.xaml" \
  --activity-id "NApplicationCard_1" --reference-id "<SCREEN_REF>" --project-dir "$PROJECT_DIR"
uip rpa uia object-repository link-elements --elements-file-path "$W/links.json" --project-dir "$PROJECT_DIR"
```

`orders-search.steps.json` holds `{"strictSelector":{"value":"<webctrl tag='INPUT' name='orderRef' />"}}`. `orders.elements.json` holds one `{"definitionFilePath":"…","description":"…"}` per element, and `links.json` one `{"workflowFilePath":"…","activityId":"…","referenceId":"…"}` per target, with `"targetProperty":"VerifyOptions.Target"` for a verification. Where the export has a picture of the window or control, pass it to `create-definition` as `--screenshot-file-path`: Studio then shows it to whoever repairs the target.

Check what each step wrote, not only its success line:

| After | Check |
|---|---|
| `create-screen` | `get-screen-xaml --reference-id "<SCREEN_REF>"` prints the selector and the URL you gave |
| `create-elements` | `get-elements --parent-reference-id "<SCREEN_REF>" --recursive` lists as many elements as your list has for the screen |
| `link-screen`, `link-elements` | the workflow holds one `Reference="` for the card, for each activity's target and for each verification target. `validate` does not report every missing one: Type Into and Keyboard Shortcuts are valid without a target and then act on whatever has the focus |

When you replace an element whose selector holds a variable, link its activities again: they keep a compiled copy of the old expression, and `validate` and `build` pass while the run fails.

### What the export cannot tell

| Not in the export | Choose |
|---|---|
| The element's tag | The tag the source recorded, before the one its control type suggests. With neither, leave `tag` out: that widens the search, while a wrong tag excludes the right node. `DIV` is a tag like any other, not a neutral default. |
| Whether a name recorded for a field is its label or its content | `aaname` when the export shows it as the label or accessible name. Otherwise the id, the `name` attribute or the caption path. |
| Whether the page holds a hidden copy of the control | `uipath-visible='1'` wherever the source's engine acts only on visible elements. Without it the hidden copy makes the selector ambiguous. |
| Whether the control sits in a shadow root | `shadowhostid='*'` where the source's engine searches shadow roots. It matches inside and outside one. |
| Whether a grid is a real HTML table | With table tags in the recorded paths, a cell is `<webctrl tag='TD' rowName='{{Key}}' colName='Status*' />`; the ending `*` covers hidden sort text in the header. Otherwise pin the row by its text, `visibleinnertext='*{{Key}}*'`, and find the cell inside it by what the source recorded. Wildcards around a key also match a longer key that contains it, so check with two similar keys. |
| Whether the window a click opens has a title of its own | A screen of its own with the application's window attributes and no title. The activities after the click use that screen, not the one the click was on. In a browser, a new tab also takes a card of its own. |

### Read the definitions back

`get-elements --recursive` prints every element of a screen with its selectors. Go through them against the export:

1. Each source step that acts on or reads a control has a linked activity, and each element has the control it came from.
2. No typed or read field carries `text`, `value`, `innertext` or `visibleinnertext`, and no check box carries its state.
3. No caption sits on a control's tag unless the export ties the two together.
4. No tag joins attributes of two nodes.
5. No `idx` or path stands where the export recorded an id, a name or a caption.
6. No regular expression that searched in the source lacks the `[\s\S]*` on both sides.
7. No address of the recorded environment is left in a selector or a screen's URL.

Write each element's description for the person who will repair it: what the control is and where it sits on the screen, by its fixed label and section, then the source object, control and locator it came from, then `not checked on the application`. Leave out values that change. In the genome's To Prove on the Real Applications, list what to check first: elements that are only a tag, positional ones, windows with no recorded title, elements with a variable (at two values each), and the suggestion, menu and list steps.

### Desktop applications and SAP

- A desktop window selector is `app`, `cls` and the fixed part of the title, with `*` for the part that changes: `<wnd app='orders.exe' cls='WindowsForms10.Window*' title='Order *' />`. A class name with a generated ending keeps its fixed beginning. The executable comes from the source's launch step, never from a locator.
- Put the launch path in `--file-path` instead of `--url`, with `--arguments` and `--working-directory` as recorded. When the export has no path, leave it out and ask for it: until then the card can only attach.
- A dialog is a screen of its own inside the same card. When a click opens it, verify that click on an element only the dialog has. The title only ranks an application's windows, so the next activity can otherwise act on a like-named control in the window behind it.
- A recorded path of child positions, with nothing else to go by, is one `<nav child='k' />` per level.
- A terminal screen has no selectors. Use the Terminal activities, with row and column from the source's screen map.
- A SAP GUI scripting id is the whole target: `<sap id='usr/ctxtFIELD' />`, without the session and `wnd[n]` parts. Give each SAP screen a window selector with its title, and put the command field and status bar on one screen without a title. Sign-in, transaction calls, toolbars, menus and the status bar have activities of their own, which the package's SAP guide describes.
