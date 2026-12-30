// Makes the C++ code callable from Python.
#include <pybind11/pybind11.h>

#include "binomial_tree.hpp"

namespace py = pybind11;

namespace {

double binomial_price(double spot, double strike, double years, double rate, double dividend_yield,
                      double volatility, bool is_call, int steps, bool early_exercise) {
    // Nothing below touches Python, so its other threads can run in the meantime.
    const py::gil_scoped_release release;
    return vol_native::binomial_price({strike, years, is_call}, {spot, rate, dividend_yield},
                                      volatility, steps, early_exercise);
}

}  // namespace

PYBIND11_MODULE(vol_native, module) {
    module.doc() = "Option pricing in C++.";
    // Names are required. With this many numbers in a row, two are easily swapped.
    module.def("binomial_price", &binomial_price, py::kw_only(), py::arg("spot"),
               py::arg("strike"), py::arg("years"), py::arg("rate"), py::arg("dividend_yield"),
               py::arg("volatility"), py::arg("is_call"), py::arg("steps"),
               py::arg("early_exercise"),
               "Price an option on a binomial tree. Rates and volatility are annual decimals.\n\n"
               "Raises ValueError for inputs that make no sense, and OverflowError for ones too "
               "extreme to price.");
}
