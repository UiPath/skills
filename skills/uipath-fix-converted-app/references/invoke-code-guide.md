# Invoke Code

An `InvokeCode` activity holds VB.NET or C# SOURCE that the robot compiles at run time. The
converter refuses it by design — translating arbitrary .NET is not what it does — and reports
it `by-design` with the remedy "rewrite what it does". That rewrite is yours. It is the one
by-design refusal you fix here, because the marker sits in the handler's flow: everything after
it, often the Submit Action, never runs, so a Save button that ends in a thrown "not converted"
is what the developer sees.

1. **Read the code.** In the workflow's XAML the activity is `<ui:InvokeCode … Code="…">`; the
   attribute is HTML-escaped and `Language` names VB or C# (VB when absent). Under
   `<ui:InvokeCode.Arguments>` each In, Out or InOut argument has an `x:Key` and a binding —
   `[AppVariable.var_X]` for an app variable, a bare name for a workflow local. The report's
   `location` names the activity, and the statement to replace is the `throw` carrying that
   location in `src/workflows.ts`.
2. **Port it as a function** next to the handler, named for what the code does, with the In
   arguments as parameters and the Out/InOut values handed back; then replace the marker with
   the call and the writes back (`setAppVar` for an app variable, an assignment for a local).
   Keep .NET's semantics exactly, not what the comments claim: `Regex.Match(…).Value` is the
   FIRST match or `""`; `ToLower().Contains` is case-insensitive containment; a JSON round trip
   (`JObject.Parse` … `ToString`) means working on a copy and handing back a new object;
   `Nothing` arrives as `undefined`. Use only what the generated runtime already offers
   (`src/lib/compat.ts`, `src/lib/runtime.ts`); add no packages.
<!--skill-flavor:verify-port:start-->
3. **Check it** with a handful of representative inputs, including the edge cases the VB's own
   comments name (and the ones they get wrong — port the regex, not the comment), then
   `npm run build`.
<!--skill-flavor:verify-port:end-->
4. **Log it** in `conversion-fixes.md` with the VB text it replaces and the argument bindings,
   mark the code `// Hand-written (conversion-fixes.md): …`, and say that a re-conversion brings
   the marker back, so the port has to be re-applied.

Leave the marker only when the code reaches something a browser cannot — a file system, a
robot-only library, a credential store — and say so; that remedy is the designer's.
