"""What a user needs from eight more requests, two of them in another language or with two ways to start.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re

from .process import AI, APP, CALC, PERSON, ROBOT, WAIT, WORK, dur, io, on_day
from .needs_1 import EN


def one(q):
    return ("b", "starts in one way only, as asked", len(q.g.starts) == 1)


def dated(q, t, days=None):
    """waits for a date the process holds; or looks every day whether that date has come"""
    g = q.g
    return q.from_date(t) or (
        dur(q.timers[t]) == 1
        and any(
            re.search("day|date|expir|permit", q.n[i]["name"], re.I) and i in g.after(t) and (t in g.after(i))
            for i in q.F(CALC)
        )
    )


def permit(q):
    g = q.g
    hr = q.F(PERSON)
    mail = q.F(APP, "mail|ask|request|tell|notif|inform|papers|send")
    mgr = [i for i in mail if re.search("manager|boss|supervisor", q.n[i]["name"], re.I)]
    ask = [i for i in mail if i not in mgr]
    early = [t for t in q.timers if set(ask) & g.after(t)]
    late = [t for t in q.timers if set(mgr) & g.after(t) and t not in early or set(mgr) & q.plain(t)]
    return [
        ("e", "starts when BambooHR has a new permit", q.start(conn=True)),
        ("e", "the person gets an email", bool(ask)),
        ("e", "HR gets a task", bool(hr)),
        ("e", "the manager gets an email", bool(mgr)),
        one(q),
        (
            "b",
            "the renewal starts on a date worked out from the permit, not after a made-up wait",
            bool(early) and all(dated(q, t) for t in early),
        ),
        ("b", "that date is 60 days before it expires", bool(re.search(r"(?<!\d)60(?!\d)|P60D|5184000", g.xml))),
        ("b", "the papers are asked for before HR hands in the renewal", g.always(ask, hr)),
        (
            "b",
            "the manager hears on the day it expires, not after a made-up wait",
            bool(late) and any(dated(q, t) for t in late),
        ),
        (
            "b",
            "a renewal that is done in time sends the manager nothing",
            bool(hr) and bool(set(g.ends()) & g.reach([b for i in hr for b in q.next(i)], mgr)),
        ),
    ]


def weekdays(q):
    """runs on Monday to Friday only: the schedule says so, or every way to the work goes through a choice on the weekday"""
    g = q.g
    tm = [q.n[i]["timer"] or "" for i in g.starts]
    if any(re.search(r"MON-FRI|\b1-5\b|\b2-6\b", x, re.I) for x in tm):
        return True
    if len(g.starts) == 5:
        return True
    if not all(re.search(r"P1D|\* \* \*|\* \* \?", x) for x in tm):
        return False
    day = "getUTCDay|getDay|weekday|week day|weekend|saturday|working day|business day"
    gates = [f["a"] for f in g.flows if re.search(day, f["cond"], re.I)] + [
        i for i, x in q.n.items() if "Gateway" in x["k"] and re.search(day, x["name"], re.I)
    ]
    gates += [
        f["a"]
        for f in g.flows
        if f["cond"] and any(re.search(day, q.n[c]["xml"], re.I) and f["a"] in g.after(c) for c in q.F(CALC))
    ]
    work = q.F(WORK + "|" + PERSON + "|" + AI)
    return bool(gates) and g.always(gates, work)


def bakery(q):
    g = q.g
    get = q.F(WORK, "order|shopify")
    lab = q.F(ROBOT, "label|print")
    sl = q.F(APP, "slack|baker|easy|slow")
    get = [i for i in get if i not in lab + sl]
    return [
        ("e", "the orders come from Shopify", bool(get)),
        ("e", "the robot PrintLabels prints", bool(lab)),
        ("e", "the bakers hear on Slack", bool(sl)),
        ("b", "starts at 5:30 UTC", any(re.search(r"T05:30|\b30 0?5 ", q.n[i]["timer"] or "") for i in g.starts)),
        ("b", "does no work on Saturday and Sunday", weekdays(q)),
        (
            "b",
            "orders are printed without a message, and no orders give a message without printing",
            bool(lab and sl)
            and (not set(sl) & g.after(lab))
            and (not set(lab) & g.after(sl))
            and g.always(get, lab + sl),
        ),
        (
            "d",
            "no orders is really tested for",
            bool(lab and sl)
            and (not q.fake_empty())
            and (not re.search(r'[=!]=+\s*"?(no orders|none|empty)', g.conds(), re.I)),
        ),
    ]


def colis(q):
    g = q.g
    ask = q.F(APP, "transporteur")
    wait = [i for i in g.find(None, None, f=WAIT) if i in q.A]
    ref = [
        i
        for i in q.F(APP, "rembours|stripe")
        if not re.search("pr[ée]ven|inform|avis|mail|annonc|confirm", q.n[i]["name"], re.I)
    ]
    hu = q.F(PERSON)
    new = [
        i
        for i in [
            j
            for j in q.F(None, "renvo|r[ée]exp|exp[ée]di|nouveau colis|envoyer")
            if q.n[j]["type"] is None and re.search("[tT]ask$", q.n[j]["k"])
        ]
        + q.F(PERSON + "|" + WORK + "|^bpmn:|^Orch", "renvo|r[ée]exp|exp[ée]di|nouveau colis|envoyer")
        if i not in ask + ref + hu and (not re.search("pr[ée]ven|inform|mail|annonc|confirm", q.n[i]["name"], re.I))
    ]
    tell = [i for i in q.F(APP, "client|pr[ée]ven|inform|mail") if i not in ask + ref + new]
    t4 = q.t(4)
    clean = lambda s: re.sub(r"\([^)]*\)", "", s)
    nm = [clean(x["name"]) for x in q.n.values() if x["name"]]
    ev = [clean(x["name"]) for x in q.n.values() if x["name"] and x["ev"]]
    return [
        ("e", "the website starts it", q.called()),
        ("e", "waits for the carrier's email itself", bool(wait)),
        ("e", "customer service gets a task", bool(hu)),
        ("e", "Stripe pays the refund", bool(ref)),
        one(q),
        (
            "b",
            "four days without an answer lead to a refund, with nobody looking",
            any(set(ref) & g.reach([t], hu) for t in t4),
        ),
        (
            "b",
            "after an answer a person chooses, and a new parcel can go out",
            bool(set(new) & g.after(hu))
            and bool(hu)
            and all(set(hu) & g.after(i) for i in wait if q.n[i]["k"] != "boundaryEvent"),
        ),
        (
            "b",
            "a new parcel comes without a refund",
            bool(new and ref) and (not set(ref) & g.after(new)) and (not set(new) & g.after(ref)),
        ),
        ("b", "every way through tells the customer", g.always(tell, g.ends())),
        ("b", "the step names are in French", not [x for x in nm if x not in ev and re.search(EN, re.sub("(?i)d[eé]cision", "", x), re.I)]),
        ("b", "the names of the events are in French too", not [x for x in ev if re.search(EN, re.sub("(?i)d[eé]cision", "", x), re.I)]),
    ]


def statements(q):
    g = q.g
    loops = [i for i, x in q.n.items() if x["loop"]]
    inl = lambda i: any(g.inside(i, l) for l in loops)
    get = q.F(APP, "airtable|tenant")
    rob = q.F(ROBOT)
    joan = [i for i in q.F(APP, "joan|bookkeep|went wrong|fail|problem|summary|overview|report") if not inl(i)]
    mail = [i for i in q.F(APP, "mail|send") if inl(i) and i not in joan]
    eh = [e for i in rob + mail for e in q.errs(i)]
    kept = [i for e in eh for i in {e} | g.after(e) if i in q.n and inl(i)]
    return [
        ("e", "the tenants come from Airtable", bool([i for i in get if not inl(i)])),
        ("e", "the robot RentStatement makes each statement", bool(rob) and all(inl(i) for i in rob)),
        ("e", "each tenant gets an email", bool(mail)),
        ("e", "Joan gets an email", bool(joan)),
        (
            "b",
            "runs on the first of each month at 6:00 UTC",
            on_day(q, 1, 6),
        ),
        one(q),
        (
            "b",
            "a statement that fails does not stop the others",
            bool(rob) and all(any(inl(e) and any(g.inside(e, l) for l in loops) for e in q.errs(i)) for i in rob),
        ),
        (
            "b",
            "an email that fails does not stop the others",
            bool(mail) and all(any(inl(e) for e in q.errs(i)) for i in mail),
        ),
        (
            "b",
            "Joan gets one email, after all of them, failures or not",
            bool(joan)
            and bool(eh)
            and all(set(joan) & g.after(e) for e in eh)
            and (not any(set(joan) & g.after(i) for i in joan)),
        ),
        (
            "d",
            "what went wrong is kept with the tenant",
            any(
                re.search(
                    "error|reason|message|why",
                    re.sub("errorEventDefinition|errorRef|errorCode", "", q.n[i]["xml"]),
                    re.I,
                )
                and q.n[i]["k"] != "boundaryEvent"
                and (q.n[i]["ev"] != "error")
                or re.search("uipath:(output|mapping)[^>]*(error|message)", q.n[i]["xml"], re.I)
                for i in kept
            ),
        ),
    ]


def leak(q):
    g = q.g
    pl = q.F(PERSON, "plumb|leak|repair|broken|fix|visit")
    x = q.F(APP, "xero|bill|invoice")
    web = [
        i
        for i in g.starts
        if q.n[i]["ev"] in (None, "message")
        and "Wait for connector" not in q.n[i]["name"]
        and ("EventTrigger" not in (q.n[i]["type"] or ""))
    ]
    sn = [i for i in g.starts if i not in web and q.n[i]["ev"] != "timer"]
    inp = io(q, "input", web).lower()
    return [
        ("e", "the plumber gets a task", bool(pl)),
        ("e", "Xero bills the repair", bool(x)),
        ("e", "a new ServiceNow alarm starts it", bool(sn)),
        ("e", "the website form starts it", bool(web)),
        ("b", "two ways to start, no more", len(g.starts) == 2),
        (
            "b",
            "both lead to the plumber",
            bool(pl) and len(g.starts) == 2 and all(set(pl) & g.reach([i]) for i in g.starts),
        ),
        ("b", "the plumber goes first, then the bill", g.always(pl, x)),
        ("b", "the address and phone number come in with the form", "address" in inp and "phone" in inp),
        ("d", "the plumber can write down what was broken", bool(pl) and all(q.field(i) for i in pl)),
    ]


def returns(q):
    g = q.g
    wh = q.F(PERSON, "shoe|look|check|inspect|return|warehouse|assess")
    pay = [
        i for i in q.F(APP, "paypal|refund") if not re.search("mail|tell|explain|inform|notif", q.n[i]["name"], re.I)
    ]
    m = [i for i in q.F(APP, "mail|tell|explain|inform|notif|why") if i not in pay]
    inp = io(q, "input").lower()
    return [
        ("e", "the shop starts it", q.called()),
        ("e", "the warehouse gets a task", bool(wh)),
        ("e", "PayPal pays the refund", bool(pay)),
        ("e", "the customer gets an email", bool(m)),
        one(q),
        (
            "b",
            "order number, reason and whether they were worn all come in",
            bool(re.search("order", inp)) and "reason" in inp and ("worn" in inp),
        ),
        ("b", "no refund before the warehouse has looked", g.always(wh, pay)),
        (
            "b",
            "shoes that are not fine get no refund",
            bool(wh and pay) and bool(set(g.ends()) & g.reach([b for i in wh for b in q.next(i)], pay)),
        ),
        (
            "b",
            "the email that explains why only goes out when they are not fine",
            bool(wh and pay and m) and any(not set(pay) & g.after(i) and i not in g.after(pay) for i in m),
        ),
    ]


def credit(q):
    g = q.g
    api = q.F("UnifiedHttpRequest|^Intsvc.ActivityExecution", "creditsafe|rating|credit|company")
    api = [i for i in api if "Unified" in (q.n[i]["type"] or "")] or [i for i in api if "mail" not in q.n[i]["name"]]
    mg = q.F(PERSON)
    inp = io(q, "input").lower()
    out = io(q, "output")
    nx = [b for i in api for b in q.next(i)]
    return [
        ("e", "other processes can start it", q.called()),
        ("e", "the API is called with an HTTP request", bool([i for i in api if "Unified" in (q.n[i]["type"] or "")])),
        ("e", "the credit manager gets a task", bool(mg)),
        one(q),
        (
            "b",
            "all three inputs come in",
            bool(re.search("compan", inp)) and "amount" in inp and bool(re.search("mail|rep", inp)),
        ),
        (
            "b",
            "a missing company number is refused without asking anybody",
            bool(api) and bool(set(g.ends()) & g.reach(g.starts, api + mg)),
        ),
        ("d", "missing is really tested for", not q.fake_empty()),
        (
            "b",
            "the manager sees only the C ratings, and never before the rating is there",
            bool(mg)
            and g.always(api, mg)
            and bool(set(g.ends()) & g.reach(nx, mg))
            and bool(re.search(r'"C"|\bC\b', g.conds())),
        ),
        (
            "b",
            "approved, refused and the manager are three different ways on",
            bool(nx)
            and bool(
                re.search('"A"', g.conds())
                and re.search('"B"', g.conds())
                or re.search(r'\bA (or|and) B\b|[\[(]["\x27]A["\x27], ?["\x27]B', g.conds())
            ),
        ),
        (
            "d",
            "gives back the decision and the reason",
            bool(re.search("decision|result|status|outcome|answer", out, re.I))
            and bool(re.search("reason", out, re.I)),
        ),
    ]


def packing(q):
    g = q.g
    send = [
        i
        for i, x in q.n.items()
        if i in q.A
        and x["k"] != "startEvent"
        and (
            re.search(r"Maestro\.SendMessage", x["type"] or "")
            or (x["ev"] == "message" and x["k"] in ("intermediateThrowEvent", "endEvent"))
            or (
                x["k"] == "sendTask"
                and (not re.search(APP, x["type"] or ""))
                and re.search("ready|packing", x["name"], re.I)
            )
        )
    ]
    rec = [
        i
        for i, x in q.n.items()
        if i in q.A
        and x["k"] != "startEvent"
        and (x["ev"] != "timer")
        and (x["k"] in ("intermediateCatchEvent", "receiveTask", "boundaryEvent"))
        and (re.search(r"Maestro\.ReceiveMessage", x["type"] or "") or x["ev"] == "message")
    ]
    dhl = q.F(APP, "dhl|pickup|pick-up")
    mail = q.F(APP, "mail|tracking|customer")
    mail = [i for i in mail if i not in dhl]
    te = q.F(APP, "teams|warehouse channel|channel")
    t = [x for x in q.t(1 / 24) if set(te) & g.after(x)]
    return [
        ("e", "the web shop starts it", q.called() or q.start(conn=True)),
        ("e", "tells the process Packing with a message, not through an app", bool(send)),
        ("e", "waits for a message", bool(rec)),
        ("e", "DHL is booked", bool(dhl)),
        ("e", "the customer gets an email", bool(mail)),
        ("e", "the warehouse hears on Teams", bool(te)),
        one(q),
        (
            "b",
            "the message sent is called order-ready",
            "order-ready"
            in " ".join(q.n[i]["xml"] for i in send) + " ".join(re.findall("<bpmn:message [^>]*>", g.xml)),
        ),
        (
            "b",
            "the message waited for is called order-packed",
            "order-packed"
            in " ".join(q.n[i]["xml"] for i in rec) + " ".join(re.findall("<bpmn:message [^>]*>", g.xml)),
        ),
        ("b", "DHL comes only after Packing has answered", g.always(rec, dhl)),
        (
            "b",
            "after an hour the warehouse hears about it, and it keeps waiting",
            bool(t) and all(not q.n[x]["stops"] or set(rec) & g.after(x) for x in t),
        ),
        ("b", "the tracking email comes after the pickup is booked", g.always(dhl, mail)),
    ]


KEYS = dict(
    permit=permit,
    bakery=bakery,
    colis=colis,
    statements=statements,
    leak=leak,
    returns=returns,
    credit=credit,
    packing=packing,
)
