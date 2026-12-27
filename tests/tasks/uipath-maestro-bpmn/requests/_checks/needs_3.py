"""What a user needs from seven more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re
from html import unescape

from .process import AI, APP, CALC, PERSON, ROBOT, WORK, io
from .needs_1 import EN
from .needs_2 import dated, one

SEND = APP + "|^bpmn:SendTask"


def told(q, name):
    return [
        i
        for i, x in q.n.items()
        if i in q.A
        and x["k"] not in ("startEvent", "boundaryEvent")
        and ("Gateway" not in x["k"])
        and (
            re.search(SEND, x["type"] or "")
            or x["k"] in ("sendTask", "intermediateThrowEvent")
            or (x.get("empty") and x["k"] in ("task", "serviceTask"))
        )
        and re.search(name, x["name"], re.I)
    ]


def twodays(q):
    """Tuesday and Thursday only: two weekly starts, a cron, or a daily start with a choice on the weekday before any work"""
    g = q.g
    tm = [q.n[i]["timer"] or "" for i in g.starts]
    if any(re.search(r"TUE,THU|\b2,4\b|\b3,5\b", x, re.I) for x in tm):
        return True
    if len(tm) == 2 and all(re.search("P7D|P1W", x) for x in tm):
        return True
    if not all(re.search(r"P1D|\* \* \*|\* \* \?", x) for x in tm):
        return False
    day = "getUTCDay|getDay|weekday|week day|tuesday|thursday"
    gates = [f["a"] for f in g.flows if re.search(day, f["cond"], re.I)] + [
        f["a"]
        for f in g.flows
        if f["cond"] and any(re.search(day, q.n[c]["xml"], re.I) and f["a"] in g.after(c) for c in q.F(CALC))
    ]
    return bool(gates) and g.always(gates, q.F(WORK + "|" + PERSON + "|" + AI))


def stock(q):
    g = q.g
    rob = q.F(ROBOT)
    save = [
        i
        for i in q.F(r"^DataFabric|^Intsvc\.ActivityExecution", "count|record|save|add|store|write|log")
        if i not in rob
    ]
    buy = q.F(PERSON)
    er = [e for i in rob for e in q.errs(i)]
    return [
        ("e", "the robot StockCount counts", bool(rob)),
        ("e", "the count goes into Data Fabric", bool(save)),
        ("e", "purchasing gets a task", bool(buy)),
        (
            "b",
            "starts at 14:00 UTC",
            bool(g.starts) and all(re.search(r"T14:00|\b0?0 14 ", q.n[i]["timer"] or "") for i in g.starts),
        ),
        ("b", "runs on Tuesday and Thursday only", twodays(q)),
        (
            "b",
            "a robot that breaks down does not stop the rest",
            bool(er and save) and all(set(save) & g.after(e) for e in er),
        ),
        (
            "b",
            "the count is then zero",
            any(
                re.search(
                    r'source="(=js:)?0"|[=:]\s*0\b|return 0|\?\?\s*0|\|\|\s*0|count[^<]{0,40}\b0\b', q.n[i]["xml"], re.I
                )
                for i in q.F(CALC)
            ),
        ),
        (
            "b",
            "every count is saved, before or without the task",
            bool(save) and g.always(save, [i for i in g.ends() if i in g.after(rob)]),
        ),
        (
            "b",
            "purchasing hears only when it is under 50",
            bool(buy)
            and bool(re.search(r"<=?\s*(50|49)\b|>=?\s*(50|49)\b", g.conds()))
            and bool(set(g.ends()) & g.reach(rob, buy)),
        ),
    ]


def shop(q):
    g = q.g
    chk = [
        i
        for i in q.A
        if i in q.n
        and re.search("stock|availab|inventor", q.n[i]["name"], re.I)
        and q.n[i]["k"].lower().endswith("task")
    ]
    res = [
        i
        for i in q.A
        if i in q.n and re.search("reserv", q.n[i]["name"], re.I) and q.n[i]["k"].lower().endswith("task")
    ]
    cost = [i for i in q.F(CALC + "|" + ROBOT) if re.search("ship|cost", q.n[i]["name"] + q.n[i]["xml"], re.I)]
    late = told(q, "long|delay|late|wait|out of stock|not in stock")
    tell = [i for i in told(q, "customer|ship|tell|mail|inform|notif") if i not in late + chk + res]
    inp = io(q, "input").lower()
    return [
        ("e", "the shop starts it", q.called()),
        (
            "e",
            "the shipping cost is worked out in the process itself",
            bool([i for i in cost if re.search(CALC, q.n[i]["type"] or "")]),
        ),
        ("e", "the customer hears it from the process", bool(late and tell)),
        one(q),
        ("b", "the stock is checked first, then the items are reserved", bool(chk and res) and g.always(chk, res)),
        (
            "b",
            "email, items and weight come in",
            bool(re.search("mail|customer|order", inp))
            and bool(re.search("item|order", inp))
            and bool(re.search("weight|order", inp)),
        ),
        (
            "b",
            "the sum is 0.80 a kilo plus 4",
            bool(re.search(r"0?\.80?\b|80", g.xml))
            and any(re.search(r"\+\s*4\b|4\s*\+|\b4(\.00?)?\b", q.n[i]["xml"]) for i in cost),
        ),
        (
            "b",
            "out of stock and in stock are told apart, one message each",
            bool(late and tell) and (not set(tell) & g.after(late)) and (not set(late) & g.after(tell)),
        ),
    ]


def course(q):
    g = q.g
    mail = q.F(APP, "mail|address|bring|how it was|ask|feedback|remind|survey")
    pay = q.F(APP, "stripe|refund|money")
    mail = [i for i in mail if i not in pay]
    aft = [
        i
        for i in mail
        if re.search("how|feedback|after|review|survey|experience|rat(e|ing)|went|opinion|liked", q.n[i]["name"], re.I)
    ]
    pre = [i for i in mail if i not in aft]
    cn = [
        i
        for i, x in q.n.items()
        if x["ev"] in ("message", "signal")
        and (x["k"] in ("boundaryEvent", "intermediateCatchEvent") or (x["k"] == "startEvent" and x["parent"]))
        and re.search("cancel", q.called_for(i), re.I)
    ] + [i for i in q.F("WaitForEvent", "cancel")]
    tp = [t for t in q.timers if set(pre) & g.after(t)]
    ta = [t for t in q.timers if set(aft) & g.after(t)]
    return [
        ("e", "a booking in Eventbrite starts it", q.start(conn=True)),
        ("e", "a cancellation is waited for", bool(cn)),
        ("e", "Stripe gives the money back", bool(pay)),
        ("e", "two emails go out", bool(pre and aft)),
        one(q),
        (
            "b",
            "the first email waits for a date worked out from the course, not a made-up wait",
            bool(tp) and any(dated(q, t) for t in tp),
        ),
        ("b", "that is three days before it starts", bool(re.search(r"(?<![\d.])3(?![\d.])|P3D|259200", g.xml))),
        (
            "b",
            "the second waits for the day after, not a made-up wait",
            bool(ta) and any(dated(q, t) for t in ta if t not in tp or len(ta) == 1),
        ),
        ("b", "a cancellation leads to the refund", bool(cn and pay) and all(set(pay) & g.after(c) for c in cn)),
        ("b", "nobody else gets a refund", bool(pay and cn) and g.always(cn, pay)),
        ("b", "after a cancellation no more emails go out", bool(cn and pay) and (not set(pre + aft) & g.after(pay))),
    ]


def factura(q):
    g = q.g
    ex = q.F("IXP|" + AI)
    hu = q.F(PERSON)
    pay = [i for i in q.F(WORK, "sap|pag")]
    m = [i for i in q.F(APP, "proveedor|avis|correo|inform|notific") if i not in pay]
    clean = lambda s: re.sub(r"\([^)]*\)", "", s)
    nm = [clean(x["name"]) for x in q.n.values() if x["name"]]
    return [
        ("e", "an email in the mailbox starts it", q.start(conn=True)),
        ("e", "the PDF is read by document extraction or an agent", bool(ex)),
        ("e", "the financial director gets a task", bool(hu)),
        ("e", "SAP pays", bool(pay)),
        ("e", "the supplier gets an email", bool(m)),
        one(q),
        ("b", "the invoice is read first", g.always(ex, hu + pay)),
        (
            "b",
            "small invoices are paid with nobody looking",
            bool(set(pay) & g.reach(g.starts, hu)) and "2000" in g.conds(),
        ),
        (
            "b",
            "a refused invoice is not paid, and the supplier hears it",
            bool(hu and m and pay)
            and (not set(pay) & g.after(m))
            and (not set(hu) & g.after(pay))
            and all(set(m) & g.after(i) for i in hu)
            and g.always(hu, m),
        ),
        ("d", "the director can leave a comment", bool(hu) and all(q.field(i) for i in hu)),
        ("b", "the names are in Spanish", not [x for x in nm if re.search(EN, re.sub("(?i)decisi[oó]n", "", x), re.I)]),
    ]


def recipe(q):
    g = q.g
    hu = q.F(PERSON)
    sp = q.F(APP, "sharepoint|recipes")
    m = [i for i in q.F(APP, "mail|tell|inform|notif|why|reject") if i not in sp]
    inp = io(q, "input").lower()
    par = [i for i, x in q.n.items() if x["k"] == "parallelGateway" and len(g.e.get(i, ())) > 1]
    same = (
        bool(par)
        and len(hu) >= 3
        and any(all(set(hu) & g.reach([b]) for b in g.e[p]) for p in par)
        or (bool(hu) and any(q.n[i]["loop"] or any(q.n[u]["loop"] for u in g.up(i)) for i in hu))
    )
    stop = (
        [
            i
            for i, x in q.n.items()
            if i in q.A
            and x["stops"]
            and (
                x["k"] == "boundaryEvent"
                and x["ev"] in ("error", "message", "signal", "escalation", "conditional")
                or (x["k"] == "startEvent" and x["parent"] and (x["ev"] in ("error", "escalation")))
            )
        ]
        + [i for i, x in q.n.items() if i in q.A and x["ev"] == "terminate"]
        + [i for i, x in q.n.items() if re.search("completionCondition", x["xml"])]
    )
    return [
        ("e", "the intranet starts it", q.called()),
        (
            "e",
            "three people get a task",
            len(hu) >= 3 or any(q.n[i]["loop"] or (g.up(i) and any(q.n[u]["loop"] for u in g.up(i))) for i in hu),
        ),
        ("e", "SharePoint keeps it", bool(sp)),
        ("e", "the sender gets an email", bool(m)),
        one(q),
        (
            "b",
            "title, text and email come in",
            bool(re.search("title|recipe", inp))
            and bool(re.search("text|recipe|content", inp))
            and bool(re.search("mail|recipe|author|submitter|sender", inp)),
        ),
        ("b", "the three look at the same time", same),
        ("b", "one no stops the others", bool(stop)),
        (
            "b",
            "a recipe that is refused does not go into the list",
            bool(m and sp) and (not set(sp) & g.after(m)) and g.always(hu, sp),
        ),
        ("d", "whoever says no can write why", bool(hu) and all(q.field(i) for i in hu)),
    ]


def address(q):
    g = q.g
    rob = q.F(ROBOT)
    hu = q.F(PERSON)
    inp = io(q, "input").lower()
    out = io(q, "output").lower()
    t = [i for i in q.t(2) if i in q.A]
    # unsure is named, or it is what is left after good and bad
    split = re.search("unsure", g.conds(), re.I) or all(re.search(rf"\b{x}\b", g.conds(), re.I) for x in ("good", "bad"))
    return [
        ("e", "other processes can start it", q.called()),
        ("e", "the robot AddressCheck checks", bool(rob)),
        ("e", "the back office gets a task", bool(hu)),
        one(q),
        (
            "b",
            "street, postcode and country come in",
            bool(re.search("street|address", inp))
            and bool(re.search("post|zip|address", inp))
            and bool(re.search("country|address", inp)),
        ),
        (
            "b",
            "only unsure ones go to a person",
            g.always(rob, hu) and bool(set(g.ends()) & g.reach(rob, hu)) and bool(split),
        ),
        (
            "b",
            "after two days it goes on without them",
            bool(t)
            and any(
                (q.n[i]["stops"] or q.n[i]["k"] == "intermediateCatchEvent") and set(g.ends()) & g.after(i, hu)
                for i in t
            ),
        ),
        ("b", "it then says unchecked", "unchecked" in g.xml.lower()),
        ("d", "the person can type the right address in", bool(hu) and all(q.field(i) for i in hu)),
        ("d", "gives back the status and the address", "status" in out and bool(re.search("address|street", out))),
    ]


def leads(q):
    g = q.g
    hu = q.F(PERSON, "call|phone|talk|speak|ring|contact")
    sf = q.F(APP, "salesforce|note|said|log|talk")
    m = [i for i in q.F(APP, "mail") if i not in sf]
    d1 = [t for t in q.t(1) if set(hu) & g.after(t)]
    rnd = any(i in g.after(i) for i in hu)
    counted = g.conds() + " ; " + " ; ".join(unescape(q.n[i]["xml"]) for i in q.F(CALC))
    return [
        ("e", "the website starts it", q.called()),
        ("e", "a person makes the call", bool(hu)),
        ("e", "Salesforce keeps what was said", bool(sf)),
        ("e", "the person gets an email", bool(m)),
        one(q),
        ("b", "nobody picks up: the next call is a day later", bool(d1) and (rnd or len(hu) >= 3)),
        (
            "b",
            "three calls at most",
            rnd and bool(re.search(r"(<|>=?|==+|<=)\s*[23]\b", counted)) or (not rnd and len(hu) == 3),
        ),
        (
            "b",
            "the email goes out only when all calls failed",
            bool(hu and sf and m) and g.always(hu, m) and (not set(m) & g.after(sf)) and (not set(sf) & g.after(m)),
        ),
        ("b", "what was said is saved only after a call", g.always(hu, sf)),
        ("d", "the sales person can write down what was said", g.always([i for i in q.F(PERSON) if q.field(i)], sf)),
    ]


KEYS = dict(stock=stock, shop=shop, course=course, factura=factura, recipe=recipe, address=address, leads=leads)
