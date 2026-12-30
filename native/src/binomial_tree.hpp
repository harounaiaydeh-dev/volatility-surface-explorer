// Prices options on a binomial tree. Knows nothing about Python.
#pragma once

namespace vol_native {

struct Option {
    double strike;
    double years;  // to expiry
    bool is_call;
};

struct Market {
    double spot;
    double rate;
    double dividend_yield;
};

// Follows domain/pricing/binomial_tree.py line by line, which explains the method.
//
// Throws std::invalid_argument for inputs that make no sense or a volatility too high
// for the number of steps, and std::overflow_error for numbers too large to store.
double binomial_price(const Option& option, const Market& market, double volatility, int steps,
                      bool early_exercise);

}  // namespace vol_native
