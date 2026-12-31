"""What a user needs from eight more requests.

Each function reads one built process and returns a list of (kind, need, met): kind "e" is the right element for a step,
"b" what the process does, "d" a detail. A need says what the user gets, never one way to build it.
"""

from __future__ import annotations

import re
from html import unescape

from .needs_2 import one
from .needs_4 import shows
from .needs_5 import waits
from .needs_6 import both, flagged, split
from .needs_7 import MAIL, bound, comes_in, done, ends_waiting, field, judges, named, rest, said, tests, typed, weekly
from .process import AI, APP, PERSON, ROBOT, io

READS = r"\b(get|read|fetch|check|look|find|search|list|poll|hämta|läs|kolla|sök)\b"


def writes(q, i):
    """The variables a step fills with a result or with what a person typed. The button that was pressed is neither."""
    xml = unescape(q.n[i]["xml"])
    found = {m[1] for x in re.findall(r"<\w+:output\b[^>]*>", xml) if '"=Action"' not in x and (m := re.search(r'\bvar="(\w+)"', x))}
    return found | {v for x in re.findall(r'\{[^{}]*"direction":\s*"(?:output|inOut)"[^{}]*\}', xml) for v in re.findall(r'"variable":\s*"vars\.(\w+)"', x)}


def uses(q, i):
    """The variables a step reads. A field that only comes out of a form names its variable too, but doesn't read it."""
    return set(re.findall(r"\bvars\.(\w+)", re.sub(r'\{[^{}]*"direction":\s*"output"[^{}]*\}', "", unescape(q.n[i]["xml"]))))


def passed_on(q, a, b):
    """What one of ``a`` gives reaches every one of ``b``, straight or by way of steps that copy it or work with it."""
    carried, more = {v for i in a for v in writes(q, i)}, True
    while more:
        more = {v for i in q.A if i in q.n and uses(q, i) & carried for v in writes(q, i)} - carried
        carried |= more
    return bool(a and b) and all(uses(q, i) & carried for i in b)


def not_stale(q, a, b):
    """``b`` gets what ``a`` changed. A step that is still open may be given nothing yet: that says nothing either way."""
    return bool(a and b) and all(not uses(q, i) or passed_on(q, a, [i]) for i in b)


def app(q, name, plain=MAIL):
    """App steps with this name. Read leniently, also a box that is no app step but says so: that takes the clearer words in
    ``plain``, because a box that only notes "Passports are here" or "Thrown away" is no email."""
    return q.F(APP, name, f=lambda x: not x.get("any")) + said(q, plain)


def only_by(q, via, ids):
    """The steps among ``ids`` that nothing leads to but ``via``. ``Graph.always`` also counts the other branch of a split."""
    other = q.g.reach(q.g.starts + q.g.globals, via)
    return [i for i in ids if via and i in q.A and i not in other]


def first(q, people):
    """The people who can get their task before anybody else in ``people`` had one."""
    return [i for i in people if i in q.g.reach(q.g.starts, rest(people, [i]))]


def together(q, a, b):
    """``a`` and ``b`` run side by side: after a split, or after a step that two plain arrows leave."""
    g = q.g
    forks = [i for i, x in q.n.items() if "Gateway" not in x["k"] and sum(f["a"] == i and not f["cond"] for f in g.flows) > 1]
    apart = not set(b) & g.after(a) and not set(a) & g.after(b)
    return bool(a and b) and apart and (both(g, a, b) or any(set(a) & g.after(i) and set(b) & g.after(i) for i in forks))


def joined(q, groups, to):
    """Whatever runs side by side comes together before ``to``: in a join, or at the end of the stage it all runs in."""
    g = q.g
    joins = [i for i, x in q.n.items() if re.search("parallel|inclusive|complex", x["k"]) and sum(f["b"] == i for f in g.flows) > 1]
    if any(all(j in g.after(a) for a in groups) and set(to) & g.after(j) for j in joins):
        return True
    return any(x["k"] == "subProcess" and all(g.inside(i, u) for a in groups for i in a) and not any(g.inside(i, u) for i in to) for u, x in q.n.items())


def goes_on(q, t):
    """What this timer starts leaves the work alone: it stops no step, and it doesn't end the process."""
    beside = q.n[t]["k"] == "intermediateCatchEvent" or not q.n[t]["stops"]
    return beside and not any(q.n[j]["ev"] == "terminate" for j in q.g.after(t) if j in q.n)


def watches(q, t, i):
    """This timer runs while step ``i`` does: it sits on the step or on a stage around it, or it waits beside it."""
    return t in q.g.on(i, "timer") or both(q.g, [t], [i])


def press(q):
    g = q.g
    # the first to get a task after the form is the lawyer, whatever the task is called
    law = first(q, judges(q))
    # marketing may get a task of its own, or the form it started with once more
    back = [i for i in rest(q.F(PERSON), law) if i in g.after(law)]
    post = app(q, "teams|post|press|channel|publish", r"teams|\bpost")
    inp = comes_in(q)
    return [
        ("e", "the form starts it", q.called()),
        ("e", "the lawyer gets a task", bool(law)),
        ("e", "marketing gets a task", bool(back)),
        ("e", "Teams gets the post", bool(post)),
        one(q),
        ("b", "the title and the text come in", bool(re.search("title|headline|subject", inp)) and bool(re.search("text|body|content|release|copy|draft", inp))),
        ("b", "nothing is posted before the lawyer approves", bool(law and post) and g.always(law, post) and not set(post) & q.plain(law)),
        ("b", "what is approved goes out without marketing", bool(law and post) and bool(set(post) & g.after(law, back)) and not set(back) & g.after(post)),
        ("b", "marketing changes it when it's sent back", bool(law and back) and not set(back) & q.plain(law)),
        ("b", "the lawyer reads it again after every change", bool(back and post) and g.always(law, post, back) and bool(set(law) & g.after(back))),
        ("d", "the lawyer sees the text", bool(law) and all(shows(q, i, "text|body|content|release|copy|draft") for i in law)),
        ("d", "the lawyer can write what's wrong", field(q, law)),
        ("d", "marketing sees what's wrong", passed_on(q, law, back)),
        ("d", "marketing can change the text", field(q, back)),
        ("d", "the lawyer gets the changed text, not the old one", passed_on(q, back, law)),
    ]


def samples(q):
    g = q.g
    boss = judges(q)
    rob = typed(q, ROBOT, "robot|ship")
    m = app(q, MAIL + "|refus|declin|sorry|reject")
    # two days, or a date that is worked out when the request comes in
    two = [t for t in q.timers if (t in q.t(2) or q.from_date(t)) and set(rob) & g.after(t)]
    # an email that the sample is on its way is extra; this is the one without a sample
    no = [i for i in m if i in g.after(boss, two + rob)]
    inp = comes_in(q)
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the sales manager gets a task", bool(boss)),
        ("e", "the robot ShipSample ships it", bool(rob)),
        ("e", "the person gets an email", bool(m)),
        one(q),
        ("b", "name, address, email and tile come in", all(re.search(w, inp) for w in ("name", "addr|street", "mail", "tile|sample|product|item|which"))),
        ("b", "nothing is shipped before the manager could say no", bool(boss and rob) and g.always(boss, rob)),
        ("b", "after two days without an answer it goes out", bool(two) and not any(set(m) & q.plain(t) - g.after(rob) for t in two)),
        # or the manager could still say no to a sample that is on its way
        ("b", "and then the manager's task is over", bool(two) and all(any(ends_waiting(q, t, i) for t in two) for i in boss)),
        ("b", "a no gives an email and no sample", bool(no and rob) and not set(rob) & g.after(no)),
        ("d", "the manager sees the request", bool(boss) and all(shows(q, i, "tile|sample|product|item|name|address|mail") for i in boss)),
    ]


def weeksales(q):
    g = q.g
    rob = typed(q, ROBOT, "robot|export")
    ai = typed(q, AI, r"\bagent\b")
    m = app(q, MAIL + r"|director|summary|report|alert|\bit\b")
    er = [e for i in rob for e in q.errs(i)]
    # the robot's failure is caught as an error, or it is a choice on what the robot gave back
    helpdesk = [i for i in m if i in g.after(rob, ai) | g.after(er, ai)]
    boss = rest(m, helpdesk)
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "a schedule starts it", any(q.n[i]["ev"] == "timer" for i in g.starts)),
        ("e", "the robot SalesExport gets the sales", bool(rob)),
        ("e", "an agent writes the summary", bool(ai)),
        ("e", "the director gets an email", bool(boss)),
        ("e", "IT gets an email", bool(helpdesk)),
        one(q),
        ("b", "every Friday at 16:00 UTC", weekly(q, 4, 16)),
        ("b", "the robot, then the summary, then the email", bool(rob and ai and boss) and g.always(rob, ai) and g.always(ai, boss)),
        ("b", "when the robot fails, IT hears and the director doesn't", bool(helpdesk and boss) and not set(boss + ai) & g.after(helpdesk) and (bool(set(helpdesk) & g.after(er)) if er else bool(re.search("fail|error|success|ok|status|state|empty|null|undefined", g.conds(), re.I)))),
        ("b", "when it works, IT hears nothing", bool(helpdesk and boss) and bool(set(boss) & g.after(rob, helpdesk)) and not set(helpdesk) & g.after(boss)),
        ("d", "the agent is given what the robot got", passed_on(q, rob, ai) or bool(re.search(r"vars\.\w*(sale|export|figure|till|report)", ax, re.I))),
    ]


def privacy(q):
    g = q.g
    hu = judges(q)
    rob = typed(q, ROBOT, r"\brobot\b|crm|shop")
    crm = named(q, rob, "crm")
    shop = rest(rob, crm)
    review = [i for i in hu if i in g.after(rob)]
    ident = rest(hu, review)
    m = app(q, MAIL + "|officer|refus|late|overdue")
    # 20 days, or a date that is worked out from the day the request came in
    twenty = [t for t in q.timers if t in q.t(20) or q.from_date(t) and re.search(r"(?<!\d)20(?!\d)", tests(q) + q.timers[t])]
    warn = only_by(q, twenty, m)
    m = rest(m, warn)
    last = [i for i in m if i in g.after(review)]
    no = [i for i in m if i in g.reach(g.starts, rob)]
    work = ident + rob + review
    late = [t for t in twenty if set(warn) & g.after(t)]
    inp = comes_in(q)
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the privacy team gets a task to check who it is", bool(ident)),
        ("e", "the robots CrmExport and ShopExport get the data", bool(crm and shop)),
        ("e", "the privacy team gets a task to go through it", bool(review)),
        ("e", "the person gets an email", bool(last)),
        ("e", "the privacy officer gets an email", bool(warn)),
        one(q),
        ("b", "name and email come in", "name" in inp and "mail" in inp),
        ("b", "no data before the person is known", bool(ident and crm and shop) and g.always(ident, crm) and g.always(ident, shop) and not set(rob) & q.plain(ident)),
        ("b", "somebody else gets an email and nothing more", bool(no) and not set(rest(rob + review + last, no)) & g.after(no)),
        ("b", "both robots at the same time", together(q, crm, shop)),
        ("b", "the team starts when both are done", bool(crm and shop and review) and g.always(crm, review) and g.always(shop, review) and joined(q, [crm, shop], review)),
        ("b", "nothing is sent before the team went through it", bool(review and last) and g.always(review, last)),
        ("b", "the 20 days count from the request, so over all of the work", bool(late) and any(all(watches(q, t, i) for i in work) for t in late)),
        ("b", "the work goes on after that email", bool(late) and all(goes_on(q, t) for t in late)),
        # a timer on a stage ends with the stage; one that waits beside the work has to be stopped, or look first
        (
            "b",
            "nobody is warned about what is finished",
            bool(late and last)
            and all(q.n[t]["k"] != "intermediateCatchEvent" or not set(warn) & q.plain(t) or any(q.n[j]["ev"] == "terminate" for j in g.after(last) if j in q.n) for t in late),
        ),
        ("d", "the team sees who asks", bool(ident) and all(shows(q, i, "name|mail|person|request") for i in ident)),
        ("d", "the team sees what the robots found", bool(review) and (passed_on(q, rob, review) or all(shows(q, i, "crm|shop|data|export|file|record|result|found") for i in review))),
        ("d", "the team can hand back what may be sent", field(q, review)),
    ]


def kundsvar(q):
    # the user writes Swedish; nobody asked for the names of the steps to be in it, so both languages count
    g = q.g
    ai = typed(q, AI, r"\bagent\w*\b")
    hu = q.F(PERSON)
    zen = app(q, "zendesk|svar|skicka|kund|ärende|stäng|repl|answer|send|close|ticket|mail", "zendesk|skicka|stäng|send|close")
    close = named(q, zen, r"stäng|avsluta|clos|solve|markera.*löst")
    look = [i for i in rest(named(q, zen, READS), close) if i in g.after(i)]
    send = [i for i in rest(zen, close, look) if hu and i in g.after(hu)]
    # Zendesk tells when the customer writes back, or the process looks there again and again
    answer = waits(q)
    heard = answer or look
    three = [t for t in q.timers if (t in q.t(3) or q.from_date(t) or look and re.search(r"(?<!\d)3(?!\d)", tests(q))) and set(close) & g.after(t)]
    ax = " ".join(q.n[i]["xml"] for i in ai)
    return [
        ("e", "a new ticket starts it, not a clock", bool(g.starts) and all(q.n[i]["ev"] != "timer" for i in g.starts)),
        ("e", "an agent drafts the reply", bool(ai)),
        ("e", "customer service gets a task", bool(hu)),
        ("e", "Zendesk sends the reply", bool(send)),
        ("e", "waits for the customer's reply itself, or keeps looking for it", bool(heard)),
        ("e", "Zendesk closes the ticket", bool(close)),
        one(q),
        ("b", "every draft goes past a colleague", bool(ai and hu and send) and g.always(ai, hu) and g.always(hu, send) and g.always(hu, send, ai)),
        ("b", "a customer who writes back gets a new draft, and the colleague reads that too", bool(heard and ai and send) and any(set(ai) & g.after(i, three) for i in heard) and g.always(ai, send, heard) and g.always(hu, send, heard)),
        ("b", "after three days of silence the ticket is closed", bool(close) and only_by(q, three, close) == close),
        ("b", "a customer who writes back stops the three days", bool(three and heard) and (any(ends_waiting(q, t, i) or ends_waiting(q, i, t) for t in three for i in answer) and not set(close) & g.after(answer, three + ai) or bool(look) and not set(close) & q.plain(look))),
        ("d", "the colleague sees the draft", bool(hu) and (passed_on(q, ai, hu) or all(shows(q, i, "förslag|forslag|svar|utkast|draft|repl|answer|suggest") for i in hu))),
        ("d", "the colleague can change it", field(q, hu)),
        ("d", "what the colleague made of it is sent", not_stale(q, hu, send)),
        ("d", "the agent is given what the customer wrote", bool(re.search(r"vars\.\w", ax))),
    ]


def customs(q):
    g = q.g
    read = q.F("^IXP") + typed(q, AI, r"\bagent\b")
    rob = typed(q, ROBOT, r"\brobot\b|FileDeclaration")
    hu = q.F(PERSON)
    dock = named(q, hu, "warehouse|dock")
    fix = rest(hu, dock)
    sms = app(q, r"twilio|sms|\btext|message|driver", r"twilio|sms|\btext (the )?(driver|message)")
    # customs turning it down is an error of the robot, or an answer that a choice looks at
    er = [e for i in rob for e in q.errs(i)]
    return [
        ("e", "an email starts it", q.start(conn=True)),
        ("e", "document reading or an agent reads the invoice", bool(read)),
        ("e", "the robot FileDeclaration hands it in", bool(rob)),
        ("e", "the customs team gets a task", bool(fix)),
        ("e", "Twilio sends the text message", bool(sms)),
        ("e", "the warehouse gets a task", bool(dock)),
        one(q),
        ("b", "the invoice is read before anything is handed in", bool(read and rob) and g.always(read, rob)),
        ("b", "what customs turns down goes to the team, and then to the robot again", bool(rob and fix) and g.always(rob, fix) and bool(set(fix) & g.after(rob)) and bool(set(rob) & g.after(fix))),
        ("b", "as often as it takes", bool(rob and fix) and any(i in g.after(i) for i in fix)),
        ("b", "nothing is final before the robot handed in the corrected one", bool(rob and fix and sms and dock) and g.always(rob, sms + dock, fix)),
        ("b", "the driver and the warehouse hear only when customs accepts it", bool(rob and sms and dock) and g.always(rob, sms) and g.always(rob, dock) and (bool(set(fix) & g.after(er)) or not set(sms + dock) & q.plain(rob))),
        ("b", "what is accepted at once needs nobody of the team", bool(fix and sms) and bool(set(sms) & g.after(rob, fix))),
        ("b", "the driver and the warehouse at the same time", together(q, sms, dock)),
        ("d", "the team sees the reason", bool(fix) and all(shows(q, i, "reason|why|error|reject|refus|messag|remark|result|response|fault|comment|status|answer") for i in fix)),
        ("d", "the team can correct the details", field(q, fix)),
        ("d", "the robot gets the corrected details, not the old ones", not_stale(q, fix, rob)),
    ]


def accounts(q):
    g = q.g
    rob = typed(q, ROBOT, r"\brobot\b|register|OpenAccount")
    opens = named(q, rob, r"\bopen|OpenAccount|creat")
    reg = rest(rob, opens)
    ai = typed(q, AI, r"\bagent\b")
    hu = q.F(PERSON)
    call = [i for i in hu if i in g.after(opens)]
    comp = named(q, rest(hu, call), "complian")
    am = rest(hu, call, comp)
    m = app(q, MAIL + "|ask|request|passport|welcome|clos|chase")
    got = waits(q) or [i for i in app(q, "mail|passport|inbox", "mail|inbox") if re.search(READS, q.n[i]["name"], re.I) and i in g.after(i)]
    m = rest(m, got)
    seven = q.t(7)
    # 21 days from the question, 14 more after the reminder, or a third round of seven
    late = q.t(21) + [t for t in q.t(14) if t in g.after(seven)] + [t for t in seven if t in g.after(t)]
    ask = [i for i in m if got and set(got) & g.after(i) and i in g.reach(g.starts, q.timers)]
    chased = named(q, m, "remind|chase|again|follow")
    welcome = [i for i in m if i in g.after(opens)]
    others = rest(m, ask, chased, welcome)
    closing = only_by(q, late, others) or [i for i in others if i in g.after(late)]
    remind = chased or only_by(q, seven, rest(m, ask, closing, welcome))
    no = [i for i in others if i in g.after(comp + am, opens)]
    inp = comes_in(q)
    return [
        ("e", "the website starts it", q.called()),
        ("e", "the robot RegisterLookup looks in the trade register", bool(reg)),
        ("e", "an agent searches the news", bool(ai)),
        ("e", "the company is asked for the passports by email", bool(ask)),
        ("e", "waits for the passports themselves", bool(got)),
        ("e", "the compliance officer gets a task", bool(comp)),
        ("e", "an account manager gets a task to decide", bool(am)),
        ("e", "the robot OpenAccount opens it", bool(opens)),
        ("e", "an account manager gets a task to call", bool(call)),
        one(q),
        ("b", "name, registration number and email come in", bool(re.search("name|company", inp)) and bool(re.search("reg|number", inp)) and "mail" in inp),
        ("b", "the three things at the same time", all(together(q, a, b) for a, b in ((reg, ai), (reg, ask), (ai, ask)))),
        ("b", "a reminder after 7 days, and the passports are still welcome", any(set(remind) & g.after(t) and (not q.n[t]["stops"] or set(got) & g.after(t)) for t in seven)),
        ("b", "after 21 days it is closed with an email, and nothing is opened", bool(late and closing) and (any(set(closing) & g.after(t) and not set(opens + comp + am) & g.after(t, got) for t in late) or flagged(q, late, closing))),
        # the way without passports may run through the same join and be closed behind it
        ("b", "nobody decides before all three are there", all([reg, ai, got, opens, comp, am]) and all(g.always(x, opens + comp + am) for x in (reg, ai, got + late)) and joined(q, [reg, ai, got], opens + comp + am)),
        ("b", "under 30 it is opened without anybody", bound(q, "<", 30) and bool(opens and comp + am) and bool(set(opens) & g.reach(g.starts, comp + am))),
        ("b", "above 70 is for compliance, so 70 isn't", bound(q, ">", 70)),
        ("b", "either compliance or an account manager decides, never both", bool(comp and am) and split(q, comp, am)),
        ("b", "a no gives an email and no account", bool(no and opens and comp and am) and all(set(no) & g.after(i, opens) for i in comp + am) and not set(opens + call + welcome) & g.after(no)),
        ("b", "a yes opens the account", bool(opens and comp and am) and all(set(opens) & g.after(i) and not set(opens) & q.plain(i) for i in comp + am)),
        ("b", "the welcome email and the call come once it's open", bool(opens and welcome and call) and g.always(opens, welcome) and g.always(opens, call)),
        ("d", "who decides sees the score", bool(comp and am) and all(shows(q, i, "score|risk") for i in comp + am)),
        ("d", "who decides sees which company it is", bool(comp and am) and all(shows(q, i, "company|name|regist") for i in comp + am)),
        ("d", "who calls sees whom", bool(call) and all(shows(q, i, "company|name|mail|contact|phone") for i in call)),
    ]


def paint(q):
    g = q.g
    hu = q.F(PERSON)
    # the lab tests first; somebody whose work leads to a test is production, and who is left is the plant manager
    others = rest(hu, first(q, hu))
    again = [i for i in named(q, others, r"\blab\b|\btest") if not named(q, [i], "pigment|manager")]  # a test drawn once for each round
    lab = rest(hu, rest(others, again))
    pigment = [i for i in rest(hu, lab) if set(lab) & g.after(i)]
    boss = rest(hu, lab, pigment)
    db = q.F("^DataFabric") or app(q, "batches table|fabric", "batches table|fabric")
    chat = rest(app(q, "teams|shift|leader", "teams|shift leader"), db)
    waste = rest(app(q, r"waste|disposal|pick (it |the batch |batch )?up|throw", "waste company"), db, chat)
    outlet = rest(app(q, "outlet|sharepoint", "outlet list|sharepoint"), db, chat, waste)
    sales = rest(app(q, r"\bsales\b", rf"({MAIL}).*\bsales\b"), db, chat, waste, outlet)
    sap = rest(app(q, r"\bsap\b|releas", r"\bsap\b"), db, chat, waste, outlet, sales)
    rob = typed(q, ROBOT, r"\brobot\b|label")
    four = [t for t in q.t(4 / 24) if set(chat) & g.after(t)]
    told = tests(q).replace("&gt;", ">").replace("&lt;", "<")
    # the reminder's own end isn't an end of the batch
    ends = rest(done(q), only_by(q, four, done(q)))
    inp = io(q, "input").lower()
    which = "batch|number|colou?r"
    return [
        ("e", "the production system calls it", q.called()),
        ("e", "the lab gets a task", bool(lab)),
        ("e", "production gets a task", bool(pigment)),
        ("e", "the plant manager gets a task", bool(boss)),
        ("e", "SAP releases the batch", bool(sap)),
        ("e", "the robot PrintLabels prints the labels", bool(rob)),
        ("e", "sales gets an email", bool(sales)),
        ("e", "SharePoint gets the second choice", bool(outlet)),
        ("e", "the waste company gets an email", bool(waste)),
        ("e", "Data Fabric keeps how it went", bool(db)),
        ("e", "the shift leader gets a message on Teams", bool(chat)),
        one(q),
        ("b", "batch number and colour come in", bool(re.search("batch|number", inp)) and bool(re.search("colou?r", inp))),
        ("b", "1.0 is still good", bound(q, "<=", r"1(?:\.0+)?")),
        ("b", "above that, pigment and then another test", bool(lab and pigment) and g.always(lab, pigment) and not set(pigment) & q.plain(lab) and not set(boss + sap) & g.after(pigment, lab)),
        # counted in a round, from 0 or from 1, before or after the test; or three tests drawn one after the other
        ("b", "three tests at most", bool(lab) and (bool(re.search(r"(<=?|>=?|={2,3})\s*[23](?![\d.])", told)) if any(i in g.after(i) for i in lab) else len(lab) == 3)),
        ("b", "the plant manager only when it isn't good after the tests", bool(lab and boss and sap) and g.always(lab, boss) and not set(boss) & q.plain(lab) and bool(set(sap) & g.reach(g.starts, boss)) and not set(lab) & g.after(boss)),
        ("b", "the labels and sales at the same time, once it's released", bool(sap) and g.always(sap, rob) and g.always(sap, sales) and together(q, rob, sales)),
        ("b", "second choice or thrown away, as the manager decides", bool(boss and outlet and waste) and g.always(boss, outlet) and g.always(boss, waste) and not set(outlet) & g.after(waste) and not set(waste) & g.after(outlet)),
        ("b", "what is thrown away isn't released", bool(waste and sap) and not set(sap + sales) & g.after(waste) and not set(waste) & g.after(sap)),
        ("b", "4 hours for every test, and the lab keeps its task", bool(four and lab) and all(any(watches(q, t, i) and (goes_on(q, t) or i in g.after(t)) for t in four) for i in lab)),
        ("b", "the shift leader hears only then", bool(chat) and only_by(q, four, chat) == chat),
        ("b", "every batch gets its line, however it ends", bool(db) and g.always(db, ends)),
        ("d", "the lab can fill in the difference", field(q, lab)),
        ("d", "the lab, production and the manager see which batch it is", bool(lab and pigment and boss) and all(shows(q, i, which) for i in hu)),
    ]


KEYS = dict(press=press, samples=samples, weeksales=weeksales, privacy=privacy, kundsvar=kundsvar, customs=customs, accounts=accounts, paint=paint)
