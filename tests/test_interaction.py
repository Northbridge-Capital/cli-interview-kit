"""Consents: who may give them, and when."""

from __future__ import annotations

from typing import Any

import pytest
from helpers import app
from projects import APP

from cli_interview_kit import (
    App,
    Command,
    Consent,
    DeclarationError,
    Interview,
    Invocation,
)


@pytest.mark.usefixtures("unattended")
def test_yes_grants_consent(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["remove", "--name", "billing", "--yes"]) == 0
    assert "OK Deleted billing." in capsys.readouterr().err


@pytest.mark.usefixtures("unattended")
def test_without_yes_a_consent_nobody_can_give_fails(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["remove", "--name", "billing"]) == 1
    assert (
        "ERROR Delete project 'billing'? This needs consent: rerun with --yes."
        in capsys.readouterr().err
    )


@pytest.mark.usefixtures("unattended")
def test_a_safe_default_answers_a_consent_nobody_can_give(
    capsys: pytest.CaptureFixture[str],
) -> None:
    overwrite = Consent(key="overwrite", when="when files exist", safe_default=False)

    def run(invocation: Invocation) -> None:
        if not overwrite.ask(invocation.console, invocation.interaction, "Overwrite?"):
            invocation.console.warning("Kept the files.")

    command = Command(name="go", help="Go.", interview=Interview(consents=(overwrite,)), run=run)
    assert App(name="tool", description="", version="1", commands=(command,)).main(["go"]) == 0
    assert "WARN Kept the files." in capsys.readouterr().err


def test_a_consent_is_asked_at_a_terminal(
    terminal: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal("n")
    assert APP.main(["remove", "--name", "billing"]) == 0
    assert "WARN Nothing was deleted." in capsys.readouterr().err


@pytest.mark.usefixtures("unattended")
def test_an_undeclared_consent_is_a_declaration_error() -> None:
    undeclared = Consent(key="sneaky", when="never listed")

    def run(invocation: Invocation) -> None:
        undeclared.ask(invocation.console, invocation.interaction, "Sure?")

    with pytest.raises(DeclarationError, match="Consent 'sneaky' is not declared"):
        app(run=run).main(["--debug", "go"])
