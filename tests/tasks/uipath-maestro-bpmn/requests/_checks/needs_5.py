"""What a user needs from seven more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re

from .process import AI, APP, CALC, PERSON, ROBOT, io
from .needs_2 import one
from .needs_4 import shows

IT = r"\b(the|and|send|wait|reject\w*|approve\w*|check|read|until|after|when|not|decision|end|done|review|booking|booked|table|manager|otherwise|is|website|refusal|confirmation|received)\b"


def waits(q, name=None):
    return [
        i
        for i, x in q.n.items()
        if i in q.A
        and i not in q.g.starts
        and x["k"] != "startEvent"
        and (
            x["ev"] in ("message", "signal")
            and x["k"] != "intermediateThrowEvent"
            and (x["k"] != "endEvent")
            or x["type"] == "Intsvc.WaitForEvent"
            or "Wait for connector" in x["name"]
        )
        and (name is None or re.search(name, x["name"], re.I))
    ]


def book(q):
    g = q.g
    m = q.F(APP, "mail|remind|tell|notif|inform|let")
    hu = q.F(PERSON)
    pick = waits(q)
    rem = [i for i in m if any(i in g.after(t) for t in q.timers)]
    first = [i for i in m if set([i]) & g.reach(g.starts, list(q.timers))]
    rem = [i for i in rem if i not in first]
    tr = [t for t in q.timers if set(rem) & g.after(t)]
    te = [t for t in q.timers if set(hu) & g.after(t)]
    return [
        ("e", "the library system starts it", q.called() or q.start(conn=True)),
        ("e", "the reader gets an email", bool(first)),
        ("e", "waits for the pick-up itself", bool(pick)),
        ("e", "a librarian gets a task", bool(hu)),
        one(q),
        (
            "b",
            "a reminder goes out while the book can still be picked up",
            bool(tr and pick) and any(not q.n[t]["stops"] or set(pick) & g.after(t) for t in tr),
        ),
        (
            "b",
            "one reminder, not again and again",
            bool(rem)
            and (not any(re.match("R", q.timers[t] or "") for t in tr))
            and (not any(i in g.after(i) for i in rem)),
        ),
        (
            "b",
            "the librarian comes only when nobody picked it up",
            bool(te and hu)
            and bool(pick)
            and (not set(hu) & g.after([p for p in pick if q.n[p]["k"] != "boundaryEvent"], q.timers))
            and g.always(te, hu),
        ),
        (
            "b",
            "a pick-up ends it without a reminder or a task",
            bool(pick) and any(not set(hu + rem) & g.after(p, q.timers) for p in pick),
        ),
    ]


def van(q):
    g = q.g
    hu = q.F(PERSON)
    m = q.F(APP, "mail|tell|send|inform|notif|offer|price|help|refus|declin")
    c = g.conds()
    x = " ".join(q.n[i]["xml"] for i in q.F(CALC))
    inp = io(q, "input").lower()
    # the email with the price: the one without a manager, or a second copy of it behind the manager's yes
    refusal = r"\bcan ?no?t|\bcan.?t\b|\bno\b|\bnot\b|sorry|help|refus|declin|reject|unable"
    direct = [
        i
        for i in m
        if i in g.reach(g.starts, hu) or re.search("price|offer|quote", q.n[i]["name"], re.I) and not re.search(refusal, q.n[i]["name"], re.I)
    ]
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the price is worked out in the process itself", bool(q.F(CALC))),
        ("e", "the manager gets a task", bool(hu)),
        ("e", "the customer gets an email", bool(m)),
        one(q),
        (
            "b",
            "email, days and kilometres come in",
            bool(re.search("mail", inp))
            and bool(re.search("day", inp))
            and bool(re.search("kilomet|km|distance", inp)),
        ),
        (
            "b",
            "45 a day plus 0.30 a kilometre",
            bool(re.search(r"(?<!\d)45(?!\d)", x)) and bool(re.search(r"0?\.30?(?!\d)|(?<!\d)30(?!\d)", x)),
        ),
        (
            "b",
            "the manager comes in above 500 only",
            bool(re.search(r"(>|&gt;|<=|&lt;=)\s*500(?!\d)", c)) and bool(hu) and bool(set(direct) & g.reach(g.starts, hu)),
        ),
        (
            "b",
            "a no gives another email than the price",
            bool(hu) and any(i in g.after(hu) and i not in direct for i in m),
        ),
        ("b", "a yes gives the price", bool(hu and direct) and bool(set(direct) & g.after(hu))),
        ("d", "the email has the sentence about 14 days", "offer is valid for 14 days" in (g.xml + q.saved).lower()),
        ("d", "the manager sees the price", bool(hu) and all(shows(q, i, "price|total|cost|amount") for i in hu)),
    ]


def flight(q):
    g = q.g
    ai = q.F(AI)
    hu = q.F(PERSON)
    add = q.F("QueueItem")
    m = [i for i in q.F(APP, "mail|tell|confirm|inform|notif|receiv") if i not in add]
    inp = io(q, "input").lower()
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "the website starts it", q.called()),
        ("e", "an agent reads the complaint", bool(ai)),
        ("e", "the head of customer care gets a task", bool(hu)),
        ("e", "the rest goes on the queue", bool(add)),
        ("e", "the passenger gets an email", bool(m)),
        one(q),
        (
            "b",
            "email, flight number and complaint come in",
            bool(re.search("mail", inp))
            and bool(re.search("flight", inp))
            and bool(re.search("complaint|wrong|problem|descr|message|text", inp)),
        ),
        (
            "b",
            "urgent ones go to the person, the rest on the queue",
            bool(hu and add)
            and (not set(add) & g.after(hu))
            and (not set(hu) & g.after(add))
            and g.always(ai, hu + add),
        ),
        ("b", "the passenger always hears", g.always(m, g.ends())),
        (
            "d",
            "the agent is given the complaint itself",
            bool(re.search(r"vars\.\w*(complaint|wrong|problem|descr|message|text)\w*", ax, re.I)),
        ),
        (
            "d",
            "the person sees the complaint",
            bool(hu) and all(shows(q, i, "complaint|wrong|problem|descr|message|text") for i in hu),
        ),
    ]


def outage(q):
    g = q.g
    ops = q.F(APP, "opsgenie|page|on.?call")
    sl = [i for i in q.F(APP, "slack|channel|post") if i not in ops]
    ji = [i for i in q.F(APP, "jira|ticket") if i not in ops + sl]
    inp = io(q, "input").lower()
    c = " ".join(f["cond"] for f in g.flows)
    x = c + " ".join(q.n[i]["xml"] for i in q.F(CALC))
    return [
        ("e", "the monitoring tool calls it", q.called()),
        ("e", "Opsgenie pages whoever is on call", bool(ops)),
        ("e", "Slack gets a post", bool(sl)),
        ("e", "Jira gets a ticket", bool(ji)),
        one(q),
        ("b", "service, users and site down come in", "service" in inp and "user" in inp and ("down" in inp)),
        (
            "b",
            "the process draws the line itself, with a number of users",
            not q.F(PERSON + "|" + AI) and bool(re.search(r"user[^;]{0,60}?(>=?|<=?|&[lg]t;=?)\s*\d+", x, re.I)),
        ),
        ("b", "a site that is down counts too", bool(re.search("down", x, re.I))),
        (
            "b",
            "serious ones get both, and no ticket",
            bool(ops and sl and ji)
            and (not set(ji) & g.after(ops + sl))
            and (not set(ops + sl) & g.after(ji))
            and bool(set(ji) & g.reach(g.starts, ops + sl)),
        ),
    ]


def tavolo(q):
    g = q.g
    hu = q.F(PERSON)
    cal = q.F(APP, "calendar")
    m = [i for i in q.F(APP, "mail|manda|invia|comunica|conferma|avvisa|informa|motivo|rifiut") if i not in cal]
    no = [i for i in m if i in g.after(hu) and i not in g.reach(g.starts, hu)]
    yes = [i for i in m if i not in no]
    inp = io(q, "input").lower()
    c = g.conds()
    nm = [re.sub(r"\([^)]*\)", "", x["name"]) for x in q.n.values() if x["name"]]
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the head waiter gets a task", bool(hu)),
        ("e", "Google Calendar keeps it", bool(cal)),
        ("e", "the customer gets an email", bool(m)),
        one(q),
        (
            "b",
            "name, email, date and number come in",
            bool(re.search("nome|client", inp))
            and "mail" in inp
            and ("data" in inp)
            and bool(re.search("person|numero|coperti|ospiti", inp)),
        ),
        (
            "b",
            "only more than 8 people need the head waiter",
            bool(re.search(r"(>|&gt;|<=|&lt;=)\s*8(?!\d)|(>=|&gt;=|<|&lt;)\s*9(?!\d)", c))
            and bool(cal and hu)
            and bool(set(cal) & g.reach(g.starts, hu)),
        ),
        ("b", "a no gives an email and no calendar entry", bool(no) and (not set(cal) & g.after(no))),
        (
            "b",
            "the rest gets a calendar entry and a confirmation",
            bool(cal and yes) and bool(set(cal) & g.after(hu)) and (g.always(cal, yes) or g.always(yes, cal)),
        ),
        ("d", "the head waiter can write why", bool(hu) and all(q.field(i) for i in hu)),
        ("b", "the names are in Italian", not [x for x in nm if re.search(IT, x, re.I)]),
    ]


def pallet(q):
    g = q.g
    rob = q.F(ROBOT)
    api = q.F("UnifiedHttpRequest")
    hu = q.F(PERSON)
    pack = [i for i in hu if re.search("pack|pallet|warehouse", q.n[i]["name"], re.I)]
    off = [i for i in hu if i not in pack]
    er = [e for i in api for e in q.errs(i)]
    x = " ".join(q.n[i]["xml"] for i in api)
    out = io(q, "output").lower()
    built = bool(re.search("retr", x, re.I)) and bool(re.search(r"\b2\b", x))
    loop = any(i in g.after(i) for i in api) and bool(re.search(r"(<=?|>=?|==+)\s*[23]\b", g.conds()))
    return [
        ("e", "the shipping software calls it", q.called()),
        ("e", "the robot CustomsForms makes the papers", bool(rob)),
        ("e", "the warehouse gets a task", bool(pack)),
        ("e", "the truck is booked with an HTTP request", bool(api)),
        ("e", "the office gets a task", bool(off)),
        one(q),
        (
            "b",
            "papers and packing at the same time",
            bool(rob and pack) and (not set(pack) & g.after(rob)) and (not set(rob) & g.after(pack)),
        ),
        ("b", "the truck waits for both", g.always(rob, api) and g.always(pack, api)),
        ("b", "the address is in the request", "api.haulio.com/v1/bookings" in g.xml),
        ("b", "two more tries, ten minutes in between", (built or loop) and bool(re.search("PT10M|PT600S", g.xml))),
        ("b", "the office phones only when it failed", bool(er and off) and g.always(er, off)),
        ("d", "the office can fill in the booking number", bool(off) and all(q.field(i) for i in off)),
        ("b", "the booking number goes back", bool(re.search("booking|number|reference", out))),
        (
            "b",
            "also when the office booked it",
            bool(off) and all("output " in q.n[i]["xml"] for i in set(g.ends()) & g.after(off)),
        ),
    ]


def portrait(q):
    g = q.g
    hu = q.F(PERSON)
    art = [
        i
        for i in hu
        if re.search("artist|paint|portrait", q.n[i]["name"], re.I)
        and (not re.search("ship|send|pack", q.n[i]["name"], re.I))
    ]
    ref = q.F(APP, "refund|stripe")
    m = [i for i in q.F(APP, "mail|picture|send|show") if i not in ref]
    can = waits(q, "cancel")
    rep = [i for i in waits(q) if i not in can]
    ship = [i for i in q.F(None, "ship") if q.n[i]["k"].lower().endswith("task") and q.n[i]["type"] != "BPMN.Variables"]
    can += [
        i
        for i, x in q.n.items()
        if x["k"] == "startEvent" and x["parent"] and (x["ev"] == "message") and (i not in can)
    ]
    cover = (
        lambda c, i: q.n[c]["on"] is not None
        and g.inside(i, q.n[c]["on"])
        or (
            q.n[c]["k"] == "startEvent"
            and q.n[q.n[c]["parent"]]["event"]
            and (q.n[q.n[c]["parent"]]["parent"] is None or g.inside(i, q.n[q.n[c]["parent"]]["parent"]))
        )
    )
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the artist gets a task", bool(art)),
        ("e", "the customer gets the picture by email", bool(m)),
        ("e", "waits for the customer's email itself", bool(rep)),
        (
            "e",
            "an agent or a person reads what they wrote",
            bool(rep) and any(i in g.after(rep) for i in q.reads() if i not in ship and i not in art),
        ),
        ("e", "Stripe pays the refund", bool(ref)),
        one(q),
        (
            "b",
            "changes go back to the artist and give a new picture",
            bool(art and rep) and all(set(art) & g.after(i) for i in rep if i in q.A) and bool(set(m) & g.after(art)),
        ),
        ("b", "it ships only after a reply", bool(ship and rep) and g.always(rep, ship)),
        (
            "b",
            "they can cancel while the artist paints and while we wait",
            bool(can and art and rep)
            and any(all(cover(c, i) or i == q.n[c]["on"] for i in art + rep) for c in can)
            or (bool(art and rep) and all(any(cover(c, i) for c in can) for i in art + rep)),
        ),
        (
            "b",
            "a cancel gives a refund and stops the rest",
            bool(can and ref)
            and all(set(ref) & g.after(c) for c in can)
            and all(q.n[c]["stops"] for c in can)
            and (not set(art + ship) & g.after(ref)),
        ),
        ("b", "no refund without a cancel", bool(can and ref) and g.always(can, ref)),
        ("d", "the artist sees the photo", bool(art) and all(shows(q, i, "photo|picture|image") for i in art)),
    ]


KEYS = dict(book=book, van=van, flight=flight, outage=outage, tavolo=tavolo, pallet=pallet, portrait=portrait)
