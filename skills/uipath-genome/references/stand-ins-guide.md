# Stand-ins Guide — trying a migration when a system it works with cannot be reached

Read when the Stand-ins answer names a system ([configuration-questions-guide.md § Stand-ins](configuration-questions-guide.md)). A stand-in is a small program on this machine that takes the place of a website or a web service. It is made from the source: what the old automation sends, what it waits for, and what it does with each answer. Two things are tried on it: that every selector finds the control the old locator describes, and that the finished automation takes its steps in order and handles every answer the old one handled.

It says nothing about the system as it is today: how it looks, what it accepts, how fast it is. Every target stays `offline-unverified` and keeps its live checks ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)), and a result is written down as "ran on stand-ins", never as tested on the application.

**Who does it.** An agent that built none of the automation, once every workflow validates: whoever misread the source would make the same mistake in the stand-in. It changes nothing in the projects. Without subagents, the session writes the pages and the cases from the source before it looks at a workflow again.

It works in a folder outside every project, and opens and closes only its own browser windows.

## Pages of a website

1. **List the locators:** every web locator of the target catalog, put together as the source's code puts it together (a base, a section, a field), with a sample value for each part that changes, real where the export holds one and otherwise in the form its patterns ask for. Beside it, the control it stands for.
2. **Write the pages:** plain HTML, as small as it can be, on which every locator has its control at the same time, with an `id` of its own where the locator fixes none. What repeats (a section, a row, an error, the fields of one kind in a block) stands there twice, and the sample values pick the second, since a selector that always takes the first passes otherwise. One page per combination of the readings the locators leave open, and no other:
   - a numbered block after a section stands inside the section's element, or beside it;
   - a caption and its field are tied by `<label for>`, or not;
   - the fields of a block stand each in an element of its own, or all in one;
   - a text tested anywhere inside an element stands in it, or in a nested node;
   - an element named by `*` has another tag than the obvious one.
   A reading another locator of the export rules out gets no page. One nothing in the export suggests (a stray element, another wrapper) gets none either: it makes every selector look unsure.
3. **Prove the pages:** evaluate each of the source's locators on each page, with an HTML library or in the browser, and take the match the source takes. Each finds its control on every page; where one does not, the page is wrong.

## Every selector on every page

1. **Try the selectors:** all that the projects hold, those an expression builds with the same sample values. Of a family that differs by a label alone, the second per block and kind of control. Serve the pages from this machine; a coded workflow in a scratch project opens each one under a window selector of its own and reads the `id` of what each element selector finds (`GetAttributeAsync`, several at once, a timeout of 1 second). It clicks and types nothing.
2. **Judge each control** over all pages:
   - It finds nothing on any page: the selector is wrong.
   - It finds another control on some page: look for a form that does not. One that finds nothing there is better, since the robot then stops instead of working on the wrong control.
   - It is right on some pages and finds nothing on others: look for a form that is right on all.
   Try each new form on every page. Where none is right on all of them, the best one stays, and its live check names what the page must look like.

## The automation on the stand-in

1. **Write the cases before anything runs,** from the source alone, up to about ten: the plain good one, then one per outcome the source tells apart (a refused sign-in, nothing found, a refused value, no answer). Each has its input, how the stand-in answers, and what must happen, with its place in the source: what the stand-in receives, the outputs and messages, whether another try follows. Where the source does something odd, the case expects just that, and the oddity is returned.
2. **Build the stand-in:** a server on this machine that answers as the case says and keeps everything it receives. A website serves the proven pages, in one layout, and changes them as the source expects after each click. A web service answers the calls the source makes, in the form the source reads.
3. **Make the copy that runs,** in your folder. Nothing it does may reach a real system:
   - Every address in its settings is the stand-in's, every recipient `nobody@example.invalid`.
   - A step on anything else (a mail, an upload, a database, a queue, an asset, a credential) becomes a log line with what it would have sent and an assignment of what it would have returned. Workflows no case reaches are taken out.
   - Waits may be shortened, the number of tries not. A private browser window becomes a normal one where the extension is not allowed in it.
   - Before the first run, search the copy for every address, recipient, account and shared path of the export and of the projects' settings. While one is left, nothing runs.
   A build error the replacements brought in is corrected in the copy and is no finding.
4. **Run each case** from a clean stand-in, through a small workflow of your own that hands the automation its inputs and keeps its outputs.
5. **Compare** what the stand-in received, the outputs and the log with the case. For a difference, go back to the source and decide: the automation is wrong, the stand-in is wrong (correct it and run again), or the source leaves it open.

## Return

- The locators and pages with their proof; the controls tried, and how many are right on every page; each selector to change, with its element, the old and the new form and what the robot would have done.
- Per case, right or not; for each fault, what the automation does, where, the source's place, and the smallest correction.
- The rows for the live checks, and what was not tried: a window's selector, a control found by a script, every step the copy replaced.

The session that runs the build makes the changes: a selector in the Object Repository through the owning skill's definition update and replace commands and in every activity linked to the changed element ([offline-definition-workarounds-guide.md § Order of commands, offline](offline-definition-workarounds-guide.md)), then validates the files they touch. The cases that failed run once more with the corrected workflows in the copy.
