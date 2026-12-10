"""Check that a compiled filter expression enforces the clauses a task requires.

A substring search is not enough: `!contains(subject,'X')`, `contains(...) || true`
and `... || channel_id=='Y'` all contain the clause without enforcing it. This
accepts only a plain AND of clauses and compares each conjunct whole.
"""

from __future__ import annotations

import re

_QUOTES = "'\"`"
_NOT_WORD = re.compile(r"\bnot\b")


def _outside_literals(text: str) -> list[bool] | None:
    """True for characters outside string literals (delimiters count as inside); None if a literal is unterminated."""
    flags: list[bool] = []
    quote = ""
    escaped = False
    for char in text:
        if quote:
            flags.append(False)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char in _QUOTES:
            quote = char
            flags.append(False)
        else:
            flags.append(True)
    return None if quote else flags


def _squash(text: str) -> str | None:
    flags = _outside_literals(text)
    if flags is None:
        return None
    return "".join(char for char, outside in zip(text, flags) if not (outside and char.isspace()))


def _is_negating(text: str) -> bool:
    """True when the expression can turn a clause off: `||`, `|`, `!` (not `!=`) or `not`."""
    flags = _outside_literals(text) or []
    bare = "".join(char if outside else " " for char, outside in zip(text, flags))
    if "|" in bare or _NOT_WORD.search(bare):
        return True
    return any(char == "!" and bare[index + 1 : index + 2] != "=" for index, char in enumerate(bare))


def _top_level_parts(text: str) -> list[str] | None:
    flags = _outside_literals(text) or []
    parts: list[str] = []
    depth = 0
    start = 0
    index = 0
    while index < len(text):
        if flags[index]:
            char = text[index]
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
                if depth < 0:
                    return None
            elif char == "&" and text[index + 1 : index + 2] == "&" and depth == 0:
                parts.append(text[start:index])
                start = index + 2
                index += 1
        index += 1
    if depth:
        return None
    parts.append(text[start:])
    return parts


def _strip_outer_parens(text: str) -> str:
    while text.startswith("(") and text.endswith(")"):
        flags = _outside_literals(text) or []
        depth = 0
        for index, char in enumerate(text):
            if flags[index] and char in "()":
                depth += 1 if char == "(" else -1
                if depth == 0 and index < len(text) - 1:
                    return text
        text = text[1:-1]
    return text


def _flatten(text: str) -> list[str] | None:
    parts = _top_level_parts(text)
    if parts is None:
        return None
    conjuncts: list[str] = []
    for part in parts:
        inner = _strip_outer_parens(part)
        if inner != part:
            nested = _flatten(inner)
            if nested is None:
                return None
            conjuncts.extend(nested)
        else:
            conjuncts.append(part)
    return conjuncts


def conjuncts(expression: object) -> list[str] | None:
    """The whitespace-free clauses an expression ANDs together, or None if it is not a plain AND."""
    if not isinstance(expression, str):
        return None
    squashed = _squash(expression)
    if squashed is None or _is_negating(expression):
        return None
    flat = _flatten(squashed)
    if flat is None or any(not part for part in flat):
        return None
    return flat


def unmet_clauses(expression: object, required: list[str | re.Pattern[str]]) -> list[str]:
    """Required clauses that are not one whole conjunct of the expression.

    A string clause matches a conjunct exactly, ignoring whitespace outside literals;
    a pattern must match a whole conjunct. An expression with `||`, `!` or `not` meets none.
    """
    found = conjuncts(expression)
    unmet: list[str] = []
    for clause in required:
        if isinstance(clause, re.Pattern):
            met = bool(found) and any(clause.fullmatch(part) for part in found)
            label = clause.pattern
        else:
            met = bool(found) and (_squash(clause) or clause) in found
            label = clause
        if not met:
            unmet.append(label)
    return unmet
