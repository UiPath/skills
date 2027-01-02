"""What a user needs from seven more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re

from .process import AI, APP, PERSON, ROBOT, dur, io
from .needs_2 import one

NL = r"\b(the|and|send|wait|reject\w*|approve\w*|check|read|until|after|when|not|decision|end|done|review|results?|advice|write|fill|sample|website submits|received|abnormal|normal|doctor|animal)\b"


def shows(q, i, what):
    return any(
        re.search(what, m, re.I)
        for m in re.findall(r'\{[^{}]*"direction":\s*"(?:input|inOut)"[^{}]*\}', q.n[i]["xml"].replace("&quot;", '"'))
    )


def market(q):
    g = q.g
    rob = q.F(ROBOT, "plan|stall")
    hu = q.F(PERSON)
    sl = q.F(APP, "slack|channel|post")
    m = [i for i in q.F(APP, "mail|stallholder|spot|tell") if i not in sl]
    er = [e for i in rob for e in q.errs(i)]
    tm = [q.n[i]["timer"] or "" for i in g.starts]
    return [
        ("e", "the robot StallPlan makes the plan", bool(rob)),
        ("e", "the plan goes to Slack", bool(sl)),
        ("e", "the stallholders get an email", bool(m)),
        ("e", "somebody in the office gets a task when the robot fails", bool(hu)),
        ("e", "a schedule starts it", any(q.n[i]["ev"] == "timer" for i in g.starts)),
        (
            "b",
            "no market day or hour is made up",
            bool(g.starts)
            and (
                not any(
                    re.search(
                        r"\d|monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend|weekday",
                        q.n[i]["name"],
                        re.I,
                    )
                    for i in g.starts
                )
            )
            and all(re.search("P1D|^$", t) for t in tm),
        ),
        (
            "b",
            "the task comes only after the robot failed",
            bool(er and hu) and all(set(hu) & g.after(e) for e in er) and bool(set(sl) & g.reach(rob, er)),
        ),
        (
            "b",
            "after the task it goes on with Slack and the emails",
            bool(hu and sl and m) and all(set(sl) & g.after(i) and set(m) & g.after(i) for i in hu),
        ),
        (
            "b",
            "one email per stallholder",
            bool(m) and all(q.n[i]["loop"] or any(q.n[u]["loop"] for u in g.up(i)) or i in g.after(i) for i in m),
        ),
    ]


def vet(q):
    g = q.g
    hu = q.F(PERSON)
    doc = [
        i for i in hu if re.search("arts|advies|beoordeel", re.sub("dierenarts", "", q.n[i]["name"], flags=re.I), re.I)
    ]
    lab = [i for i in hu if i not in doc]
    m = q.F(APP, "mail|stuur|uitslag|dierenarts|informeer|bericht")
    inp = io(q, "input").lower()
    nm = [re.sub(r"\([^)]*\)", "", x["name"]) for x in q.n.values() if x["name"]]
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the lab worker gets a task", bool(lab)),
        ("e", "the doctor gets a task", bool(doc)),
        ("e", "the vet gets an email", bool(m)),
        one(q),
        (
            "b",
            "animal, kind and email come in",
            bool(re.search("dier|naam|monster|animal|name|sample", inp))
            and bool(re.search("soort|monster|species|kind|type|sample", inp))
            and bool(re.search("mail|monster|sample", inp)),
        ),
        ("b", "the test comes first", g.always(lab, doc + m)),
        ("b", "a normal result goes out with no doctor", bool(set(m) & g.reach(lab, doc))),
        (
            "b",
            "the advice is written before the email",
            bool(doc and m) and all(set(m) & g.after(i) for i in doc) and (not set(doc) & g.after(m)),
        ),
        (
            "d",
            "the lab worker can fill in the result",
            bool(lab) and all(q.field(i) or re.search("afwijk", q.n[i]["xml"], re.I) for i in lab),
        ),
        ("d", "the doctor can write the advice", bool(doc) and all(q.field(i) for i in doc)),
        ("b", "the names are in Dutch", not [x for x in nm if re.search(NL, x, re.I)]),
    ]


def hall(q):
    g = q.g
    hu = q.F(PERSON)
    care = [i for i in hu if re.search("caretaker", q.n[i]["name"], re.I)]
    may = [i for i in hu if i not in care]
    cal = q.F(APP, "calendar")
    m = [i for i in q.F(APP, "mail|tell|inform|notif|confirm|let") if i not in cal]
    no = [i for i in m if not set(cal) & g.reach(g.starts, [i]) or not set([i]) & g.after(cal)]
    yes = [i for i in m if i in g.after(cal) or set(cal) & g.after(i)]
    no = [i for i in m if i not in yes]
    inp = io(q, "input").lower()
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the caretaker gets a task", bool(care)),
        ("e", "the mayor's office gets a task", bool(may)),
        ("e", "Google Calendar keeps it", bool(cal)),
        ("e", "the person gets an email", bool(m)),
        one(q),
        (
            "b",
            "date, purpose and email come in",
            "date" in inp and "mail" in inp and bool(re.search("for|purpose|reason|occasion|event|use", inp)),
        ),
        ("b", "the caretaker goes first", g.always(care, may)),
        (
            "b",
            "a no from the caretaker ends it before the mayor",
            bool(care and no) and bool(set(no) & g.reach(care, may)),
        ),
        (
            "b",
            "a no from either reaches the person and not the calendar",
            bool(no and care and may)
            and all(set(no) & g.after(i) for i in care + may)
            and (not set(cal) & g.after(no)),
        ),
        ("b", "the calendar needs both", g.always(care, cal) and g.always(may, cal)),
        ("d", "both can leave a comment", bool(care and may) and all(q.field(i) for i in hu)),
        (
            "d",
            "the mayor sees what the caretaker wrote",
            bool(may) and all(shows(q, i, "comment|caretaker|note|remark") for i in may),
        ),
    ]


def fridge(q):
    g = q.g
    api = q.F("UnifiedHttpRequest")
    hu = q.F(PERSON)
    t = [i for i in q.t(1 / 48) if q.n[i]["on"] and (q.n[i]["on"] in hu or any(g.inside(h, q.n[i]["on"]) for h in hu))]
    tm = q.F(APP, "teams|pharmacist")
    tm = [i for i in tm if i not in api]
    return [
        ("e", "the temperature is asked with an HTTP request", bool(api)),
        ("e", "the technician gets a task", bool(hu)),
        ("e", "Teams tells the pharmacist", bool(tm)),
        (
            "b",
            "runs every 15 minutes",
            bool(g.starts) and any(re.search(r"PT15M|0/15|\*/15", q.n[i]["timer"] or "") for i in g.starts),
        ),
        ("b", "the address is in the request", "api.coldwatch.io/v2/temperature" in g.xml),
        (
            "b",
            "only above 8 degrees",
            bool(re.search(r"(>=?|<=?|&[lg]t;=?)\s*8(\.0)?\b", g.conds())) and bool(set(g.ends()) & g.reach(api, hu)),
        ),
        (
            "b",
            "the pharmacist hears after half an hour",
            bool(t and tm) and all(set(tm) & g.after(i) for i in t) and g.always(t, tm),
        ),
        ("b", "the task stays open meanwhile", bool(t) and all(not q.n[i]["stops"] for i in t)),
    ]


def fines(q):
    g = q.g
    plate = q.F(ROBOT, "plate|own(er|s)|look")
    let = [i for i in q.F(ROBOT, "letter|print") if i not in plate]
    hu = q.F(PERSON)
    er = [e for i in plate for e in q.errs(i)]
    er = [e for e in er if q.n[e]["k"] == "boundaryEvent"] or er
    x = " ".join(q.n[i]["xml"] for i in plate)
    built = bool(re.search("retr", x, re.I)) and bool(re.search(r"\b3\b", x))
    loop = any(i in g.after(i) for i in plate) and bool(re.search(r"(<=?|>=?|==+)\s*[34]\b", g.conds()))
    return [
        ("e", "a new item on the queue starts it", q.start(name="queue") or bool(re.search("QueueItemAdded", g.xml))),
        ("e", "the robot PlateLookup looks up the owner", bool(plate)),
        ("e", "the robot LetterPrint prints", bool(let)),
        ("e", "a clerk gets a task", bool(hu)),
        one(q),
        ("b", "three more tries", built or loop),
        ("b", "five minutes in between", bool(re.search("PT5M|PT300S", g.xml))),
        (
            "b",
            "the clerk comes in only when all tries failed",
            bool(er and hu) and all(set(hu) & g.after(e) for e in er) and bool(set(let) & g.reach(plate, hu)),
        ),
        ("b", "the letter follows either way", bool(hu and let) and all(set(let) & g.after(i) for i in hu)),
        ("d", "the clerk can fill in the name and address", bool(hu) and all(q.field(i) for i in hu)),
    ]


def trial(q):
    g = q.g
    m = q.F(APP, "mail|help|ask")
    cl = [i for i in q.F(APP, "close|end|cancel|stop") if i not in m]
    hu = q.F(PERSON)
    buy = [
        i
        for i, x in q.n.items()
        if i in q.A
        and (
            x["ev"] in ("message", "signal")
            and i not in g.starts
            or x["type"] == "Intsvc.WaitForEvent"
            or ("Wait for connector" in x["name"] and i not in g.starts)
        )
    ]
    mail_t = [i for i in q.t(10) if set(m) & g.after(i)]
    end = [i for i in q.timers if set(cl) & g.after(i)]
    d = [dur(q.timers[i]) for i in end]
    return [
        ("e", "a new trial in Chargebee starts it", q.start(conn=True)),
        ("e", "the purchase is waited for", bool(buy)),
        ("e", "an email asks if they need help", bool(m)),
        ("e", "the trial is closed in Chargebee", bool(cl)),
        ("e", "customer success gets a task", bool(hu)),
        one(q),
        ("b", "the email goes out after 10 days", bool(mail_t) and g.always(mail_t, m)),
        (
            "b",
            "the trial closes after 14 days in all",
            any(
                (
                    x is not None and (abs(x - 14) < 0.1 or (abs(x - 4) < 0.1 and i in g.after(mail_t)))
                    for i, x in zip(end, d)
                )
            ),
        ),
        (
            "b",
            "a purchase leads to the call",
            bool(buy and hu) and any(set(hu) & g.after(b) for b in buy) and g.always(buy, hu),
        ),
        ("b", "a purchase can come before the tenth day too", bool(buy) and bool(set(buy) & g.reach(g.starts, m))),
        ("b", "after the call no email and no closing", bool(hu) and (not set(m + cl) & g.after(hu))),
        ("b", "a closed trial gets no call", bool(cl) and (not set(hu) & g.after(cl))),
    ]


def translate(q):
    g = q.g
    ai = q.F(AI)
    hu = q.F(PERSON)
    inp = io(q, "input").lower()
    out = io(q, "output").lower()
    return [
        ("e", "other processes can call it", q.called()),
        ("e", "an agent translates", bool(ai)),
        ("e", "an editor gets a task", bool(hu)),
        one(q),
        ("b", "text and language come in", "text" in inp and "lang" in inp),
        (
            "b",
            "English goes straight back",
            bool(set(g.ends()) & g.reach(g.starts, ai + hu)) and bool(re.search('english|"en"', g.conds(), re.I)),
        ),
        (
            "b",
            "the editor only sees unsure ones",
            g.always(ai, hu) and bool(set(g.ends()) & g.reach(ai, hu)) and bool(re.search(r"(0?\.9|90)\b", g.conds())),
        ),
        ("d", "the editor can correct the translation", bool(hu) and all(q.field(i) for i in hu)),
        ("d", "the editor sees the text or the translation", bool(hu) and all(shows(q, i, "text|transl") for i in hu)),
        (
            "d",
            "gives back the text and whether a person looked",
            bool(re.search("text|transl|english", out)) and len(out.split()) >= 2,
        ),
    ]


KEYS = dict(market=market, vet=vet, hall=hall, fridge=fridge, fines=fines, trial=trial, translate=translate)
