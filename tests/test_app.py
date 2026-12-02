"""The app: parsing, dispatch, exit codes and the error policy."""

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import CTRL_C, Keys
from helpers import Recorder, app, question
from projects import APP

from cli_interview_kit import (
    App,
    CliError,
    Command,
    Invocation,
    Option,
    __version__,
)
from cli_interview_kit.validators import whole_number


def test_ctrl_c_aborts_with_130(terminal: Keys, capsys: pytest.CaptureFixture[str]) -> None:
    terminal(CTRL_C)
    assert app(question("name")).main(["go"]) == 130
    assert "Aborted." in capsys.readouterr().err


def raising(error: BaseException) -> Any:
    def run(_invocation: Invocation) -> None:
        raise error

    return run


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        APP.main(["--version"])
    assert exit_.value.code == 0
    assert capsys.readouterr().out == "projects 1.0.0\n"
    assert __version__


def test_a_usage_error_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        APP.main(["new", "--no-such-flag"])
    assert exit_.value.code == 2
    err = capsys.readouterr().err
    assert err.startswith("usage: projects ")
    assert "ERROR unrecognized arguments: --no-such-flag" in err


@pytest.mark.usefixtures("unattended")
def test_cli_errors_print_their_message(capsys: pytest.CaptureFixture[str]) -> None:
    assert app(run=raising(CliError("It broke."))).main(["go"]) == 1
    assert capsys.readouterr().err == "ERROR It broke.\n"


@pytest.mark.usefixtures("unattended")
def test_expected_errors_print_their_message(capsys: pytest.CaptureFixture[str]) -> None:
    command = Command(name="go", help="Go.", run=raising(LookupError("Missing.")))
    tool = App(
        name="tool",
        description="",
        version="1",
        commands=(command,),
        expected_errors=(LookupError,),
    )
    assert tool.main(["go"]) == 1
    assert capsys.readouterr().err == "ERROR Missing.\n"


@pytest.mark.usefixtures("unattended")
def test_unexpected_errors_print_one_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert app(run=raising(RuntimeError("Boom."))).main(["go"]) == 1
    assert capsys.readouterr().err == (
        "ERROR Unexpected RuntimeError: Boom.. Rerun with `tool --debug ...` for the traceback.\n"
    )


@pytest.mark.usefixtures("unattended")
def test_debug_shows_the_traceback() -> None:
    with pytest.raises(RuntimeError, match="Boom"):
        app(run=raising(RuntimeError("Boom."))).main(["--debug", "go"])


@pytest.mark.usefixtures("unattended")
def test_interrupts_exit_130(capsys: pytest.CaptureFixture[str]) -> None:
    assert app(run=raising(KeyboardInterrupt())).main(["go"]) == 130
    assert capsys.readouterr().err == "ERROR Aborted.\n"


@pytest.mark.usefixtures("unattended")
def test_messages_are_never_read_as_markup(capsys: pytest.CaptureFixture[str]) -> None:
    assert app(run=raising(CliError("Bad value '[/bold]' and [red]x[/red]."))).main(["go"]) == 1
    assert capsys.readouterr().err == "ERROR Bad value '[/bold]' and [red]x[/red].\n"


@pytest.mark.usefixtures("unattended")
def test_subcommands_and_groups(capsys: pytest.CaptureFixture[str]) -> None:
    recorder = Recorder()
    leaf = Command(
        name="add",
        help="Add.",
        options=(Option(dest="skill", kind="positional", nargs="+", help="Skills."),),
        run=recorder,
    )
    group = Command(name="skills", help="Skills.", subcommands=(leaf,))
    tool = App(name="tool", description="", version="1", commands=(group,))
    assert tool.main(["skills", "add", "a", "b"]) == 0
    assert recorder.invocation is not None
    assert recorder.invocation.options == {"skill": ["a", "b"]}
    with pytest.raises(SystemExit):
        tool.main(["skills"])


@pytest.mark.usefixtures("unattended")
def test_a_runnable_group_does_not_need_a_subcommand() -> None:
    recorder = Recorder()
    leaf = Command(name="add", help="Add.", run=print)
    group = Command(name="skills", help="Skills.", subcommands=(leaf,), run=recorder)
    tool = App(name="tool", description="", version="1", commands=(group,))
    assert tool.main(["skills"]) == 0
    assert recorder.invocation is not None


@pytest.mark.usefixtures("unattended")
def test_options_of_every_kind() -> None:
    recorder = Recorder()
    command = Command(
        name="go",
        help="Go.",
        options=(
            Option(dest="check", kind="switch", help="h", exclusive="mode"),
            Option(dest="diff", kind="switch", help="h", exclusive="mode"),
            Option(dest="size", help="h", convert=int, metavar="N"),
            Option(dest="color", help="h", choices=("red", "blue")),
            Option(dest="tag", kind="append", help="h"),
        ),
        run=recorder,
    )
    tool = App(name="tool", description="", version="1", commands=(command,))
    assert (
        tool.main(["go", "--diff", "--size", "3", "--color", "red", "--tag", "a", "--tag", "b"])
        == 0
    )
    assert recorder.invocation is not None
    assert recorder.invocation.options == {
        "check": False,
        "diff": True,
        "size": 3,
        "color": "red",
        "tag": ["a", "b"],
    }
    with pytest.raises(SystemExit):
        tool.main(["go", "--check", "--diff"])


@pytest.mark.usefixtures("unattended")
def test_a_convert_error_is_a_usage_error_with_its_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command = Command(
        name="go",
        help="Go.",
        options=(Option(dest="size", help="h", convert=whole_number),),
        run=Recorder(),
    )
    tool = App(name="tool", description="", version="1", commands=(command,))
    with pytest.raises(SystemExit) as exit_info:
        tool.main(["go", "--size", "lots"])
    assert exit_info.value.code == 2
    assert "argument --size: 'lots': Enter a whole number" in capsys.readouterr().err


@pytest.mark.usefixtures("unattended")
def test_the_example_reports_cli_errors(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["new", "--name", "billing", "--dry-run"]) == 1
    assert "ERROR Project 'billing' already exists." in capsys.readouterr().err
    assert APP.main(["new", "--name", "fresh", "--dry-run"]) == 0
    captured = capsys.readouterr()
    assert "INFO Dry run: nothing is created." in captured.err
    assert "'name': 'fresh'" in captured.out


def test_questions_print_json_only(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["remove", "--questions"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document["command"] == "projects remove --yes"
    assert document["consents"] == [
        {
            "key": "delete",
            "when": "always: removing a project deletes it and its history",
            "safe_default": None,
        }
    ]
