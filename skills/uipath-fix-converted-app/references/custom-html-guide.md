# Custom HTML Controls

A Custom HTML control is a small web page the app author wrote: an HTML, a CSS and a
JavaScript document, sometimes external stylesheets and scripts, and an `App` object the
script uses to talk to the app. The converter does NOT translate it. It keeps the author's
code verbatim and runs it the way Apps does, so the converted app works on day one:

- the documents are `src/custom-html/<Page>/<Control>.html|.css|.js`, imported as text by
  the page and passed as `code={{ html, css, js, cssExternal, jsExternal, bridge }}`;
- `UiCustomHtml` renders them in an `<iframe sandbox="allow-scripts allow-forms">`, built in
  Apps' order (external CSS, the CSS, the HTML, external JS one by one, the HTML's own
  `<script>`s, the JS document, then a `controlLoad` event);
- the frame shows a spinner until the control has loaded, and an error icon naming any
  external stylesheet or script that failed to load; a disabled control takes no clicks and
  is out of the tab order, as in Apps;
- the frame's `App` object is Apps' bridge, and reaches the app's DECLARED variables only:

| In the author's script | What it does | The same thing in generated React |
|---|---|---|
| `await App.getVariable('v')` | the variable's current value; rejects `{ code: 'invalid-variable-name' }` for a name the app does not declare | `useAppVar('v')` in render, `getAppVar('v')` in a handler |
| `await App.setVariable('v', x)` | sets it; everything bound to it re-renders, exactly as an assignment in a rule does | `setAppVar('v', x)` |
| `App.onVariableChange('v', cb)` | `cb(value)` whenever the variable takes a value not deeply equal to the last one it saw — compared as Apps compares, so re-setting an equal value does not fire — from anywhere, including this script's own writes; no initial call; returns an unsubscribe | a component that reads `useAppVar('v')` re-renders — no subscription to write |
| `App.setHeight(h)` | sets the frame's height: a number or numeric string is px, anything else must be a valid CSS height | the component's own height in its CSS |
| `localStorage`, `sessionStorage`, `document.cookie` | work as in a browser, shared by every Custom HTML control in this app and no other; the page keeps them in its own storage as `uiapp-custom-html:<app>:<area>:<key>`, `<app>` being `storageScope` in `src/custom-html/bridge.ts` | the app's own `localStorage` / `sessionStorage`, reading and writing the same keys (`uiapp-custom-html:<app>:local:<key>`) so saved values carry over |

**Leaving it verbatim is correct.** Rewrite a control as React only when the result is clearly
simpler to read and keeps every behaviour — it is optional, and the developer can ask for it.

Rewrite when ALL of these hold:
- the HTML is markup for this control (a button, a badge, a small card, a list built from a
  variable), not a whole page with its own `<head>`;
- the script only reacts to events on that markup and reads or writes app variables through
  `App`;
- there are no external scripts, no `<canvas>`, no third-party widget, no timers driving
  layout.

Keep it verbatim when any of these hold — the rewrite would be a reimplementation, not a
translation: external libraries (charts, editors, maps), a full HTML document, hundreds of
lines of DOM code, or behaviour you cannot exercise to compare. Say in the log that you kept
it and why.

**To rewrite one:**
1. Read all three documents and list every `App.*` call, every DOM event handler, and every
   state the markup shows (loading, disabled, empty).
2. Write `src/components/custom/<Control>.tsx` and a `<Control>.module.css` beside it. Move the
   CSS in, scoped by the module; keep the class names the markup used so the rules still match.
   Replace `App.getVariable`/`onVariableChange` with `useAppVar`, `App.setVariable` with
   `setAppVar`, `onclick="…"` with `onClick`. Fonts the CSS `@import`s go in
   `src/styles/tokens.css` or the page's `index.html`, not in a module.
3. In `<Page>.tsx`, replace `<UiCustomHtml ctl="X" className={s.x} code={…} />` with
   `<X ctl="X" className={s.x} />` — keep `ctl` and the class, so provenance, hiding and
   layout still apply — and honour `disabled`/`hidden` the way `UiCustomHtml` does. Remove
   that control's `?raw` imports. Leave `src/custom-html/` files another control still uses.
<!--skill-flavor:verify-rewrite:start-->
4. Verify: `npm run build`; then the same steps in both versions with the browser console
   open. Every variable the original wrote must be written with the same value at the same
   moment — that is what other controls and rules react to — and a screenshot of the two
   ([screenshot-comparison-guide.md](screenshot-comparison-guide.md)) must agree.
<!--skill-flavor:verify-rewrite:end-->
5. Log it: which controls you rewrote, which you kept, and why.

**Never** add `allow-same-origin` to the frame (a `srcdoc` frame would then share the app's
origin, storage and session with the author's script), hand the frame a token, or widen the
bridge beyond app variables. Differences from Apps:
- `alert`/`confirm`/`prompt` and popups are blocked, as Apps blocks them by default. Where the
  app relied on them being allowed, add `allow-modals` or `allow-popups` to the frame's
  `sandbox` in `src/components/ui/ui-custom-html.tsx` — never `allow-same-origin`.
- `setVariable` does not reject a value of the wrong type (Apps answers `type-mismatch`).
- A relative URL in the author's HTML (`<img src="logo.png">`) resolves against this app, not
  against Apps; use an absolute URL, or put the file in `public/`.
