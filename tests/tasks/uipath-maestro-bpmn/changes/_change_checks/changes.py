"""Each change request: the process, what may change, and what has to be true of the process afterwards."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable

from _shared.edit_check import local
from _shared.process_run import decide, process_run

from .kept import Allowed, days, fields, lines, nodes, same_events, touched, without_button, without_time

Needs = list[tuple[str, bool]]


def _run(root: ET.Element, inputs: dict, steps: dict[str, str], fire: tuple[str, ...] = ()) -> dict:
    """What happens on paper; a run that stops counts as one that did nothing."""
    try:
        run = process_run(root, inputs, steps=steps, fire=fire)
    except SystemExit as stop:
        run = {"failed": str(stop)}
    return {"ends": [], "did": [], "visited": [], "sent": {}, "vars": {}, **run}


def _name(root: ET.Element, step: str) -> str:
    e = nodes(root).get(step)
    return "" if e is None else " ".join((e.get("name") or step).split())


def _exact(name: str) -> str:
    return "^" + re.escape(name) + "$" if name else "(?!)"  # a step that is gone is never the one meant


def _new(before: ET.Element, after: ET.Element, *kinds: str) -> list[ET.Element]:
    old = nodes(before)
    return [e for i, e in nodes(after).items() if i not in old and (not kinds or local(e.tag) in kinds)]


def _new_people(before: ET.Element, after: ET.Element) -> set[str]:
    return {" ".join((e.get("name") or e.get("id")).split()) for e in _new(before, after, "userTask")}


def _answers(root: ET.Element, people: set[str], yes: bool) -> dict[str, str]:
    """What these people answer when they say yes or no, or nothing when one of them can't."""
    found: dict[str, str] = {}
    for name in people:
        try:
            found |= decide(root, _exact(name), yes)
        except SystemExit:
            return {}
    return found


def _press(name: str, *buttons: str) -> dict[str, str]:
    """A person presses these buttons, one each time the step comes, the last one from then on."""
    count = f"vars['times {name}']"
    return {_exact(name): f"({count} = ({count} || 0) + 1, {{Action: {json.dumps(buttons)}[Math.min({count}, {len(buttons)}) - 1]}})"}


# --- a new supplier ----------------------------------------------------------------
SUPPLIER = "SupplierOnboarding"
S = {
    "sanctions": "Activity_m1m7rdd", "credit": "Activity_863xijy", "risk": "Activity_n5nspl6", "compliance": "Activity_7k9s7i1", "late": "Event_jz1y2rn",
    "buyer": "Activity_iw1w21b", "route": "Gateway_m3hx5hs", "details": "Activity_x5mbphk", "erp": "Activity_4kxyh7u",
}  # fmt: skip


def _supplier(root: ET.Element, spend: float, *buttons: str, score: int = 80, **steps: str) -> dict:
    answers = {
        _exact(_name(root, S["sanctions"])): "({response: {code: 200, headers: {}, body: {hits: 0}}})",
        _exact(_name(root, S["credit"])): f"({{creditScore: {score}}})",
        _exact(_name(root, S["erp"])): "({supplierNumber: 'S-1'})",
        **(_press(_name(root, S["buyer"]), *buttons) if buttons else {}),
        **steps,
    }
    return _run(root, {"supplierName": "Acme", "country": "CA", "yearlySpend": spend, "contactChannel": "C1"}, answers)


def second_yes(before: ET.Element, after: ET.Element) -> Needs:
    people = _new_people(before, after)
    with_cfo = lambda yes: _answers(after, people, yes)  # noqa: E731
    asked = lambda run: bool(people & set(run["did"]))  # noqa: E731
    big_yes, big_no = _supplier(after, 300000, "Approve", **with_cfo(True)), _supplier(after, 300000, "Approve", **with_cfo(False))
    small, edge = _supplier(after, 100000, "Approve", **with_cfo(False)), _supplier(after, 250000, "Approve", **with_cfo(False))
    buyer_no = _supplier(after, 300000, "Reject", **with_cfo(True))
    erp = _name(after, S["erp"])
    return [
        ("a second person decides, with a way to say no", bool(people) and bool(with_cfo(False))),
        ("over 250,000 the supplier goes on once both said yes", asked(big_yes) and "Supplier active" in big_yes["ends"] and erp in big_yes["did"]),
        ("a no from the CFO ends as rejected", asked(big_no) and big_no["ends"] == ["Supplier rejected"] and erp not in big_no["did"]),
        ("a no from the CFO sets the status like any other rejection", "REJECTED" in big_no["vars"].values()),
        ("below the limit nobody else is asked", not asked(small) and "Supplier active" in small["ends"]),
        ("at exactly 250,000 nobody else is asked", not asked(edge) and "Supplier active" in edge["ends"]),
        ("the CFO isn't asked when the buyer said no", not asked(buyer_no) and buyer_no["ends"] == ["Supplier rejected"]),
        ("the CFO sees which supplier it is", any("Acme" in json.dumps(big_yes["sent"].get(name, [])) for name in people)),
    ]


def fewer_buttons(before: ET.Element, after: ET.Element) -> Needs:
    buttons = [o.get("name") for o in fields(after, S["buyer"]).get("outcomes", [])]
    text = ET.tostring(after, encoding="unicode")
    yes, no = _supplier(after, 1000, "Approve"), _supplier(after, 1000, "Reject")
    return [
        ("the buyer can approve or reject and nothing else", buttons == ["Approve", "Reject"]),
        ("nothing asks for more details any more", S["details"] not in nodes(after)),
        ("no way out waits for a button that is gone", "Ask for more" not in text),
        ("approve and reject still lead where they did", yes["ends"] == ["Supplier active"] and no["ends"] == ["Supplier rejected"]),
        ("compliance has ten days", days(after, S["late"]) == (10, False)),
        ("the deadline isn't still called five days", not re.search(r"\b(5|five)\b", _name(after, S["late"]))),
    ]


def _folder(root: ET.Element, step: str) -> tuple[str, set[str]]:
    """The folder a step runs its resource in, and the keys its bindings carry."""
    bindings = {b.get("id"): b for b in root.iter() if local(b.tag) == "binding"}
    rows = {r.get("name"): r.get("value") or r.text or "" for r in nodes(root)[step].iter() if local(r.tag) == "input"}
    found = [bindings.get(rows.get(k, "").removeprefix("=bindings.")) for k in ("name", "folderPath")]
    folder = found[1].get("default") if found[1] is not None else rows.get("folderPath", "")
    return folder, {b.get("resourceKey") for b in found if b is not None}


def settings(before: ET.Element, after: ET.Element) -> Needs:
    folder, keys = _folder(after, S["credit"])
    name, compliance = _name(after, S["buyer"]), _name(after, S["compliance"])
    low, high = _supplier(after, 1000, "Approve", score=45), _supplier(after, 1000, "Approve", score=55)
    notes = " ".join("".join(t.itertext()) for t in after.iter() if local(t.tag) == "textAnnotation")
    return [
        ("the credit check runs in Shared/Finance", folder == "Shared/Finance"),
        ("nothing still points it at the old folder", all("Purchasing" not in (k or "") for k in keys)),
        ("a score of 45 counts as high risk", compliance in low["did"]),
        ("a score of 55 doesn't", compliance not in high["did"] and name in high["did"]),
        ("the buyer sees the credit score", "55" in json.dumps(high["sent"].get(name, []))),
        ("the note on the picture says the new limit", "50" in notes and "40" not in notes),
    ]


CREDIT_BINDINGS = frozenset({"b0qwz3", "bp1uu4"})

# --- renewing certificates, inside a loop --------------------------------------------
TRAINING = "TrainingRenewals"
ASK, CHECK, RECORD = "askPersonForNewCertificate", "hrChecksCertificate", "recordNewExpiryDate"


def _training(root: ET.Element, people: list[dict], *buttons: str, fire: tuple[str, ...] = ()) -> dict:
    steps = {_exact(_name(root, "findExpiringCertificates")): f"({{list: {json.dumps(people)}}})"}
    return _run(root, {}, steps | _press(_name(root, CHECK), *(buttons or ("accept",))), fire)


def on_leave(before: ET.Element, after: ET.Element) -> Needs:
    here, away = {"name": "Ann", "email": "a@example.com", "onLeave": False}, {"name": "Bo", "email": "b@example.com", "onLeave": True}
    ask, record = _name(after, ASK), _name(after, RECORD)
    mixed, all_away, none_away = _training(after, [away, here]), _training(after, [away, away]), _training(after, [here, here])
    return [
        ("someone on leave isn't asked, the others are", mixed["did"].count(ask) == 1 and mixed["did"].count(record) == 1),
        ("the order of the list doesn't matter", _training(after, [here, away])["did"].count(ask) == 1),
        ("a list with only people on leave still finishes", ask not in all_away["did"] and all_away["ends"] == ["Week done"]),
        ("with nobody on leave everyone is asked", none_away["did"].count(ask) == 2 and none_away["ends"] == ["Week done"]),
    ]


def deadlines(before: ET.Element, after: ET.Element) -> Needs:
    ann = [{"name": "Ann", "email": "a@example.com"}]
    new = [" ".join((e.get("name") or e.get("id")).split()) for e in _new(before, after) if local(e.tag).endswith("Task")]
    second = _training(after, ann, "refuse", "accept")
    late = _training(after, ann, "accept", fire=(_exact(_name(after, "onTimeout21Days")),))
    message = [e for e in _new(before, after, "sendTask", "serviceTask") if "Intsvc." in ET.tostring(e, encoding="unicode")]
    told = [n for n in second["did"] if n in new]
    checks = [i for i, n in enumerate(second["did"]) if n == _name(after, CHECK)]
    return [
        ("people have five weeks", days(after, "onTimeout21Days") == (35, False)),
        ("the reminder comes every week", days(after, "every4Days") == (7, True)),
        ("the deadline isn't still called 21 days", not re.search(r"21|three", _name(after, "onTimeout21Days"))),
        ("the reminder isn't still called 4 days", not re.search(r"\b(4|four)\b", _name(after, "every4Days"))),
        ("one step in an app tells the site office", len(message) == 1 and len(new) == 1),
        ("it comes once, after HR accepted", len(told) == 1 and len(checks) == 2 and second["did"].index(told[0]) > checks[1]),
        ("it doesn't come when the deadline passed", bool(new) and not set(new) & set(late["did"]) and _name(after, "blockSiteAccess") in late["did"]),
    ]


# --- freight claims, with an outside agent and ways that can both apply ----------------
FREIGHT = "FreightClaims"
F = {
    "register": "Activity_ic5lcgz", "photos": "Activity_lhdjzl7", "carrier": "Activity_g44lhgb", "assess": "Activity_rj355v0", "gw": "Gateway_yipo1ti",
    "tell": "Activity_inmk8rx", "down": "Event_6mn1okm", "rules": "Activity_0dw11ea", "due": "Gateway_eloup4c", "pay": "Activity_mpve83n",
    "charge": "Activity_dpescia", "settled": "Gateway_y4q45nu", "survey": "Activity_4wxxcja", "warehouse": "Event_08zg76d", "archive": "Activity_xoftor4",
    "done": "Event_1e4bzfu",
}  # fmt: skip


def _freight(root: ET.Element, *buttons: str, fault: bool = True, amount: int = 90, fire: tuple[str, ...] = (), others: dict[str, str] | None = None) -> dict:
    steps = {
        _exact(_name(root, F["photos"])): "({damage: {kind: 'dent'}})",
        _exact(_name(root, F["carrier"])): f"({{atFault: {json.dumps(fault)}}})",
        _exact(_name(root, F["rules"])): f"({{amount: {amount}}})",
        **(others or {}),
        **_press(_name(root, F["assess"]), *buttons),
    }
    return _run(root, {"claimNumber": "C-7", "customer": "Acme", "photos": ["p1"]}, steps, fire)


def _reaches(root: ET.Element, a: str, b: str) -> bool:
    ways, seen, queue = lines(root), set(), [a]
    while queue:
        at = queue.pop()
        for x, y in ways:
            if x == at and y not in seen:
                seen.add(y)
                queue.append(y)
    return b in seen


def at_once(before: ET.Element, after: ET.Element) -> Needs:
    run = _freight(after, "Accept")
    photos, carrier, assess = (_name(after, F[k]) for k in ("photos", "carrier", "assess"))
    down = _freight(after, "Turn down")
    return [
        ("neither of the two waits for the other", not _reaches(after, F["photos"], F["carrier"]) and not _reaches(after, F["carrier"], F["photos"])),
        ("both come after the claim is registered", _reaches(after, F["register"], F["photos"]) and _reaches(after, F["register"], F["carrier"])),
        ("the assessor decides once, when both are there", run["did"].count(assess) == 1 and {photos, carrier} <= set(run["did"][: run["did"].index(assess)])),
        ("an accepted claim still ends as settled", run["ends"] == ["Claim settled"]),
        ("one that is turned down still ends that way", down["ends"] == ["Claim turned down"]),
    ]


def more_proof(before: ET.Element, after: ET.Element) -> Needs:
    new = _new(before, after)
    timed = [e for e in new if any(local(c.tag) == "timerEventDefinition" for c in e)]
    waits = [e for e in new if e not in timed and local(e.tag) in ("receiveTask", "intermediateCatchEvent", "boundaryEvent", "eventBasedGateway")]
    label = lambda es: tuple(_exact(" ".join((e.get("name") or e.get("id")).split())) for e in es)  # noqa: E731
    # deciding again may be the same step or one of its own for the second time
    assess, tell = _name(after, F["assess"]), _name(after, F["tell"])
    second = _new_people(before, after) - {assess}
    proof = _freight(after, "Turn down", "Accept", fire=label(waits), others=_answers(after, second, True))
    silent = _freight(after, "Turn down", fire=label(timed))
    accepted = _freight(after, "Accept", fire=label(timed))
    return [
        ("it waits for the customer's proof", bool(waits)),
        ("the customer has 14 days", any(days(after, e.get("id")) == (14, False) for e in timed)),
        ("with new proof the assessor decides again", proof["did"].count(assess) == 2 or (proof["did"].count(assess) == 1 and bool(second & set(proof["did"])))),
        ("a claim accepted the second time is settled like any other", proof["ends"] == ["Claim settled"] and _name(after, F["pay"]) in proof["did"]),
        ("with no proof the claim stays turned down", silent["ends"] == ["Claim turned down"] and silent["did"].count(assess) == 1),
        ("the customer hears that the claim was turned down", tell in proof["did"] and tell in silent["did"]),
        ("a claim accepted at once doesn't wait", accepted["ends"] == ["Claim settled"] and tell not in accepted["did"]),
    ]


def drop_and_move(before: ET.Element, after: ET.Element) -> Needs:
    run, down = _freight(after, "Accept"), _freight(after, "Turn down")
    warehouse, rules, archive = (_name(after, F[k]) for k in ("warehouse", "rules", "archive"))
    seen = run["visited"]
    order = lambda a, b: a in seen and b in seen and seen.index(a) < seen.index(b)  # noqa: E731
    return [
        ("nobody gets a survey", F["survey"] not in nodes(after)),
        ("the warehouse hears it before anything else happens to an accepted claim", order(warehouse, rules) and seen.count(warehouse) == 1),
        ("a claim that is turned down doesn't release the goods", warehouse not in down["visited"] and down["ends"] == ["Claim turned down"]),
        ("the claim is still paid, charged, archived and settled", order(rules, archive) and run["ends"] == ["Claim settled"]
            and {_name(after, F["pay"]), _name(after, F["charge"])} <= set(run["did"])),
        ("with nothing due it still finishes", _freight(after, "Accept", fault=False, amount=0)["ends"] == ["Claim settled"]),
    ]  # fmt: skip


def _pairs(ids: dict[str, str], *pairs: str) -> frozenset[tuple[str, str]]:
    return frozenset((ids[a], ids[b]) for a, b in (p.split(">") for p in pairs))


CHANGES: dict[str, tuple[str, Allowed, Callable[[ET.Element, ET.Element], Needs]]] = {
    "second_yes": (SUPPLIER, Allowed(cut=_pairs(S, "route>erp", "buyer>route")), second_yes),
    "fewer_buttons": (SUPPLIER, Allowed(gone=frozenset({S["details"]}), changed={S["buyer"]: without_button("Ask for more"), S["late"]: without_time}), fewer_buttons),
    "settings": (SUPPLIER, Allowed(changed={S["credit"]: None, S["risk"]: None, S["buyer"]: None}, bindings=CREDIT_BINDINGS, notes=True), settings),
    "on_leave": (TRAINING, Allowed(changed={"forEachPerson": None}, cut=frozenset({
        ("forEachPerson_start", "collectCertificate"), ("collectCertificate", "forEachPerson_end"), ("collectCertificate_start", ASK), (RECORD, "collectCertificate_end"),
    })), on_leave),
    "deadlines": (TRAINING, Allowed(changed={"onTimeout21Days": without_time, "every4Days": without_time}, cut=frozenset({
        ("checkIsAccept", RECORD), (RECORD, "collectCertificate_end"),
    })), deadlines),
    "at_once": (FREIGHT, Allowed(cut=_pairs(F, "register>photos", "photos>carrier", "carrier>assess")), at_once),
    "more_proof": (FREIGHT, Allowed(cut=_pairs(F, "tell>down", "carrier>assess", "assess>gw", "gw>tell"), joined=_pairs(F, "gw>down"), shows=frozenset({F["assess"]})), more_proof),
    "drop_and_move": (FREIGHT, Allowed(
        gone=frozenset({F["survey"]}), cut=_pairs(F, "gw>rules", "warehouse>archive"), joined=_pairs(F, "gw>warehouse", "warehouse>rules", "settled>archive"),
    ), drop_and_move),
}  # fmt: skip


def judge(change: str, before: ET.Element, after: ET.Element) -> tuple[Needs, list[str]]:
    """What the request asks for as (need, met), and everything it doesn't name that changed all the same."""
    _, allowed, needs = CHANGES[change]
    same_events(before, after)
    return needs(before, after), touched(before, after, allowed)
