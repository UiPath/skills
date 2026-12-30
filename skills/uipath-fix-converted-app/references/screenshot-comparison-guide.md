# Comparing Two Screenshots

Path C of [SKILL.md](../SKILL.md).

The developer gives you a picture of the low-code app and a picture of the converted one, and
you find the differences by LOOKING at them. There is no harness and no browser automation
here: those are internal tools the developer does not have. Everything below works from two
images and, when a measurement is needed, one line they paste into their browser.

Use this whenever the complaint is about how a page looks, and whenever you are about to tell
someone a page "looks right".

1. **Check the two pictures are comparable.** Same page, same data, same window width. If
   they are not, ask for a matching pair rather than reading meaning into the mismatch — a
   narrower window re-wraps a layout and invents differences that are not there. If you were
   given only the low-code picture, ask for the converted one; you cannot take it yourself.
2. **Read both in the same order, top to bottom and left to right, and write every
   difference down before explaining any of them.** Explaining as you go makes you stop at
   the first one. Work the list: is every control present, and in the same order; is each
   one's text identical, character for character; are heading and label colour, weight and
   size the same; do the fields have the same frame; is spacing and alignment the same; is
   anything cut off, overlapping or missing a scrollbar; do empty states match ("No data" on
   one side against real rows on the other); are images shown or placeholdered.
3. **Turn each difference into a hypothesis before touching code.** Text present on one side
   and absent on the other is usually invisible rather than missing — an authored colour that
   matches the background. Text at a different size or weight is usually a named heading or
   label style overriding the authored typography. A different STRING is an expression or a
   format helper, not CSS. A missing row is a data call. A control in the wrong place is
   layout; a control that is not there at all is the component.
4. **Measure rather than squint, without any tooling.** The eye cannot separate 28px from
   32px, and white text on a white page looks exactly like a control that failed to render.
   Ask the developer to open each app, press F12, paste this into the Console and send you
   both answers — it works in the low-code app and the converted one alike:

   ```js
   (function (text) {
     const all = [...document.querySelectorAll('*')].filter(
       (e) => e.children.length === 0 && (e.textContent || '').trim() === text);
     const el = all[all.length - 1];
     if (!el) return 'no element with exactly that text';
     const c = getComputedStyle(el);
     const p = el.parentElement ? getComputedStyle(el.parentElement) : c;
     return { text, color: c.color, fontWeight: c.fontWeight, fontSize: c.fontSize,
       fontFamily: c.fontFamily, background: c.backgroundColor, behind: p.backgroundColor,
       textAlign: c.textAlign, box: el.getBoundingClientRect().toJSON() };
   })('the exact text you can see')
   ```

<!--skill-flavor:measure-extra:start-->
<!--skill-flavor:measure-extra:end-->
   Two answers side by side settle colour, weight, size, font, the background behind the
   text and the box, in seconds. That is how a heading that looked "missing" turned out to be
   the authored white being applied where Apps ignores it and renders 32px.
5. **Fix in the generated code, then ask for one more screenshot of that page.** A visual fix
   is not finished until the second pair agrees. List in the log the differences that remain
   and why, and put anything systemic under `## For the converter team`.

Things this comparison catches that nothing else does: invisible text, a heading at the wrong
size or weight, a control that rendered off-screen, a grid whose columns do not line up, a
page that cannot scroll, an image placeholder where the original shows a picture, and text
that is right but formatted differently. Every one of those has happened on a real app.
