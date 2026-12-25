# Stand-ins Guide — trying a migration when a system it works with cannot be reached

Read when the Stand-ins answer names a system ([configuration-questions-guide.md § Stand-ins](configuration-questions-guide.md)). A stand-in is a small program on this machine that takes the place of a website, a web service or a desktop application. It is made from the source: what the old automation sends, what it waits for, and what it does with each answer. Two things are tried on it: that every selector finds the control the old locator describes, and that the finished automation takes its steps in order and handles every answer the old one handled.

It says nothing about the system as it is today: how it looks, what it accepts, how fast it is. Every target stays `offline-unverified` and keeps its live checks ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)), and a result is written down as "ran on stand-ins", never as tested on the application.

**What can stand in for a desktop application.** The controls the source recognises by what a program can give its own: a window's class, title and control ids; an accessible name and role; a UI Automation id, class, name and control type; a Java component's name and role. Not SAP GUI, whose ids come from SAP's own scripting, nor a terminal, a remote desktop, or a control known by a picture or a position alone.

**Who does it.** An agent that built none of the automation, once every workflow validates: whoever misread the source would make the same mistake in the stand-in. It changes nothing in the projects. It tries the selectors itself; the runs it only prepares, for the session that runs the build (§ Running the cases). Without subagents, the session writes the pages and the cases from the source before it looks at a workflow again.

It works in a folder outside every project, and opens and closes only its own windows and programs. Every run, its own and the session's, is `uip rpa run`: a debug session, which the owning skill prescribes for UI workflows, stops at an error and waits for somebody. The yes to the stand-ins is the consent to run. A run goes in the background and is waited for, and nothing it runs is edited before it has ended.

## Pages of a website

1. **List the locators:** every web locator of the target catalog, put together as the source's code puts it together (a base, a section, a field), with a sample value for each part that changes, real where the export holds one and otherwise in the form its patterns ask for. Beside it, the control it stands for.
2. **Write the pages:** plain HTML, as small as it can be, on which every locator has its control at the same time, with an `id` of its own where the locator fixes none. Locators the source uses on another screen get a page of their own. What repeats (a section, a row, an error, the fields of one kind in a block) stands there twice, and the sample values pick the second unless the source takes the first, since a selector that always takes the first passes otherwise. The first page reads the locators in the nearest way; each reading they leave open gets one page that differs from the first in it alone, and a last page takes all of them together:
   - the blocks that follow a section's heading stand inside the section's element, or beside it;
   - a caption and its field are tied by `<label for>`, or not;
   - the fields of a block stand each in an element of its own, or all in one;
   - a text tested anywhere inside an element stands in it, or in a nested node;
   - an element named by `*` has another tag than the obvious one.
   A reading another locator of the export rules out gets no page. One nothing in the export suggests (a stray element, another wrapper) gets none either: it makes every selector look unsure.
3. **Prove the pages:** evaluate each of the source's locators on each page, with an HTML library or in the browser, and take the match the source takes. Each finds its control on every page; where one does not, the page is wrong.

## The windows of a desktop application

1. **List the controls** the source recognises in it: the executable, the window, and every attribute recorded on each control, the matched ones apart from the rest. Where the export holds pictures of a window, add the other controls of the same kinds they show, with the names they show: a selector may take one of those for its own.
2. **Write the program,** as small as it can be, under a name no real window has, since under the recorded one the selectors could reach a window of the user's: an executable `<name>-standin.exe`, or for Java, which runs as `java.exe`, a mark in the title. The window selectors under trial name it instead of the recorded one, and so do the copy's. It is written in the technology the attributes come from:
   - Win32: windows and controls created through the Windows API. A recorded class of another toolkit (`TEdit`, `ThunderRT6CommandButton`) is registered under that name with the behaviour of the standard control it stands for (`GetClassInfoEx` on `Edit`, `Button` or `ComboBox`, then `RegisterClassEx`), and each control gets its recorded id. The accessible names and roles follow from the captions and the standard control.
   - UI Automation: a WPF window whose controls carry the recorded id and name, with an automation peer that reports the recorded class and control type.
   - Java: a Swing window whose components carry the recorded names and accessible names, in the recorded order under the recorded kinds of parents. Neighbours nobody recorded are not invented, so a path of positions is not tried.
   What repeats stands there twice, as on a page. A refusal or a question comes up as the window the source waits for, opened once the click that causes it has returned (`SwingUtilities.invokeLater`): a simulated click otherwise waits until that window is closed.
3. **Prove the program:** read each control's attributes with the UI Automation package's attribute listing. Every attribute the source matches holds, and only on the controls the source tells apart by a position.

## Every selector on every page

1. **Try the selectors:** all that the projects hold, each as its element and its activity write it, which is the same text, variable names included; those an expression builds get the same sample values. Of a family that differs by a label alone, one per block and kind of control: the second, where the block holds several. Serve the pages from this machine; a coded workflow in a scratch project opens each one under a window selector of its own and reads the `id` of what each element selector finds (`GetAttributeAsync`, several at once, a timeout of 1 second). It clicks and types nothing. For a desktop application, the same on each window of the program: the program writes down where each control stands on the screen, and the `position` attribute of what a selector finds is compared with that.
2. **Judge each control** over all pages:
   - It finds nothing on any page: the selector is wrong.
   - It asks for an attribute the source never recorded, and finds its control without it: neither right nor wrong, a live check that names the attribute.
   - It finds another control on some page: look for a form that does not. One that finds nothing there is better, since the robot then stops instead of working on the wrong control.
   - It is right on some pages and finds nothing on others: look for a form that is right on all.
   Try each new form on every page. Where none is right on all of them, the best one stays, and its live check names what the page must look like.

## The automation on the stand-in

1. **Write the cases before anything runs,** from the source and, where the genome decided otherwise, from the genome, up to about ten: the plain good one, then one per outcome the source tells apart (a refused sign-in, nothing found, a refused value, no answer). Each has its input, how the stand-in answers, and what must happen, with its place in the source: what the stand-in receives, the outputs and messages, whether another try follows. Where the source does something odd, the case expects just that, and the oddity is returned. The data is invented, with no person, account or address of the export: when this machine's robot is signed in to an Orchestrator, the log lines of every run are sent there.
2. **Build the stand-in:** a server on this machine that answers as the case says and keeps everything it receives. A website serves the proven pages, in one layout, and changes them as the source expects after each click. A web service answers the calls the source makes, in the form the source reads. A desktop program opens the windows the source expects after each step and writes down what was typed, chosen and clicked. Every kind keeps each value every time it is sent or entered, the same one twice included, since most comparisons need them.
3. **Write the script that makes the copy that runs,** in your folder. The projects are still being corrected, and the copy is made again from them after each correction: the script finds each step it replaces by its place in the workflow, and stops where one is missing or stands there twice. Nothing the copy does may reach a real system:
   - Every window selector (in the Object Repository, the cards and the settings) and every start of an application names the stand-in, never the recorded program. For a website that is its address in `url`, never the browser and a title alone, which also fit a tab of the user's. The copy closes only tabs it opened: closing the whole browser, or stopping its process, becomes a log line.
   - Every address in its settings is the stand-in's, and every recipient setting has an address of its own that leads nowhere (`<setting>@example.invalid`), so that a case can check who gets what.
   - A step on anything else (a mail, an upload, a database, a queue, an asset, a credential, a picture of the screen, which would show the user's), and one inside a library that cannot be installed here, becomes a log line with what it would have sent and an assignment of what it would have returned, taken from the case's input, so that cases can differ; a replaced fetch of the next item returns none after the case's last. Workflows no case reaches are taken out, and so is a settings file the projects ship with the real addresses. A library with such steps is packed from its own copy under a version of its own, into a feed in your folder that the copy installs it from.
   - Waits and timeouts may be shortened, those typed in a workflow included, the number of tries not. A private browser window becomes a normal one.
   - Its last step searches the copy for every address, recipient, account, shared path, executable and window title of the export and of the projects' settings, and prints what is left.
   Make the copy once and build it. A build error the replacements brought in is corrected in the script and is no finding.
4. **Write the command that runs the cases,** named one by one, one after another. Each starts from a clean stand-in, through a small workflow of your own that hands the automation its inputs and keeps its outputs. It calls the outermost workflow whose steps are not all replaced. For each case the command compares what the stand-in received, the outputs and the log with what must happen, and prints only what differs, with the path of the log. Start no case with it: ask the stand-in yourself, without the automation, for each of its answers.

## Running the cases

By the session that runs the build, once its corrections and the checkers' are in the projects and these build: the cases then run on what is delivered, and a long run costs a session that waits for it less than an agent, which loads everything it carries again.

1. **Make the copy again** with the script. Then make its search yourself, look at every step that reaches outside the stand-in, and see that every library with such steps is the copy's own version from its feed. While one is left that could reach a real system, nothing runs.
2. **Run the good case first.** The others would meet its faults too, so those are corrected before the rest runs, with one command in the background. A run that cannot load the copy's library, although the copy builds, is served by a Studio host that was started before the library was installed: close the project in it and run again.
3. **Settle each difference** in the source, at the place the case names: the automation is wrong, the stand-in is wrong (correct it and run again), or the source leaves it open. What a case expects changes only where the source shows that it was written down wrong. The order of steps is read from the automation's log. Two differences are no faults: a departure from the source that the genome or the workflow itself states, which is the user's to decide, and an input method the program refuses, which the real application may take and which becomes a live check.
4. **Correct a fault in the projects,** make the copy again and run the cases it touched once more. The record keeps the first result beside the last.

## Return

- The locators and pages with their proof; the controls tried, and how many are right on every page; each selector to change, with its element, the old and the new form and what the robot would have done. A form that only works by counting or naming what nobody recorded is no correction: the control is then a live check, to be indicated on the real application.
- Where the automation is to run: the cases with what must happen, the script that makes the copy and what its search still finds, every step it replaces, and the command that runs the cases.
- The rows for the live checks: each case as a `run` row with its input and what must happen, to be repeated on a test instance of the real system; and what was not tried: a window's selector, a control found by a script, every step the copy replaced.

The session that runs the build makes the changes: a selector in the Object Repository, through the owning skill's definition update and replace commands, and in every activity linked to the changed element ([offline-definition-workarounds-guide.md § Order of commands, offline](offline-definition-workarounds-guide.md)). It validates the files they touch.
