# Web Pages Guide

How `uip mobile` reads and acts on a page: in a mobile browser, or in a web view inside an app. Rules: [../SKILL.md](../SKILL.md).

## Contexts

A session is in one context at a time: `NATIVE_APP`, its native screen, or the page of a web view or a browser. Every command reads and acts in the current context.

| Session | Starts in | To reach a page |
| --- | --- | --- |
| Browser session (capabilities with a `browserName`) | The context the server reports, normally the page | Nothing to do |
| App session | `NATIVE_APP` | Open the screen that shows the web view, then `contexts list` and `contexts switch` |

```bash
uip mobile contexts list --session '<SESSION_NAME>' --output json
uip mobile contexts switch '<CONTEXT_NAME>' --session '<SESSION_NAME>' --output json
uip mobile screens get --session '<SESSION_NAME>' --output json
```

- `contexts list` marks the current context (`Current: true`). `uip mobile sessions get <SESSION_NAME> --output json` shows it as `Data.Context`.
- A web view is listed only while the app shows it. `Data.WebViews` above 0 on a native screen says one is there.
- After a switch no earlier ref applies, in either direction: read the screen.
- Switch back to `NATIVE_APP` for the app's native parts, such as its toolbar or a system dialog.
- `contexts switch` is not an action: it takes no `--description`, returns no screen, and is not recorded in a trace.

## The Table of a Page

`screens get` on a page lists the elements in view, controls and texts, from the top down.

```json
{
  "Result": "Success",
  "Code": "ScreensGet",
  "Data": {
    "Session": "<SESSION_NAME>",
    "Platform": "Android",
    "Context": "CHROMIUM",
    "Url": "<PAGE_URL>",
    "Title": "Checkout",
    "Width": 412,
    "Height": 760,
    "ElementCount": 2,
    "Elements": {
      "Columns": ["Ref", "Class", "Text", "Id", "Description", "X", "Y", "Flags"],
      "Rows": [
        ["e1", "input[text]", "", "#postcode", "Postcode", 206, 240, "focusable"],
        ["e2", "a", "Help", "", "/help", 206, 320, "clickable"]
      ]
    },
    "Screenshot": "<SCREENSHOT_PATH>"
  }
}
```

| Column | On a page |
| --- | --- |
| `Class` | The tag, with the input type or the role: `input[password]`, `div[tab]` |
| `Id` | `#id`, `name=…` or `data=…` |
| `Description` | The label, the placeholder, or the path of a link without its query and fragment |
| `Text` | The text; cut after 120 characters, ending in `…` |
| `X`, `Y` | CSS pixels of the part of the element in view. `Width` and `Height` are CSS pixels too. Not pixels of the screenshot |
| `Flags` | `covered`: another element covers this one |

- `Url` comes without its query and fragment.
- An element scrolled out of view is not listed: swipe to it.
- Elements inside an iframe or a shadow root are not listed, and `elements list --search` does not find them.
- An input for a one-time code or for a card's number, security code or expiry counts as a password field: `<masked>`, and `--text-file` only.
- `--detail full` lists up to 1,000 elements and saves no page source.

## Acting on a Page

| Command | On a page |
| --- | --- |
| `elements tap <REF>` | A click on the element |
| `elements tap --locator '<LOCATOR>' --strategy <STRATEGY>` | `css` or `xpath` only. `id`, `accessibility-id`, `uiautomator` and `class-chain` are refused (exit 3) |
| `elements tap --x <X> --y <Y>` | Clicks the element at that point, in CSS pixels |
| `elements tap --count 2` | Two clicks |
| `elements tap --duration <MS>` | Refused: a page takes no long press |
| `elements set-text <REF>` | Clears the field and types |
| `keys type --ref <REF>` | Types into that element, with no tap first |
| `keys press --key back` | A step back in the page's history, on iOS too |
| `keys press --key enter` | Enter in the field that has the focus |
| `gestures swipe --direction <DIRECTION>` | Scrolls 65% of the part in view; `Action` has `ScrollX` and `ScrollY` |
| `links open '<URL>'` | Loads the link in the page (browser session, page context) |
| `apps activate`, `apps terminate`, `keys hide-keyboard`, device keys | Act on the device in any context; the page is read after them |

An id the task gives for a page element is a `css` locator:

```bash
uip mobile elements tap --locator '#<ELEMENT_ID>' --strategy css --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

## Covered Elements

A browser can refuse a click on an element another one covers, such as a dialog that asks to confirm or a cookie banner. The tap then fails with `execution_failed`, and `Data` holds the page.

1. Find what covers it in `Data` and deal with it as a user would: close the dialog, accept or dismiss the banner.
2. Tap the element again, by its ref from the screen step 1 returned.
3. `--force` clicks the element by a script, past the cover (`Action.Via` is `script`). Use it only when the cover cannot be removed, and never in a test step that checks the cover itself: a user could not have made that click.

## When the Page Is Gone

- A read or an action fails and `Instructions` says to list the contexts: the session left its page (the web view closed, the browser stopped, the app changed the context). Run `uip mobile contexts list --session <SESSION_NAME> --output json`, switch to a context of that list, read the screen.
- `contexts switch` fails with `not_found`: the name is not in the list, or the web view closed. Open its screen in the app first, then list again.
- `links open` fails with `not_supported` in a browser session: the session is in `NATIVE_APP`. Switch to the page's context first.
- After `apps terminate` of the browser the page's context is gone: `apps activate`, then `contexts list`.
