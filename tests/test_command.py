"""Declaring commands and options."""

from __future__ import annotations

from typing import Any

import pytest
from helpers import question
from pydantic import ValidationError

from cli_interview_kit import App, Command, Example, Interview, Option
from cli_interview_kit.command import RESERVED_NAMES


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"kind": "value", "nargs": "*"}, "only a positional takes nargs"),
        ({"kind": "switch", "choices": ("a",)}, "a switch takes no value settings"),
        ({"kind": "positional", "exclusive": "x"}, "a positional cannot be mutually exclusive"),
    ],
)
def test_options_reject_settings_that_do_not_fit_their_kind(
    fields: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        Option(dest="thing", help="A thing.", **fields)


def test_a_command_runs_something() -> None:
    with pytest.raises(ValidationError, match="has neither a run nor subcommands"):
        Command(name="go", help="Go.")


@pytest.mark.parametrize(
    ("options", "questions"),
    [
        ((Option(dest="name", help="h"),), (question("name"),)),
        ((Option(dest="yes", kind="switch", help="h"),), ()),
        ((), (question("describe"),)),
        ((Option(dest="debug", kind="switch", help="h"),), ()),
    ],
)
def test_command_names_do_not_clash(
    options: tuple[Option, ...], questions: tuple[Any, ...]
) -> None:
    with pytest.raises(ValidationError, match="more than once or as a reserved name"):
        Command(
            name="go",
            help="Go.",
            options=options,
            interview=Interview(questions=questions),
            run=print,
        )


def test_command_names_are_unique() -> None:
    go = Command(name="go", help="Go.", run=print)
    with pytest.raises(ValidationError, match="duplicate subcommands"):
        Command(name="group", help="Group.", subcommands=(go, go))
    with pytest.raises(ValidationError, match="duplicate commands"):
        App(name="tool", description="", version="1", commands=(go, go))


def test_version_is_free_for_a_command() -> None:
    Command(name="go", help="Go.", options=(Option(dest="version", help="h"),), run=print)


def test_reserved_names_are_exactly_the_flags_the_kit_adds() -> None:
    interactive = Command(
        name="go",
        help="Go.",
        interview=Interview(questions=(question("name"),)),
        run=lambda invocation: None,
    )
    app = App(name="tool", description="A tool.", version="1", commands=(interactive,))
    parsed = vars(app.build_parser().parse_args(["go", "--name", "x"]))
    # argparse stores neither --help nor --describe; the kit's private names start with `_`.
    stored = {name for name in parsed if not name.startswith("_") and name != "name"}
    assert stored | {"help", "describe"} == RESERVED_NAMES


def test_an_example_is_shown_as_a_quoted_shell_line() -> None:
    example = Example(argv=("--name", "my project", "--yes"), says="Create it.")
    assert example.shell("tool new") == "tool new --name 'my project' --yes"
    assert Example(argv=(), says="Run it.").shell("tool go") == "tool go"


def test_an_example_says_what_it_does_in_one_short_sentence() -> None:
    with pytest.raises(ValidationError, match="at most 80 characters"):
        Example(argv=(), says="x" * 81)
