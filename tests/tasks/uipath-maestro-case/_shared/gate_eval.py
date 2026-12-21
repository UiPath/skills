"""Evaluate a case rule gate over boolean case variables, without running any JavaScript.

Grammar (anything else is refused):
  expr   := or
  or     := and ('||' and)*
  and    := eq ('&&' eq)*
  eq     := unary (('===' | '!==' | '==' | '!=') unary)?
  unary  := '!' unary | atom
  atom   := '(' expr ')' | 'true' | 'false' | var
  var    := 'vars' ('.' | '?.') NAME | 'vars' '[' QUOTED_NAME ']'

Values follow JavaScript for these operators: an unknown variable is undefined, which is
falsy and equals neither true nor false.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(
    r"\s*(?:(===|!==|==|!=|&&|\|\||\?\.|[!().\[\]])|(true|false|vars)\b|([A-Za-z_]\w*)|'([A-Za-z_]\w*)'|\"([A-Za-z_]\w*)\")"
)
_UNDEFINED = object()


class GateError(ValueError):
    """The gate uses something outside the grammar."""


def _tokens(src: str) -> list[tuple[str, str]]:
    out, i = [], 0
    src = src.rstrip()
    while i < len(src):
        m = _TOKEN.match(src, i)
        if not m or m.end() == i:
            raise GateError(f"unsupported text at {src[i:i + 20]!r}")
        op, kw, name, sq, dq = m.groups()
        if op:
            out.append(("op", op))
        elif kw:
            out.append(("kw", kw))
        elif name:
            out.append(("name", name))
        else:
            out.append(("str", sq or dq))
        i = m.end()
    return out


def _truthy(v: object) -> bool:
    return v is not _UNDEFINED and bool(v)


def evaluate(expr: str, variables: dict[str, bool]) -> bool:
    """Truthiness of `expr` (a leading `=` or `=js:` is dropped). Raises GateError."""
    toks = _tokens(re.sub(r"^=(js:)?", "", expr.strip()))
    pos = 0

    def peek() -> tuple[str, str] | None:
        return toks[pos] if pos < len(toks) else None

    def take(kind: str, value: str | None = None) -> str:
        nonlocal pos
        t = peek()
        if not t or t[0] != kind or (value is not None and t[1] != value):
            raise GateError(f"expected {value or kind} at token {pos}, got {t}")
        pos += 1
        return t[1]

    def var() -> object:
        take("kw", "vars")
        t = peek()
        if t in (("op", "."), ("op", "?.")):
            take("op")
            name = take("name")
        else:
            take("op", "[")
            name = take("str")
            take("op", "]")
        return variables.get(name, _UNDEFINED)

    def atom() -> object:
        t = peek()
        if t == ("op", "("):
            take("op", "(")
            v = or_()
            take("op", ")")
            return v
        if t in (("kw", "true"), ("kw", "false")):
            take("kw")
            return t[1] == "true"
        return var()

    def unary() -> object:
        if peek() == ("op", "!"):
            take("op", "!")
            return not _truthy(unary())
        return atom()

    def eq() -> object:
        left = unary()
        t = peek()
        if t and t[0] == "op" and t[1] in ("===", "!==", "==", "!="):
            take("op")
            right = unary()
            same = (left is _UNDEFINED and right is _UNDEFINED) or (
                left is not _UNDEFINED and right is not _UNDEFINED and left == right
            )
            return same if t[1] in ("===", "==") else not same
        return left

    def and_() -> object:
        v = eq()
        while peek() == ("op", "&&"):
            take("op", "&&")
            right = eq()
            v = right if _truthy(v) else v
        return v

    def or_() -> object:
        v = and_()
        while peek() == ("op", "||"):
            take("op", "||")
            right = and_()
            v = v if _truthy(v) else right
        return v

    result = or_()
    if pos != len(toks):
        raise GateError(f"unexpected token {toks[pos]}")
    return _truthy(result)
