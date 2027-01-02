"""What a user needs from seven more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re

from .process import AI, APP, CALC, PERSON, ROBOT, dur, io
from .needs_2 import one
from .needs_4 import shows
from .needs_5 import waits

PT = r"\b(the|and|send|wait|reject\w*|approve\w*|check|read|until|after|when|not|decision|end|done|review|vacation|holiday|leave|employee|manager|otherwise|request|refusal|confirmation|received|days)\b"


def looped(q, i):
    return bool(q.n[i]["loop"] or any(q.n[u]["loop"] for u in q.g.up(i)) or i in q.g.after(i))


def flagged(q, ts, act):
    g = q.g
    near = (
        [i for t in ts for i in g.e.get(t, ())]
        + [j for t in ts for i in g.e.get(t, ()) for j in g.e.get(i, ())]
        + list(ts)
    )
    names = {v for i in near if i in q.n for v in re.findall(r'\bvar="(\w+)"', q.n[i]["xml"])}
    for f in g.flows:
        v = re.findall(r"vars\.(\w+)", f["cond"])
        if any(x in names for x in v) and act and set(act) & g.reach([f["b"]]) and g.always([f["a"]], act):
            return True
    return False


def solar(q):
    g = q.g
    hu = q.F(PERSON)
    doc = q.F(APP, "docusign|sign|quote to|send quote")
    ns = [i for i in q.F(APP, "netsuite|limit|credit") if i not in doc]
    m = [i for i in q.F(APP, "mail|tell|inform|notif|remark|refus|declin|reject") if i not in doc + ns]
    inp = io(q, "input").lower()
    " ".join(f["cond"] for f in g.flows)
    sizes = r"(>|&gt;|<=?|&lt;=?)\s*=?\s*(vars|Number|parse)"
    big = [f for f in g.flows if re.search(sizes, f["cond"], re.I)] or [i for i in q.F(CALC, xml=sizes) if set(hu) & g.after(i)]
    return [
        ("e", "the site starts it", q.called()),
        ("e", "NetSuite gives the credit limit", bool(ns)),
        ("e", "finance gets a task", bool(hu)),
        ("e", "DocuSign sends the quote", bool(doc)),
        ("e", "the sales person gets an email", bool(m)),
        one(q),
        (
            "b",
            "customer number, amount and email come in",
            "customer" in inp and bool(re.search("amount|quote", inp)) and ("mail" in inp),
        ),
        ("b", "the amount is compared with the limit itself, as a size", bool(big)),
        ("b", "within the limit it goes straight out", bool(hu and doc) and bool(set(doc) & g.reach(g.starts, hu))),
        ("b", "a no gives the email and no quote", bool(hu and m) and g.always(hu, m) and (not set(doc) & g.after(m))),
        ("b", "a yes gives the quote", bool(hu and doc) and bool(set(doc) & g.after(hu))),
        ("d", "finance can add a remark", bool(hu) and all(q.field(i) for i in hu)),
        ("d", "finance sees the amount", bool(hu) and all(shows(q, i, "amount|quote") for i in hu)),
    ]


def recall(q):
    g = q.g
    sh = q.F(APP, r"shopify|^(get|find|look|list|fetch)\b")
    te = [i for i in q.F(APP, "teams|channel|post") if i not in sh]
    m = [i for i in q.F(APP, "mail|recall|tell|inform|notif") if i not in sh + te]
    rob = q.F(ROBOT)
    w = waits(q)
    t3 = [i for i in q.timers if dur(q.timers[i]) is not None and abs(dur(q.timers[i]) - 21) < 0.1]
    par = lambda i: any(q.n[u]["loop"] == "par" for u in [i] + g.up(i))
    return [
        ("e", "a person starts it", q.called()),
        ("e", "Shopify gives the buyers", bool(sh)),
        ("e", "the buyers get an email", bool(m)),
        ("e", "waits for the answers themselves", bool(w)),
        ("e", "the robot RecallLetter makes the letter", bool(rob)),
        ("e", "Teams gets a post", bool(te)),
        one(q),
        ("b", "the product number comes in", "product" in io(q, "input").lower()),
        ("b", "all buyers at the same time", bool(m and w) and all(par(i) or not any(q.n[u]["loop"] for u in [i] + g.up(i)) for i in m) and all(par(i) for i in w)),
        ("b", "3 weeks", bool(t3)),
        (
            "b",
            "the letter only when nobody answered in time",
            bool(rob and t3) and (g.always(t3, rob) or flagged(q, t3, rob)),
        ),
        (
            "b",
            "who answered gets no letter",
            bool(w and rob) and (not any(set(rob) & g.after(i, q.timers) for i in w) or flagged(q, t3, rob)),
        ),
        (
            "b",
            "one post, after everybody",
            bool(te) and (not any(looped(q, i) for i in te)) and bool(m) and g.always(sh, te),
        ),
    ]


def donation(q):
    g = q.g
    hu = q.F(PERSON)
    rob = q.F(ROBOT)
    m = q.F(APP, "mail|thank")
    inp = io(q, "input").lower()
    c = g.conds()
    n = lambda v: bool(re.search(r"(>=|&gt;=|<(?!=)|&lt;(?!=))\s*%d(?!\d)" % v, c))
    wrong = lambda v: bool(
        re.search(r"(>(?!=)|&gt;(?!=)|<=|&lt;=)\s*%d(?!\d)" % v, " ".join(f["cond"] for f in g.flows))
    )
    return [
        ("e", "the site starts it", q.called()),
        ("e", "the donor gets an email", bool(m)),
        ("e", "the robot GiftCertificate makes the certificate", bool(rob)),
        ("e", "the director gets a task", bool(hu)),
        one(q),
        ("b", "name, email and amount come in", "mail" in inp and "amount" in inp and ("name" in inp)),
        ("b", "everybody is thanked", g.always(m, g.ends())),
        ("b", "from 50, so 50 counts", n(50) and (not wrong(50))),
        ("b", "from 1000, so 1000 counts", n(1000) and (not wrong(1000))),
        (
            "b",
            "no certificate and no call for a small gift",
            bool(m) and bool(set(g.ends()) & g.reach(g.starts, rob + hu)),
        ),
        (
            "b",
            "a big gift gets both",
            bool(rob and hu) and (bool(set(hu) & g.after(rob)) or bool(set(rob) & g.after(hu)) or both(g, rob, hu)),
        ),
    ]


def both(g, a, b):
    return any(
        (
            any((set(a) & g.reach([x]) for x in g.e.get(i, ())))
            and any((set(b) & g.reach([x]) for x in g.e.get(i, ())))
            for i, x in g.n.items()
            if re.search("parallel|inclusive", x["k"])
        )
    )


def ferias(q):
    g = q.g
    hu = q.F(PERSON)
    hr = [i for i in hu if re.search(r"rh\b|recursos|humanos", q.n[i]["name"], re.I)]
    bo = [i for i in hu if i not in hr]
    wd = q.F(APP, "workday|regist")
    m = [i for i in q.F(APP, "mail|envia|informa|comunica|confirma|avisa|recus|motivo") if i not in wd]
    no = [i for i in m if not set([i]) & g.after(wd) and (not set(wd) & g.after(i))]
    yes = [i for i in m if i not in no]
    inp = io(q, "input").lower()
    c = g.conds()
    nm = [re.sub(r"\([^)]*\)", "", x["name"]) for x in q.n.values() if x["name"]]
    return [
        ("e", "the portal starts it", q.called()),
        ("e", "the boss gets a task", bool(bo)),
        ("e", "HR gets a task", bool(hr)),
        ("e", "Workday keeps it", bool(wd)),
        ("e", "the employee gets an email", bool(m)),
        one(q),
        (
            "b",
            "name, email, date and days come in",
            bool(re.search("nome|name", inp))
            and "mail" in inp
            and bool(re.search("data|in[ií]cio|date|start", inp))
            and bool(re.search("dias|days", inp)),
        ),
        (
            "b",
            "HR only above 15 days",
            bool(re.search(r"(>(?!=)|&gt;(?!=)|<=|&lt;=)\s*15(?!\d)|(>=|&gt;=|<(?!=)|&lt;(?!=))\s*16(?!\d)", c))
            and bool(wd and hr)
            and bool(set(wd) & g.reach(g.starts, hr)),
        ),
        ("b", "HR comes after the boss", bool(hr and bo) and g.always(bo, hr) and (not set(bo) & g.after(hr))),
        (
            "b",
            "a no from either gives an email and no entry",
            bool(no and bo and hr) and bool(set(no) & g.reach(g.starts, hr)) and bool(set(no) & g.after(hr)),
        ),
        ("b", "approved leave is kept and confirmed", bool(wd and yes) and (g.always(wd, yes) or g.always(yes, wd))),
        ("d", "both can write why", bool(hu) and all(q.field(i) for i in hu)),
        ("b", "the names are in Portuguese", not [x for x in nm if re.search(PT, x, re.I)]),
    ]


def tools(q):
    g = q.g
    sent = q.F(APP, r"mail|IT desk|twilio|\btext|\bsms")  # these may name the list or the tool too
    air = [i for i in q.F(APP, "airtable|overdue|list") if i not in sent]
    hu = q.F(PERSON)
    tx = [i for i in q.F(APP, "twilio|text|sms") if i not in air]
    it = [i for i in q.F(APP, r"mail|IT\b|desk") if i not in air + tx]
    er = [e for i in air for e in q.errs(i)]
    tm = " ".join(q.n[i]["timer"] or "" for i in g.starts)
    return [
        ("e", "a schedule starts it", any(q.n[i]["ev"] == "timer" for i in g.starts)),
        ("e", "Airtable gives the list", bool(air)),
        ("e", "Twilio sends the text", bool(tx)),
        ("e", "somebody in the shop gets a task", bool(hu)),
        ("e", "the IT desk gets an email", bool(it)),
        one(q),
        (
            "b",
            "every week at 8",
            bool(re.search(r"P1W|P7D|MON|\* \* 1", tm, re.I)) and bool(re.search("T08:00|(^| )0? ?0 8 ", tm)),
        ),
        ("b", "each tool by itself", bool(tx and hu) and all(looped(q, i) for i in tx + hu)),
        (
            "b",
            "more than 30 days late gets a call and no text",
            bool(re.search(r"(>(?!=)|&gt;(?!=)|<=|&lt;=)\s*30(?!\d)", g.conds()))
            and bool(tx and hu)
            and split(q, hu, tx),
        ),
        (
            "b",
            "no list gives the email and nothing else",
            bool(er and it) and g.always(er, it) and all(not set(tx + hu) & g.after(e) for e in er),
        ),
    ]


def split(q, a, b):
    g = q.g
    [i for i, x in q.n.items() if x["loop"]]
    gw = [i for i, x in q.n.items() if re.search("exclusive|inclusive", x["k"])]
    for i in gw:
        o = [f["b"] for f in g.flows if f["a"] == i]
        if len(o) < 2:
            continue
        r = [g.reach([x], [i]) for x in o]
        if any(set(a) & x and (not set(b) & x) for x in r) and any(set(b) & x and (not set(a) & x) for x in r):
            return True
    return False


def visa(q):
    g = q.g
    hu = q.F(PERSON)
    mg = [
        i
        for i in hu
        if re.search("manager|travel", q.n[i]["name"], re.I) and (not re.search(r"\bhr\b", q.n[i]["name"], re.I))
    ]
    hr = [i for i in hu if i not in mg]
    m = q.F(APP, "mail|remind")
    rob = q.F(ROBOT)
    inp = io(q, "input").lower()
    out = io(q, "output").lower()
    t3 = [i for i in q.t(3) if set(m) & g.after(i)]
    t5 = [i for i in q.timers if set(mg) & g.after(i) and i not in t3]
    d5 = [
        i
        for i in t5
        if dur(q.timers[i]) is not None
        and (abs(dur(q.timers[i]) - 5) < 0.1 or (abs(dur(q.timers[i]) - 2) < 0.1 and i in g.after(t3)))
    ]
    return [
        ("e", "the HR system calls it", q.called()),
        ("e", "HR gets a task", bool(hr)),
        ("e", "a reminder goes out by email", bool(m)),
        ("e", "the travel manager gets a task", bool(mg)),
        ("e", "the robot VisaForm sends it in", bool(rob)),
        one(q),
        (
            "b",
            "name, country and date come in",
            bool(re.search("name|employee", inp)) and "country" in inp and bool(re.search("date|depart", inp)),
        ),
        ("b", "the reminder comes after 3 days and the task stays", bool(t3) and any(not q.n[i]["stops"] for i in t3)),
        ("b", "after 5 days the task of HR ends", bool(d5) and any(q.n[i]["stops"] and q.n[i]["on"] for i in d5)),
        ("b", "the manager only when HR was too late", bool(mg and d5) and (g.always(d5, mg) or flagged(q, d5, mg))),
        (
            "b",
            "the application follows either way",
            bool(rob and hr and mg) and all(set(rob) & g.after(i) for i in hr + mg),
        ),
        ("b", "the application number goes back", bool(re.search("application|number", out))),
        ("d", "both can add the passport copy", bool(hu) and all(q.field(i) for i in hu)),
    ]


def lab(q):
    g = q.g
    ai = q.F(AI)
    hu = q.F(PERSON)
    er = [e for i in ai for e in q.errs(i)]
    inp = io(q, "input").lower()
    out = io(q, "output").lower()
    c = g.conds()
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "the lab software calls it", q.called()),
        ("e", "an agent reads the report", bool(ai)),
        ("e", "a doctor gets a task", bool(hu)),
        ("e", "nothing else is added", not q.F(APP)),
        one(q),
        ("b", "the report comes in", "report" in inp),
        ("b", "at least 85, so 85 counts", bool(re.search(r"(>=|&gt;=|<(?!=)|&lt;(?!=))\s*(85|0?\.85)(?!\d)", c))),
        ("b", "a sure answer needs no doctor", bool(hu) and bool(set(g.ends()) & g.reach(g.starts, hu + er))),
        (
            "b",
            "the doctor also does it when the agent fails",
            bool(er and hu) and all(set(hu) & g.after(e) for e in er),
        ),
        ("b", "the code goes back", bool(re.search("code|diagnos", out))),
        ("d", "the doctor can fill in the code", bool(hu) and all(q.field(i) for i in hu)),
        ("d", "the doctor sees the report", bool(hu) and all(shows(q, i, "report") for i in hu)),
        ("d", "the agent is given the report", bool(re.search(r"vars\.\w*report", ax, re.I))),
    ]


KEYS = dict(solar=solar, recall=recall, donation=donation, ferias=ferias, tools=tools, visa=visa, lab=lab)
