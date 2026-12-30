<!--skill-flavor:source-export:start-->
**The original app's export is not in this project.** For an app converted from Apps Studio
(the report's `source.kind` is `vb`), ask the user for its `.uiapp` export when the tables above
are not enough — a rule's nesting, a property you cannot find, or an expression whose
identifiers resolve to nothing you can see.
<!--skill-flavor:source-export:end-->

<!--skill-flavor:solution-source:start-->
**For a Solution app the specification is the XAML, and the original app is usually in this
same Solution.** List `/solution/`: the low-code app's project is the one the report's
`source.name` names. Read its files there and never change them. When it is not there, ask the
user for the `.uis`, which is a zip of the same files.
<!--skill-flavor:solution-source:end-->
