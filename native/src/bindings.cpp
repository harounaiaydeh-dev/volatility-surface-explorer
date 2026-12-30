// Makes the C++ code callable from Python.
#include <pybind11/pybind11.h>

#include <string>

#include "binomial_tree.hpp"

namespace py = pybind11;

namespace {

double binomial_price(double spot, double strike, double years, double rate, double dividend_yield,
                      double volatility, bool is_call, int steps, bool early_exercise) {
    // Python's other threads wait while this runs. Letting them in is meant for long work.
    // Here a call takes microseconds, and a solver making thousands of them would spend far
    // longer waiting for its next turn than calculating.
    return vol_native::binomial_price({strike, years, is_call}, {spot, rate, dividend_yield},
                                      volatility, steps, early_exercise);
}

// Lets a benchmark say what it measured.
std::string compiler() {
#if defined(__clang__)
    return "Clang " __clang_version__;
#elif defined(__GNUC__)
    return "GCC " __VERSION__;
#elif defined(_MSC_VER)
    return "MSVC " + std::to_string(_MSC_VER);
#else
    return "unknown compiler";
#endif
}

}  // namespace

PYBIND11_MODULE(vol_native, module) {
    module.doc() = "Option pricing in C++.";
    module.attr("compiler") = compiler();
    // Names are required. With this many numbers in a row, two are easily swapped.
    module.def("binomial_price", &binomial_price, py::kw_only(), py::arg("spot"),
               py::arg("strike"), py::arg("years"), py::arg("rate"), py::arg("dividend_yield"),
               py::arg("volatility"), py::arg("is_call"), py::arg("steps"),
               py::arg("early_exercise"),
               "Price an option on a binomial tree. Rates and volatility are annual decimals.\n\n"
               "Raises ValueError for inputs that make no sense, and OverflowError for ones too "
               "extreme to price.");
}
