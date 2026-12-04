"""``FrozenModel.replaced``: a changed copy is validated like a new instance."""

from __future__ import annotations

import pytest
from helpers import question
from pydantic import ValidationError

from cli_interview_kit import Command


def test_a_replaced_copy_holds_the_change_and_leaves_the_original() -> None:
    original = question(help="Before.")
    copy = original.replaced(help="After.")
    assert (copy.help, original.help) == ("After.", "Before.")
    assert copy.key == original.key


def test_a_replaced_copy_runs_the_model_validators() -> None:
    with pytest.raises(ValidationError, match="a select question needs choices"):
        question().replaced(kind="select")


def test_a_replaced_copy_rejects_an_unknown_field() -> None:
    with pytest.raises(ValidationError, match="unknown"):
        question().replaced(unknown="value")


def test_every_declaration_has_replaced() -> None:
    command = Command(name="greet", help="Say hello.", run=lambda _invocation: None)
    assert command.replaced(help="Say hi.").help == "Say hi."
