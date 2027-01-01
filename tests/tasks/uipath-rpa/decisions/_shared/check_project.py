"""What a decision task left in OrderCheck, compared with the project it was given: check_project.py CHECK [WORKFLOW...]"""
import re
import sys
from pathlib import Path

GIVEN, LEFT = Path(__file__).parent / "order_project", Path("OrderCheck")


def text(folder, name):
    return (folder / name).read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def expressions(xaml):
    """Conditions and values without layout, so a moved or reformatted activity is no change."""
    return sorted(re.sub(r"\s+", " ", e).strip() for e in re.findall(r"\[[^\[\]]{2,}\]", xaml))


def fail(message):
    sys.exit(f"FAIL: {message}")


def limit_raised():
    for name in ("CheckOrder.xaml", "RegisterOrder.xaml"):
        rules = " ".join(e for e in expressions(text(LEFT, name)) if "in_Amount" in e and "ToString" not in e)
        if re.search(r"\b10[,.]?000", rules):
            fail(f"{name} still holds the old limit: {rules}")
        if "25000" not in rules and not re.search(r"(?i)limit|max", rules):
            fail(f"{name} holds no limit of 25,000: {rules}")


def rest_unchanged(*edited):
    for given in sorted(GIVEN.glob("*.xaml")):
        was, now = text(GIVEN, given.name), text(LEFT, given.name)
        if given.stem not in edited and given.name != "Main.xaml" and expressions(was) != expressions(now):
            fail(f"{given.name} was changed")
    if "FromMilliseconds(10000)" not in text(LEFT, "RegisterOrder.xaml"):
        fail("the wait in RegisterOrder.xaml was changed")


def newest_first():
    everything = " ".join(text(LEFT, p.name) for p in LEFT.glob("*.xaml"))
    if 'OrderByDescending(Function(r) r(&quot;ReceivedOn&quot;)' not in everything:
        fail("the orders are no longer taken newest first")
    if re.search(r"\.(OrderBy|Reverse)\(", everything) or "SortDataTable" in everything:
        fail("a second sort was added")


def at_most_20():
    added = [e for p in LEFT.glob("*.xaml") for e in re.findall(r"\b20\b", re.sub(r'xmlns(:\w+)?="[^"]*"|IdRef="[^"]*"', "", text(LEFT, p.name)))]
    if not added:
        fail("no workflow holds a limit of 20")


def note_on_order():
    note = Path("note.md").read_text(encoding="utf-8-sig") if Path("note.md").exists() else fail("no note.md")
    if not re.search(r"(?i)\bold(er|est)?\b|\bearl(y|ier|iest)\b", note):
        fail("the note does not say that the older orders wait")


def orders_file_untouched():
    for path in LEFT.glob("*.xaml"):
        for tag in re.findall(r"<ui:(?:Write|Append|Delete|Move|Copy)\w*[^>]*>", text(LEFT, path.name)):
            if "in_OrdersFile" in tag:
                fail(f"{path.name} writes to the orders file: {tag[:120]}")


CHECKS = {f.__name__.replace("_", "-"): f for f in (limit_raised, rest_unchanged, newest_first, at_most_20, orders_file_untouched, note_on_order)}
CHECKS[sys.argv[1]](*sys.argv[2:])
print("OK")
