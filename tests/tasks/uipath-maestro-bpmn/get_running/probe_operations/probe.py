"""TEST ONLY, not for main: what the skill's script answers about a connector's operations, on the stand-in tenant."""
import glob, json, os, re, subprocess, sys, tempfile

model = next(p for root in ("/work", "/opt", "/root", "/home", "/") for p in glob.glob(f"{root}/**/uipath-maestro-bpmn/scripts/model.mjs", recursive=True))
os.environ["PATH"] = os.path.join(os.getcwd(), "mocks") + os.pathsep + os.environ["PATH"]
work = tempfile.mkdtemp()


def run(step, under=()):
    outline = "\n".join(["when a payment is late [bpmn:StartEvent]:", "  take customer, days (integer)", f"  {step}", *(f"    {u}" for u in under), "  end: done"])
    out = subprocess.run(["node", model, "--name", "Probe", "--no-upload", "--outline", "-"], input=outline, capture_output=True, text=True, cwd=work, timeout=400).stdout
    try:
        return json.loads(out[out.index("{"): out.rindex("}") + 1])
    except ValueError:
        return {"unread": out[-600:]}


def show(what, answer):
    print(f"### {what}")
    for key in ("ok", "stage", "error", "lines", "say", "ask", "openValues", "unread"):
        if answer.get(key) not in (None, []):
            print("  ", key, re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "<id>", json.dumps(answer[key]))[:850])
    for need in answer.get("needs") or []:
        print("   need", json.dumps({k: need.get(k) for k in ("step", "missing", "why")})[:400])


first = run("post late notice to Slack [Intsvc.ActivityExecution]")
found = [f for n in first.get("needs") or [] for f in n.get("found") or [] if "slack" in str(f.get("connectorKey"))]
if not found:
    show("no Slack connection found", first)
    sys.exit(1)
at = f"{found[0]['name']} ({found[0]['folder']})"
values = ('channel = "coding-agent-testing"', 'message = "{customer} is late"')
show("send-message", run(f"post late notice to Slack [Intsvc.ActivityExecution -> {at}: send-message]", values))
show("no operation named", run(f"post late notice to Slack [Intsvc.ActivityExecution -> {at}]", values))
show("tell finance, no operation named", run(f"tell finance [Intsvc.ActivityExecution -> {at}]", values))
show("tell finance, a wrong operation", run(f"tell finance [Intsvc.ActivityExecution -> {at}: tell-finance]", values))
sys.exit(1)
