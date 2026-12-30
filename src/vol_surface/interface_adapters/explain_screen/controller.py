"""Turns a question about a screen into a use case request."""

from collections.abc import Sequence

from vol_surface.interface_adapters.explain_screen.state import ExchangeState, ScreenContext
from vol_surface.use_cases.explain_screen.input_boundary import ExplainScreenInputBoundary
from vol_surface.use_cases.explain_screen.input_data import Exchange, ExplainScreenInputData


class ExplainScreenController:
    def __init__(self, interactor: ExplainScreenInputBoundary) -> None:
        self._interactor = interactor

    def ask(self, question: str, context: ScreenContext, earlier: Sequence[ExchangeState]) -> None:
        self._interactor.execute(
            ExplainScreenInputData(
                screen=context.screen,
                question=question,
                about="\n\n".join(filter(None, (context.about, context.background))),
                facts=context.facts,
                earlier=tuple(
                    Exchange(exchange.question, exchange.answer)
                    for exchange in earlier
                    # A bad answer would lead to more of them.
                    if exchange.screen == context.screen
                    and exchange.answer
                    and not (exchange.error or exchange.warning)
                ),
            )
        )

    def stop(self) -> None:
        self._interactor.stop()
