# Requirements

What this project must do, the conditions it works under, and what it deliberately does not do.
Each requirement says where it is verified, so a change that breaks one fails a test, not a user.

## Purpose

Let a team build command-line tools whose every prompt is **declared once** and can be answered
by a person at a terminal, by flags in scripts and CI, or by an AI assistant interviewing the
user in its own chat, with the same validation and the same safety rules in all three.

## Functional requirements

| ID | Requirement | Verified by |
|---|---|---|
| F1 | Every question has a flag derived from its key, so every command runs from flags alone. | `test_flags_answer_every_kind` (`tests/test_interview.py`) |
| F2 | At a terminal, each applicable question its flag did not answer is asked; an invalid answer shows its error and is asked again. | `tests/test_interview.py`, `tests/test__suggest.py` |
| F3 | When nobody can be asked (`--yes`, a non-terminal stdin), each question takes its default, and one with no safe default fails naming its flag. | `test_a_required_answer_nobody_gives_fails_naming_its_flag`, `test_a_run_with_stdin_closed_fails_at_once_instead_of_waiting` |
| F4 | A consent is given only by `--yes` or a person; with nobody to ask it takes its safe default or fails asking for `--yes`. A command cannot ask for a consent it did not declare. | `test_yes_grants_consent`, `test_without_yes_a_consent_nobody_can_give_fails`, `test_an_undeclared_consent_is_a_declaration_error` |
| F5 | Questions apply conditionally on earlier answers, options and facts; a flag for a question that does not apply fails the run. | `test_conditions_see_options_and_facts`, `test_a_flag_for_a_question_that_does_not_apply_fails` |
| F6 | Every command that runs has `--describe`, which prints a versioned JSON document from which any AI assistant can run the command: help, examples and options; for a command that asks, also its questions, local choices and suggestions, groups, consents and a procedure. A command that asks nothing gets no interview parts. | `tests/test_describe_document.py` (snapshot), `test_a_command_without_questions_is_described_in_a_few_lines`, `test_a_command_that_asks_carries_the_procedure_and_its_questions`, `test_every_command_that_runs_can_describe_itself_but_only_one_that_asks_takes_yes`, `test_an_agent_runs_the_document_s_command_with_its_answers_as_flags` |
| F7 | A declaration that cannot work is rejected when it is built, naming the question and the problem. | `tests/test_interview.py`, `tests/test_command.py` |
| F8 | One error policy with fixed exit codes: 0 success, 1 failure, 2 usage error, 130 interrupted; `--debug` shows the traceback. | `tests/test_app.py` |
| F9 | Results go to stdout and status lines to stderr; user input in a status line is never read as markup. | `tests/test_console.py`, `test_messages_are_never_read_as_markup` |
| F10 | A command's examples are shown in its `--help` and `--describe`, and an example its command's parser rejects fails the app when it is built. | `test_command_help_ends_with_its_examples`, `test_an_example_the_command_rejects_fails_the_declaration`, `test_a_subcommand_s_example_is_checked_under_its_full_command_line` |
| F11 | A usage error is reported by the command it concerns, names an unknown or missing command as a command, and teaches the fix: the closest flag or command to a typo, up to two of the command's examples, and its `--describe`. | `test_an_unknown_flag_shows_the_closest_flag_the_examples_and_describe`, `test_an_unknown_command_is_named_as_one_with_the_closest_command`, `test_a_missing_command_is_named_as_one`, `test_nothing_close_is_not_guessed_and_at_most_two_examples_show` |

## Non-functional requirements

| ID | Requirement | Verified by |
|---|---|---|
| N1 | Works on macOS, Linux and Windows; Python 3.11 and newer. | CI matrix (3 OSes × Python 3.11, 3.14) |
| N2 | The declared dependency lower bounds work, not just the locked versions. | CI `test-lowest` |
| N3 | Four runtime dependencies only: pydantic, questionary, prompt-toolkit and rich. Another needs a strong case. | Review (`pyproject.toml`) |
| N4 | The package builds, renders on PyPI and imports from a clean environment; it is typed (`py.typed`). | CI `build` (`twine check --strict`) |
| N5 | 95% or more test coverage; warnings in tests are errors; the README and the example are executed by the tests. | CI `test`, `tests/test_readme.py` |
| N6 | `mypy --strict` passes on the source, the tests and the example; workflows pass `actionlint` and `zizmor`; actions are pinned to commit SHAs. | CI `lint` |
| N7 | The API reference is generated from the docstrings, builds without warnings, and lists every public name; the source and tests follow the docstring and comment rules, and every pydantic field is described. | CI `docs`, `tests/test_api_reference.py`, `tests/test_docstrings.py` |

## Environment and constraints

- **Terminals:** prompts need a terminal prompt_toolkit supports, which includes the usual ones on
  macOS, Linux and Windows. Without one, the command runs from flags and defaults.
- **Assistants:** any assistant that can run a shell command and read its output can follow
  `--describe`; nothing in the package is specific to one assistant.
- **Repository rules** (managed outside this repo): a code owner must approve every pull
  request, merges are squash-only, `ci-required` must pass, and tags matching `v*` are
  protected. Releases are tags on `main`, published to PyPI and as a GitHub Release (see
  CONTRIBUTING.md).

## Out of scope

A replacement for argparse's parsing itself; shell completion; configuration files or
environment-variable defaults; translations; asynchronous commands; typed answer objects (answers
are a `dict` keyed by question key). Each can be proposed in an issue.

## Verification status

Every requirement above is covered by the test suite and CI. The prompts are tested through
prompt_toolkit's pipe input, which checks answers and keys but not how a prompt looks; visual
changes are checked by hand in a real terminal.
