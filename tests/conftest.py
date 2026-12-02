"""Fixtures that run commands at a fake terminal (``terminal``) or with nobody to ask."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from cli_interview_kit import interaction

ENTER = "\r"
DOWN = "\x1b[B"
UP = "\x1b[A"
TAB = "\t"
SPACE = " "
CTRL_C = "\x03"
BACKSPACE = "\x7f"


class _Pipe:
    def isatty(self) -> bool:
        return False


Keys = Callable[..., None]


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> Iterator[Keys]:
    """Yield ``keys(*chunks)``, which types into the next prompts."""
    # A console of its own: Windows would ask the real one, which a test run may not have.
    monkeypatch.setattr(interaction, "_stdin_is_terminal", lambda: True)
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):

        def keys(*chunks: str) -> None:
            pipe.send_text("".join(chunks))

        yield keys


@pytest.fixture
def unattended(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make stdin a pipe: nobody can be asked."""
    monkeypatch.setattr(sys, "stdin", _Pipe())
