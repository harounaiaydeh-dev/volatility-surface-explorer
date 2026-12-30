#include "binomial_tree.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <string>
#include <vector>

namespace vol_native {
namespace {

// With a larger move than this, no chance between 0 and 1 gives the right average price.
constexpr double kLargestMove = 2.0;

void require_finite(const char* name, double value) {
    if (!std::isfinite(value)) {
        throw std::invalid_argument(std::string(name) + " must be finite");
    }
}

void require_positive(const char* name, double value) {
    if (!std::isfinite(value) || value <= 0) {
        throw std::invalid_argument(std::string(name) + " must be positive and finite");
    }
}

// C++ does not stop when a number overflows. It carries on with infinity, which could
// end up hidden inside a price that looks fine.
double checked(double result) {
    if (!std::isfinite(result)) {
        throw std::overflow_error("the inputs are too extreme to price");
    }
    return result;
}

}  // namespace

double binomial_price(const Option& option, const Market& market, double volatility, int steps,
                      bool early_exercise) {
    require_positive("strike", option.strike);
    require_positive("time to expiry", option.years);
    require_positive("spot", market.spot);
    require_finite("rate", market.rate);
    require_finite("dividend yield", market.dividend_yield);
    require_positive("volatility", volatility);
    if (steps < 1) {
        throw std::invalid_argument("steps must be at least 1");
    }

    const double step_time = option.years / steps;
    const double move = volatility * std::sqrt(step_time);
    if (move >= kLargestMove) {
        throw std::invalid_argument("volatility is too high for this many steps");
    }
    const double drift = (market.rate - market.dividend_yield) * step_time - move * move / 2;

    const double up_chance =
        (std::expm1(move * move / 2) - std::expm1(-move)) / (2 * std::sinh(move));
    const double discount = checked(std::exp(-market.rate * step_time));
    const double up_weight = discount * up_chance;
    const double down_weight = discount * (1 - up_chance);
    const double undo_up = checked(std::exp(-drift - move));

    const double sign = option.is_call ? 1.0 : -1.0;
    const auto count = static_cast<std::size_t>(steps);
    std::vector<double> spots(count + 1);
    std::vector<double> values(count + 1);
    for (std::size_t ups = 0; ups <= count; ++ups) {
        const double growth = steps * (drift - move) + 2 * move * static_cast<double>(ups);
        spots[ups] = market.spot * std::exp(growth);
        values[ups] = std::max(sign * (spots[ups] - option.strike), 0.0);
    }

    checked(spots[count]);  // the highest one

    // Each pass overwrites the later step with the one before it. Position `ups` is not
    // needed again once it has been read, so one array is enough.
    for (std::size_t last = count; last > 0; --last) {
        if (early_exercise) {
            for (std::size_t ups = 0; ups < last; ++ups) {
                const double waiting = up_weight * values[ups + 1] + down_weight * values[ups];
                spots[ups] = spots[ups + 1] * undo_up;
                values[ups] = std::max(waiting, sign * (spots[ups] - option.strike));
            }
        } else {
            for (std::size_t ups = 0; ups < last; ++ups) {
                values[ups] = up_weight * values[ups + 1] + down_weight * values[ups];
            }
        }
    }
    return checked(values[0]);
}

}  // namespace vol_native
