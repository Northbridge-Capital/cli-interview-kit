"""The app: parsing, dispatch, exit codes and the error policy."""

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import CTRL_C, Keys
from helpers import Recorder, app, question
from projects import APP
from pydantic import ValidationError

from cli_interview_kit import (
    App,
    CliError,
    Command,
    Example,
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
    assert err.startswith("usage: projects new ")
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


def test_describe_prints_json_only(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["remove", "--describe"]) == 0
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


def _with_example(*argv: str, subcommand: bool = False) -> App:
    """Return an app whose ``go`` command, or ``go sub``, declares one example."""
    leaf = Command(
        name="sub" if subcommand else "go",
        help="Go.",
        options=(
            Option(dest="size", help="h", convert=whole_number),
            Option(dest="color", help="h", choices=("red",)),
            Option(dest="target", kind="positional", help="h"),
        ),
        examples=(Example(argv=argv, says="Go."),),
        run=Recorder(),
    )
    top = Command(name="go", help="Go.", subcommands=(leaf,)) if subcommand else leaf
    return App(name="tool", description="", version="1", commands=(top,))


@pytest.mark.parametrize(
    ("argv", "problem"),
    [
        (("x", "--nope"), "unrecognized arguments: --nope"),
        (("x", "--size"), "argument --size: expected one argument"),
        (("x", "--color", "blue"), "argument --color: invalid choice: 'blue'"),
        (("x", "--size", "lots"), "argument --size: 'lots': Enter a whole number"),
        ((), "the following arguments are required: target"),
    ],
)
def test_an_example_the_command_rejects_fails_the_declaration(
    argv: tuple[str, ...], problem: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(ValidationError, match="does not parse") as error:
        _with_example(*argv)
    assert problem in str(error.value)
    assert capsys.readouterr() == ("", "")


def test_a_subcommand_s_example_is_checked_under_its_full_command_line() -> None:
    _ = _with_example("x", "--size", "3", subcommand=True)
    with pytest.raises(ValidationError, match="example `tool go sub x --nope` does not parse"):
        _with_example("x", "--nope", subcommand=True)


def test_every_command_that_runs_can_describe_itself_but_only_one_that_asks_takes_yes() -> None:
    plain = Command(name="plain", help="Plain.", run=Recorder())
    group = Command(name="group", help="Group.", subcommands=(plain,))
    tool = App(name="tool", description="", version="1", commands=(group,))
    assert tool.main(["group", "plain", "--describe"]) == 0
    with pytest.raises(SystemExit):
        tool.build_parser().parse_args(["group", "plain", "--yes"])
    with pytest.raises(SystemExit):
        tool.build_parser().parse_args(["group", "--describe"])


def test_describe_needs_no_required_argument(capsys: pytest.CaptureFixture[str]) -> None:
    add = Command(
        name="add",
        help="Add a source.",
        options=(Option(dest="source", kind="positional", help="The source."),),
        run=Recorder(),
    )
    tool = App(name="tool", description="", version="1", commands=(add,))
    assert tool.main(["add", "--describe"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["command"] == "tool add"


def _usage_error(tool: App, argv: list[str], capsys: pytest.CaptureFixture[str]) -> list[str]:
    """Run ``argv``, expect a usage error, and return the lines after the usage line."""
    with pytest.raises(SystemExit) as exit_:
        tool.main(argv)
    assert exit_.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    return captured.err.splitlines()[1:]


def test_an_unknown_flag_shows_the_closest_flag_the_examples_and_describe(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _usage_error(APP, ["new", "--nme", "x"], capsys) == [
        "ERROR unrecognized arguments: --nme x",
        "INFO Did you mean `--name`?",
        "INFO Example: `projects new --yes --name ledger` (Create a library with every default.)",
        "INFO Example: `projects new --yes --name api --template service --environment prod` "
        "(Create a service deployed to prod.)",
        "INFO Run `projects new --describe` for every option.",
    ]


def test_an_unknown_command_is_named_as_one_with_the_closest_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exit_:
        APP.main(["nwe"])
    assert exit_.value.code == 2
    assert capsys.readouterr().err == (
        "usage: projects [-h] [--version] [--debug] COMMAND ...\n"
        "ERROR invalid command 'nwe' (choose from new, remove)\n"
        "INFO Did you mean `new`?\n"
    )


def test_a_missing_command_is_named_as_one(capsys: pytest.CaptureFixture[str]) -> None:
    assert _usage_error(APP, [], capsys) == ["ERROR the following arguments are required: COMMAND"]


def test_nothing_close_is_not_guessed_and_at_most_two_examples_show(
    capsys: pytest.CaptureFixture[str],
) -> None:
    examples = tuple(Example(argv=(f"x{i}",), says=f"Go {i}.") for i in range(3))
    go = Command(
        name="go",
        help="Go.",
        options=(Option(dest="target", kind="positional", help="h"),),
        examples=examples,
        run=Recorder(),
    )
    tool = App(name="tool", description="", version="1", commands=(go,))
    lines = _usage_error(tool, ["go", "x", "--zzzzzz"], capsys)
    assert lines == [
        "ERROR unrecognized arguments: --zzzzzz",
        "INFO Example: `tool go x0` (Go 0.)",
        "INFO Example: `tool go x1` (Go 1.)",
        "INFO Run `tool go --describe` for every option.",
    ]
