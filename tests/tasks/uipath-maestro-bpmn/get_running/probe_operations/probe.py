"""TEST ONLY, not for main: what the skill's script answers about a connector's operations, on the stand-in tenant."""
import glob, json, os, re, subprocess, sys, tempfile, time

model = next(p for root in ("/work", "/opt", "/root", "/home", "/") for p in glob.glob(f"{root}/**/uipath-maestro-bpmn/scripts/model.mjs", recursive=True))
PLAIN = os.environ["PATH"]
STAND_IN = os.path.join(os.getcwd(), "mocks") + os.pathsep + PLAIN


def answer_to(outline, *more, path=STAND_IN, inside=None):
    work = tempfile.mkdtemp(dir=inside)
    began = time.time()
    out = subprocess.run(["node", model, "--name", "Probe", "--outline", "-", *more], input=outline, capture_output=True, text=True, cwd=work, timeout=400, env={**os.environ, "PATH": path})
    try:
        answer = json.loads(out.stdout[out.stdout.index("{"): out.stdout.rindex("}") + 1])
    except ValueError:
        answer = {"unread": (out.stdout + out.stderr)[-600:]}
    return {**answer, "seconds": round(time.time() - began, 1)}


def run(step, under=(), **more):
    return answer_to("\n".join(["when a payment is late [bpmn:StartEvent]:", "  take customer, days (integer)", f"  {step}", *(f"    {u}" for u in under), "  end: done"]), "--no-upload", **more)


def show(what, answer):
    print(f"### {what}")
    for key in ("ok", "seconds", "stage", "error", "detail", "lines", "say", "ask", "openValues", "unread"):
        if answer.get(key) not in (None, []):
            print("  ", key, re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "<id>", json.dumps(answer[key]))[:1200])
    for need in answer.get("needs") or []:
        print("   need", json.dumps({k: need.get(k) for k in ("step", "missing", "why")})[:400])


SKETCH = """when an invoice arrives [bpmn:StartEvent]:
  take vendor, amount (number)
  record invoice [Orchestrator.StartJob]
  if amount is 1000 or more:
    decision = manager reviews invoice [Actions.HITL]
    end: reviewed
  else:
    approve automatically [bpmn:Task]
    end: approved
"""
here = os.getcwd()
for what, more in (("in a new folder of /tmp, stand-in uip", {}), ("in the task's folder, stand-in uip", {"inside": here}), ("in a new folder of /tmp, real uip", {"path": PLAIN}), ("in the task's folder, real uip", {"path": PLAIN, "inside": here})):
    show(f"invoice, model only, {what}", answer_to(SKETCH, "--model-only", "--no-upload", **more))

first = run("post late notice to Slack [Intsvc.ActivityExecution]", inside=here)
found = [f for n in first.get("needs") or [] for f in n.get("found") or [] if "slack" in str(f.get("connectorKey"))]
if not found:
    show("no Slack connection found", first)
    sys.exit(1)
at = f"{found[0]['name']} ({found[0]['folder']})"
values = ('channel = "coding-agent-testing"', 'message = "{customer} is late"')
show("send-message", run(f"post late notice to Slack [Intsvc.ActivityExecution -> {at}: send-message]", values, inside=here))
show("no operation named", run(f"post late notice to Slack [Intsvc.ActivityExecution -> {at}]", values, inside=here))
show("tell finance, no operation named", run(f"tell finance [Intsvc.ActivityExecution -> {at}]", values, inside=here))
show("tell finance, a wrong operation", run(f"tell finance [Intsvc.ActivityExecution -> {at}: tell-finance]", values, inside=here))
sys.exit(1)
