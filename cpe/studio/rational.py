"""Compare two numeric examples exactly. Agreement is never a proof."""

from fractions import Fraction


def _bounded(value: Fraction) -> Fraction:
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 1024:
        raise ValueError
    return value


def _parse(source: str) -> Fraction:
    if type(source) is not str or len(source) > 128 or not source.isascii():
        raise ValueError
    spaces = " \t\r\n"
    rest = source.lstrip(spaces)

    def take(token: str) -> bool:
        nonlocal rest
        if not rest.startswith(token):
            return False
        rest = rest[len(token) :].lstrip(spaces)
        return True

    def factor(depth: int) -> Fraction:
        nonlocal rest
        if depth > 16:
            raise ValueError
        if take("-"):
            return -factor(depth + 1)
        if take("+"):
            return factor(depth + 1)
        if take("("):
            value = expression(depth + 1)
            if not take(")"):
                raise ValueError
        else:
            digits = len(rest) - len(rest.lstrip("0123456789"))
            if not 1 <= digits <= 18:
                raise ValueError
            value = Fraction(int(rest[:digits]))
            rest = rest[digits:].lstrip(spaces)
        # Recursing on the right gives -2**2 == -4 and 2**1**2 == 2.
        if take("**"):
            power = factor(depth + 1)
            if power.denominator != 1 or not 0 <= power <= 4 or value == power == 0:
                raise ValueError
            value = _bounded(value ** power.numerator)
        return value

    def term(depth: int) -> Fraction:
        value = factor(depth)
        while True:
            if take("*"):
                value = _bounded(value * factor(depth))
            elif take("/"):
                value = _bounded(value / factor(depth))
            else:
                return value

    def expression(depth: int) -> Fraction:
        value = term(depth)
        while True:
            if take("+"):
                value = _bounded(value + term(depth))
            elif take("-"):
                value = _bounded(value - term(depth))
            else:
                return value

    result = expression(0)
    if rest:
        raise ValueError
    return result


def probe(left: str, right: str) -> dict:
    """Return canonical rational strings and equality for this pair only.

    Invalid, undefined (including 0**0), or oversized inputs return only
    {"status": "unavailable"}. Each side allows 128 ASCII characters, 18 digits
    per integer, 16 nested groups/signs/powers, and 1024 bits per fraction part.
    Exponents must evaluate to integers from 0 through 4.
    """
    try:
        a, b = _parse(left), _parse(right)
    except (ValueError, ZeroDivisionError):
        return {"status": "unavailable"}
    return {"status": "ok", "equal": a == b, "left": str(a), "right": str(b)}
