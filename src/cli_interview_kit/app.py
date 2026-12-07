"""The app: one parser from the command declarations, and one error policy.

``CliError`` exits 1 with its message, Ctrl-C 130, a usage error 2, anything else 1.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from typing import Any, NoReturn

from pydantic import Field, model_validator

from cli_interview_kit._help import print_help, print_usage
from cli_interview_kit._model import FrozenModel
from cli_interview_kit.command import Command, Example, Invocation, Option
from cli_interview_kit.console import Console
from cli_interview_kit.errors import CliError
from cli_interview_kit.interaction import Interaction

_COMMAND = "_cik_command"
_PARSER = "_cik_parser"
_UNRECOGNIZED = re.compile(r"unrecognized arguments: (.+)")
_INVALID_COMMAND = re.compile(r"invalid command '([^']*)'")


class _Described(Exception):
    """Carry a command's ``--describe`` document out of argparse, before it checks the rest."""

    def __init__(self, document: dict[str, Any]) -> None:
        super().__init__(document)
        self.document = document


class _DescribeAction(argparse.Action):
    """Raise the command's ``--describe`` document as argparse reads it, as ``--help`` exits."""

    def __init__(
        self,
        option_strings: list[str],
        dest: str,
        *,
        command: Command,
        command_line: str,
        help: str,
    ) -> None:
        super().__init__(option_strings, dest, nargs=0, default=argparse.SUPPRESS, help=help)
        self.command = command
        self.command_line = command_line

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> NoReturn:
        raise _Described(self.command.document(self.command_line))


class _ArgumentParser(argparse.ArgumentParser):
    """An ``ArgumentParser`` whose help and usage render through rich."""

    # add_subparsers() gives every subparser its parent's class, so this covers every command.

    examples: tuple[Example, ...] = ()
    """The examples of the command this parser parses, for its help."""

    def print_help(self, file: object = None) -> None:
        """Print the help through rich, ignoring ``file``."""
        _ = file
        print_help(self, [(e.shell(self.prog), e.says) for e in self.examples])

    def print_usage(self, file: object = None) -> None:
        """Print the usage line through rich, ignoring ``file``."""
        _ = file
        print_usage(self)

    def _check_value(self, action: argparse.Action, value: Any) -> None:
        """Reject a value outside its choices, naming an unknown command as a command."""
        if isinstance(action, argparse._SubParsersAction) and value not in action.choices:
            choices = ", ".join(action.choices)
            raise argparse.ArgumentError(None, f"invalid command '{value}' (choose from {choices})")
        super()._check_value(action, value)

    def error(self, message: str) -> NoReturn:
        """Print the usage, the message and how to get it right, then exit with status 2."""
        print_usage(self)
        console = Console()
        console.error(message)
        for hint in self._hints(message):
            console.info(hint)
        self.exit(2)

    def _hints(self, message: str) -> list[str]:
        """Return the closest flag or command to a typo, the examples, and where to read more."""
        hints: list[str] = []
        if guess := _closest(message, self._actions):
            hints.append(f"Did you mean `{guess}`?")
        hints.extend(f"Example: `{e.shell(self.prog)}` ({e.says})" for e in self.examples[:2])
        if "--describe" in self._option_string_actions:
            hints.append(f"Run `{self.prog} --describe` for every option.")
        return hints


class _Unparsable(Exception):
    """An example the command's parser rejects."""


class _CheckingParser(_ArgumentParser):
    """A parser that raises on a usage error instead of printing it and exiting."""

    def error(self, message: str) -> NoReturn:
        """Raise the message, so checking an example never prints or exits."""
        raise _Unparsable(message)


class App(FrozenModel):
    """A command-line app built from command declarations.

    Methods
    -------
    main
        Run the command ``argv`` selects and return the exit code.
    build_parser
        Return the argument parser for every declared command.
    """

    name: str = Field(min_length=1, description="Program name.")
    description: str = Field(description="Top-level help.")
    version: str = Field(min_length=1, description="What ``--version`` prints after the name.")
    commands: tuple[Command, ...] = Field(min_length=1, description="The top-level commands.")
    expected_errors: tuple[type[Exception], ...] = Field(
        default=(),
        description=(
            "Further exception types whose message is reported like a ``CliError``, "
            "for failures the app's own libraries raise."
        ),
    )

    @model_validator(mode="after")
    def _check_commands(self) -> App:
        """Reject duplicate top-level command names, and examples their command rejects."""
        names = [command.name for command in self.commands]
        if duplicated := sorted({n for n in names if names.count(n) > 1}):
            raise ValueError(f"App '{self.name}' has duplicate commands: {duplicated}.")
        parser = self._build(_CheckingParser)
        problems: list[str] = []
        for path, command in _walk(self.commands, ()):
            for example in command.examples:
                try:
                    _ = parser.parse_args([*path, *example.argv])
                except _Unparsable as error:
                    line = example.shell(" ".join((self.name, *path)))
                    problems.append(f"example `{line}` does not parse: {error}")
        if problems:
            raise ValueError("; ".join(problems) + ".")
        return self

    def main(self, argv: Sequence[str] | None = None) -> int:
        """Run the command ``argv`` selects and return the exit code.

        Parameters
        ----------
        argv
            The arguments after the program name; ``sys.argv[1:]`` if omitted.

        Returns
        -------
        The exit code: 0 on success, 1 on a failure, 130 when interrupted.

        Raises
        ------
        SystemExit
            A usage error (an unknown flag, a bad choice) exits with status 2, as argparse does.
        """
        console = Console()
        try:
            args, extra = self.build_parser().parse_known_args(argv)
        except _Described as described:
            _ = sys.stdout.write(json.dumps(described.document, indent=2) + "\n")
            return 0
        if extra:
            # Reported by the command's own parser, which knows its flags and examples.
            vars(args)[_PARSER].error(f"unrecognized arguments: {' '.join(extra)}")
        try:
            self._dispatch(console, vars(args))
        except CliError as error:
            console.error(str(error))
            return 1
        except KeyboardInterrupt:
            console.error("Aborted.")
            return 130
        except Exception as error:
            if args.debug:
                raise
            if isinstance(error, self.expected_errors):
                console.error(str(error))
                return 1
            console.error(
                f"Unexpected {type(error).__name__}: {error}. Rerun with "
                f"`{self.name} --debug ...` for the traceback."
            )
            return 1
        return 0

    def build_parser(self) -> argparse.ArgumentParser:
        """Return the argument parser for every declared command.

        Returns
        -------
        The parser, with ``--version``, ``--debug`` and one subparser per command.
        """
        return self._build(_ArgumentParser)

    def _build(self, parser_class: type[_ArgumentParser]) -> _ArgumentParser:
        """Return the parser for every declared command, every parser of ``parser_class``."""
        parser = parser_class(prog=self.name, description=self.description)
        _ = parser.add_argument(
            "--version", action="version", version=f"{self.name} {self.version}"
        )
        _ = parser.add_argument(
            "--debug",
            action="store_true",
            help="Show the full traceback when a command fails unexpectedly.",
        )
        _add_commands(parser, self.commands, (self.name,), required=True)
        return parser

    def _dispatch(self, console: Console, values: dict[str, Any]) -> None:
        """Answer the selected command's interview and run it."""
        command: Command = values[_COMMAND]
        options = {option.dest: values.get(option.dest) for option in command.options}
        interaction = Interaction.resolve(
            bool(values.get("yes")), declared=command.interview.consent_keys
        )
        answers = command.interview.run(console, interaction, values, options)
        # A command without a run has subcommands, and argparse requires one.
        assert command.run is not None  # noqa: S101 -- see the comment above
        command.run(
            Invocation(console=console, interaction=interaction, answers=answers, options=options)
        )


def _add_commands(
    parser: _ArgumentParser,
    commands: Sequence[Command],
    path: tuple[str, ...],
    *,
    required: bool,
) -> None:
    """Add a subparser for each command, recursively."""
    subparsers = parser.add_subparsers(
        dest=f"_cik_{len(path)}", metavar="COMMAND", required=required
    )
    for command in commands:
        sub = subparsers.add_parser(command.name, help=command.help, description=command.help)
        sub.examples = command.examples
        command_path = (*path, command.name)
        sub.set_defaults(**{_COMMAND: command, _PARSER: sub})
        _add_options(sub, command.options)
        if command.interactive:
            command.interview.add_arguments(sub)
        if command.run is not None:
            _add_interaction_flags(sub, command, " ".join(command_path))
        if command.subcommands:
            _add_commands(sub, command.subcommands, command_path, required=command.run is None)


def _add_options(parser: argparse.ArgumentParser, options: Sequence[Option]) -> None:
    """Add a command's plain options and positionals."""
    exclusive: dict[str, argparse._MutuallyExclusiveGroup] = {}  # pyright: ignore[reportPrivateUsage]
    for option in options:
        target: argparse._ActionsContainer = parser  # pyright: ignore[reportPrivateUsage]
        if option.exclusive is not None:
            if option.exclusive not in exclusive:
                exclusive[option.exclusive] = parser.add_mutually_exclusive_group()
            target = exclusive[option.exclusive]
        kwargs: dict[str, Any] = {"help": option.help}
        if option.metavar:
            kwargs["metavar"] = option.metavar
        if option.choices:
            kwargs["choices"] = list(option.choices)
        if option.convert is not None:
            kwargs["type"] = _reported(option.convert)
        if option.kind == "positional":
            if option.nargs:
                kwargs["nargs"] = option.nargs
            _ = target.add_argument(option.dest, **kwargs)
            continue
        if option.kind == "switch":
            kwargs["action"] = "store_true"
        elif option.kind == "append":
            kwargs["action"] = "append"
        _ = target.add_argument(option.flag, dest=option.dest, **kwargs)


def _reported(convert: Callable[[str], Any]) -> Callable[[str], Any]:
    """Wrap ``convert`` so argparse shows its ``ValueError`` message instead of dropping it."""

    def converted(value: str) -> Any:
        """Convert ``value``, reporting a ``ValueError`` as the usage error it is."""
        try:
            return convert(value)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"'{value}': {error}") from error

    return converted


def _add_interaction_flags(
    parser: argparse.ArgumentParser, command: Command, command_line: str
) -> None:
    """Add ``--describe``, and ``--yes`` when the command asks anything."""
    group = parser.add_argument_group("interaction")
    if command.interactive:
        _ = group.add_argument(
            "--yes",
            action="store_true",
            help=(
                "Never prompt: every unanswered question takes its default (one "
                "with no safe default fails, naming its flag) and every consent "
                "the command asks for is given."
            ),
        )
    _ = group.add_argument(
        "--describe",
        action=_DescribeAction,
        command=command,
        command_line=command_line,
        help=(
            "Print everything needed to run the command as JSON and exit: its "
            "examples, options, questions and consents, so an AI assistant can run it."
        ),
    )


def _closest(message: str, actions: Sequence[argparse.Action]) -> str | None:
    """Return the flag or command name closest to the one a usage error rejects, if any."""
    if unrecognized := _UNRECOGNIZED.search(message):
        words = unrecognized.group(1).split()
        typo = next((w for w in words if w.startswith("-")), words[0]).split("=")[0]
        names = [flag for action in actions for flag in action.option_strings]
    elif invalid := _INVALID_COMMAND.search(message):
        typo = invalid.group(1)
        names = [
            name
            for action in actions
            if isinstance(action, argparse._SubParsersAction)
            for name in action.choices
        ]
    else:
        return None
    return next(iter(difflib.get_close_matches(typo, names, n=1)), None)


def _walk(
    commands: Sequence[Command], path: tuple[str, ...]
) -> Iterator[tuple[tuple[str, ...], Command]]:
    """Yield every command with the names that select it, depth first."""
    for command in commands:
        command_path = (*path, command.name)
        yield command_path, command
        yield from _walk(command.subcommands, command_path)
