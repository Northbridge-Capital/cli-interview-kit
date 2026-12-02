"""Rich-rendered ``--help`` and usage output, built from the parser's own model.

Each flag is listed on its own line with its help beneath it; all text is printed literally.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from rich.console import Console as RichConsole
from rich.padding import Padding
from rich.text import Text

# argparse exposes its model only as underscored attributes; CI runs the oldest and newest Python.
_SUMMARIZE_THRESHOLD = 8
"""Above this many flags, the usage line shows ``[OPTIONS]`` instead."""


def usage_line(parser: argparse.ArgumentParser) -> str:
    """Return the parser's ``usage: ...`` line."""
    actions = parser._actions
    flags = [a for a in actions if a.option_strings and a.option_strings != ["-h", "--help"]]
    if len(flags) <= _SUMMARIZE_THRESHOLD:
        formatter = argparse.HelpFormatter(prog=parser.prog)
        formatter.add_usage(
            parser.usage,
            actions,
            parser._mutually_exclusive_groups,
        )
        return formatter.format_help().strip()
    positionals = [_metavar(a) for a in actions if not a.option_strings]
    return " ".join([f"usage: {parser.prog}", "[-h]", "[OPTIONS]", *positionals])


def print_usage(parser: argparse.ArgumentParser) -> None:
    """Print the usage line to stderr, as argparse does on a usage error."""
    RichConsole(stderr=True).print(Text(usage_line(parser)))


def print_help(parser: argparse.ArgumentParser, examples: Sequence[tuple[str, str]]) -> None:
    """Print the full help: usage, description, every group of flags, then the examples."""
    console = RichConsole()
    console.print(Text(usage_line(parser)))
    if parser.description:
        console.print()
        console.print(Text(parser.description))
    for group in parser._action_groups:
        _print_group(console, group)
    _print_rows(console, "examples", examples)


def _print_group(console: RichConsole, group: argparse._ArgumentGroup) -> None:
    """Print one group's title, then each flag with its help beneath it."""
    title = group.title or ""
    rows: list[tuple[str, str]] = []
    for action in group._group_actions:
        if action.help == argparse.SUPPRESS:
            continue
        if isinstance(action, argparse._SubParsersAction):
            title = "commands"
            choices: list[argparse.Action] = action._choices_actions
            rows.extend((choice.dest, choice.help or "") for choice in choices)
            continue
        rows.append((_invocation(action), action.help or ""))
    _print_rows(console, title, rows)


def _print_rows(console: RichConsole, title: str, rows: Sequence[tuple[str, str]]) -> None:
    """Print a titled list: each entry on its own line, its help indented beneath it."""
    if not rows:
        return
    console.print()
    console.print(Text(f"{title}:", style="bold cyan"))
    for invocation, help_text in rows:
        console.print(Text(f"  {invocation}", style="cyan"))
        if help_text:
            console.print(Padding(Text(help_text), (0, 0, 0, 4), expand=False))


def _invocation(action: argparse.Action) -> str:
    """Return every flag of an action with its metavar, e.g. ``--yes, --no-yes``."""
    if not action.option_strings:
        return _metavar(action)
    if action.nargs == 0:
        return ", ".join(action.option_strings)
    return f"{', '.join(action.option_strings)} {_metavar(action)}"


def _metavar(action: argparse.Action) -> str:
    """Return how an action's value is shown: its metavar, choices or name."""
    if isinstance(action.metavar, str):
        return action.metavar
    if action.choices:
        return "{" + ",".join(str(c) for c in action.choices) + "}"
    return action.dest if not action.option_strings else action.dest.upper()
