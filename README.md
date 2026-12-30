# Volatility Surface Explorer

A desktop app that prices options, solves for the volatility the market is implying, and draws the result as an interactive 3D surface.

> **Status:** all planned milestones are finished. Ideas for later are in the [roadmap](#roadmap).

![The volatility surface, with the smiles of two expiries beside it and the expected price range below](docs/images/surface.png)

## What it does

Pick a ticker, and the app loads its options chain, removes unreliable quotes, solves for each option's implied volatility, and plots volatility against strike and expiry. A separate pricing screen compares Black-Scholes, a Monte Carlo simulation and a binomial tree for American options, and shows the Greeks. Finally, an arbitrage screen lists prices that contradict each other. Every screen can explain itself, and a language model on your own computer can answer questions about it.

The app is for learning and analysis. It does not place trades or give investment advice.

### Pricing

![An option's price in large type, above a chart of what it is worth at other stock prices](docs/images/pricing.png)

### Options chain

![Calls going up and puts going down from each strike](docs/images/chain.png)

### Arbitrage checks

![One call priced above the line that the others follow](docs/images/arbitrage.png)

### Explanations

![A question about the surface, answered beside it](docs/images/explain.png)

The screenshots show the built-in demo data.

## Use cases

### UC1: Price an option
- **Main flow:** The user enters spot, strike, time to expiry, interest rate, dividend yield, volatility and call or put, then picks a pricing model. The app shows the price and the Greeks. A chart shows what the option is worth at other stock prices, both today and on the expiry date. Monte Carlo results include a standard error. Each model calculates its own Greeks. Rates and volatility are entered as percentages.
- **Error cases:** A spot, strike, expiry or volatility that is not positive; a missing or non-numeric field.

### UC2: Load an options chain
- **Main flow:** The user enters a ticker, or clicks one of the examples that are shown until then. The app fetches the chain, filters out bad quotes, and shows what remains along with how many quotes were removed and why. The user picks an expiry date on a line in time. A chart compares the volume or open interest of calls and puts at each strike, and a heading says which there is more of. A table lists the quotes for that date.
- **Error cases:** Unknown ticker; a ticker with no listed options; no connection (saved data is used if available, and the user is told how old it is).

### UC3: Solve for implied volatility
- **Main flow:** Given an option's market price, the app finds the volatility that makes the model price match it. Options are treated as American.
- **Error cases:** A price outside the no-arbitrage bounds, or equal to what exercising the option now would pay, which has no single solution; a solver that does not converge. Either way the option is skipped and reported, never plotted as a guess.

### UC4: View the volatility surface
- **Main flow:** The app interpolates the solved volatilities onto a grid and draws a surface the user can rotate and zoom. Along the bottom, a chart shows the price range that options expect by each expiry. Clicking a date there, or moving along with the arrow keys, shows its volatility smile in 2D and marks it on the surface. A second expiry can be added to compare, and another chart shows how volatility changes with expiry. Hovering over any chart reads its values.
- **Error cases:** Too few valid quotes or expiries to build a surface.

### UC5: Check for arbitrage
- **Main flow:** The app looks for option prices that contradict each other, such as a call that costs more than a call with the same expiry and a lower strike, and for places where the surface does so. A heading says how many it found. Each one comes with the options involved and, where there is a trade, its profit per share, the largest first. Choosing one shows it on a chart, with the wrong price joined to where it should be. A table lists them all. The rules are explained in [the math](#the-math).
- **Error cases:** The same as loading a chain (UC2). Finding nothing is a normal result, and the app says so.

### UC6: Explain a screen
- **Main flow:** The user opens a panel beside any screen, which says in plain words what is on it. The user can then ask questions. A language model answers from the figures on that screen, and the app points out any figure in the answer that is not there. A few questions can be asked with one click. Each screen keeps its own conversation until the app closes.
- **Error cases:** Ollama is not running, or does not have the model; an answer that breaks off. The panel says what to do, and the built-in explanation works without a model.

## Architecture

The project uses Clean Architecture. Source code dependencies point inward only.

```
View  ->  Controller  ->  Input Boundary  <-  Interactor  ->  Domain
                                                  |
View  <-  ViewModel  <-  Presenter  ->  Output Boundary
                                                  |
                                        Gateway interface
                                                  ^
                              Market data / cache implementation
```

| Layer | Contains | May import |
|-------|----------|------------|
| `domain` | Entities, pricing models, solvers, surface | Standard library, NumPy |
| `use_cases` | Interactors, boundaries, input/output data, gateway interfaces | `domain` |
| `interface_adapters` | Controllers, presenters, view models | `use_cases` |
| `data_access` | Market data, cache and interpolation implementations | `use_cases`, `domain`, external libraries |
| `view` | Windows, forms, charts | `interface_adapters`, PySide6, PyQtGraph |
| `app` | Entry point that wires everything together | Everything |

**The rule to protect:** `domain` and `use_cases` never import PySide6, PyQtGraph, yfinance or SQLite. An automated test checks this.

### Project layout

```
volatility-surface-explorer/
  src/vol_surface/
    domain/
      option.py                 OptionContract, OptionType, OptionQuote
      chain.py                  OptionsChain
      market.py                 MarketInputs (spot, rate, dividend yield)
      greeks.py                 Greeks
      surface.py                VolatilityPoint, VolatilitySurface
      outlook.py                Volatility at the forward price, expected price range
      validation.py             Shared input checks
      pricing/
        pricing_model.py        PricingModel, GreeksCalculator (interfaces),
                                PriceEstimate
        black_scholes.py
        monte_carlo.py
        binomial_tree.py        Handles early exercise
        tree_greeks.py          Greeks from a tree's prices
        bounds.py               No-arbitrage price bounds
      solvers/
        volatility_solver.py    VolatilitySolver (interface)
        newton.py
        bisection.py
        fallback.py             Newton first, then bisection
      filters/
        quote_filter.py         QuoteFilter (interface)
        liquidity.py
        spread.py
        arbitrage_bounds.py
      arbitrage/
        arbitrage_check.py      ArbitrageCheck (interface), ArbitrageViolation
        strike_order.py
        spread_width.py
        butterfly.py
        calendar_spread.py      Checks the surface, not single quotes
        pairs.py                Shared by the checks that compare two strikes
    use_cases/
      gateways.py               OptionsChainGateway, ChainCache,
                                SurfaceInterpolator, LanguageModel (interfaces)
      filtered_chain.py         Loading and filtering, shared by use cases
      surface_builder.py        Quotes to surface, shared by use cases
      price_option/
      load_chain/
      solve_implied_vol/        Called by surface_builder, not by a screen
      build_surface/
      check_arbitrage/
      explain_screen/
        figures.py              Finds made up figures in an answer
    interface_adapters/
      view_model.py             ViewModel (observable state)
      chain_text.py             Wording shared by the ticker screens
      price_option/
      load_chain/
      build_surface/
      check_arbitrage/
      explain_screen/
        screens.py              Says in words what each screen shows
    data_access/
      yfinance_gateway.py
      cached_gateway.py
      sqlite_chain_cache.py
      demo_gateway.py           Offline sample data
      expiry.py                 Expiry dates to years
      scipy_interpolator.py     Implements SurfaceInterpolator
      native_binomial_tree.py   Implements PricingModel with vol_native
      ollama_model.py           Implements LanguageModel
    view/
      main_window.py
      navigation.py             Names of the screens, along the top
      pricing_view.py
      chain_view.py
      surface_view.py
      arbitrage_view.py
      explain_panel.py          Explanation and questions beside a screen
      explainable_screen.py     What a screen needs for that
      surface_plot.py           3D surface chart
      smile_plot.py             2D smile chart
      term_plot.py              Volatility by expiry
      range_plot.py             Expected price range by expiry
      date_line.py              Expiry dates along a line, to choose from
      chain_plot.py             Calls and puts by strike
      finding_plot.py           Why an arbitrage finding is a problem
      finding_list.py           Arbitrage findings to choose from
      axis.py                   Round numbers for the bottom of a chart
      hover_plot.py             What the 2D charts share
      expiry_picker.py          List of expiry dates
      readout.py                Label that follows the mouse over a chart
      result_header.py          Key figures above a ticker's results
      ticker_bar.py             Ticker box that runs a task in the background
      start_page.py             What a screen shows until a ticker is loaded
      sketches.py               Drawings for that
      text_table.py             Read-only table, shared by screens
      greek_tile.py             One Greek on the pricing screen
      value_plot.py             What an option is worth at each stock price
      big_number.py             Price in the largest type that fits
      text_field.py             Labelled text box with an error message
      segmented_control.py      Row of buttons for choosing one option
      style.py                  Colours, stylesheet and small helpers
      icons/
      fonts/                    Instrument Sans, and the licence it comes with
      shared_ticker.py          The ticker all screens are looking at
      loading_bar.py            Shows that a ticker is loading
      worker.py                 Runs slow work off the UI thread
    app/
      main.py
  native/                       Optional C++ package, vol_native
    src/
      binomial_tree.cpp         The same tree as binomial_tree.py, without any Python
      bindings.cpp              Makes it callable from Python
    CMakeLists.txt
    pyproject.toml
  benchmarks/
    binomial_tree.py            Times NumPy against C++
  tests/                        Mirrors src/ and native/
  docs/images/                  Screenshots for this file
  pyproject.toml
  README.md
```

Each use case folder holds its `InputBoundary`, `InputData`, `Interactor`, `OutputBoundary` and `OutputData`. The exception is `solve_implied_vol`, which returns its output to the surface builder and so has no `OutputBoundary`.

### SOLID in this project

| Principle | How it applies |
|-----------|----------------|
| **Single Responsibility** | Pricing, solving, filtering and drawing are separate classes. `SurfaceView` draws a surface and does not calculate one. |
| **Open/Closed** | The binomial tree was added by writing a new `PricingModel`, without editing the interactors. Its C++ version was added the same way. New filters and arbitrage checks on quotes work the same way. |
| **Liskov Substitution** | Every `OptionsChainGateway` returns the same types and raises the same errors, so `DemoGateway` can stand in for the live one. Shared contract tests check this. |
| **Interface Segregation** | `PricingModel` only prices. Greeks sit behind a separate `GreeksCalculator`, so the tree is not forced to provide them. `TreeGreeks` works them out from its prices. |
| **Dependency Inversion** | Interactors receive interfaces through their constructors. Only `app/main.py` knows the concrete classes. |

### Design patterns
- **Strategy:** interchangeable pricing models, solvers, filters and arbitrage checks
- **Decorator:** `CachedGateway` wraps another gateway and adds caching
- **Observer:** views update when their view model changes

## The math

**Black-Scholes** with continuous dividend yield `q`:

```
d1   = [ln(S/K) + (r - q + sigma^2 / 2) * T] / (sigma * sqrt(T))
d2   = d1 - sigma * sqrt(T)

Call = S * e^(-qT) * N(d1) - K * e^(-rT) * N(d2)
Put  = K * e^(-rT) * N(-d2) - S * e^(-qT) * N(-d1)
```

**Monte Carlo** simulates the price at expiry, then discounts the average payoff:

```
S_T = S * exp((r - q - sigma^2 / 2) * T + sigma * sqrt(T) * Z),   Z ~ N(0, 1)
```

**The binomial tree** handles **American** options, which can be exercised early. It splits the time to expiry into steps of length `dt`, in which the price moves either up or down:

```
up   = exp((r - q - sigma^2 / 2) * dt + sigma * sqrt(dt))
down = exp((r - q - sigma^2 / 2) * dt - sigma * sqrt(dt))
p    = (exp((r - q) * dt) - down) / (up - down)

Value = max(exercising now, e^(-r * dt) * (p * Value_up + (1 - p) * Value_down))
```

At expiry the value is the payoff, and the last line is then worked backwards to today. Without the choice to exercise, the tree agrees with Black-Scholes. The better known version of the tree leaves the drift out of `up` and `down`, but at very low volatility its `p` is no longer between 0 and 1, and a solver does try volatilities that low.

**Greeks** differ between the models. Black-Scholes has formulas for them. Monte Carlo averages how much each simulated payoff reacts. The tree is priced again with slightly different inputs. For American puts the difference matters. With `S = 100, K = 120, r = 5%, q = 0, sigma = 20%, T = 1`, delta is -0.71 for a European put and -0.91 for an American one, which is close to being exercised and so moves almost one for one with the stock.

**Implied volatility** is the `sigma` that solves `ModelPrice(sigma) = MarketPrice`. The surface treats options as American, so it solves with the binomial tree and bisection, which needs only prices. For European options there is a faster solver. Newton's method uses vega, which Black-Scholes provides, and falls back to bisection where vega is close to zero and Newton becomes unstable.

Some American prices have no single answer. A put with a strike of 150 on a stock at 100 is worth exactly 50 at many low volatilities, because exercising it at once is best at all of them. The solver reports such prices instead of guessing.

**What ignoring early exercise would do:** the table prices American puts at a true volatility of 20% (`S = 100, r = 4%, q = 1%`), then solves for the volatility with each model:

| Put | European model | American model |
|-----|---------------:|---------------:|
| Strike 100, 6 months | 20.49% | 19.99% |
| Strike 100, 1 year | 20.80% | 19.98% |
| Strike 100, 2 years | 21.35% | 19.98% |
| Strike 80, 2 years | 20.39% | 20.01% |

The European model does not know about the right to exercise early, so it explains the extra value with volatility that is not there. The error is largest close to the current price and for late expiries. Out-of-the-money calls hardly change, because with a dividend this small there is little to gain from exercising them early.

**Expected price range:** each expiry's volatility at the forward price `F` is read off its smile, on a straight line between the nearest two strikes. If it is right, and prices move the way Black-Scholes assumes, the price ends up in this range about 68% of the time:

```
F * exp(-sigma^2 * T / 2 - sigma * sqrt(T))   to   F * exp(-sigma^2 * T / 2 + sigma * sqrt(T))
```

**Surface:** volatilities are placed on a grid of log-moneyness, `ln(K/F)` with `F = S * e^((r - q)T)`, and time to expiry. Interpolation across expiries uses total variance, `sigma^2 * T`. The surface is not extended beyond the strikes the market quotes, so its edges are uneven.

**Arbitrage checks** look for prices that break a rule which holds whatever the market does:

| Check | The rule |
|-------|----------|
| Strike order | A call with a lower strike always pays at least as much as one with a higher strike, so it must not cost less. For puts it is the other way round. |
| Spread width | Two calls, or two puts, must not differ in price by more than their strikes do, because that gap is the most one can pay over the other. |
| Butterfly | An option must not cost more than a blend of the strikes on either side, because the blend always pays at least as much. |
| Calendar | Total variance, `sigma^2 * T`, must not fall as expiry gets longer, because a longer period contains the shorter one. |

The first three compare quotes of the same type and expiry, buying at the ask and selling at the bid, so they only report trades the quotes would allow. The calendar check reads the surface, which is built from mid prices, so its findings are warning signs and not trades.

### Assumptions and limits
- The surface treats every option as **American**, which is right for US single stocks. Options on some indices are **European**, so their volatilities would come out slightly too low.
- Monte Carlo Greeks are estimates, like its price. They use the same random numbers every time, so the same inputs give the same results.
- The surface uses a tree with 200 steps, which puts its volatilities within about 0.05 percentage points of a much finer tree.
- Interest rate and dividend yield are treated as constant.
- Free market data may be delayed or stale, which is why quotes are filtered before solving.
- The expected price range uses one volatility per expiry, so it ignores the shape of the smile. It says how uncertain the market is, not where the price will go.
- The interpolated surface is not guaranteed to be arbitrage-free.
- Options expiring within a week are left out of the surface, because small price errors move their volatility a lot.
- The filters judge each quote alone, so a stale price that is still possible in theory can pass and leave a spike.
- Arbitrage profits leave out commissions, and free quotes may be out of date, so a finding usually means a bad price and not free money.

### Limits of the explanations
- The text at the top of the panel is written by the app, from the same figures as the screen. Trust it over an answer.
- The model is small enough for a laptop, so it can misunderstand things. In testing it once explained correctly why low strikes are dearer, then ended with the opposite conclusion.
- The app checks figures, not reasoning. It does not point out a figure that is on the screen but used wrongly, or a made up one that happens to match another.
- The model only knows the figures the app gives it, which are a selection. It is told not to predict prices or recommend trades.

## Benchmark: NumPy against C++

How long it takes to price one American put on a binomial tree:

![C++ is faster at every size, but its lead shrinks as the tree grows](docs/images/benchmark.png)

| Steps | NumPy | C++ | Speedup |
|------:|------:|----:|--------:|
| 100 | 0.553 ms | 0.012 ms | 46x |
| 500 | 2.17 ms | 0.0552 ms | 39x |
| 1,000 | 4.72 ms | 0.196 ms | 24x |
| 5,000 | 43.8 ms | 5.85 ms | 7x |

The pricing screen uses 500 steps, so there the C++ version is about 39 times faster.

**Why the lead shrinks:** the tree is worked out one step at a time, and Python spends a few microseconds giving NumPy each instruction, however little there is to calculate. C++ has no such delay. In a bigger tree each instruction covers more numbers, so the delay matters less, and the calculation itself was already running in compiled code.

**How it was measured:** each time is the middle of 200 runs, on one thread. The two versions took turns, and had to agree on the price to within 0.00000001 before anything was timed. The computer was a Linux cloud machine with an Intel Xeon at 2.30 GHz, running Python 3.13.18 and NumPy 2.5.5. The C++ was built with GCC 13.3.0 at `-O3`, with no settings specific to that processor. From 500 steps up, repeated runs gave nearly the same speedups. At 100 steps they ranged from 46x to 64x.

To measure your own computer, install the C++ package as described in [setup](#setup), then run:

```bash
python benchmarks/binomial_tree.py
```

## Tech stack

| Purpose | Tool |
|---------|------|
| Language | Python 3.11+ |
| Desktop UI | PySide6 (Qt) |
| 2D and 3D charts | PyQtGraph with PyOpenGL |
| Numerics | NumPy, SciPy |
| Market data | yfinance (unofficial, so it sits behind a gateway and can be replaced) |
| Local cache | SQLite |
| Optional explanations | Ollama, which runs a language model on your own computer |
| Optional C++ code | C++17, pybind11, CMake |
| Tests | pytest |
| Code quality | Ruff, mypy |

SciPy is used outside `domain`, for surface interpolation (behind `SurfaceInterpolator`) and for checking results in tests.

## Setup

Requires Python 3.11 or newer.

```bash
git clone https://github.com/harounaiaydeh-dev/volatility-surface-explorer.git
cd volatility-surface-explorer
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m vol_surface.app.main
```

Run without an internet connection:

```bash
python -m vol_surface.app.main --demo
```

Demo mode has one made-up ticker, `DEMO`, with one overpriced call for the arbitrage checks to find, plus `NOOPT`, which shows what a ticker without options looks like.

### Questions about a screen (optional)

The Explain button works straight away. To ask questions as well, install [Ollama](https://ollama.com/download), open it, and download the model once (about 3.4 GB):

```bash
ollama pull qwen3.5:4b
```

Questions and figures go to Ollama on your own computer and not over the internet. A computer with 8 GB of memory is enough, though it helps to close other large programs. The first answer takes longer, because the model has to be loaded, and it is unloaded two minutes after the last one.

To use another model that Ollama has, give its name:

```bash
python -m vol_surface.app.main --ai-model llama3.2
```

### Faster American prices (optional)

American options are priced on a binomial tree, which is written in both Python and C++. The app works without the C++ version and uses it if it is installed. Both give the same results, but a surface needs about 20 prices for each option. On the computer used for the [benchmark](#benchmark-numpy-against-c), solving 750 options took 0.2 seconds with C++ and 17 seconds without. Building it needs a C++ compiler:

- **macOS:** `xcode-select --install`
- **Windows:** Visual Studio Build Tools, with "Desktop development with C++"
- **Linux:** `g++`, for example from `sudo apt install build-essential`

Then, from the project folder:

```bash
pip install ./native
```

To go back to the Python version, run `pip uninstall vol-native`.

### Checks

```bash
pytest
ruff check .
mypy src
```

## Testing

- **Known value:** with `S = 100, K = 100, r = 5%, q = 0, sigma = 20%, T = 1`, the call is about `10.4506` and the put about `5.5735`.
- **Put-call parity:** `Call - Put = S * e^(-qT) - K * e^(-rT)` holds across many inputs.
- **Binomial tree:** without early exercise it matches Black-Scholes. A call without dividends gains nothing from early exercise, and a put with a very long expiry approaches the known price of one that never expires.
- **Greeks:** the Black-Scholes formulas match finite-difference estimates. Monte Carlo and the tree without early exercise match the formulas.
- **Monte Carlo:** with a fixed seed, the price lands within three standard errors of Black-Scholes.
- **Implied volatility round trip:** price an option at a known volatility, solve it back, and recover the same number. Checked for European and American options.
- **Solver fallback:** very low vega cases reach bisection and still converge.
- **Expected price range:** about 68% of simulated prices end inside it, and Black-Scholes gives the same chances.
- **Arbitrage checks:** fair prices give no findings, and a price moved out of line gives the expected trade and profit.
- **C++ against Python:** both trees give the same price to nine decimal places, from almost no volatility to 2,000%. These tests are skipped if the C++ package is not installed.
- **Explanations:** made up figures are found in an answer, and rounded ones and dates in words are not mistaken for them. The tests use a stand-in for the model, so they do not judge its answers.
- **Interactors:** tested with in-memory gateways and fake presenters, with no network or UI.
- **Architecture:** a test fails if an inner layer imports an outer one.

## Roadmap

- [x] **Milestone 0, setup:** project skeleton, `pyproject.toml`, pytest, Ruff, mypy, architecture test
- [x] **Milestone 1, pricing:** Black-Scholes, Greeks, Monte Carlo, known-value tests
- [x] **Milestone 2, first screen:** UC1 working from form to result
- [x] **Milestone 3, implied volatility:** Newton, bisection, fallback, round-trip tests
- [x] **Milestone 4, market data:** demo gateway, live gateway, filters, cache
- [x] **Milestone 5, surface:** interpolation, 3D surface, 2D smile
- [x] **Milestone 6, arbitrage checks:** strike order, spread width, butterflies, calendar, screen

### Stretch goals
1. **Done:** binomial tree model for American options, in Python and C++
2. Monte Carlo variance reduction, with the improvement measured
3. C++ Monte Carlo engine that uses several threads. With one thread there is little to gain, because NumPy already runs the whole simulation as one batch in compiled code. That is why the tree was moved to C++ first.
4. SVI fit for a smoother surface

## Author

Haroun Aiaydeh
