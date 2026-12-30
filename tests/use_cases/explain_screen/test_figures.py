import pytest

from vol_surface.use_cases.explain_screen.figures import unknown_figures

SCREEN = "Spot price: 1,234.50. Volatility 21.83%. Theta -0.0176. Expiry 2027-12-30, strike 100."
SCREENS = [SCREEN, SCREEN.replace("2027-12-30", "30 Dec 2027")]


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize(
    "answer",
    [
        "The price is 1,234.50, or 1234.5.",
        "Volatility is about 21.8%, or roughly 22%.",
        "It loses 0.018 a day.",  # without the minus sign, which words often replace
        "Theta is -0.0176.",
        "It expires on 2027-12-30, with a strike of $100.00.",
        "There are 2 reasons, and 1 share per option. It is a 12-month option.",
        "It ends at 100.",
        "It expires on December 30, 2027, or 30 December 2027, or Dec 30th, in late 2027.",
        "In December 2027 it ends, on the 30th of December. May it rise? Mark 100 down.",
        "",
    ],
)
def test_accepts_figures_from_the_screen(answer: str, screen: str) -> None:
    assert unknown_figures(answer, screen) == ()


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize(
    ("answer", "unknown"),
    [
        ("It could reach 150.", ("150",)),
        ("Volatility is 21.9%, not 21.83%.", ("21.9",)),
        ("Pay 3.75 for it. Yes, 3.75, or 1,500.", ("3.75", "1,500")),
        ("By 2028-01-15 it is over.", ("2028-01-15",)),
        ("By January 15, 2028 it is over.", ("January 15, 2028",)),
        ("By 29 December or in 2029.", ("29 December", "2029")),
        ("It takes 30 days.", ("30",)),  # which is only there as part of a date
        ("In December 150.50 is likely.", ("150.50",)),
    ],
)
def test_reports_the_others_once(answer: str, unknown: tuple[str, ...], screen: str) -> None:
    assert unknown_figures(answer, screen) == unknown
