"""Finds figures in an answer that did not come from the screen."""

import re

# Not part of a longer word or date. Commas only between groups of three digits.
_NUMBER = re.compile(r"(?<![\w.,-])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w-]|[.,]\d)")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")

# Small whole numbers are mostly words, as in "two reasons" or "1 share".
_SMALLEST_FIGURE = 13


def _numbers(text: str) -> list[str]:
    return _NUMBER.findall(_DATE.sub(" ", text))


def _value(number: str) -> float:
    return abs(float(number.replace(",", "")))


def unknown_figures(answer: str, sources: str) -> tuple[str, ...]:
    """Numbers and dates in the answer that are not in the sources, not even rounded.

    A language model can make up a figure that looks right, so the user has to be told.
    """
    known = [_value(number) for number in _numbers(sources)]
    unknown = [date for date in _DATE.findall(answer) if date not in sources]
    for number in _numbers(answer):
        value = _value(number)
        decimals = len(number.partition(".")[2])
        if decimals == 0 and value < _SMALLEST_FIGURE:
            continue
        # The small extra covers halves, which can round either way.
        if all(abs(value - other) > 0.5 * 10**-decimals + 1e-9 for other in known):
            unknown.append(number)
    return tuple(dict.fromkeys(unknown))  # without repeats, in order
