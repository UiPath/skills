<!--skill-flavor:operate-auth:start-->
Everything that touches the cloud: publish, deploy, debug, trigger, inspect,
and instance lifecycle. Studio Web signs you in to the tenant of the user, so
there is no login step.
<!--skill-flavor:operate-auth:end-->

<!--skill-flavor:operate-format:start-->
**Never run `format` on a merged file.** In Studio Web almost every write is a
merge into the canvas of the user. The `layout` of the original holds the
positions of the user, and `merge` keeps them and places each added node,
moving later nodes right or down and growing containers only to fit added ones.
`format` lays out every node again and discards them.

A new `.flow` that `compile` wrote straight, with no merge, needs no `format`
either. For a source with no `.layout()`, `compile` lays out every node the way
`format` does and gives each its canvas-shape size: a container (a loop, for
example) 560 × 320, an agent node 288 × 96, every other node 96 × 96. A
decompiled `new.flow` carries a `.layout()` with the canvas trigger's entry:
delete that call before you compile, or every other node stays on one row.
<!--skill-flavor:operate-format:end-->

<!--skill-flavor:layout-sdk-version:start-->
5. **`at` and `dim` need `@uipath/maestro-builder-sdk` 6.36.0 or later** — check that `dist/api-index.md` of the SDK that Studio Web ships lists them. If not, write the entry long-hand, `{ position: { x, y } }` with an optional `size: { width, height }`.
<!--skill-flavor:layout-sdk-version:end-->

<!--skill-flavor:operate-publish:start-->
"Publish" means the open solution, with `uip solution publish`. Studio Web
packages the solution and signs in, so there is no pack or upload step:

```bash
uip solution publish --output json
uip solution publish --location "<key or name>" --output json
uip solution publish --personal-workspace --output json
```

With no destination flag and one destination, it publishes there. With
several destinations, it publishes nothing and lists them: ask the user, then
run it again with `--location`. Offer exactly the choices the command returned.
Publish is asynchronous: tell the user to check the result in the Publish
history of Studio Web. A personal-workspace publish deploys itself. A
shared-location publish does not: deploy it with `uip solution deploy run`
(the `uipath-solution` skill has the contract).
<!--skill-flavor:operate-publish:end-->

<!--skill-flavor:operate-debug:start-->
```bash
uip maestro flow debug "<Project>" --inputs '{}'
```

`<Project>` is a project name in the open solution, not a path; it defaults to
the open project. Debug runs the saved copy of the flow open in the designer,
so there is no pack or upload step. To run another flow of the project, ask the
user to open it in the Explorer first.

**Always pass `--inputs`:** the flow's input values as JSON, or `'{}'` when the
flow takes none. Without it, Studio Web opens its Debug configuration dialog by
default, and the run waits for the user to click **Save & Debug**.

`flow debug` executes the flow for real: it sends the emails, posts the
messages, calls the APIs. It is not a validation step — `validate` is. After *Build it*, never ask about a run: run it only when the request
asked for one, otherwise the final report's `Unverified:` says the flow did not
run. When a
user can answer and did not ask for the run, ask before each run, even when the
request is for a flow that works. With nobody to ask, run it when the request is
for a flow that works, unless a connection was guessed ([bindings.md](bindings.md#where-both-values-come-from));
otherwise report the flow as unverified rather than
letting a passing `validate` stand as the result. The reply is plain text:
[CLI-LOOP.md — Reading the reply](CLI-LOOP.md#reading-the-reply).
<!--skill-flavor:operate-debug:end-->

<!--skill-flavor:operate-debug-wait:start-->
- **A flow with a human task suspends at it, so `TimedOut` is expected.** See [hitl.md](hitl.md#live-debug-of-a-flow-with-a-human-task).
- **The reply waits up to 120 s.** Pass `--timeout <seconds>` to change it,
  from 10 to 130.
- **`TimedOut after <N>s` is not a failure.** The run continues in the host,
  and the timeout does not stop it: do not troubleshoot it, and do not re-run
  it. The exception: when the reply says Studio Web may be waiting for
  Save & Debug, the run has not started. Ask the user to click **Save & Debug**
  in the Debug configuration dialog. The reply has no instance id: when it gives a `Trace ID`, read the result
  later with `uip traces spans get <Trace ID>`; otherwise tell the user to
  follow the run in Studio Web.
- **Run debug again only after a fresh AskUserQuestion** that says it executes
  the flow again, possibly while the first run is still going.
- **Re-run only after changing the flow.** Never to re-read the reply the
  completed run already returned.
<!--skill-flavor:operate-debug-wait:end-->

<!--skill-flavor:operate-debug-scratch-copy:start-->
- **Every process and connection node must resolve.** A node bound to a
  resource the tenant lacks (a placeholder key awaiting the real process, a stub
  connection) fails provisioning and starts no run, though `check` and
  `validate` pass it. Each connection must also be
  in the solution ([SKILL.md](../SKILL.md#the-connector-loop-in-studio-web),
  step 7). `flow debug` takes no simulations. To run past a connector,
  trigger, wait-for-event or external-agent node whose connection is not bound
  yet, simulate it in an eval
  ([evaluate.md](evaluate.md#run-a-node-that-has-no-connection)); never delete
  it. An HTTP node cannot be simulated. Name any other blocking node to the
  user. Do not debug a copy of the
  project: Studio Web cannot delete the copy afterwards.
<!--skill-flavor:operate-debug-scratch-copy:end-->

<!--skill-flavor:operate-debug-inputs:start-->
```bash
uip maestro flow debug "<Project>" --inputs '{"numberA": 5, "numberB": 7}'
```
<!--skill-flavor:operate-debug-inputs:end-->

<!--skill-flavor:operate-debug-attachment:start-->
A `types.file` input takes a file reference, never a path. Upload the file with
a repeatable `--attachment`; the left side is the input name, and `--inputs`
then carries only the other inputs:

```bash
uip maestro flow debug "<Project>" --attachment <inputName>=<absolute path>
```

- **Where the file comes from.** A file the user attached in chat is under
  `/attachments/…`; a file you write goes under `/tmp/…`. Any other path is
  refused, `/solution` included: Studio Web reads project files as text, so a
  binary file would arrive corrupted. At most 30 MiB per file and 5 files.
- **Never put a path in `--inputs` for a file input.** The host refuses it
  before the run starts.
- **Rerunning with the same file.** The reply's `Attachment inputs:` line holds
  the references as JSON. Pass that JSON, merged with any other inputs, to
  `--inputs` instead of uploading again. A reference with only the `ID` runs,
  but the flow gets no file name.
- **When the reply says `--attachment` is not available on this cluster,** ask
  the user to run the flow from the designer with the file.

At runtime the variable is a file reference, not a path and never content: [its shape and name field](author.md#variable-types). A flow that parses the file passes that reference to a file-reading step, such as an RPA process taking it as its file argument ([rpa-workflow.md](rpa-workflow.md#where-the-job-runs)).
<!--skill-flavor:operate-debug-attachment:end-->

<!--skill-flavor:operate-debug-entry-point:start-->
**A flow with more than one root starts at the default root.** That is the
trigger marked `isDefaultEntryPoint`, else the first trigger. To run another
root, pass its path exactly as the `entry-points.json` of the project lists it.
For a flow that is `content/<file>.bpmn#<triggerNodeId>`; the `content/` prefix
is optional:

```bash
uip maestro flow debug "<Project>" --entry-point "content/<file>.bpmn#<triggerNodeId>" --inputs '{}'
```

A wrong value fails and lists the valid paths. A bare trigger node id is not a
valid value here. `--entry-point` cannot run another flow: Studio Web always
runs the flow open in the designer.
<!--skill-flavor:operate-debug-entry-point:end-->

<!--skill-flavor:operate-debug-report:start-->
Report the status line first, then the `Trace ID` when the reply has one. The
reply has no Studio Web URL and no instance id: do not invent them.

`Faulted` means the cause is already in that same reply. Find the faulted
element and its message in `Execution trace`. For more detail, run
`uip traces spans get <Trace ID>`. Do not re-run the flow. When you expect a
long reply, redirect it to a file as you start the run, then search the file:
<!--skill-flavor:operate-debug-report:end-->

<!--skill-flavor:operate-debug-redirect:start-->
```bash
cd /solution/<Project>
uip maestro flow debug "<Project>" --inputs '{}' > .flow-sdk/flow-debug.txt
```
<!--skill-flavor:operate-debug-redirect:end-->

<!--skill-flavor:operate-instance-id:start-->
Every `instance` command needs `--folder-key` (`-f`) or it is rejected before
reaching the API. Get one from `uip or folders list --output json`, or from the
job or process context. The instance id comes from a `job status` response or
`instance list`. A `uip maestro flow debug` reply in Studio Web has none.
<!--skill-flavor:operate-instance-id:end-->

<!--skill-flavor:refresh-command:start-->
```bash
uip solution resources list --source local --output json
uip solution resources add --source remote --kind connection --cloud-key <ConnectionId> --output json
```
<!--skill-flavor:refresh-command:end-->

<!--skill-flavor:refresh-when:start-->
Do not run `uip solution resources refresh` in Studio Web. The solution has no
local `.uipx`, so the command fails with "no .uipx manifest found". Before
`uip solution publish` or `uip maestro flow debug`, list the solution's local
resources. Add each connection the flow uses that is not in the list. A
connection that is not in the solution fails at run time with a binding error.
<!--skill-flavor:refresh-when:end-->

<!--skill-flavor:debug-shared-resources:start-->
  Shared resources reach the run through the connections of the open solution
  (`uip solution resources add`), not through the debug folder.
<!--skill-flavor:debug-shared-resources:end-->

<!--skill-flavor:operate-debug-conversational:start-->
**Do not debug a conversational flow here.** When the start root is a
`conversationTrigger()` (the default root, or the one `--entry-point` names),
tell the user to chat with it from the Studio Web designer. The host returns no
chat link.
<!--skill-flavor:operate-debug-conversational:end-->

<!--skill-flavor:compile-layout-sdk-upgrade:start-->
or tell the user the flow needs `@uipath/maestro-builder-sdk` 6.113.0 or later: Studio Web owns the SDK copy.
<!--skill-flavor:compile-layout-sdk-upgrade:end-->
