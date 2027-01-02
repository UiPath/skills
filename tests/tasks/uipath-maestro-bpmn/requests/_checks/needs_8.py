"""What a user needs from eight more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re

from .needs_1 import EN
from .needs_2 import one
from .needs_4 import shows
from .needs_5 import waits
from .needs_6 import both, looped
from .needs_7 import HTTP, MAIL, app, bound, comes_in, done, ends_waiting, field, judges, named, rest, said, skips, tests, typed
from .process import AI, APP, CALC, PERSON, ROBOT, io, on_day

# Words of a step's name in another language than the Polish of the request.
PL = r"\b(the|send|wait|reject\w*|approve\w*|check|read|reply|until|after|when|not|timeout|every|days?|hours?|received|error|book|add|decision|is|end|done|otherwise|for each|set|teacher|student|substitute|office|voor|elke|instellen|niet|uur|anders)\b"


def bankchange(q):
    g = q.g
    hu = q.F(PERSON)
    call = named(q, hu, r"purchas|phone|\bcall")
    fi = rest(hu, call)
    ai = q.F(AI + "|^IXP")
    log = q.F(r"^DataFabric") or [i for i in app(q, "bankchanges|fabric|record|log") if not named(q, [i], r"\bsap\b")]
    # an app step may only be called "Send message" or "Send email"
    teams = rest(app(q, "teams|unknown|don't know|not found|tell finance|send .*message"), log)
    sec = rest(app(q, "security|send email"), log, teams)
    sap = rest(app(q, "sap|supplier|bank|account") + q.F(ROBOT, "sap|supplier|bank|account"), log, teams, sec)
    look = [i for i in named(q, sap, r"look|find|get\b|search|check|query|fetch|read|known") if not named(q, [i], "chang|updat")]
    change = rest(sap, look)
    return [
        ("e", "an email starts it", q.start(conn=True)),
        ("e", "an agent reads the email", bool(ai)),
        ("e", "SAP is asked for the supplier", bool(look)),
        ("e", "purchasing gets a task", bool(call)),
        ("e", "the finance manager gets a task", bool(fi)),
        ("e", "SAP gets the new number", bool(change)),
        ("e", "Data Fabric keeps the change", bool(log)),
        ("e", "Teams gets a message", bool(teams)),
        ("e", "the security team gets an email", bool(sec)),
        one(q),
        ("b", "an unknown supplier gives a message and nothing else", bool(teams and hu) and not set(hu + change + log + sec) & g.after(teams) and not g.always(teams, hu)),
        ("b", "the finance manager comes after the phone call", bool(call and fi) and g.always(call, fi) and not set(call) & g.after(fi)),
        ("b", "nothing changes in SAP before both said yes", bool(call and fi and change) and g.always(call, change) and g.always(fi, change)),
        ("b", "a no from either one goes to the security team", bool(sec and fi) and bool(set(sec) & g.reach(call, fi)) and bool(set(sec) & g.after(fi))),
        ("b", "and then nothing changes", bool(sec and change) and not set(change + log) & g.after(sec) and not set(sec) & g.after(change)),
        ("b", "every change is written down", bool(change and log) and (g.always(log, done(q), change) or g.always(log, change)) and g.always(fi, log)),
        ("d", "purchasing sees the number we already have", bool(call) and all(shows(q, i, "phone|tel|known|contact|number") for i in call)),
        ("d", "the finance manager sees which supplier it is", bool(fi) and all(shows(q, i, "supplier|vendor|name") for i in fi)),
    ]


def exams(q):
    g = q.g
    hu = q.F(PERSON)
    teacher = named(q, hu, "teacher")
    office = rest(hu, teacher)
    ai = typed(q, AI, r"\bagent\b")
    read = q.F("^IXP") + named(q, ai, "read|extract|scan")
    marks = rest(ai, read) or [i for i in ai if re.search("mark|score|grade", q.n[i]["name"], re.I)]
    save = q.F(r"^DataFabric") or app(q, "marks|fabric|save|store|table|record")
    m = rest(app(q, MAIL + "|student|pass|fail"), save)
    decided = [f["a"] for f in g.flows if re.search(r"(?<!\d)(55|54)(?!\d)", f["cond"])]
    decided += [i for i in q.F(CALC) if re.search(r"(>=|&gt;=|<|&lt;)\s*55(?!\d)", q.n[i]["xml"])]
    return [
        ("e", "an exam on the queue starts it", q.start(name="queue") or "QueueItemAdded" in g.xml),
        ("e", "document reading or an agent reads the scan", bool(read)),
        ("e", "an agent marks the answers", bool(marks)),
        ("e", "a teacher gets a task", bool(teacher)),
        ("e", "the exam office gets a task", bool(office)),
        ("e", "Data Fabric keeps the mark", bool(save)),
        ("e", "the student gets an email", bool(m)),
        one(q),
        ("b", "the teacher from 50, so 50 counts", bound(q, ">=", 50)),
        ("b", "the teacher to 60, so 60 counts", bound(q, "<=", 60)),
        ("b", "55 is a pass", bound(q, ">=", 55)),
        ("b", "the other marks need no teacher", skips(q, teacher)),
        ("b", "the mark is saved and passed or failed after the teacher", bool(teacher and save) and g.always(save, done(q), teacher) and not set(teacher) & g.after(save) and any(d in g.after(teacher) for d in decided)),
        ("b", "the exam office only when a scan can't be read", bool(office and marks) and bool(set(marks) & g.reach(g.starts, office))),
        ("b", "what the office types in is marked like the others", bool(office and marks) and bool(set(marks) & g.after(office))),
        ("b", "every mark is saved and every student hears", bool(save and m) and g.always(save, done(q)) and g.always(m, done(q))),
        ("b", "the teacher isn't told the agent's mark", bool(teacher) and not any(_told(q, i, "marks?|scores?|grades?|points") for i in teacher)),
        ("d", "the teacher can fill in the mark", field(q, teacher)),
        ("d", "the office can type in the answers", field(q, office)),
        ("d", "the teacher sees the answers", bool(teacher) and all(shows(q, i, "answer|scan|exam|pdf|file|attach") for i in teacher)),
    ]


def _told(q, i, what):
    """The task shows this to the person: a field that only goes in, by its id or by the value that fills it."""
    fields = re.findall(r'\{[^{}]*"direction":\s*"input"[^{}]*\}', q.n[i]["xml"].replace("&quot;", '"'))
    return any(re.search(rf'"(id|binding)":\s*"[^"]*({what})"', x, re.I) for x in fields)


def dumping(q):
    g = q.g
    ai = typed(q, AI, r"\bagent\b")
    crew = q.F(PERSON)
    fire = typed(q, HTTP, "fire|brigade|incident") or q.F(APP + "|" + ROBOT, "fire|brigade")
    boss = rest(app(q, "teams|supervisor"), fire) or [i for i in q.F(APP) if i in g.after(q.t(3)) and re.search("supervisor", q.n[i]["xml"], re.I)]
    m = rest(app(q, MAIL + "|clear|report"), fire, boss)
    inp = io(q, "input").lower()
    t3 = [t for t in q.t(3) if set(boss) & g.after(t)]
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "the city app starts it", q.called()),
        ("e", "an agent looks at the photo", bool(ai)),
        ("e", "a web request goes to the fire brigade", bool(typed(q, HTTP, "fire|brigade|incident"))),
        ("e", "the crew gets a task", bool(crew)),
        ("e", "the supervisor gets a message on Teams", bool(boss)),
        ("e", "who reported it gets an email", bool(m)),
        one(q),
        ("b", "photo, place and email come in", bool(re.search("photo|image|picture", inp)) and bool(re.search("place|location|address|street|where", inp)) and "mail" in inp),
        ("b", "dangerous rubbish goes to the fire brigade and not to the crew", bool(fire and crew) and not set(crew) & g.after(fire) and not set(fire) & g.after(crew) and bool(set(crew) & g.reach(g.starts, fire))),
        ("b", "the agent looks first", bool(ai and fire and crew) and g.always(ai, fire) and g.always(ai, crew)),
        ("b", "after 3 days the supervisor hears and the crew still has its task", bool(t3 and crew) and any(not q.n[t]["stops"] or set(crew) & g.after(t) or both(g, [t], crew) for t in t3)),
        ("b", "the supervisor hears only then", bool(t3) and g.always(t3, boss)),
        ("b", "the email comes when it's cleared", bool(crew and m) and bool(set(m) & g.after(crew))),
        ("d", "it goes to the address that was given", "api.brandweer.example/v2/incidents" in g.xml + q.saved),
        ("d", "the agent is given the photo", bool(re.search(r"vars\.\w*(photo|image|picture)", ax, re.I))),
        ("d", "the crew sees the place", bool(crew) and all(shows(q, i, "place|location|address|street|where") for i in crew)),
        ("d", "the crew can add a photo", field(q, crew)),
    ]


def supplier(q):
    g = q.g
    vat = typed(q, HTTP, r"\bvat\b|vies")
    hu = judges(q)
    legal = named(q, hu, "legal")
    money = rest(hu, legal)
    sign = [i for i in app(q, "docusign|contract") if not named(q, [i], "buyer|not signed|unsigned")]
    m = rest(app(q, MAIL + "|buyer"), sign, vat)
    sap = rest(q.F(APP + "|" + ROBOT, r"\bsap\b|create"), sign, m)
    signed = waits(q) or [i for i in named(q, sign, r"^wait\b") if any(x["on"] == i for x in q.n.values())]
    t14 = [t for t in q.t(14) if set(m) & g.after(t)]
    late = [i for i in m if t14 and g.always(t14, [i])]
    wrong = [i for i in m if i in g.reach(g.starts, hu)]
    inp = comes_in(q)
    return [
        ("e", "the form starts it", q.called()),
        ("e", "a web request checks the VAT number", bool(vat)),
        ("e", "legal gets a task", bool(legal)),
        ("e", "finance gets a task", bool(money)),
        ("e", "SAP gets the supplier", bool(sap)),
        ("e", "DocuSign sends the contract", bool(sign)),
        ("e", "the buyer gets an email", bool(m)),
        ("e", "waits for the signature itself", bool(signed)),
        one(q),
        ("b", "name, VAT number and both emails come in", bool(re.search("name|company|supplier", inp)) and "vat" in inp and len(re.findall("mail", inp)) > 1),
        ("b", "a wrong VAT number gives an email and nothing else", bool(wrong and hu) and not set(hu + sap + sign) & g.after(wrong)),
        ("b", "legal and finance at the same time", bool(legal and money) and both(g, legal, money) and not set(money) & g.after(legal) and not set(legal) & g.after(money)),
        ("b", "nothing in SAP before both said yes", bool(legal and money and sap) and g.always(legal, sap) and g.always(money, sap)),
        ("b", "a no from either one gives an email and no supplier", bool(legal and money and sap) and all(any(i in g.after(x, sap) and not set(sap + sign) & g.after(i) for i in rest(m, wrong, late)) for x in (legal, money))),
        ("b", "the contract goes out when the supplier is in SAP", bool(sap and sign) and g.always(sap, sign)),
        ("b", "after 14 days without a signature the buyer hears", bool(late and sign) and g.always(sign, late)),
        ("b", "nobody hears that once it's signed", bool(late and signed) and any(ends_waiting(q, t, w) or not set(late) & g.after(w, t14) for t in t14 for w in signed)),
        ("d", "it asks the address that was given", "vies/rest-api/check-vat-number" in g.xml + q.saved),
        ("d", "both can write a reason", field(q, legal + money)),
        ("d", "both see which supplier it is", bool(hu) and all(shows(q, i, "company|supplier|vendor|name|vat") for i in hu)),
    ]


def taller(q):
    g = q.g
    hu = q.F(PERSON)
    look = named(q, hu, "revis|inspec|diagn")
    phone = rest(named(q, hu, "llam|tel[eé]f|call|phone"), look) or rest(named(q, hu, "recep"), look)
    # reception may also be the one who reads the email that came back
    fix = rest(named(q, hu, "repar"), look, phone) or rest(hu, look, phone) or rest(said(q, "mec[aá]nico.*repar"), look, phone)
    pay = app(q, "stripe|cobr|pago|charge")
    quote = rest(app(q, "presup|cotiz|quote"), pay)
    m = rest(app(q, "recog|list[oa]|avis|correo|mail|notif|enviar|collect|ready"), pay, quote)
    answer = waits(q)
    t1 = [t for t in q.t(1) if set(phone) & g.after(t)]
    inp = io(q, "input").lower()
    nm = [re.sub(r"\([^)]*\)|(?i:decisi[oó]n|error)", "", x["name"]) for x in q.n.values() if x["name"]]
    readers = rest(q.reads(), look, phone, fix)
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the mechanic gets a task to inspect", bool(look)),
        ("e", "the customer gets the quote by email", bool(quote)),
        ("e", "waits for the answer itself", bool(answer)),
        ("e", "reception gets a task to call", bool(phone)),
        ("e", "the mechanic gets a task to repair", bool(fix)),
        ("e", "Stripe takes the money", bool(pay)),
        ("e", "the customer gets an email at the end", bool(m)),
        one(q),
        ("b", "number plate and email come in", bool(re.search("matr|plate|placa", inp)) and bool(re.search("mail|correo", inp))),
        ("b", "a quote only above 300 euros, so not at 300", bound(q, ">", 300) and bool(fix and quote) and bool(set(fix) & g.reach(g.starts, quote))),
        ("b", "after 24 hours without an answer reception calls", bool(t1 and phone) and g.always(t1, phone)),
        ("b", "somebody makes sense of the answer", bool(answer) and any(set(readers) & g.after(w, t1) for w in answer)),
        ("b", "a no costs the inspection and nothing is repaired", bool(pay and fix) and bool(set(pay) & g.reach(quote, fix)) and bool(re.search(r"(?<!\d)40(?!\d)", g.xml + q.saved))),
        ("b", "a yes is repaired, by email or by phone", bool(fix and phone) and bool(set(fix) & g.after(phone)) and bool(set(fix) & g.after(answer, phone))),
        ("b", "the repair comes before the money", bool(fix and pay) and not set(fix) & g.after(pay)),
        ("b", "every customer is told to collect the car", bool(m and pay) and g.always(m, done(q)) and g.always(pay, done(q))),
        ("b", "the names are in Spanish", not [x for x in nm if re.search(EN, x, re.I)]),
        ("d", "the mechanic can write the repair and the price", field(q, look)),
        ("d", "reception can write whether the customer agrees", bool(phone) and all(q.field(i) or '"outcomes"' in q.n[i]["xml"] or "=Action" in q.n[i]["xml"] for i in phone)),
    ]


def lekcje(q):
    g = q.g
    hu = q.F(PERSON)
    office = named(q, hu, "biur|nowy termin|umów|umaw|office|reschedul") or said(q, "biur")
    people = rest(hu, office)
    sheet = app(q, "arkusz|sheet|pobierz|lista|listę|odczyt|get|read")
    m = rest(app(q, "mail|wyślij|powiadom|przepro|uczni|zapyta|zapytan|poinformuj|student|apolog|tell"), sheet)
    answer = waits(q)
    asked = people or [i for i in m if looped(q, i)]
    given = people or answer
    told = [i for i in m if i not in asked and not looped(q, i)] or rest(m, asked)
    sorry = [i for i in told if office and (set(office) & g.after(i) or i in g.after(office) or both(g, [i], office))]
    found = rest(told, sorry)
    # or a deadline that is worked out when the question goes out
    worked_out = r"PT2H|7200000|2\s*\*\s*(60\s*\*\s*60|3600)|[gs]et(UTC)?Hours"
    two = q.t(1 / 12) or [t for t in q.timers if q.from_date(t) and re.search(worked_out, g.xml)]
    stages = [u for i in asked for u in [i, *g.up(i)] if q.n[u]["loop"]]
    inp = io(q, "input").lower()
    nm = [re.sub(r"\([^)]*\)", "", x["name"]) for x in q.n.values() if x["name"]]
    return [
        ("e", "the form starts it", q.called()),
        ("e", "Google Sheets gives the substitutes", bool(sheet)),
        ("e", "a substitute is asked and can answer", bool(asked and given)),
        ("e", "the student gets an email", bool(told)),
        ("e", "the office gets a task", bool(office)),
        one(q),
        ("b", "the lesson, the student and the email come in", bool(re.search("dat|godz|lekc|termin", inp)) and bool(re.search("ucz|imi|student", inp)) and "mail" in inp),
        ("b", "one after the other", bool(asked) and all(looped(q, i) for i in asked) and all(q.n[u]["loop"] == "seq" for u in stages)),
        ("b", "two hours each, then the next one", bool(two and given) and any(ends_waiting(q, t, i) for t in two for i in given)),
        ("b", "nobody else is asked after a yes", bool(asked) and _stops_asking(q, asked, given, stages)),
        ("b", "a yes gives an email with the name and no apology", bool(found and office) and not set(office + sorry) & g.after(found)),
        ("b", "nobody can: an apology and a task for the office", bool(sorry and office)),
        ("b", "the names are in Polish", not [x for x in nm if re.search(PL, x, re.I)]),
        ("d", "the substitute sees when the lesson is", bool(asked) and (not people or all(shows(q, i, "dat|godz|lekc|termin") for i in people))),
    ]


def _stops_asking(q, asked, given, stages):
    """After a yes the round ends: the repeat has a condition, the next round passes the question by, or the way leads out."""
    g = q.g
    if not stages:  # drawn by hand: a way from the answer that never comes back to the question
        return any(set(done(q)) & g.after(i, asked) for i in given)
    for u in stages:
        if "completionCondition" in q.n[u]["xml"]:
            return True
        # what one round settles for the next isn't on any path, so every way through the round is looked at
        if q.n[u]["k"] == "subProcess" and u + "/out" in g._walk([(u, frozenset())], set(asked), {})[0]:
            return True
    return any(q.n[j]["ev"] in ("error", "terminate", "escalation") for i in given for j in g.after(i) if j in q.n and q.n[j]["k"] == "endEvent")


def lifts(q):
    g = q.g
    hu = q.F(PERSON)
    rob = typed(q, ROBOT, r"\brobot\b|(Block|Order)Card|LiftControl")
    teams = app(q, "teams|team lead")
    firm = rest(app(q, "repair|firm"), teams)
    last = rest(app(q, "building|manager|summary|overview|report|result"), teams, firm)
    get = rest(app(q, "lift|fabric|get|read|list"), teams, firm, last)
    last = [i for i in last if not set(hu) & g.after(i) or looped(q, i)]
    # what a round keeps for the end isn't the email
    last = [i for i in last if not looped(q, i) or q.n[i]["type"] != "BPMN.Variables" and named(q, [i], "building|manager")]
    get = get or [i for i in q.F(APP) if hu and set(hu) & g.after(i) and not looped(q, i)]
    t5 = [t for t in q.t(5) if set(teams) & g.after(t)]
    around = [u for i in hu for u in [i, *g.up(i)] if q.n[u]["loop"]]
    kept = " ".join(q.n[i]["xml"] for i in {*q.F(CALC), *last, *around, *q.F("^BPMN|^Orchestrator.StartJob")})
    return [
        ("e", "a schedule starts it", any(q.n[i]["ev"] == "timer" for i in g.starts)),
        ("e", "Data Fabric gives the lifts", bool(get)),
        ("e", "a technician gets a task", bool(hu)),
        ("e", "the robot LiftControl stops the lift", bool(rob)),
        ("e", "the repair firm gets an email", bool(firm)),
        ("e", "the team leader gets a message on Teams", bool(teams)),
        ("e", "the building manager gets an email", bool(last)),
        one(q),
        ("b", "on the first of the month at 7:00 UTC", on_day(q, 1, 7)),
        ("b", "every lift has a task, all at the same time", bool(around) and all(q.n[u]["loop"] == "par" for u in around)),
        ("b", "an unsafe lift is stopped and the firm hears, before the others are done", bool(hu and rob and firm) and all(looped(q, i) for i in rob + firm) and g.always(hu, rob) and g.always(hu, firm)),
        ("b", "a safe lift stays on", bool(hu and rob and firm) and not set(rob + firm) & q.plain(hu)),
        ("b", "after 5 days the team leader hears and the task stays", bool(t5) and any(not q.n[t]["stops"] or set(hu) & g.after(t) for t in t5)),
        ("b", "one email at the end, after every lift", bool(hu and last) and not any(looped(q, i) for i in last) and g.always(last, [i for i in done(q) if not g.up(i) and i in g.after(hu)]) and all(set(last) & g.after(i) for i in hu)),
        ("d", "the unsafe lifts are kept for that email", bool(re.search(r"un_?safe|not_?safe|!\s*\w*[.\w]*safe|safe\w*\s*(!==?|===?)\s*(false|true)|safe\w*[^<]{0,30}(false|no)\b", kept, re.I))),
        ("d", "the technician can fill in if it's safe, and a remark", field(q, hu)),
        ("d", "the technician sees which lift it is", bool(hu) and all(shows(q, i, "lift|building|address|location|name|item") for i in hu)),
    ]


def tender(q):
    g = q.g
    hu = q.F(PERSON)
    board = named(q, hu, "board|pick|choos|select")
    lead = [i for i in rest(hu, board) if not any(i in g.e.get(s, ()) for s in g.starts)]
    ai = typed(q, AI, r"\bagent\b")
    offer = waits(q)
    sign = app(q, "docusign|contract")
    m = rest(app(q, MAIL + "|invit|request|ask|company|companies|reject|regret|lost|offer"), sign)
    lost = [i for i in m if board and i in g.after(board)]
    dates = [t for t in q.timers if q.from_date(t)]
    ask = [i for i in rest(m, lost) if i not in g.after(dates)]
    collect = [i for i in app(q, "mail|offer|read|get|inbox") if i in g.after(ask)]  # or reads the mailbox once the date has passed
    inp = comes_in(q)
    loops = lambda i: [u for u in [i, *g.up(i)] if q.n[u]["loop"]]
    few = tests(q).replace("&gt;", ">").replace("&lt;", "<")
    return [
        ("e", "the form starts it", q.called()),
        ("e", "the companies get an email", bool(ask)),
        ("e", "waits for the offers themselves, or reads them on the closing date", bool(offer) or bool(dates) and bool(set(collect) & g.after(dates))),
        ("e", "an agent reads the offers", bool(ai)),
        ("e", "the project manager gets a task", bool(lead)),
        ("e", "the board gets a task", bool(board)),
        ("e", "DocuSign sends the contract", bool(sign)),
        ("e", "the others get an email", bool(lost)),
        one(q),
        ("b", "description, closing date and companies come in", all(re.search(w, inp) for w in ("descr|work|project", "clos|date|deadline", "compan|supplier|bidder|vendor"))),
        ("b", "all companies are emailed at once", bool(ask) and all((looped(q, i) or named(q, [i], "all|compan(ies)|every|each")) and all(q.n[u]["loop"] == "par" for u in loops(i)) for i in ask)),
        ("b", "the closing date ends the waiting", bool(dates and board) and (any(ends_waiting(q, t, w) or both(g, [t], [w]) for t in dates for w in offer) or g.always(dates, board))),
        ("b", "fewer than three, so not at three", bool(re.search(r"(<(?!=)|>=)\s*3(?!\d)|(<=|>(?!=))\s*2(?!\d)", few)) and bool(lead and board) and bool(set(board) & g.reach(g.starts, lead))),
        ("b", "the project manager can stop it or go on", bool(lead and board) and bool(set(board) & g.after(lead)) and bool(set(g.ends()) & g.after(lead, board))),
        ("b", "the contract waits for the board", bool(board and sign) and g.always(board, sign)),
        ("b", "each of the others gets an email", bool(lost) and all(looped(q, i) or named(q, [i], "compan(ies)|others") for i in lost)),
        ("b", "the winner doesn't get that one", bool(lost) and _leaves_one_out(q, lost, board)),
        ("d", "the board sees the offers", bool(board) and all(shows(q, i, "offer|price|compan|bid") for i in board)),
        ("d", "the board can pick one", bool(board) and all(q.field(i) for i in board)),
    ]


def _leaves_one_out(q, lost, board):
    """Within a round there is a way around the email, or the list is made anew between the board and the emails."""
    g = q.g
    stages = [u for i in lost for u in g.up(i) if q.n[u]["loop"]]
    if any(u + "/out" in g.reach([u], lost) for u in stages):
        return True
    made = r"filter\s*\(|!==?|(?i:other|lost|losing|unsuccessful|reject)"
    loops = " ".join(q.n[u]["xml"] for i in lost for u in [i, *g.up(i)] if q.n[u]["loop"])
    return bool(re.search(r"filter\s*\(", loops)) or any(re.search(made, q.n[i]["xml"] + q.n[i]["name"]) for i in set(q.F(CALC)) & g.after(board))


KEYS = dict(bankchange=bankchange, exams=exams, dumping=dumping, supplier=supplier, taller=taller, lekcje=lekcje, lifts=lifts, tender=tender)
