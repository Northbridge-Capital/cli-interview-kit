"""The ``--describe`` document: a contract assistants read, pinned by a snapshot.

Regenerate with ``UPDATE_SNAPSHOTS=1`` only for an intended change; raise the version if needed.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import get_args

import pytest
from helpers import question
from projects import APP

from cli_interview_kit import App, Command, CustomKind, Example, Interview, Option, QuestionKind
from cli_interview_kit.interview import HOW_TO_ANSWER

SNAPSHOT = Path(__file__).parent / "snapshots" / "projects_new_describe.json"


def test_the_document_matches_the_snapshot(capsys: pytest.CaptureFixture[str]) -> None:
    assert APP.main(["new", "--describe"]) == 0
    document = capsys.readouterr().out
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.parent.mkdir(exist_ok=True)
        SNAPSHOT.write_text(document, encoding="utf-8")
    assert document == SNAPSHOT.read_text(encoding="utf-8")


def test_offline_sources_are_listed_and_others_named() -> None:
    interview = Interview(
        questions=(
            question("env", "select", choices_from="envs"),
            question("pin", "per_item", items_from="schemas", suggestions_from="versions"),
            question("owner", suggestions_from="owners"),
            question("stage", "custom", custom="stage"),
        ),
        choices={
            "envs": lambda _a, _i: ["dev"],
            "schemas": lambda _a, _i: ["a", "b"],
            "versions": lambda _a, item: [f"{item}-1"],
            "owners": lambda _a, _i: ["me"],
        },
        offline=frozenset({"schemas", "versions"}),
        custom_kinds={"stage": CustomKind(flag_form="NAME:KIND", parse=list, prompt=print)},
    )
    document = interview.describe()
    env, pin, owner, _ = document["questions"]
    assert "choices_now" not in env
    assert env["choices_from"] == "envs"
    assert pin["items_now"] == ["a", "b"]
    assert pin["suggestions_now"] == {"a": ["a-1"], "b": ["b-1"]}
    assert "suggestions_now" not in owner
    assert document["custom_kinds"] == {"stage": "NAME:KIND"}


def test_per_item_suggestions_without_local_items_are_one_list() -> None:
    interview = Interview(
        questions=(question("pin", "per_item", items_from="schemas", suggestions_from="versions"),),
        choices={"schemas": lambda _a, _i: ["a"], "versions": lambda _a, _i: ["1"]},
        offline=frozenset({"versions"}),
    )
    assert interview.describe()["questions"][0]["suggestions_now"] == ["1"]


def test_validators_are_named() -> None:
    def identifier(value: str) -> str:
        return value

    document = Interview(questions=(question("name", validator=identifier),)).describe()
    assert document["questions"][0]["validator"] == "identifier"


def test_annotations_are_stored_and_listed_but_not_interpreted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command = Command(
        name="deploy",
        help="Deploy.",
        interview=Interview(questions=(question("env"),)),
        annotations={"myapp.agent": "hand-off"},
        run=lambda invocation: None,
    )
    assert Command(name="plain", help="Plain.", run=lambda i: None).annotations == {}
    app = App(name="myapp", description="d", version="1", commands=(command,))
    assert app.main(["deploy", "--describe"]) == 0
    assert json.loads(capsys.readouterr().out)["annotations"] == {"myapp.agent": "hand-off"}


def test_every_kind_says_how_to_answer_it() -> None:
    assert list(HOW_TO_ANSWER) == list(get_args(QuestionKind))


def test_a_command_without_questions_is_described_in_a_few_lines(
    capsys: pytest.CaptureFixture[str],
) -> None:
    command = Command(
        name="list",
        help="List the projects.",
        options=(Option(dest="owner", help="Only this team's."),),
        examples=(Example(argv=("--owner", "data team"), says="List the data team's projects."),),
        run=lambda invocation: None,
    )
    app = App(name="tool", description="d", version="1", commands=(command,))
    assert app.main(["list", "--describe"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "version": 1,
        "command": "tool list",
        "help": "List the projects.",
        "examples": [
            {"command": "tool list --owner 'data team'", "says": "List the data team's projects."}
        ],
        "options": [{"flag": "--owner", "kind": "value", "help": "Only this team's."}],
        "annotations": {},
    }


def test_a_command_that_asks_carries_the_procedure_and_its_questions(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert APP.main(["new", "--describe"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["command"] == "projects new --yes"
    assert {"how_to_answer", "procedure", "rules", "questions", "consents"} <= document.keys()
