"""What a user needs from seven more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re
from datetime import date

from .needs_2 import one
from .needs_4 import shows
from .needs_5 import waits
from .needs_6 import both, flagged, looped, split
from .process import AI, APP, CALC, PERSON, ROBOT, dur, io

HTTP = r"^Intsvc\.UnifiedHttpRequest"
MAIL = "mail|tell|notif|inform|let .*know|remind|send|write to|hear"


def typed(q, ty, name):
    """Steps of this type, whatever they are called. Read leniently, also a box that is no such step but says so in its name."""
    return q.F(ty) + said(q, name)


def app(q, name):
    """App steps with this name; read leniently, also a box that is no app step but says so in its name."""
    return q.F(APP, name, f=lambda x: not x.get("any")) + said(q, name)


def said(q, name):
    """Boxes that are no such step but say so in their name. A box that is there to set a value isn't one."""
    if not q.g.lenient:
        return []
    sets = re.compile(r"^(set|definir|ustaw|define)\b", re.I)
    return q.F(None, name, f=lambda x: x["k"] in ("task", "serviceTask") and (x.get("any") or x["type"] == "BPMN.Variables" and not sets.search(x["name"])))


def named(q, ids, words):
    return [i for i in ids if re.search(words, q.n[i]["name"], re.I)]


def rest(ids, *others):
    taken = {i for ids_ in others for i in ids_}
    return [i for i in ids if i not in taken]


def tests(q):
    """Every condition of the process: on an arrow, in a choice's name, in a script or a value that is set."""
    return q.g.conds() + " ; " + " ; ".join(q.n[i]["xml"] for i in q.F(CALC))


def bound(q, op, value):
    """The process compares with this value, and the value itself falls on the side that ``op`` says: ">=", ">", "<" or "<="."""
    text = tests(q).replace("&gt;", ">").replace("&lt;", "<")
    same = {">=": (r">=", r"<(?!=)"), "<": (r">=", r"<(?!=)"), ">": (r">(?!=)", "<="), "<=": (r">(?!=)", "<=")}[op]
    turned = {">=": (r"<=", r">(?!=)"), "<": (r"<=", r">(?!=)"), ">": (r"<(?!=)", ">="), "<=": (r"<(?!=)", ">=")}[op]
    ahead = rf"({same[0]}|{same[1]})\s*{value}(?![\d.])"
    return bool(re.search(ahead + rf"|(?<![\d.]){value}\s*({turned[0]}|{turned[1]})", text))


def done(q):
    """Where the process ends as it should, not where it fails on purpose or a handler ends it after a failure."""
    failed = {x["parent"] for x in q.n.values() if x["k"] == "startEvent" and x["ev"] == "error"}
    return [i for i in q.g.ends() if q.n[i]["ev"] != "error" and not failed & set(q.g.up(i))]


def skips(q, ids):
    """The process can end without these steps."""
    return bool(ids) and bool(set(done(q)) & q.g.reach(q.g.starts, ids))


def comes_in(q):
    """What the process is given: its inputs, and what the first person who gets a task fills in."""
    first = [i for i in q.F(PERSON) if any(i in q.g.e.get(s, ()) for s in q.g.starts)]
    filled = [x for i in first for x in re.findall(r'"id":\s*"(\w+)"[^{}]*"direction":\s*"(?:output|inOut)"', q.n[i]["xml"].replace("&quot;", '"'))]
    return " ".join([io(q, "input"), *filled]).lower()


def judges(q):
    """The people who get a task, without the one who fills in the form that starts it."""
    return [i for i in q.F(PERSON) if not (io(q, "input") == "" and any(i in q.g.e.get(s, ()) for s in q.g.starts))]


def field(q, ids):
    return bool(ids) and all(q.field(i) for i in ids)


def licence(q):
    g = q.g
    hu = judges(q)
    rob = typed(q, ROBOT, "robot|assign")
    m = app(q, MAIL + "|ready|reason")
    inp = comes_in(q)
    return [
        ("e", "the intranet starts it", q.called()),
        ("e", "the manager gets a task", bool(hu)),
        ("e", "the robot AssignLicence gives the licence", bool(rob)),
        ("e", "the employee gets an email", bool(m)),
        one(q),
        ("b", "email, software and reason come in", "mail" in inp and bool(re.search("software|licen|app", inp)) and bool(re.search("reason|why|justif|purpose|need", inp))),
        ("b", "no licence without the manager's yes", bool(hu and rob) and g.always(hu, rob) and bool(set(done(q)) & g.after(hu, rob))),
        ("b", "a yes gives the licence, and then the email", bool(rob and m) and bool(set(m) & g.after(rob))),
        ("b", "a no gives an email", bool(hu and m) and any(not set(rob) & g.after(i) for i in set(m) & g.after(hu, rob))),
        ("d", "the manager can write the reason", field(q, hu)),
        ("d", "the manager sees which software and why", bool(hu) and all(shows(q, i, "software|licen|app") and shows(q, i, "reason|why|justif|purpose|need") for i in hu)),
    ]


def euros(q):
    g = q.g
    web = q.F(HTTP) or typed(q, HTTP, "rate|frankfurter|exchange|api|service")
    table = rest(q.F(APP) or typed(q, APP, "rate|last|saved|stored|fabric|table|fallback|keep|save|store"), web)
    keep = r"^\W*(save|store|add|create|insert|keep|write|update|upsert|record|log|put)\b"
    save = named(q, table, keep)
    read = rest(table, save)
    if any(q.n[i].get("any") for i in web + table):  # boxes without a type are only told apart by their names
        web = [i for i in web if not re.search(keep + "|last|saved|stored|fabric|table", q.n[i]["name"], re.I)]
        table = rest(typed(q, APP, "rate|last|saved|stored|fabric|table|fallback|keep|save|store"), web)
        save, read = named(q, table, keep), [i for i in table if not re.search(keep, q.n[i]["name"], re.I)]
    er = [e for i in web for e in q.errs(i)]
    # whatever goes to the table once there is a new rate saves it, unless it only looks there
    if web and er:
        fresh = g.after(web, er)
        looks = named(q, table, r"\b(get|read|find|look|check|list|query|search|fetch|last)\b")
        save = [i for i in {*save, *rest(table, looks)} if i in fresh] or save
        read = [i for i in rest(read, save) if i not in fresh] or rest(read, save)  # a look whether it is in there comes later
    # a look whether the new rate is in the table already isn't the last rate, and an unknown currency can have an end of its own
    read = [i for i in read if i in g.after(er)] or read
    er = [e for e in er if set(read) & g.after(e) or not (q.n[e]["err"] or re.search(r"\d{3}", q.n[e]["name"]))]
    inp, out = io(q, "input").lower(), io(q, "output").lower()
    return [
        ("e", "other processes call it", q.called()),
        ("e", "the web address is asked for the rate", bool(web)),
        ("e", "the last rate comes out of Data Fabric", bool(read)),
        ("e", "a new rate goes into Data Fabric", bool(save)),
        one(q),
        ("b", "an amount and a currency come in", "amount" in inp and "curr" in inp),
        ("b", "the euros and the date of the rate go back", bool(re.search("eur|amount|result|value|total", out)) and bool(re.search("date|day", out))),
        ("b", "euros are given back without asking", bool(re.search("eur", tests(q), re.I)) and skips(q, web + read)),
        ("b", "when nobody answers, the last rate is used", bool(er and read) and all(set(read) & g.after(e) for e in er)),
        ("b", "the last rate is used only then", bool(er and read) and (g.always(er, read) or flagged(q, er, read) or _held_a_rate(q, web, save, read))),
        ("b", "every new rate is saved", bool(web and save) and ((g.always(save + er + _there_already(q, save), done(q), web)) or flagged(q, er, save) or _is_new(q, save) or _it_answered(q, web, save) or _held_a_rate(q, web, save, read))),
        ("d", "it asks the address that was given", "api.frankfurter.dev/v1/latest" in g.xml + q.saved),
    ]


def _is_new(q, save):
    """A choice that saves the rate whenever it came from the web address."""
    return any(set(save) & q.g.reach([f["b"]]) and q.g.always([f["a"]], save) and re.search(r"frankfurter|new.?rate|fresh|\.(rates|base)\b", f["cond"], re.I) for f in q.g.flows)


def _it_answered(q, web, save):
    """A choice that saves the rate when the web address gave one: its answer stays empty when it doesn't answer."""
    answers = {v for i in web for v in re.findall(r'\bvar="(\w+)"', q.n[i]["xml"])}
    there = r"!==?\s*(null|undefined|\"\")|!\(\s*vars\.\w+ ===? (null|undefined)"
    told = [f for f in q.g.flows if answers & set(re.findall(r"vars\.(\w+)", f["cond"]))]
    given = [f for f in told if re.search(there, f["cond"])]
    # "if it is missing ... else": the other way is taken when it answered. Only when nothing else is in the condition.
    missing = r"=js:\s*\(?vars\.(\w+) ===? null(?: \|\| vars\.\1\.length ===? 0)?\)?"
    gone = [f for f in told if (m := re.fullmatch(missing, f["cond"].strip())) and m[1] in answers]
    given += [x for f in gone for x in q.g.flows if x["a"] == f["a"] and x is not f and not x["cond"]]
    return any(set(save) & q.g.reach([f["b"]]) and q.g.always([f["b"]], save) for f in given)


def _held_a_rate(q, web, save, read):
    """A choice on a value worked out from the web address's answer: one way always saves and never takes the last rate, the other the reverse."""
    g = q.g
    answers = {v for i in web for v in re.findall(r'\bvar="(\w+)"', q.n[i]["xml"])}
    held = {
        v
        for i in q.F(CALC)
        if i in g.after(web) and answers & set(re.findall(r"vars\.(\w+)", q.n[i]["xml"]))
        for v in re.findall(r'\bvar="(\w+)"', q.n[i]["xml"])
    }
    ways = {}
    for f in g.flows:
        ways.setdefault(f["a"], []).append(f)
    for a, out in ways.items():
        asked = [(f, v) for f in out for v in held & set(re.findall(r"vars\.(\w+)", f["cond"]))]
        if len(out) != 2 or not asked:
            continue
        first, about = asked[0]
        no = bool(re.match(r"(?i:no|not|missing|failed|empty|without)(?![a-z])", about)) != bool(re.search(r"\bfalse\b|!\s*\(?vars|!==? true", first["cond"]))
        other = next(f for f in out if f is not first)
        new, last = (other, first) if no else (first, other)
        saves = g.always(save, done(q), [new["b"]]) and not set(read) & g.reach([new["b"]])
        takes = g.always(read, done(q), [last["b"]]) and not set(save) & g.reach([last["b"]])
        if save and read and saves and takes and not set(read) & g.reach(web + [e for i in web for e in q.errs(i)], [a]):
            return True
    return False


def _there_already(q, save):
    """A choice that only leaves the saving out because the table has this rate already."""
    looks = [i for i in q.F(APP, r"\b(find|look|check|get|search|query)\b") if i not in save]
    asked = {j for i in looks for j in q.next(i)}
    around = [f for f in q.g.flows if save and set(save) & set(q.next(f["a"]))]
    return [f["a"] for f in around if f["a"] in asked or re.search("already|find|exist|saved|found", f["cond"] + f["name"], re.I)]


def reviews(q):
    g = q.g
    ai = typed(q, AI, r"\bagent\b")
    hu = q.F(PERSON)
    zen = app(q, "zendesk|ticket")
    sl = rest(app(q, "slack|channel|post|happy|share"), zen)
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "a review starts it, not a clock", bool(g.starts) and all(q.n[i]["ev"] != "timer" for i in g.starts)),
        ("e", "an agent reads the review", bool(ai)),
        ("e", "Zendesk gets a ticket", bool(zen)),
        ("e", "Slack gets a post", bool(sl)),
        ("e", "the safety officer gets a task", bool(hu)),
        one(q),
        ("b", "a ticket or a post, never both", bool(zen and sl) and (split(q, zen, sl) or skips(q, zen) and skips(q, sl) and all(re.search(w, g.conds(), re.I) for w in ("negative", "positive")))),
        ("b", "spam is left alone", skips(q, zen + sl)),
        ("b", "the safety officer only when somebody got hurt", skips(q, hu)),
        (
            "b",
            "the safety officer whatever else the review says",
            bool(hu and zen and sl)
            and all(set(t) & g.after(hu) or set(hu) & g.after(t) or both(g, hu, t) for t in (zen, sl))
            and bool(set(hu) & g.reach(g.starts, zen + sl))
            and bool(set(done(q)) & g.after(hu, zen + sl)),
        ),
        ("d", "the agent is given the review", bool(re.search(r"vars\.\w*(review|text|comment|content|body|trustpilot|event|start|response)", ax, re.I))),
        ("d", "the safety officer sees the review", bool(hu) and all(shows(q, i, "review|text|comment|content") for i in hu)),
    ]


def weekly(q, day, hour):
    """Runs every week on this day (0 is Monday) at this hour, whichever way the timer says it."""
    name, number = "MON TUE WED THU FRI SAT SUN".split()[day], day + 1
    for i in q.g.starts:
        t = q.n[i]["timer"] or ""
        if re.search(rf"\b0?0 0?{hour} \S+ \S+ ({name}|{number}|{number + 1})\b", t, re.I):
            return True
        first = re.search(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):00", t)
        if first and re.search("P7D|P1W", t) and int(first[4]) == hour and date(*map(int, first.groups()[:3])).weekday() == day:
            return True
    return False


def parcels(q):
    g = q.g
    hu = q.F(PERSON)
    rob = typed(q, ROBOT, "robot|parcel ?list")
    m = app(q, MAIL + "|ineke")
    sheet = rest(app(q, "sheet|famil|google|get|read"), m) or named(q, m, "sheet")
    m = rest(m, sheet)
    nobody = [i for i in m if i in g.reach(g.starts, rob + hu)]
    each = rest(m, nobody)
    return [
        ("e", "a schedule starts it", any(q.n[i]["ev"] == "timer" for i in g.starts)),
        ("e", "Google Sheets gives the families", bool(sheet)),
        ("e", "the robot ParcelList makes the list", bool(rob)),
        ("e", "the warehouse gets a task", bool(hu)),
        ("e", "the drivers get an email", bool(each)),
        one(q),
        ("b", "every Thursday at 6:00 UTC", weekly(q, 3, 6)),
        ("b", "the robot, then the packing, then the drivers", bool(rob and hu and each) and g.always(rob, hu) and g.always(hu, each)),
        ("b", "every driver gets an email of their own", bool(each) and all(looped(q, i) for i in each)),
        (
            "b",
            "without families only Ineke hears",
            bool(nobody and rob) and not set(rob + hu + each) & g.after(nobody) and not set(done(q)) & g.reach(g.starts, rob + nobody),
        ),
        ("d", "no families is really tested for", bool(nobody) and not q.fake_empty()),
        ("d", "the warehouse sees what to pack", bool(hu) and all(shows(q, i, "parcel|list|pack|content|item|famil") for i in hu)),
    ]


def ends_waiting(q, event, i):
    """This event takes over from step ``i``: it interrupts the step or a stage around it, or both wait side by side."""
    g = q.g
    if event in g.on(i, q.n[event]["ev"] or "message") and q.n[event]["stops"]:
        return True
    handler = q.n[event]["parent"]
    if q.n[event]["k"] == "startEvent" and handler and q.n[handler]["event"] and q.n[event]["stops"] and (q.n[handler]["parent"] in (None, *g.up(i))):
        return True
    before = [f["a"] for f in g.flows if f["b"] == event]
    if any(q.n[b]["k"] == "eventBasedGateway" and i in q.next(b) for b in before):
        return True
    stopped = any(q.n[j]["ev"] in ("terminate", "error") for j in g.after(event) if j in q.n)
    return stopped and i not in g.after(event) and both(g, [event], [i])


def unpaid(q):
    g = q.g
    hu = q.F(PERSON)
    m = app(q, MAIL + "|agency|collect|hand")
    agency = named(q, m, "agency|collect|hand")
    rem = rest(m, agency)
    # a handler that covers the whole process starts with the event itself
    paid = waits(q) + [i for i, x in q.n.items() if x["k"] == "startEvent" and x["ev"] == "message" and x["parent"] and q.n[x["parent"]]["event"]]
    called = {i: " ".join([q.n[i]["name"], q.n[i]["message"], *(q.n[u]["name"] for u in g.up(i)[:1] if q.n[u]["event"])]) for i in paid}
    paid = [i for i in paid if re.search(r"pay|paid|xero|money|settle", called[i], re.I)]
    # or it looks in Xero again and again, and stops everything once it's paid
    look = [i for i in app(q, "xero|payment|paid|status") if i in g.after(i) and any(q.n[j]["ev"] == "terminate" for j in g.after(i) if j in q.n)]
    xero = app(q, "xero|payment|paid|status")
    again = [t for t, x in q.timers.items() if str(x).startswith("R/") and set(xero) & g.after(t) and any(q.n[j]["ev"] == "terminate" for j in g.after(t) if j in q.n)]
    pause = [t for t in q.timers if set(rem + hu + agency) & g.after(t)]
    weeks = q.t(7) + q.t(14)
    # a handler's own end stops the handler, not the process around it
    whole = [t for t in again if not any(q.n[u]["event"] for u in g.up(t))]
    asks_first = bool(again and xero and hu and pause) and g.always(xero, rem[1:] + hu + agency, pause)
    look += [i for i in xero if whole and i in g.after(whole)] if asks_first else []
    before = [t for t in pause if set(agency) & g.after(t)]
    late = [
        t
        for t in before
        if q.from_date(t)
        or dur(q.timers[t]) == 30 and t not in g.after(weeks)
        or dur(q.timers[t]) == 16 and (q.n[t]["on"] or t not in g.after(hu))
    ]
    return [
        ("e", "the customer gets an email", bool(rem)),
        ("e", "accounts gets a task", bool(hu)),
        ("e", "the collection agency gets an email", bool(agency)),
        ("e", "waits for the payment itself, or keeps looking for it", bool(paid or look or again)),
        one(q),
        ("b", "a week later a second reminder", any(set(rem) & g.after(t, agency) for t in q.t(7))),
        ("b", "the phone call two weeks after the first", bool(hu) and (len(q.t(7)) > 1 or bool(q.t(14)) or any(t in g.after(t) for t in q.t(7)))),
        ("b", "the agency 30 days after the first reminder, however long the call takes", bool(late)),
        ("b", "a payment ends every wait and the call", bool((paid or look) and hu and pause) and (bool(look) or all(any(ends_waiting(q, p, i) for p in paid) for i in pause + hu))),
        ("b", "after a payment nobody hears from us", asks_first or bool((paid or look) and hu) and not set(m + hu) & g.after(paid + look)),
        ("d", "accounts can write what was agreed", field(q, hu)),
        ("d", "accounts sees whom to call and for what", bool(hu) and all(shows(q, i, "invoice|customer|phone|amount|contact") for i in hu)),
    ]


def jobad(q):
    g = q.g
    ai = typed(q, AI, r"\bagent\b")
    hu = [i for i in q.F(PERSON) if i in g.after(ai) and i in g.reach(g.starts, q.timers)]
    rob = [i for i in q.F(ROBOT) if not re.search("linkedin|mail", q.n[i]["name"], re.I)]
    off = named(q, rob, "remov|take|off|delete|down")
    on = rest(rob, off)
    posts = q.F(None, "linkedin", k="[tT]ask")  # a colleague may post it by hand: "we post it on LinkedIn"
    li = [i for i in posts if re.search(APP + "|" + PERSON, q.n[i]["type"] or "")]
    hu = rest(hu, posts)
    m = rest(app(q, MAIL + "|closed"), posts)
    told = m or q.F(ROBOT, "mail")
    inp = comes_in(q)
    ax = " ".join(q.n[i]["xml"] for i in ai)
    changes = "(change|comment|feedback|remark|note|revis)"
    # the wish can also be added to something the agent gets already, such as the description
    back = [i for i in q.F(CALC) if i in g.after(hu) and set(ai) & g.after(i) and re.search(r"vars\.\w*" + changes, q.n[i]["xml"], re.I)]
    until = [t for t in q.timers if set(off) & g.after(t)]
    dated = [t for t in until if q.from_date(t) or dur(q.timers[t]) == 1 and t in g.after(t)]
    day_later = r"86400|864e5|\+\s*1\b|1000\s*\*\s*60\s*\*\s*60\s*\*\s*24|24\s*\*\s*60|plus\(|add"
    return [
        ("e", "the intranet starts it", q.called()),
        ("e", "an agent writes the ad", bool(ai)),
        ("e", "the team lead gets a task", bool(hu)),
        ("e", "the robot PostJob puts it on the website", bool(on)),
        ("e", "LinkedIn gets a post, from the process or a colleague", bool(li)),
        ("e", "the robot RemoveJob takes it off", bool(off)),
        ("e", "the team lead gets an email", bool(m)),
        one(q),
        ("b", "title, description, email and last day come in", all(re.search(w, inp) for w in ("title", "descr", "mail", "date|day|until|deadline|clos"))),
        ("b", "the agent tries again when the team lead wants changes", bool(ai and hu) and bool(set(ai) & g.after(hu)) and bool(set(hu) & g.after(ai))),
        ("b", "nothing is public before the team lead says it's fine", bool(hu and on and posts) and g.always(hu, on) and g.always(hu, posts)),
        ("b", "it comes off after a date from the request", bool(dated) and g.always(dated, off)),
        ("b", "that is the day after the last day", bool(dated) and (bool(q.t(1)) or any(re.search(day_later, q.n[i]["xml"] + (q.n[i]["timer"] or "")) for i in dated + q.F(CALC)))),
        ("b", "the email comes when the last day has passed", bool(off and told) and g.always(until, told)),
        ("d", "the team lead can write what should change", field(q, hu)),
        ("d", "the team lead sees the ad", bool(hu) and all(shows(q, i, r"\bad\b|advert|_ad|Ad\b|text|draft") for i in hu)),
        ("d", "the agent is told what should change", bool(re.search(r"vars\.\w*" + changes, ax, re.I)) or any(f'var="{v}"' in q.n[i]["xml"] for i in back for v in re.findall(r"vars\.(\w+)", ax))),
    ]


def lostcard(q):
    g = q.g
    rob = typed(q, ROBOT, r"\brobot\b|(Block|Order)Card|LiftControl")
    block = named(q, rob, "block")
    order = rest(rob, block)
    hu = q.F(PERSON)
    task = named(q, hu, "police|upload")
    desk = rest(hu, task)
    up = task + waits(q, "police|report|upload")
    m = app(q, MAIL + "|manager")
    late = [i for i in m if re.search("manager|no police|missing|police", q.n[i]["name"], re.I)]
    ready = rest(m, late)
    inp = io(q, "input").lower()
    t5 = [t for t in q.t(5) if set(late) & g.after(t)]
    return [
        ("e", "the form starts it", q.called()),
        ("e", "the robot BlockCard blocks the card", bool(block)),
        ("e", "the robot OrderCard orders the new one", bool(order)),
        ("e", "the employee gets a task for the police report", bool(task)),
        ("e", "reception gets a task", bool(desk)),
        ("e", "emails go out", bool(ready and late)),
        one(q),
        ("b", "name, email, last 4 digits and stolen come in", all(re.search(w, inp) for w in ("name", "mail", "digit|last|card|four", "stolen|lost|type|kind|reason|status"))),
        ("b", "blocking and ordering start at the same time", bool(block and order) and both(g, block, order) and not set(order) & g.after(block) and not set(block) & g.after(order)),
        ("b", "the card is blocked whatever was filled in", bool(set(block) & q.plain(g.starts))),
        ("b", "the police report only when it was stolen", bool(up) and not set(up) & q.plain(g.starts)),
        ("b", "the police report doesn't hold up the new card", bool(up and desk) and not set(desk + ready + order) & g.after(up)),
        ("b", "after 5 days without it the manager hears", bool(t5) and g.always(t5, late)),
        ("b", "reception and the employee hear when the new card is there", bool(order and desk and ready) and g.always(order, desk) and g.always(order, ready)),
        ("d", "the police report comes in", bool(up) and all(q.field(i) for i in task)),
        ("d", "reception sees whose card it is", bool(desk) and all(shows(q, i, "name|employee|mail") for i in desk)),
    ]


KEYS = dict(licence=licence, euros=euros, reviews=reviews, parcels=parcels, unpaid=unpaid, jobad=jobad, lostcard=lostcard)
