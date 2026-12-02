"""Who runs a command: an agent answering from ``--questions``, and a run nobody can answer."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from projects import APP

EXAMPLE = Path(__file__).parent.parent / "examples" / "projects.py"


def _flags(question: dict[str, Any], answer: Any) -> list[str]:
    """Return the flags that give ``answer``, as the document's ``how_to_answer`` says."""
    flag = question["flag"]
    kind = question["kind"]
    if kind == "confirm":
        return [flag if answer else f"--no-{flag.removeprefix('--')}"]
    if kind in ("multiselect", "list"):
        return [part for value in answer for part in (flag, str(value))]
    if kind == "pairs":
        return [part for key, value in answer.items() for part in (flag, f"{key}={value}")]
    return [flag, str(answer)]


@pytest.mark.parametrize(
    "answers",
    [
        pytest.param({"name": "fresh"}, id="required-only"),
        pytest.param(
            {
                "name": "fresh",
                "template": "library",
                "owner": "data",
                "package": "fresh_lib",
                "dependency": ["pydantic", "rich"],
                "label": {"team": "core"},
                "ci": False,
            },
            id="library",
        ),
        pytest.param(
            {
                "name": "api",
                "template": "service",
                "environment": ["dev"],
                "memory": "1g",
                "instances": 3,
            },
            id="service",
        ),
    ],
)
@pytest.mark.usefixtures("unattended")
def test_an_agent_runs_the_document_s_command_with_its_answers_as_flags(
    capsys: pytest.CaptureFixture[str], answers: dict[str, Any]
) -> None:
    assert APP.main(["new", "--questions"]) == 0
    document = json.loads(capsys.readouterr().out)
    questions = {question["key"]: question for question in document["questions"]}
    program, *command = document["command"].split()
    assert program == APP.name
    flags = [flag for key, answer in answers.items() for flag in _flags(questions[key], answer)]
    assert APP.main([*command, *flags, "--dry-run"]) == 0
    created = capsys.readouterr().out
    for key, answer in answers.items():
        assert f"'{key}': {answer!r}" in created


def test_a_run_with_stdin_closed_fails_at_once_instead_of_waiting() -> None:
    result = subprocess.run(  # noqa: S603 -- this interpreter and the repository's example
        [sys.executable, str(EXAMPLE), "new"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 1
    assert "--name is required" in result.stderr
