import math
from dataclasses import replace
from itertools import product

import pytest
from scipy.integrate import quad
from scipy.stats import norm

from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.black_scholes import BlackScholes

CALL, PUT = OptionType.CALL, OptionType.PUT
MODEL = BlackScholes()

# (strike, expiry, rate, dividend yield, volatility) with spot fixed at 100
CASES = list(product([80.0, 100.0, 125.0], [0.1, 2.0], [-0.01, 0.05], [0.0, 0.03], [0.1, 0.6]))


def price(contract: OptionContract, market: MarketInputs, volatility: float) -> float:
    return MODEL.price(contract, market, volatility).value


@pytest.mark.parametrize(("option_type", "expected"), [(CALL, 10.4506), (PUT, 5.5735)])
def test_known_value(option_type: OptionType, expected: float) -> None:
    result = MODEL.price(OptionContract(100, 1, option_type), MarketInputs(100, 0.05), 0.2)
    assert result.value == pytest.approx(expected, abs=5e-5)
    assert result.standard_error is None


@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_put_call_parity(k: float, t: float, r: float, q: float, vol: float) -> None:
    market = MarketInputs(100, r, q)
    difference = price(OptionContract(k, t, CALL), market, vol) - price(
        OptionContract(k, t, PUT), market, vol
    )
    assert difference == pytest.approx(100 * math.exp(-q * t) - k * math.exp(-r * t), abs=1e-10)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_matches_integrated_payoff(
    k: float, t: float, r: float, q: float, vol: float, option_type: OptionType
) -> None:
    """Integrates the discounted payoff directly, without using the closed-form formula."""
    sd = vol * math.sqrt(t)
    drift = (r - q - vol**2 / 2) * t
    kink = (math.log(k / 100) - drift) / sd  # the payoff is zero on one side of this
    sign = 1 if option_type is CALL else -1

    def integrand(z: float) -> float:
        return sign * (100 * math.exp(drift + sd * z) - k) * norm.pdf(z)

    bounds = (kink, max(kink, 0) + 12) if option_type is CALL else (min(kink, 0) - 12, kink)
    expected = math.exp(-r * t) * quad(integrand, *bounds, epsabs=1e-11)[0]
    actual = price(OptionContract(k, t, option_type), MarketInputs(100, r, q), vol)
    assert actual == pytest.approx(expected, abs=1e-8)


@pytest.mark.parametrize("option_type", OptionType)
@pytest.mark.parametrize(("k", "t", "r", "q", "vol"), CASES)
def test_greeks_match_finite_differences(
    k: float, t: float, r: float, q: float, vol: float, option_type: OptionType
) -> None:
    contract, market = OptionContract(k, t, option_type), MarketInputs(100, r, q)
    greeks = MODEL.greeks(contract, market, vol)

    def at_spot(s: float) -> float:
        return price(contract, replace(market, spot=s), vol)

    h = 1e-4
    ds = 1e-2
    delta = (at_spot(100 + ds) - at_spot(100 - ds)) / (2 * ds)
    gamma = (at_spot(100 + ds) - 2 * at_spot(100) + at_spot(100 - ds)) / ds**2
    vega = (price(contract, market, vol + h) - price(contract, market, vol - h)) / (2 * h)
    rho = (
        price(contract, replace(market, rate=r + h), vol)
        - price(contract, replace(market, rate=r - h), vol)
    ) / (2 * h)
    # Time passing shortens the time to expiry, hence the reversed order.
    theta = (
        price(replace(contract, time_to_expiry=t - h), market, vol)
        - price(replace(contract, time_to_expiry=t + h), market, vol)
    ) / (2 * h)

    assert greeks.delta == pytest.approx(delta, abs=1e-5)
    assert greeks.gamma == pytest.approx(gamma, abs=1e-5)
    assert greeks.vega == pytest.approx(vega, abs=1e-3)
    assert greeks.rho == pytest.approx(rho, abs=1e-3)
    assert greeks.theta == pytest.approx(theta, abs=1e-3)


def test_far_out_of_the_money_price_keeps_precision() -> None:
    """A tiny price must stay positive rather than round to zero."""
    value = price(OptionContract(300, 0.25, CALL), MarketInputs(100, 0.0), 0.2)
    assert 0 < value < 1e-20


@pytest.mark.parametrize("bad", [0.0, -0.2, math.nan, math.inf])
def test_rejects_bad_volatility(bad: float) -> None:
    contract, market = OptionContract(100, 1, CALL), MarketInputs(100, 0.05)
    with pytest.raises(ValueError, match="volatility"):
        MODEL.price(contract, market, bad)
    with pytest.raises(ValueError, match="volatility"):
        MODEL.greeks(contract, market, bad)
