"""The controller and the presenter, which between them keep the conversation."""

import pytest

from vol_surface.interface_adapters.explain_screen.controller import ExplainScreenController
from vol_surface.interface_adapters.explain_screen.presenter import ExplainScreenPresenter
from vol_surface.interface_adapters.explain_screen.state import (
    ExchangeState,
    ExplainScreenState,
    ScreenContext,
)
from vol_surface.interface_adapters.view_model import ViewModel
from vol_surface.use_cases.explain_screen.input_boundary import ExplainScreenInputBoundary
from vol_surface.use_cases.explain_screen.input_data import Exchange, ExplainScreenInputData
from vol_surface.use_cases.explain_screen.output_boundary import AnswerProblem


class FakeInteractor(ExplainScreenInputBoundary):
    def __init__(self) -> None:
        self.requests: list[ExplainScreenInputData] = []
        self.stopped = False

    def execute(self, input_data: ExplainScreenInputData) -> None:
        self.requests.append(input_data)

    def stop(self) -> None:
        self.stopped = True


def test_sends_the_screen_with_its_own_good_answers() -> None:
    interactor = FakeInteractor()
    ExplainScreenController(interactor).ask(
        "Why?",
        ScreenContext("Pricing", "One option.", ("Price: 10",), "Theta is time."),
        [
            ExchangeState("Pricing", "What?", "An option."),
            ExchangeState("Arbitrage", "Other screen?", "Yes."),
            ExchangeState("Pricing", "Made up?", "It is 77.", warning="Check 77."),
            ExchangeState("Pricing", "Broke off?", "It", error="Failed."),
            ExchangeState("Pricing", "Unanswered?"),
        ],
    )
    assert interactor.requests == [
        ExplainScreenInputData(
            screen="Pricing",
            question="Why?",
            about="One option.\n\nTheta is time.",
            facts=("Price: 10",),
            earlier=(Exchange("What?", "An option."),),
        )
    ]


@pytest.fixture
def view_model() -> ViewModel[ExplainScreenState]:
    return ViewModel(ExplainScreenState())


def test_an_answer_grows_and_ends(view_model: ViewModel[ExplainScreenState]) -> None:
    presenter = ExplainScreenPresenter(view_model)
    presenter.present_question("Pricing", "What?")
    assert view_model.state == ExplainScreenState((ExchangeState("Pricing", "What?"),), True)
    presenter.present_answer("An")
    presenter.present_answer("An option.")
    presenter.present_end(())
    first = ExchangeState("Pricing", "What?", "An option.")
    assert view_model.state == ExplainScreenState((first,), False)

    presenter.present_question("Pricing", "Why?")
    presenter.present_answer("Because of 77 and 88.")
    presenter.present_end(("77", "88"))
    assert view_model.state.exchanges[0] == first
    assert "77, 88" in view_model.state.exchanges[1].warning


def test_no_answer_at_all_is_said_so(view_model: ViewModel[ExplainScreenState]) -> None:
    presenter = ExplainScreenPresenter(view_model)
    presenter.present_question("Pricing", "What?")
    presenter.present_end(())
    assert view_model.state.exchanges[0].error


@pytest.mark.parametrize("problem", AnswerProblem)
def test_failures_are_explained(
    view_model: ViewModel[ExplainScreenState], problem: AnswerProblem
) -> None:
    presenter = ExplainScreenPresenter(view_model)
    presenter.present_question("Pricing", "What?")
    presenter.present_failure(problem, "tiny")
    assert not view_model.state.is_answering
    error = view_model.state.exchanges[0].error
    assert error and "{" not in error
    assert ("ollama pull tiny" in error) == (problem is AnswerProblem.NO_MODEL)
