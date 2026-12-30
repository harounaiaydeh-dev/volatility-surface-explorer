"""Finds figures in an answer that did not come from the screen."""

import re
from collections.abc import Sequence

# Not part of a longer word or date. Commas only between groups of three digits.
_NUMBER = re.compile(r"(?<![\w.,-])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w-]|[.,]\d)")
_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
# "December 30, 2027", "30 Dec 2027", "30th of December" or "December 2027".
_DATE_IN_WORDS = re.compile(
    r"\b(?:(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?)?"
    r"(?P<month>January|February|March|April|May|June|July|August|September|October|November"
    r"|December|(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b\.?)"
    r"(?:\s+(?P<day_after>\d{1,2})(?:st|nd|rd|th)?\b(?![.,]?\d))?(?:,?\s+(?P<year>\d{4})\b)?"
)

# Small whole numbers are mostly words, as in "two reasons" or "1 share".
_SMALLEST_FIGURE = 13


def _numbers(text: str) -> list[str]:
    """Leaves out those that are part of a date."""
    return _NUMBER.findall(_DATE_IN_WORDS.sub(" ", _DATE.sub(" ", text)))


def _dates(text: str) -> list[tuple[int, int, int]]:
    """The complete dates, as year, month and day."""
    written = [(int(y), int(m), int(d)) for y, m, d in _DATE.findall(text)]
    for date in _DATE_IN_WORDS.finditer(text):
        day, year = date["day"] or date["day_after"], date["year"]
        if day and year:
            written.append((int(year), _month(date), int(day)))
    return written


def _month(date: re.Match[str]) -> int:
    return _MONTHS.index(date["month"][:3].lower()) + 1


def _is_known(date: re.Match[str], known: Sequence[tuple[int, int, int]]) -> bool:
    """Whether the parts of the date that were written down match one of the known dates."""
    month = _month(date)
    day, year = date["day"] or date["day_after"], date["year"]
    if not (day or year):
        return True  # only a month, or the word "May"
    return any(
        month == known_month
        and (not day or int(day) == known_day)
        and (not year or int(year) == known_year)
        for known_year, known_month, known_day in known
    )


def _value(number: str) -> float:
    return abs(float(number.replace(",", "")))


def unknown_figures(answer: str, sources: str) -> tuple[str, ...]:
    """Numbers and dates in the answer that are not in the sources, not even rounded.

    A language model can make up a figure that looks right, so the user has to be told.
    """
    dates = _dates(sources)
    unknown = [
        date[0] for date in _DATE.finditer(answer) if tuple(map(int, date.groups())) not in dates
    ]
    unknown += [date[0] for date in _DATE_IN_WORDS.finditer(answer) if not _is_known(date, dates)]
    known = [_value(number) for number in _numbers(sources)]
    known += [year for year, _, _ in dates]  # which can be mentioned by itself
    for number in _numbers(answer):
        value = _value(number)
        decimals = len(number.partition(".")[2])
        if decimals == 0 and value < _SMALLEST_FIGURE:
            continue
        # The small extra covers halves, which can round either way.
        if all(abs(value - other) > 0.5 * 10**-decimals + 1e-9 for other in known):
            unknown.append(number)
    return tuple(dict.fromkeys(unknown))  # without repeats, in order
