# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/) (while `0.x`, a breaking change bumps the minor
version).

## [Unreleased]

## [0.4.2] - 2026-12-07

### Fixed

- `--describe` works on a command with a required argument: it now acts as soon as it is read,
  as `--help` does, instead of failing with "the following arguments are required".

## [0.4.1] - 2026-12-04

### Added

- `replaced(**changes)` on every model (`Question`, `Option`, `Command`, `Consent`, `Example`
  and the rest): a copy with some fields changed, validated like a new instance, so a derived
  declaration cannot skip the checks `model_copy(update=...)` would skip.

## [0.4.0] - 2026-12-02

### Added

- `Example` and `Command.examples`: command lines that run a command, shown at the end of its
  `--help` and in `--describe`. The app parses every example with the command's parser when it
  is built and rejects one that does not parse (an unknown flag, a missing value, a wrong
  choice), so an example cannot drift from the flags.
- `Command.document(command_line)`: the `--describe` document, now with the command's `help` and
  `examples`.
- A usage error teaches the fix, one line each on stderr: the closest flag or command to a typo
  ("Did you mean `--name`?"), up to two of the command's examples, and the command's
  `--describe`. An unknown flag is now reported by its command, with that command's usage line,
  instead of by the program.
- An unknown or missing command is named as one ("invalid command 'nwe' (choose from new,
  remove)", "required: COMMAND"), not by the kit's internal argument name; usage lines show
  `COMMAND` where they listed every command.

### Changed

- **Breaking:** `--questions` is renamed `--describe`, with no alias, and every command that runs
  has it, not only one that asks questions; `--yes` stays on commands that ask. The document's
  format is unchanged apart from the new `help` and `examples` fields, so its `version` stays 1.
  A command that asks nothing gets only its help, examples, options and annotations, without
  the questions, consents and procedure.
  `describe` is a reserved name instead of `questions`.
- **Breaking:** `Interview.document(...)` is replaced by `Command.document(command_line)`;
  `Interview.describe()` returns the interview's part of it. `QUESTIONS_FORMAT_VERSION` is
  renamed `DOCUMENT_VERSION`.

## [0.3.1] - 2026-12-02

### Fixed

- A `ValueError` raised by an `Option`'s `convert` is reported with its message, as a
  validator's is, instead of argparse's generic "invalid value". Any validator can now be an
  option's `convert`.
- On Windows, a run whose stdin is not a console (e.g. `NUL`, as CI and agents give it) no longer
  tries to prompt and crash: it runs unattended, as on other systems.

## [0.3.0] - 2026-12-01

### Added

- The README says why the kit exists: one reviewed path for people, CI and AI agents, and why
  a CLI rather than an MCP server.

### Changed

- Every pydantic field is described in `Field(description=...)` rather than in its class's
  docstring; the API reference renders them from there.
- **Breaking:** `Interview.document` takes the command's `annotations`, so the whole `--questions`
  document is built in one place; the document's `rules` explain `annotations`.
- **Breaking:** `Interaction.resolve` and `Interaction` require `declared`. Without it every
  consent failed, so the default was a trap.

## [0.2.1] - 2026-12-01

### Fixed

- A question the interview never asks (`prompted=False`) is answered exactly as an unattended run
  answers it. An unanswered `multiselect` is now every choice, as documented (it was `[]`), and
  a `per_item` question now takes its `default` for each item (it was `{}`).
- A `per_item` answer must be one of the question's choices, from a flag or a default; with a
  single choice it is taken, as for `select`.
- An optional `select` that nobody answers and that has no default is `None`; it no longer fails
  as if it were required.
- The README said a consent is never given by a default; a declared `safe_default` is.

## [0.2.0] - 2026-12-01

### Added

- `Command.annotations`: free-form string metadata for the app built on the kit (for example,
  whether an AI assistant may run the command). The kit stores it and lists it in the
  `--questions` document under `annotations`, but never interprets it.

## [0.1.3] - 2026-11-28

No code changes.

### Added

- API reference documentation, generated from the docstrings and type annotations, at
  <https://northbridge-capital.github.io/cli-interview-kit/>. It is linked from the PyPI sidebar and the README.

## [0.1.2] - 2026-11-27

No code changes.

### Fixed

- The README's PyPI and Python-version badges render on the PyPI page again; they now use URLs
  that bypass a stale cached error.

## [0.1.1] - 2026-11-27

No behavior changes.

### Added

- A Code of Conduct.

### Changed

- Docstrings follow the NumPy convention (parameters, returns, raises, attributes and methods,
  without types) and are checked in CI.
- CI now lints for common security issues (ruff's `S`/bandit rules), matching the scrutiny a
  package installed by third parties warrants.

## [0.1.0] - 2026-11-27

First release.

### Added

- Declare commands as data: `App`, `Command`, `Option`, `Interview`, `Question`, `Consent`,
  `CustomKind`, and `when` conditions.
- Nine question kinds: `text`, `select`, `multiselect`, `confirm`, `int`, `list`, `pairs`,
  `per_item` and `custom`, each with a flag derived from its key.
- A terminal interview that validates every answer and asks again until it passes, with
  suggestions listed under free-text inputs as you type.
- Unattended runs: `--yes` and non-terminal stdin answer from flags and defaults, and fail naming
  the flag of an answer with no safe default. Consents are given only by `--yes` or a person.
- `--questions`: the interview as a versioned JSON document with a procedure, so any AI assistant
  can interview a user and run the command.
- Declarations are validated when they are built; asking for an undeclared consent raises
  `DeclarationError`.
- One error policy with documented exit codes, `--debug` for tracebacks, and `--version`.
- `Console`: results on stdout, plain-text status lines and progress on stderr.
- Built-in validators `non_empty`, `whole_number` and `byte_size`, and `parse_kv` for custom
  kinds.
