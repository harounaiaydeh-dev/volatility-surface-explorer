"""Black-Scholes prices and Greeks with a continuous dividend yield."""

import math

from vol_surface.domain.greeks import Greeks
from vol_surface.domain.market import MarketInputs
from vol_surface.domain.option import OptionContract, OptionType
from vol_surface.domain.pricing.pricing_model import GreeksCalculator, PriceEstimate, PricingModel
from vol_surface.domain.validation import require_positive


def _normal_cdf(x: float) -> float:
    # erfc keeps its precision far into the lower tail, where 1 + erf(x) would round to 0.
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _d1_d2(
    contract: OptionContract, market: MarketInputs, volatility: float
) -> tuple[float, float]:
    t = contract.time_to_expiry
    drift = market.rate - market.dividend_yield + 0.5 * volatility**2
    total_volatility = volatility * math.sqrt(t)
    d1 = (math.log(market.spot / contract.strike) + drift * t) / total_volatility
    return d1, d1 - total_volatility


class BlackScholes(PricingModel, GreeksCalculator):
    def price(
        self, contract: OptionContract, market: MarketInputs, volatility: float
    ) -> PriceEstimate:
        require_positive("volatility", volatility)
        d1, d2 = _d1_d2(contract, market, volatility)
        t = contract.time_to_expiry
        spot_pv = market.spot * math.exp(-market.dividend_yield * t)
        strike_pv = contract.strike * math.exp(-market.rate * t)

        if contract.option_type is OptionType.CALL:
            value = spot_pv * _normal_cdf(d1) - strike_pv * _normal_cdf(d2)
        else:
            value = strike_pv * _normal_cdf(-d2) - spot_pv * _normal_cdf(-d1)
        return PriceEstimate(value)

    def greeks(self, contract: OptionContract, market: MarketInputs, volatility: float) -> Greeks:
        require_positive("volatility", volatility)
        d1, d2 = _d1_d2(contract, market, volatility)
        t = contract.time_to_expiry
        q_discount = math.exp(-market.dividend_yield * t)
        spot_pv = market.spot * q_discount
        strike_pv = contract.strike * math.exp(-market.rate * t)

        # The call and put formulas differ only in this sign.
        sign = 1 if contract.option_type is OptionType.CALL else -1
        spot_term = sign * spot_pv * _normal_cdf(sign * d1)
        strike_term = sign * strike_pv * _normal_cdf(sign * d2)

        vega = spot_pv * _normal_pdf(d1) * math.sqrt(t)
        return Greeks(
            delta=sign * q_discount * _normal_cdf(sign * d1),
            gamma=q_discount * _normal_pdf(d1) / (market.spot * volatility * math.sqrt(t)),
            vega=vega,
            theta=(
                -vega * volatility / (2 * t)
                - market.rate * strike_term
                + market.dividend_yield * spot_term
            ),
            rho=t * strike_term,
        )
