"""The interview: declaring questions, and answering them at a terminal, by flags or by defaults."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest
from conftest import BACKSPACE, DOWN, ENTER, SPACE, TAB, Keys
from helpers import Recorder, answers_of, app, question
from projects import APP
from pydantic import ValidationError

from cli_interview_kit import (
    CliError,
    Consent,
    Console,
    CustomKind,
    Interview,
    Option,
    when,
)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (
            {"kind": "text", "choices": ("a",)},
            "only select, multiselect and per_item questions take choices",
        ),
        ({"kind": "select"}, "a select question needs choices or choices_from"),
        (
            {"kind": "text", "flag_choices_from": "x"},
            "only select and multiselect questions take flag_choices_from",
        ),
        ({"kind": "per_item"}, "items_from is required on a per_item question"),
        ({"kind": "text", "items_from": "x"}, "items_from is required on a per_item question"),
        ({"kind": "custom"}, "custom is required on a custom question"),
        (
            {"kind": "confirm", "suggestions_from": "x"},
            "only text, list and per_item questions take suggestions_from",
        ),
        (
            {"kind": "int", "validator": str.strip},
            "only text, list, pairs and per_item questions take a validator",
        ),
        (
            {"kind": "list", "default_from": "x"},
            "only text, select and per_item questions take default_from",
        ),
        (
            {"kind": "text", "default": "a", "default_from": "x"},
            "set default or default_from, not both",
        ),
        ({"kind": "confirm", "default": "yes"}, "a confirm question cannot default to 'yes'"),
        ({"kind": "int", "default": True}, "a int question cannot default to True"),
        ({"kind": "text", "default": 3}, "a text question cannot default to 3"),
        ({"kind": "list", "default": "a"}, "a list question cannot default to 'a'"),
        (
            {"kind": "text", "required": True, "default": "a"},
            "a required question has no safe default",
        ),
        ({"kind": "confirm", "required": True}, "a confirm question cannot be required"),
        ({"kind": "text", "required": True, "group": "g"}, "a required question cannot be grouped"),
        (
            {"kind": "text", "required": True, "prompted": False},
            "a required question must be prompted",
        ),
        (
            {"kind": "per_item", "items_from": "x", "prompt": "Value of {item} in {env}"},
            r"a per_item prompt may only use the \{item\} placeholder",
        ),
    ],
)
def test_questions_reject_settings_that_do_not_fit_their_kind(
    fields: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        question("name", **fields)


@pytest.mark.parametrize("key", ["Name", "my-key", "1st", ""])
def test_question_keys_are_snake_case(key: str) -> None:
    with pytest.raises(ValidationError):
        question(key)


@pytest.mark.parametrize(
    ("interview", "message"),
    [
        (
            {"questions": (question("a", "select", choices_from="x"),)},
            "--a names undeclared choices source 'x'",
        ),
        (
            {"questions": (question("a", default_from="x"),)},
            "--a names undeclared defaults source 'x'",
        ),
        (
            {"questions": (question("a", "custom", custom="x"),)},
            "--a names undeclared custom kind 'x'",
        ),
        ({"questions": (question("a", group="x"),)}, "--a names undeclared group 'x'"),
        ({"offline": frozenset({"x"})}, "offline names undeclared choices source 'x'"),
        ({"questions": (question("a"), question("a"))}, "question key 'a' is declared twice"),
        (
            {"consents": (Consent(key="c", when="w"), Consent(key="c", when="w"))},
            "consent key 'c' is declared twice",
        ),
        ({"groups": {"g": "nothing"}}, "group 'g' has no questions"),
        ({"questions": (question("a", default="{b}"),)}, r"--a's default references \{b\}"),
        (
            {"questions": (question("b", "int"), question("a", default="{b}"))},
            r"--a's default references \{b\}, which is not an earlier text or select question",
        ),
        ({"questions": (question("a", default="{item}"),)}, r"references \{item\}"),
        (
            {"questions": (question("a", when_all=(when("b", True),)), question("b", "confirm"))},
            "--a depends on 'b', which is not answered before it",
        ),
        (
            {"questions": (question("a", when_any=(when("a", "x"),)),)},
            "--a depends on 'a'",
        ),
    ],
)
def test_interviews_reject_references_to_anything_undeclared(
    interview: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        Interview(**interview)


def test_per_item_defaults_may_use_item() -> None:
    Interview(
        questions=(question("a", "per_item", items_from="s", default="{item}"),),
        choices={"s": lambda _a, _i: []},
    )


def test_custom_kinds_need_a_flag_form() -> None:
    with pytest.raises(ValidationError):
        CustomKind(flag_form="", parse=list, prompt=print)


def test_declarations_are_immutable() -> None:
    declared = question("name")
    with pytest.raises(ValidationError):
        declared.key = "other"


def test_the_example_interview(terminal: Keys, capsys: pytest.CaptureFixture[str]) -> None:
    terminal(
        "demo",
        ENTER,  # name
        DOWN,
        ENTER,  # template: service
        ENTER,  # owner: keeps the default
        ENTER,  # environments: every one stays ticked
        ENTER,
        ENTER,  # memory, instances
        ENTER,  # package: defaults to the name
        "y",
        "requests",
        ENTER,
        "n",  # one dependency
        "n",  # no labels
        "n",  # no CI
    )
    assert APP.main(["new"]) == 0
    out = capsys.readouterr().out
    for expected in (
        "'name': 'demo'",
        "'template': 'service'",
        "'owner': 'platform'",
        "'environment': ['dev', 'prod']",
        "'instances': 2",
        "'package': 'demo'",
        "'dependency': ['requests']",
        "'ci': False",
    ):
        assert expected in out


def test_flags_are_not_asked_again(terminal: Keys) -> None:
    answers = answers_of(
        "",
        terminal,
        question("name"),
        question("fast", "confirm"),
        argv=("--name", "x", "--no-fast"),
    )
    assert answers == {"name": "x", "fast": False}


def test_an_invalid_answer_is_asked_again(terminal: Keys) -> None:
    def short(value: str) -> str:
        if len(value) > 2:
            raise ValueError("Too long.")
        return value

    answers = answers_of(
        "abc" + ENTER + BACKSPACE + ENTER, terminal, question("name", validator=short)
    )
    assert answers == {"name": "ab"}


def test_a_required_text_answer_cannot_be_blank(terminal: Keys) -> None:
    assert answers_of(ENTER + "x" + ENTER, terminal, question("name", required=True)) == {
        "name": "x"
    }


def test_select_and_multiselect(terminal: Keys) -> None:
    answers = answers_of(
        DOWN + ENTER + SPACE + DOWN + ENTER,
        terminal,
        question("color", "select", choices=("red", "blue"), labels={"red": "Red!"}),
        question("tag", "multiselect", choices=("a", "b", "c")),
    )
    assert answers == {"color": "blue", "tag": ["b", "c"]}


def test_a_required_multiselect_needs_a_choice(
    terminal: Keys, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal(SPACE, DOWN, SPACE, ENTER)
    assert app(question("tag", "multiselect", choices=("a", "b"), required=True)).main(["go"]) == 1
    assert "--tag: choose at least one." in capsys.readouterr().err


def test_int_answers(terminal: Keys) -> None:
    answers = answers_of(
        "x" + ENTER + BACKSPACE + "7" + ENTER + ENTER,
        terminal,
        question("count", "int"),
        question("workers", "int", default=3),
    )
    assert answers == {"count": 7, "workers": 3}


def test_lists_and_pairs(terminal: Keys) -> None:
    answers = answers_of(
        "a"
        + ENTER
        + "y"
        + "b"
        + ENTER
        + "n"  # required list: no "Add?" first
        + "y"
        + "k"
        + ENTER
        + "v"
        + ENTER
        + "y"
        + "k"
        + ENTER
        + BACKSPACE
        + "j"
        + ENTER
        + "w"
        + ENTER
        + "n",
        terminal,
        question("item", "list", required=True),
        question("label", "pairs"),
    )
    assert answers == {"item": ["a", "b"], "label": {"k": "v", "j": "w"}}


def test_list_suggestions_leave_out_what_was_entered(terminal: Keys) -> None:
    answers = answers_of(
        "y" + DOWN + ENTER + "y" + DOWN + ENTER + "n",
        terminal,
        question("item", "list", suggestions_from="known"),
        choices={"known": lambda _a, _i: ["first", "second"]},
    )
    assert answers == {"item": ["first", "second"]}


def test_text_suggestions_complete_with_tab(terminal: Keys) -> None:
    answers = answers_of(
        "pla" + TAB + ENTER,
        terminal,
        question("owner", suggestions_from="owners"),
        choices={"owners": lambda _a, _i: ["platform", "data"]},
    )
    assert answers == {"owner": "platform"}


def test_per_item_asks_each_item(terminal: Keys) -> None:
    answers = answers_of(
        DOWN + ENTER + ENTER,
        terminal,
        question(
            "pin",
            "per_item",
            items_from="schemas",
            choices_from="versions",
            prompt="Version of {item}",
        ),
        question("path", "per_item", items_from="one", default="/{item}"),
        choices={
            "schemas": lambda _a, _i: ["orders"],
            "versions": lambda _a, _i: ["1", "2"],
            "one": lambda _a, _i: ["x"],
        },
    )
    assert answers == {"pin": {"orders": "2"}, "path": {"x": "/x"}}


def test_custom_kinds_prompt_themselves(terminal: Keys) -> None:
    def ask(console: Console) -> str:
        return console.text("Stage")

    stage = CustomKind(flag_form="X", parse=lambda values: values, prompt=ask)
    answers = answers_of(
        "s" + ENTER,
        terminal,
        question("stage", "custom", custom="stage"),
        custom_kinds={"stage": stage},
    )
    assert answers == {"stage": "s"}


def run(*questions: Any, argv: tuple[str, ...] = (), **interview: Any) -> dict[str, Any]:
    recorder = Recorder()
    assert app(*questions, run=recorder, **interview).main(["go", *argv]) == 0
    return recorder.answers


def fails(
    capsys: pytest.CaptureFixture[str],
    *questions: Any,
    argv: tuple[str, ...] = (),
    **interview: Any,
) -> str:
    assert app(*questions, **interview).main(["go", *argv]) == 1
    return capsys.readouterr().err


@pytest.mark.usefixtures("unattended")
def test_flags_answer_every_kind() -> None:
    answers = run(
        question("name"),
        question("color", "select", choices=("red", "blue")),
        question("tag", "multiselect", choices=("a", "b", "c")),
        question("fast", "confirm"),
        question("count", "int"),
        question("item", "list"),
        question("label", "pairs"),
        argv=(
            "--name",
            "x",
            "--color",
            "blue",
            "--tag",
            "c",
            "--tag",
            "a",
            "--tag",
            "c",
            "--fast",
            "--count",
            "3",
            "--item",
            "p",
            "--item",
            "q",
            "--label",
            "k=v=w",
        ),
    )
    assert answers == {
        "name": "x",
        "color": "blue",
        "tag": ["c", "a"],
        "fast": True,
        "count": 3,
        "item": ["p", "q"],
        "label": {"k": "v=w"},
    }


@pytest.mark.usefixtures("unattended")
def test_defaults_answer_what_no_flag_did() -> None:
    answers = run(
        question("name", default="demo"),
        question("package", default="{name}_pkg"),
        question("color", "select", choices=("red", "blue"), default="blue"),
        question("tag", "multiselect", choices=("a", "b")),
        question("fast", "confirm", default=True),
        question("slow", "confirm"),
        question("count", "int", default=4),
        question("other", "int"),
        question("item", "list"),
        question("label", "pairs"),
    )
    assert answers == {
        "name": "demo",
        "package": "demo_pkg",
        "color": "blue",
        "tag": ["a", "b"],
        "fast": True,
        "slow": False,
        "count": 4,
        "other": None,
        "item": [],
        "label": {},
    }


@pytest.mark.usefixtures("unattended")
def test_a_placeholder_for_an_unanswered_question_is_empty() -> None:
    answers = run(
        question("mode", "select", choices=("a", "b"), default="a"),
        question("name", when_all=(when("mode", "b"),)),
        question("package", default="pkg{name}"),
    )
    assert answers["package"] == "pkg"


@pytest.mark.usefixtures("unattended")
@pytest.mark.parametrize(
    "declared",
    [
        question("name", required=True),
        question("color", "select", choices=("red", "blue"), required=True),
        question("count", "int", required=True),
        question("item", "list", required=True),
        question("label", "pairs", required=True),
    ],
)
def test_a_required_answer_nobody_gives_fails_naming_its_flag(
    capsys: pytest.CaptureFixture[str], declared: Any
) -> None:
    assert f"{declared.flag} is required" in fails(capsys, declared)


@pytest.mark.usefixtures("unattended")
def test_a_required_multiselect_with_no_choices_fails(capsys: pytest.CaptureFixture[str]) -> None:
    err = fails(
        capsys,
        question("tag", "multiselect", choices_from="none", required=True),
        choices={"none": lambda _a, _i: []},
    )
    assert "--tag: choose at least one." in err


@pytest.mark.usefixtures("unattended")
def test_a_flag_value_failing_validation_fails_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    def short(value: str) -> str:
        if len(value) > 3:
            raise ValueError("Too long.")
        return value

    err = fails(capsys, question("name", validator=short), argv=("--name", "abcd"))
    assert "--name 'abcd': Too long." in err


@pytest.mark.usefixtures("unattended")
def test_a_default_failing_validation_fails_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    def never(_value: str) -> str:
        raise ValueError("Never valid.")

    assert "--name 'x': Never valid." in fails(
        capsys, question("name", default="x", validator=never)
    )


@pytest.mark.usefixtures("unattended")
def test_pairs_values_are_validated(capsys: pytest.CaptureFixture[str]) -> None:
    def digits(value: str) -> str:
        if not value.isdigit():
            raise ValueError("Digits only.")
        return value

    err = fails(capsys, question("label", "pairs", validator=digits), argv=("--label", "k=v"))
    assert "--label k=... 'v': Digits only." in err


@pytest.mark.usefixtures("unattended")
@pytest.mark.parametrize("bad", ["novalue", "=value"])
def test_pairs_need_a_key_and_an_equals_sign(capsys: pytest.CaptureFixture[str], bad: str) -> None:
    err = fails(capsys, question("label", "pairs"), argv=("--label", bad))
    assert f"--label expects KEY=VALUE; got '{bad}'." in err


@pytest.mark.usefixtures("unattended")
def test_a_flag_for_a_question_that_does_not_apply_fails(
    capsys: pytest.CaptureFixture[str],
) -> None:
    err = fails(
        capsys,
        question("mode", "select", choices=("a", "b"), default="a"),
        question(
            "extra", when_all=(when("mode", "b"),), when_any=(when("mode", "b"), when("x", True))
        ),
        argv=("--extra", "1"),
    )
    assert (
        "--extra does not apply here: it is only used when mode is b and mode is b or x is true."
        in err
    )


@pytest.mark.usefixtures("unattended")
def test_conditions_see_options_and_facts() -> None:
    def facts(context: Mapping[str, Any]) -> dict[str, Any]:
        return {"big": context.get("size") == "l"}

    recorder = Recorder()
    tool = app(
        question("size", "select", choices=("s", "l"), default="s"),
        question("workers", "int", default=8, when_all=(when("big", True),)),
        question("dry", "confirm", when_all=(when("plan", True),)),
        run=recorder,
        options=(Option(dest="plan", kind="switch", help="Plan."),),
        facts=facts,
    )
    assert tool.main(["go", "--size", "l"]) == 0
    assert recorder.answers == {"size": "l", "workers": 8}
    assert recorder.invocation is not None
    assert recorder.invocation.options == {"plan": False}


@pytest.mark.usefixtures("unattended")
def test_select_flags_are_checked_against_dynamic_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sources = {"colors": lambda _a, _i: ["red"], "hidden": lambda _a, _i: ["black"]}
    color = question("color", "select", choices_from="colors", flag_choices_from="hidden")
    assert run(color, argv=("--color", "black"), choices=sources) == {"color": "black"}
    err = fails(capsys, color, argv=("--color", "blue"), choices=sources)
    assert "--color 'blue' must be one of: red, black." in err


@pytest.mark.usefixtures("unattended")
def test_a_select_with_one_choice_takes_it(capsys: pytest.CaptureFixture[str]) -> None:
    answers = run(
        question("env", "select", choices_from="envs"), choices={"envs": lambda _a, _i: ["dev"]}
    )
    assert answers == {"env": "dev"}
    assert "INFO Env: dev" in capsys.readouterr().err


@pytest.mark.usefixtures("unattended")
def test_a_select_with_nothing_to_choose_fails(capsys: pytest.CaptureFixture[str]) -> None:
    err = fails(
        capsys, question("env", "select", choices_from="envs"), choices={"envs": lambda _a, _i: []}
    )
    assert "--env: there is nothing to choose from." in err


@pytest.mark.usefixtures("unattended")
def test_a_select_default_must_be_a_choice(capsys: pytest.CaptureFixture[str]) -> None:
    err = fails(
        capsys,
        question("env", "select", choices_from="envs", default="prod"),
        choices={"envs": lambda _a, _i: ["dev", "test"]},
    )
    assert "--env: its default 'prod' is not one of dev, test; pass --env." in err


@pytest.mark.usefixtures("unattended")
def test_a_select_default_can_come_from_a_source() -> None:
    answers = run(
        question("env", "select", choices=("dev", "test"), default_from="env"),
        defaults={"env": lambda _a, _i: "test"},
    )
    assert answers == {"env": "test"}


@pytest.mark.usefixtures("unattended")
def test_multiselect_flags_must_be_choices(capsys: pytest.CaptureFixture[str]) -> None:
    sources = {"tags": lambda _a, _i: ["a"]}
    tag = question("tag", "multiselect", choices_from="tags")
    assert "--tag names x, which is not among: a." in fails(
        capsys, tag, argv=("--tag", "x"), choices=sources
    )
    assert "--tag names x, y, which are not among: a." in fails(
        capsys, tag, argv=("--tag", "x", "--tag", "y"), choices=sources
    )


@pytest.mark.usefixtures("unattended")
def test_per_item_answers_one_value_per_item(capsys: pytest.CaptureFixture[str]) -> None:
    pin = question(
        "pin",
        "per_item",
        items_from="schemas",
        default_from="pinned",
        prompt="Version of {item}",
    )
    interview: dict[str, Any] = {
        "choices": {"schemas": lambda _a, _i: ["a", "b", "c"]},
        "defaults": {"pinned": lambda _a, item: None if item == "c" else f"{item}-1"},
    }
    assert run(pin, argv=("--pin", "b=2"), **interview) == {"pin": {"a": "a-1", "b": "2", "c": ""}}
    assert "--pin names z, not among: a, b, c." in fails(
        capsys, pin, argv=("--pin", "z=1"), **interview
    )


@pytest.mark.usefixtures("unattended")
def test_per_item_defaults_may_use_the_item() -> None:
    answers = run(
        question("path", "per_item", items_from="envs", default="/data/{item}"),
        choices={"envs": lambda _a, _i: ["dev", "prod"]},
    )
    assert answers == {"path": {"dev": "/data/dev", "prod": "/data/prod"}}


@pytest.mark.usefixtures("unattended")
def test_a_required_per_item_answer_fails_naming_the_item(
    capsys: pytest.CaptureFixture[str],
) -> None:
    err = fails(
        capsys,
        question("path", "per_item", items_from="envs", required=True),
        choices={"envs": lambda _a, _i: ["dev"]},
    )
    assert "--path dev=... is required" in err


@pytest.mark.usefixtures("unattended")
def test_unprompted_questions_are_answered_as_an_unattended_run_would() -> None:
    answers = run(
        question("item", "list", prompted=False),
        question("tag", "multiselect", choices=("a", "b"), prompted=False),
        question("label", "pairs", prompted=False),
        question("path", "per_item", items_from="envs", prompted=False),
        question("root", "per_item", items_from="envs", default="/data/{item}", prompted=False),
        question("fast", "confirm", default=True, prompted=False),
        question("name", default="demo"),
        question("package", default="{name}_pkg", prompted=False),
        question("color", "select", choices=("a", "b"), default_from="color", prompted=False),
        choices={"envs": lambda _a, _i: ["dev"]},
        defaults={"color": lambda _a, _i: "b"},
    )
    assert answers == {
        "item": [],
        "tag": ["a", "b"],
        "label": {},
        "path": {"dev": ""},
        "root": {"dev": "/data/dev"},
        "fast": True,
        "name": "demo",
        "package": "demo_pkg",
        "color": "b",
    }


@pytest.mark.usefixtures("unattended")
def test_custom_kinds_parse_their_flags(capsys: pytest.CaptureFixture[str]) -> None:
    stage = CustomKind(
        flag_form="NAME:KIND",
        parse=lambda values: [tuple(v.split(":")) for v in values],
        prompt=lambda _console: [],
    )
    declared = question("stage", "custom", custom="stage")
    assert run(declared, argv=("--stage", "a:b"), custom_kinds={"stage": stage}) == {
        "stage": [("a", "b")]
    }
    assert run(declared, custom_kinds={"stage": stage}) == {"stage": None}
    required = question("stage", "custom", custom="stage", required=True)
    assert "--stage is required" in fails(capsys, required, custom_kinds={"stage": stage})


@pytest.mark.usefixtures("unattended")
def test_parse_errors_from_custom_kinds_fail_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    def parse(values: list[str]) -> object:
        raise CliError(f"--stage: bad {values[0]}.")

    stage = CustomKind(flag_form="X", parse=parse, prompt=lambda _console: None)
    err = fails(
        capsys,
        question("stage", "custom", custom="stage"),
        argv=("--stage", "q"),
        custom_kinds={"stage": stage},
    )
    assert "--stage: bad q." in err


@pytest.mark.usefixtures("unattended")
def test_per_item_answers_must_be_among_its_choices(capsys: pytest.CaptureFixture[str]) -> None:
    envs = {"envs": lambda _a, _i: ["dev"], "sizes": lambda _a, _i: ["s", "m"]}
    sized = question("size", "per_item", items_from="envs", choices_from="sizes")
    err = fails(capsys, sized, argv=("--size", "dev=xl"), choices=envs)
    assert "--size dev=... 'xl' must be one of: s, m" in err
    assert run(sized, argv=("--size", "dev=m"), choices=envs) == {"size": {"dev": "m"}}
    bad_default = question(
        "size", "per_item", items_from="envs", choices_from="sizes", default="xl"
    )
    assert "its default 'xl' is not one of s, m" in fails(capsys, bad_default, choices=envs)


@pytest.mark.usefixtures("unattended")
def test_a_per_item_question_with_one_choice_takes_it() -> None:
    one = {"envs": lambda _a, _i: ["dev"], "sizes": lambda _a, _i: ["s"]}
    sized = question("size", "per_item", items_from="envs", choices_from="sizes")
    assert run(sized, choices=one) == {"size": {"dev": "s"}}


@pytest.mark.usefixtures("unattended")
def test_an_optional_select_nobody_answers_has_no_answer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    optional = question("color", "select", choices=("red", "blue"))
    assert run(optional) == {"color": None}
    required = question("color", "select", choices=("red", "blue"), required=True)
    assert "--color is required" in fails(capsys, required)
