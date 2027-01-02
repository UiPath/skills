"""What a user needs from seventeen long requests with several things at once.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import html
import re
from html import unescape

from .process import AI, APP, CALC, PERSON, ROBOT, WORK, dur, io, on_day


def counted(q, t, act):
    """one timer in a loop with a counter: how many times it runs out and `act` follows, before the loop takes the other way; None when it is not such a loop"""
    g = q.g
    if t not in g.after(t):
        return None
    for f in g.flows:
        m = re.search(r"vars\.(\w+)\s*(<=?)\s*(\d+)\s*$", f["cond"])
        if not m or f["a"] not in g.after(t):
            continue
        v, le, cap = (m[1], m[2] == "<=", int(m[3]))
        src = lambda i: re.search('name="%s"[^>]*source="([^"]*)"' % v, q.n[i]["xml"]) or re.search('source="([^"]*)"[^>]*var="%s"' % v, q.n[i]["xml"])
        sets = {i: src(i)[1] for i in q.A if i in q.n and src(i)}
        init = [int(x) for x in (re.sub(r"\D", "", y) for y in sets.values() if re.fullmatch(r"=js:\d+", y))]
        inc = [i for i, y in sets.items() if re.search(r"\+ ?1\)?$", y)]
        if len(init) > 1 or len(inc) != 1:
            continue
        n, before, times = ((init or [0])[0], inc[0] in g.after(t, [f["a"]]), 0)
        if not before and inc[0] not in g.reach([f["b"]], [t]) or not set(act) & g.reach([f["b"]], [t]):
            continue
        while times < 99:
            n += before
            if not (n <= cap if le else n < cap):
                return times
            times += 1
            n += not before
    return None


def lease(q):
    g = q.g
    wait = [
        i
        for i in g.find(
            None,
            None,
            f=lambda x: x["type"] == "Intsvc.WaitForEvent"
            or ("Wait for connector" in x["name"] and x["k"] != "startEvent"),
        )
        if i in q.A
    ]
    sign = q.F(APP, "docusign|sign|contract")
    sign = [i for i in sign if not re.search("final|inspect|tenant details", q.n[i]["name"], re.I)]
    insp = q.F(WORK, "inspect")
    ppl = q.F(PERSON)
    ask = q.F(APP, "tenant|renew|stay|ask|remind|chase|follow")
    d = [dur(x) for x in q.timers.values() if dur(x) is not None]
    c = [x for x in q.timers.values() if x and x.startswith("R")]
    near = lambda v: sum(abs(x - v) < 0.1 for x in d)
    cyc14 = any(abs((dur(x) or 0) - 14) < 0.1 for x in c)
    loop = any(counted(q, t, ask) == 2 for t in q.t(14))
    judge = [i for i in q.reads() if not re.search("contract", q.n[i]["name"], re.I)]
    nxt = [b for w in wait for b in q.next(w)]
    return [
        ("e", "starts when the property system emails", q.start(conn=True)),
        (
            "e",
            "the PDF is read by document extraction or an agent, before the tenant is asked",
            any(set(ask) & g.after(i) for i in q.F("IXP|" + AI)),
        ),
        ("e", "waits for the tenant's email itself", bool(wait)),
        (
            "e",
            "what the tenant wrote is read by an agent or a person",
            bool(wait) and any(set(sign) & g.after(i) for i in set(judge) & g.reach(nxt)),
        ),
        ("e", "the inspection is booked in Outlook", bool(q.F(APP, "inspect"))),
        (
            "b",
            "chases after two weeks and again after four",
            cyc14 or loop or (near(14) >= 1 and near(28) >= 1) or (near(14) >= 2),
        ),
        (
            "b",
            "no answer after six weeks leads to the inspection, never to a contract",
            (loop or near(42) > 0 or near(14) >= 3 or (near(28) >= 1 and near(14) >= 2) or (cyc14 and near(42) > 0))
            and any(
                set(insp) & g.after(t) and (not set(sign) & q.plain(t))
                for t in q.timers
                if q.n[t]["stops"] or q.n[t]["k"] == "intermediateCatchEvent"
            ),
        ),
        (
            "b",
            "the 3% is worked out",
            bool(q.F(CALC, None, xml=r"1\.03|3 ?%|rent")) or bool(q.F(None, "3 ?%|new rent|raise|increase")),
        ),
        (
            "b",
            "someone in lettings looks at the contract before it goes out",
            g.always([i for i in ppl if re.search("letting|contract|lease", q.n[i]["name"], re.I)], sign),
        ),
        ("b", "a tenant who stays gets no inspection", bool(sign and insp) and (not set(insp) & g.after(sign))),
    ]


def refund(q):
    g = q.g
    pay = q.F(APP, "stripe|pay|refund|money", f=lambda x: not re.search("mail|tell|notif|inform|let ", x["name"], re.I))
    H = [i for i in q.F(PERSON) if not i in g.after(pay)]
    dr = [i for i in H if re.search("director", q.n[i]["name"], re.I)]
    team = [i for i in H if i not in dr]
    m = [i for i in q.F(APP) if i not in pay]
    c = g.conds()
    return [
        ("e", "the website calls it", q.called()),
        ("e", "pays through Stripe", bool(pay)),
        ("e", "two people's steps: Sandra's team and the finance director", len(dr) == 1 and len(team) == 1),
        (
            "b",
            "the limit is 100, not the 50 the user took back",
            bool(re.search(r"(?<!\d)100(?!\d)", c)) and (not re.search(r"(?<!\d)50(?!\d)", c)),
        ),
        ("b", "small refunds are paid without anybody looking", bool(set(pay) & g.reach(g.starts, H))),
        (
            "b",
            "the director comes in over 1000, and only after the team",
            bool(re.search(r"(?<!\d)1000(?!\d)", c))
            and bool(set(dr) & g.after(team))
            and (not set(team) & g.after(dr)),
        ),
        ("b", "a no from either means no payment", bool(H) and all(set(g.ends()) & g.reach(q.next(i), pay) for i in H)),
        ("d", "whoever says no can write why", bool(H) and all(q.field(i) for i in H)),
        ("b", "every way through sends the customer an email", g.always(m, g.ends())),
        ("b", "never two emails", bool(m) and (not any(set(m) & g.after(i) for i in m))),
    ]


def payslips(q):
    g = q.g
    loops = [i for i, x in q.n.items() if x["loop"]]
    inl = lambda i: any(g.inside(i, l) for l in loops)
    H = q.F(PERSON)
    mg = [i for i in H if inl(i)]
    ok = [i for i in H if not inl(i)]
    calc = [i for i in q.F(CALC, None, k="script") if inl(i)]
    bank = q.F(ROBOT, "bank")
    hr = q.F(APP, r"\bHR\b")
    return [
        ("e", "the robot BankUpload sends the file", bool(bank)),
        ("e", "the hours come from Kronos", bool(q.F(WORK, "hours|kronos"))),
        ("e", "pay is worked out by a script, per person", bool(calc)),
        ("e", "the manager and Ines each get a task", bool(mg) and bool(ok)),
        (
            "b",
            "runs on the 25th of each month at 7:00 UTC",
            on_day(q, 25, 7),
        ),
        (
            "b",
            "one missing entry does not hold up the others",
            bool(mg) and all(any(q.n[l]["loop"] == "par" for l in loops if g.inside(i, l)) for i in mg),
        ),
        ("d", "the manager can type the hours in", bool(mg) and all(q.field(i) for i in mg)),
        ("d", "missing hours are really tested for", bool(mg) and (not q.fake_empty())),
        (
            "b",
            "pay is still worked out after the manager filled the hours in",
            bool(calc) and any(set(calc) & g.after(i) for i in mg),
        ),
        ("b", "nothing reaches the bank before Ines signs off", g.always(ok, bank)),
        (
            "b",
            "a no from Ines sends HR an email and nothing to the bank",
            bool(hr and bank)
            and (not set(bank) & g.after(hr))
            and (not set(hr) & g.after(bank))
            and any(set(hr) & g.after(i) for i in ok),
        ),
    ]


def _beside(g, t, work):
    """The wait and the task each have a branch of their own, so the wait never stops the task."""
    return any(
        t in g.reach([a]) and not set(work) & g.reach([a]) and set(work) & g.reach([b]) and t not in g.reach([b])
        for i, x in g.n.items()
        if x["k"] == "parallelGateway"
        for a in g.e.get(i, ())
        for b in g.e.get(i, ())
    )


def _unless_done(q, t, work, act):
    """After this wait the step runs only when what the task gives says that it isn't done."""
    g = q.g
    gives = {v for i in work for v in re.findall(r'\bvar="(\w+)"', q.n[i]["xml"])}
    still_open = r"!==? *true|=== *false|== *false|!\(? *vars|== *null|== *undefined"
    for f in g.flows:
        if f["a"] in g.after(t) and gives & set(re.findall(r"vars\.(\w+)", f["cond"])) and re.search(still_open, f["cond"]):
            others = [o["b"] for o in g.flows if o["a"] == f["a"] and o is not f]
            if set(act) & g.reach([f["b"]]) and not set(act) & (g.after(t, [f["a"]]) | g.reach(others)):
                return True
    return False


def clinic(q):
    g = q.g
    ai = q.F(AI)
    nurse = q.F(PERSON, "nurse|call")
    page = q.F(APP, "page|pager|doctor|on.?call")
    tick = q.F(APP, "zendesk|ticket")
    tm = [t for t in q.t(10 / 1440) if q.n[t]["on"] in nurse + [u for i in nurse for u in g.up(i)]]
    beside = [t for t in q.t(10 / 1440) if t not in tm and _beside(g, t, nurse)]
    return [
        ("e", "the site sends the message in", q.called()),
        ("e", "an agent works out what the message is about", bool(ai) and g.always(ai, nurse + tick)),
        ("e", "the nurse gets a task", bool(nurse)),
        ("e", "PagerDuty pages the doctor", bool(page)),
        ("e", "the rest becomes a Zendesk ticket", bool(tick)),
        (
            "b",
            "urgent and other messages part ways",
            bool(nurse and tick)
            and bool(set(nurse) & g.reach(g.starts, tick))
            and bool(set(tick) & g.reach(g.starts, nurse)),
        ),
        ("b", "the doctor is paged after 10 minutes", any(set(page) & g.after(t) for t in tm) or any(_unless_done(q, t, nurse, page) for t in beside)),
        ("b", "the nurse can still finish it", bool(tm + beside) and all(not q.n[t]["stops"] for t in tm)),
        (
            "b",
            "no agent answers the patient",
            not [
                i
                for i in q.F(AI)
                if re.search("answer|reply|respon|advi|draft", re.sub(r"\b(no|not|without|never)\b.*", "", q.n[i]["name"], flags=re.I), re.I)
            ],
        ),
    ]


def trip(q):
    g = q.g
    no = "cancel|undo|release|refund|void"
    bk = lambda w: [
        i for i in q.F(WORK, w) if not re.search(no + "|mail|tell|notif|itiner|inform", q.n[i]["name"], re.I)
    ]
    cn = lambda w: [i for i in q.F(WORK, w) if re.search(no, q.n[i]["name"], re.I)]
    F, H, C = (bk("flight|amadeus"), bk("hotel|booking"), bk(r"\bcar\b(?!d)|hertz"))
    xF = cn("flight|amadeus")
    xH = [i for i in cn("hotel|booking") if i not in xF]
    xC = [i for i in cn(r"\bcar\b(?!d)|hertz") if i not in xF + xH]
    pay = q.F(APP, "charge|stripe|card")
    it = q.F(APP, "itinerary")
    told = [i for i in q.msgs() if i not in it]
    comp = [i for i, x in q.n.items() if x["ev"] == "compensate"]
    h = lambda S: [e for i in S for e in q.errs(i)]
    hit = lambda S, x: bool(S) and bool(h(S)) and (bool(set(x) & g.after(h(S))) or len(comp) > 1)
    return [
        ("e", "flight, hotel and car are each reserved", bool(F and H and C)),
        ("e", "Stripe charges the card", bool(pay)),
        ("e", "the itinerary goes out by email", bool(it)),
        ("b", "when the car fails, flight and hotel are cancelled", hit(C, xF) and hit(C, xH)),
        ("b", "when the hotel fails, the flight is cancelled", hit(H, xF)),
        (
            "b",
            "nothing is cancelled that was never reserved",
            bool(h(F) and h(H))
            and (not set(xF) & q.plain(h(F)))
            and (not set(xH) & q.plain(h(H)))
            and (not set(xC) & q.plain(h(C))),
        ),
        (
            "b",
            "the customer hears about each failure",
            all(S and h(S) and set(told) & g.after(h(S)) for S in (F, H, C)),
        ),
        ("b", "the card is charged only once all three are fine", all(g.always(S, pay) for S in (F, H, C))),
        (
            "b",
            "a failed trip is never charged",
            bool(pay) and all(h(S) and (not set(pay) & g.after(h(S))) for S in (F, H, C)),
        ),
        ("b", "the itinerary comes after the charge", g.always(pay, it)),
    ]


def joiner(q):
    g = q.g
    T = PERSON + "|" + WORK
    loan = q.F(T, "loan|replace|spare|temporary")
    lap = [i for i in q.F(T, "laptop") if i not in loan]
    desk = q.F(T, "desk")
    wd = q.F(T, "workday")
    wel = q.F(APP, "welcome|day one|first.day|plan")
    wel = [i for i in wel if i not in wd]
    tm = [t for t in q.timers if set(loan) & g.after(t)]
    par = [i for i, x in q.n.items() if x["k"] == "parallelGateway"]
    return [
        ("e", "starts when DocuSign has the signature", q.start(conn=True)),
        ("e", "IT and facilities get tasks", bool(q.F(PERSON, "laptop")) and bool(q.F(PERSON, "desk"))),
        ("e", "the welcome goes out by email", bool(wel)),
        (
            "b",
            "laptop, desk and Workday start together",
            bool(par and lap and desk and wd)
            and (not any(set(b) & g.after(a) for a in (lap, desk, wd) for b in (lap, desk, wd) if a is not b)),
        ),
        (
            "b",
            "the welcome email waits for desk and Workday",
            bool(wel) and all(S and set(wel) & g.after(S) for S in (desk, wd)),
        ),
        ("b", "the welcome email does not wait for the laptop", bool(wel and lap) and (not set(wel) & g.after(lap))),
        ("b", "a loan laptop is handed out when time is up", bool(loan and tm)),
        (
            "b",
            "that time is three days before their first day, not a made-up wait",
            bool(tm)
            and all(
                q.from_date(t)
                or (
                    dur(q.timers[t]) == 1
                    and any(
                        re.search("day|date", q.n[i]["name"], re.I) and i in g.after(t) and (t in g.after(i))
                        for i in q.F(CALC)
                    )
                )
                for t in tm
            ),
        ),
        (
            "b",
            "no loan laptop when the real one came",
            bool(loan and lap) and bool(set(g.ends()) & g.reach(q.next(lap[0]), loan + tm)),
        ),
    ]


def delivery(q):
    g = q.g
    rd = q.F("IXP|" + AI, "read|extract|note")
    sap = [i for i in q.F(WORK, "sap|order|receipt|goods") if not re.search(r"^(?!.*\bsap\b).*\b(back|return)", q.n[i]["name"], re.I)]
    gr = [i for i in sap if re.search("receipt|post|book", q.n[i]["name"], re.I)]
    H = q.F(PERSON)
    st = q.F("SetTransactionStatus")
    po = q.F("Postpone")
    eh = lambda S: [e for i in S for e in q.errs(i)]
    bad = [i for i in st if re.search("fail", q.n[i]["name"] + q.n[i]["xml"], re.I)]
    return [
        ("e", "starts for each note on the queue", q.start(name="queue")),
        ("e", "the PDF is read by document extraction", bool(q.F("IXP"))),
        ("e", "the order comes from SAP and the receipt goes there", bool(gr) and len(sap) > len(gr)),
        ("e", "someone in the warehouse gets a task", bool(H)),
        ("e", "the note is marked on the queue", bool(st)),
        ("e", "the note goes back on the queue for later", bool(po)),
        ("b", "a matching note needs nobody", bool(set(gr) & g.reach(g.starts, H))),
        (
            "b",
            "goods can be sent back without a receipt",
            bool(H) and bool(set(g.ends()) & g.reach([b for i in H for b in q.next(i)], gr)),
        ),
        (
            "b",
            "a note we cannot read is marked failed",
            bool(rd)
            and any(set(bad or st) & g.after(e) for e in eh(rd))
            or (bool(rd and bad) and any(set(bad) & g.reach([b], sap) for i in rd for b in q.next(i))),
        ),
        (
            "b",
            "when SAP is down, the note waits instead of failing, at every SAP step",
            bool(sap and po) and all(q.errs(i) and set(po) & g.after(q.errs(i)) for i in sap),
        ),
        ("b", "no note is left without a status", g.always(st + po, g.ends())),
    ]


def sanctions(q):
    g = q.g
    H = q.F(PERSON)
    api = q.F("UnifiedHttpRequest")
    outs = io(q, "output")
    tm = [t for t in q.t(1) if any(q.n[t]["on"] in [i] + g.up(i) for i in H)]
    return [
        ("e", "other processes can start it", q.called()),
        ("e", "the API is called with an HTTP request", bool(api)),
        ("e", "compliance gets a task", bool(H)),
        (
            "d",
            "gives back the result and the reason",
            bool(re.search("result|status|outcome|decision", outs, re.I)) and bool(re.search("reason", outs, re.I)),
        ),
        (
            "b",
            "compliance only sees the unsure ones",
            bool(H) and bool(set(g.ends()) & g.reach(g.starts, H)) and g.always(api, H),
        ),
        ("b", "compliance has 24 hours, then it goes on without them", bool(tm) and all(q.n[t]["stops"] for t in tm)),
        (
            "b",
            "out of time means blocked",
            any(re.search("blocked", q.n[i]["xml"], re.I) for t in tm for i in g.after(t)),
        ),
    ]


def claims(q):
    g = q.g
    ai = q.F("AsyncExecution$")
    H = q.F(PERSON)
    case = q.F("StartCaseMgmtProcessAsync")
    small = q.F("StartAgenticProcess$")
    wr = [i for i in q.F(APP) if re.search("payout|pay|amount|guidewire|write|update", q.n[i]["name"], re.I)]
    c = g.conds()
    anyc = q.F("StartCaseMgmt")
    anys = q.F("StartAgenticProcess")
    return [
        ("e", "starts from Guidewire", q.start(conn=True)),
        ("e", "the CrewAI agent runs outside UiPath", bool(ai)),
        ("e", "investigators get a task", bool(H)),
        ("e", "the Major Loss case is started without waiting", bool(case)),
        ("e", "Small Claims runs and is waited for", bool(small)),
        ("b", "the score comes first", g.always(q.F(AI), H + anyc + anys)),
        (
            "b",
            "80 itself counts as high",
            bool(re.search(r">=\s*80(?!\d)|<\s*80(?!\d)|>\s*79(?!\d)", c))
            and (not re.search(r"(?<![=])>\s*80(?!\d)|<=\s*80(?!\d)", c)),
        ),
        (
            "b",
            "the size is only looked at after the investigators, who may close it",
            bool(H)
            and bool(set(anyc) & g.after(H))
            and bool(set(anys) & g.after(H))
            and bool(set(g.ends()) & g.reach([b for i in H for b in q.next(i)], anyc + anys)),
        ),
        ("b", "the line is at 20,000", bool(re.search(r">\s*20[ _,.]?000(?!\d)|<=\s*20[ _,.]?000(?!\d)", c))),
        (
            "b",
            "what Small Claims paid is written on the claim",
            bool(wr) and bool(anys) and bool(set(wr) & g.after(anys)) and (not set(wr) & g.after(anyc)),
        ),
    ]


def catering(q):
    g = q.g
    pay = q.F(APP, "half|50|charge|stripe|fee")
    inv = [i for i in q.F(APP, "invoice") if i not in pay]
    quote = q.F(APP, "quote")
    buy = [
        i
        for i in q.F(PERSON + "|" + WORK + "|^bpmn:", r"\b(buy|food|purchase|ingredients)\b")
        if i not in pay + inv + quote and not re.search("cancel", q.n[i]["name"], re.I)
    ]
    ev = [
        i
        for i, x in q.n.items()
        if x["ev"] == "message"
        and (
            x["k"] == "boundaryEvent" or (x["k"] == "startEvent" and x["parent"]) or x["k"] == "intermediateCatchEvent"
        )
        and (i in q.A)
    ]
    ch = [i for i in ev if set(quote) & g.reach(q.next(i), buy)]
    ca = [i for i in ev if i not in ch and re.search("cancel", q.n[i]["name"], re.I)]
    late = [i for i in ca if set(pay) & g.after(i)]

    def splits(i: str) -> bool:
        """One cancellation for both: it looks up an answer that says whether the food is bought by then."""
        fixed = {(v, x, True) for s in g.after(buy) for v, x in g.sets.get(s, {}).items() if x}
        old = {x for facts in g.states.get(q.n[i]["on"], ()) for x in facts if x[2] and x[0] in {v for v, _, _ in fixed} and x not in fixed}
        return bool(fixed and old) and not set(pay) & g.after(i, given=old) and not set(g.ends()) & g.after(i, pay, given=fixed)

    free = [i for i in ca if not set(pay) & g.after(i) or splits(i)]
    tb = [t for t in q.timers if set(buy) & g.after(t)]
    ti = [t for t in q.timers if set(inv) & g.after(t) and t in g.after(buy)]
    again = lambda i: not q.n[i]["stops"] if q.n[i]["k"] != "intermediateCatchEvent" else i in g.after(i)
    region = lambda i: q.n[i]["on"] or (q.n[i]["parent"] and q.n[q.n[i]["parent"]]["parent"])
    # a task with the buttons "bought" and "Other" only counts when "bought" was pressed
    pressed = [
        (m[1], b, True)
        for i in buy
        for m in [re.search(r'source="=Action"[^>]*\bvar="(\w+)"', q.n[i]["xml"])]
        for b in re.findall(r'"name":\s*"([^"]*(?:bought|done|yes)[^"]*)"', unescape(q.n[i]["xml"]), re.I)
        if m and not re.search(r"\bnot\b", b, re.I)
    ]
    bought = g.after(buy, given=pressed) if len(pressed) == 1 else g.after(buy)
    # a stage that is over as soon as the food is bought: no step or wait comes after it in there
    closes = lambda stage: not [i for i in g.after(buy) if i in q.n and g.inside(i, stage) and (q.n[i]["type"] or i in q.timers)]
    return [
        ("e", "the website starts it", q.called()),
        ("e", "quote and invoice go out by email", bool(quote and inv)),
        ("e", "Stripe charges the cancellation", bool(pay)),
        (
            "b",
            "the guest number can change again and again, with a new quote each time",
            bool(ch) and any(again(i) for i in ch),
        ),
        (
            "b",
            "no change once the food is bought",
            bool(ch and buy)
            and all(
                q.n[i]["k"] == "intermediateCatchEvent"
                and i not in bought
                or (
                    region(i)
                    and region(i) in q.n
                    and (not any(g.inside(b, region(i)) for b in buy) or closes(region(i)))
                    and (region(i) not in g.after(buy))
                )
                for i in ch
            ),
        ),
        (
            "b",
            "cancelling before that is free and ends it",
            bool(free) and all(q.n[i]["stops"] and (not set(buy + inv) & g.after(i)) for i in free),
        ),
        (
            "b",
            "cancelling later charges half and ends it",
            bool(late) and all(q.n[i]["stops"] and (not set(inv) & g.after(i)) for i in late),
        ),
        (
            "b",
            "the food is bought two days before the event, not after a made-up wait",
            bool(tb) and all(q.from_date(t) for t in tb),
        ),
        (
            "b",
            "the invoice goes out the day after the event, not after a made-up wait",
            bool(ti) and any(q.from_date(t) for t in ti),
        ),
    ]


EN = r"\b(the|send|wait|reject\w*|application|approve\w*|candidate|applicant|check|read|reply|until|after|when|not|timeout|every|days?|invite|confirmed|received|error|compare|review|book|add|decision|is|end|done|on)\b"


# "Einmal nachfassen", and the verb in two parts: "Fasse einmal per E-Mail nach"
FOLLOW_UP = r"nachfass|erinner|nachhak|\b(fass|hak|frag)\w*\b.*\bnach$"


def bewerbung(q):
    g = q.g
    H = q.F(PERSON)
    no = q.F(APP, "absage|ablehn")
    inv = q.F(
        APP,
        "termin|einlad|vorschlag",
        f=lambda x: not re.search("outlook|kalender|eintrag|" + FOLLOW_UP, x["name"], re.I),
    )
    cal = q.F(APP, "outlook|kalender|eintrag")
    nf = q.F(APP, FOLLOW_UP)
    # an email right after five days is the follow-up, whatever it is called
    nf += [i for t in q.t(5) for i in g.e.get(t, ()) if i in q.F(APP) and i not in nf + no + cal]
    t5 = [t for t in q.t(5) if set(nf) & g.after(t)]
    t10 = [
        t
        for t in q.timers
        if dur(q.timers[t])
        and (abs(dur(q.timers[t]) - 10) < 0.1 or (abs(dur(q.timers[t]) - 5) < 0.1 and t in g.after(t5)))
    ]
    wait = [
        i
        for i in g.find(
            None,
            None,
            f=lambda x: x["type"] == "Intsvc.WaitForEvent"
            or ("Wait for connector" in x["name"] and x["k"] != "startEvent"),
        )
        if i in q.A
    ]
    clean = lambda s: re.sub(r"\([^)]*\)", "", s)
    step = [clean(x["name"]) for x in q.n.values() if x["name"] and x["ev"] is None and ("Gateway" not in x["k"])]
    evs = [clean(x["name"]) for x in q.n.values() if x["name"] and x["ev"]]
    return [
        ("e", "starts from SmartRecruiters", q.start(conn=True)),
        ("e", "an agent compares and writes the assessment", bool(q.F(AI)) and g.always(q.F(AI), H)),
        ("e", "HR gets a task", bool(H)),
        ("e", "waits for the person's answer by email", bool(wait)),
        ("e", "the date goes into Outlook", bool(cal)),
        ("b", "HR decides before any invitation or rejection", g.always(H, inv) and g.always(H, no)),
        (
            "b",
            "one follow-up after five days, not one every five days",
            bool(t5) and (not any(q.timers[t].startswith("R") for t in t5)),
        ),
        (
            "b",
            "ten days without an answer ends it, with nothing in the calendar",
            bool(t10)
            and any(
                not set(cal) & g.after(t) and (q.n[t]["stops"] or q.n[t]["k"] == "intermediateCatchEvent") for t in t10
            ),
        ),
        (
            "b",
            "the step names are in German, as the request is",
            bool(step) and (not [x for x in step if re.search(EN, x, re.I)]),
        ),
        ("b", "the names of the events are in German too", not [x for x in evs if re.search(EN, x, re.I)]),
    ]


def quotes(q):
    g = q.g
    api = q.F("UnifiedHttpRequest")
    loops = [i for i, x in q.n.items() if x["loop"] and any(g.inside(a, i) for a in api)]
    pick = [
        i
        for i in q.F(CALC, None)
        if any(i in g.after(a) for a in api)
        and (not any(g.inside(i, l) for l in loops))
        and re.search("cheap|lowest|best|pick|price|choose|compare", q.n[i]["name"], re.I)
    ]
    br = [i for i in q.F(APP) if i not in api]
    tm = q.t(2 / 24)
    eh = [e for a in api for e in q.errs(a)]
    return [
        ("e", "the broker's system calls it", q.called()),
        ("e", "each insurer gets its own HTTP request", bool(api and loops)),
        ("e", "a script picks the cheapest", bool(pick)),
        ("e", "the broker hears by email or message", bool(br)),
        ("b", "all insurers are asked at the same time", bool(loops) and all(q.n[l]["loop"] == "par" for l in loops)),
        ("b", "after two hours it goes on with the prices there are", any(set(pick) & g.after(t) for t in tm)),
        (
            "b",
            "one broken insurer does not stop the rest",
            bool(eh) and all(any(g.inside(e, l) for l in loops) and set(pick) & g.after(e) for e in eh),
        ),
        (
            "b",
            "no price at all is told to the broker instead",
            len(br) > 1 and any(not set(br) & g.after(i) for i in br) and bool(q.g.conds()),
        ),
    ]


def backup(q):
    g = q.g
    run = q.F(ROBOT, "ledger|backup")
    al = q.F(APP, "pager|alert|engineer|on.?call")
    rec = [i for i in q.F(APP, "record|log|write|line|save|backups|add|store|create") if i not in al]
    tm = q.t(2 / 24)
    # a timer that lets the robot run on leaves the line to what comes after the robot
    nx = [b for r in run for b in g.e.get(r, ()) if b not in tm] + [e for r in run for e in q.errs(r)]
    nx += [t for t in tm if q.n[t]["stops"]]
    allx = " ".join(q.n[r]["xml"] for r in run)
    m15 = q.t(15 / 1440)
    ds = " ".join(x["name"] + " " + x["xml"] for x in q.n.values()) + g.conds()
    wd = (
        any(re.search("MON-FRI|1-5|2-6", q.n[i]["timer"] or "", re.I) for i in g.starts)
        or len(g.starts) == 5
        or (
            bool(
                re.search(
                    "getUTCDay|getDay|weekday|week day|weekend|saturday|working day",
                    re.sub("<bpmn:startEvent.*?</bpmn:startEvent>", "", ds, flags=re.S),
                    re.I,
                )
            )
            and (
                not all(
                    re.search("weekday|weekend", q.n[i]["name"], re.I)
                    and len(g.find(None, "weekday|weekend|saturday")) == 1
                    for i in g.starts
                )
            )
        )
    )
    return [
        ("e", "the robot LedgerBackup runs", bool(run)),
        ("e", "PagerDuty alerts the engineer", bool(al)),
        ("e", "each night gets a record in Data Fabric", bool(rec)),
        ("b", "starts at 22:00 UTC", any(re.search(r"T22:00|\b0 22 ", q.n[i]["timer"] or "") for i in g.starts)),
        ("b", "only Monday to Friday", wd),
        ("b", "after two hours the engineer is alerted", any(set(al) & g.after(t) for t in tm)),
        (
            "b",
            "one more try, a quarter of an hour later",
            bool(re.search('maxRetryCount="1"[^>]*PT15M', allx))
            or (bool(m15) and any(set(run) & g.after(t) for t in m15)),
        ),
        (
            "b",
            "a failure for good alerts the engineer",
            bool(run) and all(q.errs(r) for r in run) and any(set(al) & g.after(q.errs(r)) for r in run),
        ),
        ("b", "good, bad or late, there is always a line", bool(run) and g.always(rec + [t for t in tm if not q.n[t]["stops"]], g.ends(), frm=nx)),
    ]


def grants(q):
    g = q.g
    loops = [i for i, x in q.n.items() if x["loop"]]
    inl = lambda i: any(g.inside(i, l) for l in loops)
    H = q.F(PERSON)
    pan = [i for i in H if inl(i)]
    ch = [i for i in H if not inl(i)]
    t4 = q.t(4)
    t7 = q.t(7) + q.t(3)
    avg = [i for i in q.F(CALC) if re.search("average|mean|score", q.n[i]["name"], re.I) and (not inl(i))]
    m = [i for i in q.F(APP) if not inl(i) and (not any(i in g.after(t) and i not in g.after(avg) for t in t4))]
    rem = [i for i in q.F(APP) if any(i in g.after(t) for t in t4)]
    c = g.conds()
    src = " " + " ".join(html.unescape(q.n[i]["xml"]) for i in q.F(CALC))
    return [
        ("e", "the portal calls it", q.called()),
        ("e", "each panel member gets a task", bool(pan)),
        ("e", "a script works out the average", bool(avg)),
        ("e", "the chair gets a task", bool(ch)),
        (
            "b",
            "they score at the same time, one task each",
            bool(pan) and all(any(q.n[l]["loop"] == "par" for l in loops if g.inside(i, l)) for i in pan),
        ),
        ("d", "each can enter a score", bool(pan) and all(q.field(i) for i in pan)),
        (
            "b",
            "a reminder after four days, and they can still score",
            bool(rem) and all(not q.n[t]["stops"] or set(pan) & g.after(t) for t in t4),
        ),
        (
            "b",
            "after a week it goes on with the scores there are",
            any(set(avg) & g.after(t) for t in t7 if q.n[t]["stops"] or q.n[t]["k"] == "intermediateCatchEvent"),
        ),
        (
            "b",
            "7 itself is a yes and 5 is for the chair",
            bool(re.search(r">=\s*7(?![\d.])|<\s*7(?![\d.])", c + src))
            and bool(re.search(r"<\s*5(?![\d.])|>=\s*5(?![\d.])", c + src)),
        ),
        (
            "b",
            "a clear yes or no does not go to the chair",
            bool(ch) and bool(set(g.ends()) & g.reach([b for a in avg for b in q.next(a)], ch)),
        ),
        ("b", "the applicant always gets an email", g.always(m, g.ends())),
    ]


def meters(q):
    g = q.g
    get = q.F(WORK, "file|reading|sftp|look|fetch|download|get|check")
    bulk = q.F("BulkAddQueueItems")
    add = q.F("QueueItem")
    m = [i for i in q.F(APP, "mail|team|tell|notif|alert") if i not in add]
    [i for i, x in q.n.items() if x["loop"]]
    lim = [
        t
        for t in q.timers
        if set(m) & g.after(t) and (dur(q.timers[t]) or 0) * 24 <= 2.01 or re.search("T03:00", q.timers[t] or "")
    ]
    return [
        ("e", "the file comes from SFTP", bool([i for i in get if i not in m + add])),
        ("e", "40,000 readings go on the queue in bulk, not one call each", bool(bulk) and len(add) == len(bulk)),
        ("e", "the network team gets an email", bool(m)),
        (
            "b",
            "runs every night at 1:00 UTC",
            any(re.search(r"T01:00.*P1D|\b0 0?1 ", q.n[i]["timer"] or "") for i in g.starts),
        ),
        ("b", "nobody waits for the robots", bool(add) and (not q.F("CreateAndWait"))),
        (
            "b",
            "looks again when the file is late",
            any(i in g.after(i) for i in get)
            or any(re.search("uipath:retry|:retry ", q.n[i]["xml"]) for i in get)
            or any(re.search("Wait for connector", x["name"]) for x in q.n.values()),
        ),
        ("b", "gives up at 3:00", bool(lim)),
        ("b", "without a file nothing goes on the queue", bool(m and add) and (not set(add) & g.after(m))),
        ("b", "a night with a file sends no email", bool(add) and bool(set(g.ends()) & g.reach(g.starts, m))),
    ]


def damages(q):
    g = q.g
    ai = q.F(AI)
    H = q.F(PERSON)
    qu = [
        i
        for i in H
        if re.search("quality|sampl|check|audit", q.n[i]["name"], re.I)
        and (not re.search("front", q.n[i]["name"], re.I))
    ]
    fo = [i for i in H if i not in qu]
    pay = [i for i in q.F(APP) if re.search("pay|adyen|transfer", q.n[i]["name"], re.I)]
    c = g.conds()
    eh = [e for i in ai for e in q.errs(i)]
    src = " ".join((x["name"] + " " + x["xml"] for i, x in q.n.items() if x["type"] and re.search(CALC, x["type"]))) + c
    return [
        ("e", "the app calls it", q.called()),
        ("e", "an agent decides first", bool(ai) and g.always(ai + eh, H)),
        ("e", "the front office gets a task", bool(fo)),
        ("e", "Adyen pays", bool(pay)),
        ("e", "the quality team gets a task", bool(qu)),
        (
            "b",
            "85 itself is sure enough, 300 itself is not small",
            bool(re.search(r">=\s*0?\.?85(?!\d)|<\s*0?\.?85(?!\d)", c))
            and bool(re.search(r"<\s*300(?!\d)|>=\s*300(?!\d)", c))
            or any(re.search("85", q.n[i]["name"]) and re.search("300", q.n[i]["name"]) for i in q.F(CALC)),
        ),
        ("b", "sure and small claims are paid without anybody", bool(pay) and bool(set(pay) & g.reach(g.starts, H))),
        (
            "d",
            "the front office sees what the agent thought",
            bool(fo)
            and any(
                set(re.findall(r"vars\.(\w+)", q.n[i]["xml"]))
                & set(re.findall(r'var="(\w+)"', " ".join(q.n[a]["xml"] for a in ai)))
                or len(re.findall(r'"direction":\s*"(?:input|inOut)"', q.n[i]["xml"])) > 1
                for i in fo
            ),
        ),
        ("b", "when the agent crashes, the front office decides", bool(eh) and bool(set(fo) & g.after(eh))),
        (
            "b",
            "a claim the front office refuses is not paid",
            bool(fo) and all(set(g.ends()) & g.reach(q.next(i), pay) for i in fo),
        ),
        (
            "b",
            "only some of them go to quality",
            bool(qu)
            and bool(re.search(r"twenty|1 in 20|\b20\b|0?\.05|5 ?%|sampl|random", src, re.I))
            and bool(set(g.ends()) & g.reach(g.starts, H)),
        ),
        ("b", "the guest does not wait for quality", bool(qu and pay) and (not set(pay) & g.after(qu))),
        ("b", "what the front office decided does not go to quality", bool(qu and fo) and (not set(qu) & q.plain(fo))),
    ]


def spend(q):
    g = q.g
    H = q.F(PERSON)
    loops = [i for i, x in q.n.items() if x["loop"]]
    inl = lambda i: any(g.inside(i, l) for l in loops)
    sup = q.F(APP, "supplier|vendor|order")
    req = [
        i
        for i in q.F(APP)
        if i not in sup
        and re.search("request|refus|reject|reason|tell|mail|inform|no", q.n[i]["name"], re.I)
        and (not re.search("get|read|list|fetch|look", q.n[i]["name"], re.I))
    ]
    t3 = [t for t in q.t(3) if set(H) & g.after(t)]
    mi = [l for l in loops if any(g.inside(i, l) for i in H)]
    drawn = [i for i in H if i in g.after(i) and (not any(g.inside(i, l) for l in mi))]
    stop = (
        lambda i: any(
            (x["k"] == "endEvent" and x["ev"] in ("error", "terminate") and (j in g.after(i)) for j, x in q.n.items())
        )
        or any("completionCondition" in q.n[l]["xml"] for l in mi)
        or (i in drawn and bool(set(req) & g.after(i)))
    )
    return [
        ("e", "starts from Coupa", q.start(conn=True)),
        ("e", "each approver gets a task", bool(H)),
        ("e", "requester and supplier get an email", bool(req and sup)),
        ("b", "as many approvers as the list has, not a fixed number", bool(mi or drawn)),
        ("b", "one after the other, in order", bool(mi or drawn) and all(q.n[l]["loop"] == "seq" for l in mi)),
        ("b", "a no stops it, and nobody else is asked", bool(H) and all(stop(i) for i in H)),
        ("d", "whoever says no can write why", bool(H) and all(q.field(i) for i in H)),
        (
            "b",
            "the person who asked hears about a no, and only then",
            bool(req and sup) and bool(set(req) & g.after(H)) and bool(set(sup) & g.reach(g.starts, req)),
        ),
        (
            "b",
            "after three days the manager decides instead",
            bool(t3)
            and all(q.n[t]["stops"] for t in t3)
            and any(
                re.search("manager|supervisor|boss|in place|instead", q.n[i]["name"], re.I)
                for t in t3
                for i in set(H) & g.after(t)
            ),
        ),
        ("b", "a refused request never reaches the supplier", bool(req and sup) and (not set(sup) & g.after(req))),
        (
            "b",
            "nothing goes to the supplier before everybody was asked",
            bool(sup and (mi or drawn))
            and all(not inl(i) for i in sup)
            and (g.always(mi, sup) if mi else g.always(H, sup)),
        ),
    ]


KEYS = {
    f.__name__: f
    for f in (
        lease,
        refund,
        payslips,
        clinic,
        trip,
        joiner,
        delivery,
        sanctions,
        claims,
        catering,
        bewerbung,
        quotes,
        backup,
        grants,
        meters,
        damages,
        spend,
    )
}
