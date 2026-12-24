# Stand-in Pages Guide — trying a migration's web selectors when no application can be reached

Read when the Live application answer is stand-in pages ([configuration-questions-guide.md § UI steps](configuration-questions-guide.md)): pages written from the source's own locators, on which every selector of the build is tried. They show whether a selector finds the control the source's locator describes, never that the application still looks so: every target stays `offline-unverified` and keeps its live checks ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)).

**Who does it.** An agent that wrote none of the selectors, once every workflow with UI activities is linked and validates: whoever misread a locator would write the same mistake into its page. It reads the projects and changes nothing in them. Without subagents, the session writes the pages from the locators before it looks at a selector again.

It works in a folder outside every project, opens and closes only its own browser windows, and clicks and types nothing.

## Steps

1. **List the locators:** every web locator of the target catalog, put together as the source's code puts it together (a base, a section, a field), with a sample value for each part that changes, real where the export holds one and otherwise in the form its patterns ask for. Beside it, the control it stands for.
2. **Write the pages:** plain HTML, as small as it can be, on which every locator has its control at the same time, with an `id` of its own where the locator fixes none. What repeats (a section, a row, an error) stands there twice, and the sample values pick the second, since a selector that always takes the first passes otherwise. One page per combination of the readings the locators leave open, and no other:
   - a numbered block after a section stands inside the section's element, or beside it;
   - a caption and its field are tied by `<label for>`, or not;
   - a text tested anywhere inside an element stands in it, or in a nested node;
   - an element named by `*` has another tag than the obvious one.
   A reading another locator of the export rules out gets no page. One nothing in the export suggests (a stray element, another wrapper) gets none either: it makes every selector look unsure.
3. **Prove the pages:** evaluate each of the source's locators on each page, with an HTML library or in the browser, and take the match the source takes. Each finds its control on every page; where one does not, the page is wrong.
4. **Try the selectors:** all that the projects hold, those an expression builds with the same sample values. Of a family that differs by a label alone, one per block and kind of control. Serve the pages from this machine; a coded workflow in a scratch project opens each one under a window selector of its own and reads the `id` of what each element selector finds (`GetAttributeAsync`, several at once, a timeout of 1 second).
5. **Judge each control** over all pages:
   - It finds nothing on any page: the selector is wrong.
   - It finds another control on some page: look for a form that does not. One that finds nothing there is better, since the robot then stops instead of working on the wrong control.
   - It is right on some pages and finds nothing on others: look for a form that is right on all.
   Try each new form on every page. Where none is right on all of them, the best one stays, and its live check names what the page must look like.
6. **Return** the locators and pages with their proof; the controls tried, how many are right on every page; each selector to change, with its element, the old and the new form and what the robot would have done; the rows for the live checks; and what was not tried (a window's selector, a control found by a script).

The session that runs the build makes the changes, in the Object Repository through the owning skill's definition update and replace commands and in every activity linked to a changed element ([offline-definition-workarounds-guide.md § Order of commands, offline](offline-definition-workarounds-guide.md)), and validates the files they touch.
