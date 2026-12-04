# Contributing

Thanks for helping. Bug reports, fixes, docs and features are all welcome; for anything
larger than a small fix, please open an issue first so we can agree on the approach.

## Setup and checks

Requires [uv](https://docs.astral.sh/uv/) and [just](https://github.com/casey/just).

```bash
just sync   # install dependencies
just lint   # ruff, ruff format, mypy (strict)
just test   # pytest in parallel, with the coverage gate
```

CI runs the same checks on every pull request (the aggregate `ci-required` job passes only when all
of them do, and is the single check meant for branch protection): lint and types, the tests on Linux, macOS and
Windows with Python 3.11 and 3.14, the tests against the **lowest** dependency versions that
`pyproject.toml` allows, and a build check (`twine check`, clean-environment import).

### Test layout

The tests mirror the source: the tests of `src/cli_interview_kit/interview.py` are in
`tests/test_interview.py`, and those of a private module keep its underscore
(`_suggest.py` -> `tests/test__suggest.py`). Checks of the whole repository (docstrings, the
API reference, the README, the `--describe` snapshot) have their own modules. Shared builders
are in `tests/helpers.py`, fixtures in `tests/conftest.py`.

### Testing prompts

The tests drive the real prompts: `tests/conftest.py`'s `terminal` fixture types keystrokes into
a prompt_toolkit pipe, and `unattended` makes stdin a pipe. Use them rather than mocking
`Console`, so a change in questionary or prompt_toolkit is caught. Still try a changed prompt in a
real terminal (`just example new`): the tests check answers, not how a prompt looks.

### The `--describe` snapshot

`tests/snapshots/projects_new_describe.json` pins the document assistants read. When a change
to it is intended, regenerate it with
`UPDATE_SNAPSHOTS=1 uv run pytest tests/test_describe_document.py`, review the diff, and raise
`DOCUMENT_VERSION` if a field changed meaning or was removed.

## Where things are

- [docs/requirements.md](docs/requirements.md): what the project must do and the conditions it
  works under. A change that alters a requirement updates it in the same pull request.
- [docs/design.md](docs/design.md): how it works, the module map, decisions, and where to extend.

## Design rules

Every change, a feature as much as a refactor, meets these five requirements:

1. **Root cause.** Ask what makes the problem exist, then restructure it. Never wrap, shim or
   layer an abstraction around a symptom.
2. **Lean.** Delete, don't deprecate. No backwards-compatibility branches, dead code, or
   options kept "just in case"; an option that only ever takes one value becomes a constant.
3. **Single source of truth.** No logic or constant lives in two places; consumers derive. If two
   artifacts must agree, derive one from the other, or add a test that checks they match.
4. **Reuse without speculation.** Factor out logic used more than once. Don't extract
   single-use code, and don't add extension points nothing uses yet.
5. **Docs move with the code.** Docstrings, the README, `docs/` and `CHANGELOG.md` (under
   `[Unreleased]`) are correct in the same pull request; a deliberate trade-off is recorded
   where it is made.

**Code style**

- **Native first:** use the standard library or a dependency already in use before writing it.
- **Simple, but production-like:** no async or threads without a measured need. Validate what
  external systems return, fail loudly, and never let a partial result pass as complete.
- **Pydantic for data, never dataclasses:** value objects subclass `FrozenModel` (frozen,
  unknown fields rejected); a changed copy comes from `replaced(...)`, which validates it,
  never `model_copy(update=...)`. Mutable state (the suggestion prompt's) is a plain `BaseModel`.
  Plain classes hold behaviour only.
- **Precise types:** `mypy --strict` on everything. `Any` only for genuinely dynamic values,
  `object` for values passed through, `Literal` aliases declared once, and `cast` as a last
  resort: narrow the type at its source instead.
- **One name per concept** across modules, files and commands; no `utils.py`.

**cli-interview-kit's own rules**

- **Four runtime dependencies:** pydantic, questionary, prompt-toolkit and rich; another needs a
  strong case.
- **Declarations fail early.** A setting that cannot work is rejected when the declaration is
  built, not when a user runs the command.
- **Every prompt has a flag,** and every consent is declared, so `--describe` describes the
  whole command.

**Testing:** a behaviour change comes with a test that pins it, in the same commit. Test your
code, not its dependencies. Run what you touched locally (`just lint`, the tests for that area);
`just test` runs the whole suite in parallel with the coverage gate, as CI does.

## Docstrings and comments

NumPy style, with no types: the signature's annotations are the single source of truth. ruff's
`D` rules (numpy convention) check the section format, and `tests/test_docstrings.py` (an AST
check, no extra dependency) checks the rest, over the package and the tests.

**Public and private.** A name is private when it starts with `_`, lives in a `_`-prefixed
module (`_help`, `_model`, `_prompts`, `_suggest`), is nested in a function, or belongs to a
private class. Names re-exported in `cli_interview_kit.__all__` are public wherever they are
defined. Dunder methods have no docstring; a constructor's parameters go in the class's
`Parameters` section.

**Private functions and classes** get one line: imperative mood for a function, a noun phrase
for a class, ending with a period, at most 100 characters, with no sections. Something obscure
that does not fit gets a one-line comment above the definition; everything else is left out.

```python
# Identifiers come from a job parameter, so each part is quoted, never interpolated.
def _quote(identifier: str) -> str:
    """Quote an identifier for use in a query."""
```

**Public functions** get a summary, an optional description of at most 3 lines, then, in this
order and only when they apply:

- **Parameters:** each parameter in signature order (`self`/`cls` excluded): the bare name, then
  an indented description of at most 2 lines. State the default when it is not obvious.
- **Returns** (or **Yields** for a generator): prose of at most 2 lines, with no type line.
- **Raises:** each exception class, then when it is raised.

**Public classes** get a summary, an optional short description, then `Parameters` (only for a
class with its own `__init__`), `Attributes`, `Methods` (each public method with a one-line
description), and `Raises` last. On a pydantic model, `Attributes` holds only `ClassVar`s and
properties: **every field, public or private, is described in `Field(description=...)`**, never
in the docstring; `docs/conf.py` renders them on the API reference. A property's docstring is a
one-line noun phrase.

**Modules** each have a docstring: a one-line summary, then at most 2 lines.

**Comments** are one line, only for something obscure: a non-obvious constraint, a platform or
data quirk, verified external behaviour, or why unusual code is necessary. A comment that
restates the code is deleted, and a longer explanation is cut to its essential line, not moved.
Tool directives (`# noqa`, `# type: ...`) do not count.

**Tests** have a module docstring and follow the length limits, but not the section rules.

## Documentation

The API reference is generated with [Sphinx](https://www.sphinx-doc.org/) from the docstrings
and type annotations: `numpydoc` renders the NumPy-style sections in the `pydata-sphinx-theme`,
and the README, `docs/requirements.md` and `docs/design.md` are included as pages.

- **Preview** with `just docs` (live reload). `just docs-build` builds it the way CI does:
  warnings are errors.
- **Adding a public name:** list it in `docs/api.rst` under the right heading.
  `tests/test_api_reference.py` fails if a name in `__all__` is missing.
- **Types** are never written in docstrings; `docs/conf.py` adds them to the rendered
  parameter lists from the annotations.
- The Sphinx packages live in the separate `docs` dependency group, so they never affect the
  runtime dependencies.

## Pull requests

1. Fork the repository (or branch, if you are a maintainer) and branch off `main` using
   `feature/…`, `fix/…`, `docs/…` or `chore/…`.
2. Open a pull request against `main`. Branches are merged by **squash**, so the pull request
   title becomes the commit message: make it a short imperative summary.
3. A code owner must approve before merging (`.github/CODEOWNERS`); other reviews are welcome
   but do not satisfy the merge rule. An author cannot approve their own pull request, so a
   code owner should not open the pull request they are meant to approve.

## Releasing

Releases are tags on `main`, published to PyPI. Tags matching `v*` are protected: they
cannot be moved or deleted except by organisation admins, so check before you tag, and never
reuse a version.

1. In a pull request, bump `version` in `pyproject.toml`, run `uv lock` (CI uses `--locked`),
   and in `CHANGELOG.md` move the `[Unreleased]` entries under the new version with its date.
   Merge it.
2. Dry-run the release: Actions > **Release** > Run workflow, on `main`. It performs the same
   checks and build as a real release but publishes nothing (tick `testpypi` to also upload the
   build to TestPyPI, once per version). Fix anything it reports; tags cannot be undone, so do
   not skip this.
3. A maintainer tags the merge commit and pushes the tag:

   ```bash
   git switch main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```

4. The `Release` workflow checks that the tag is on `main` and equals the `pyproject.toml`
   version, builds the package, and publishes a GitHub Release (that version's `CHANGELOG.md`
   section as the notes, wheel and sdist attached; it fails if the changelog has no section for
   the version). The PyPI upload then waits for a reviewer to approve the `pypi` environment
   (Actions run > Review deployments).
5. Consumers widen their version range when they need the release.

### How PyPI publishing is configured

The `Release` workflow publishes with PyPI **trusted publishing** (GitHub's OIDC identity), so no
token or secret is stored anywhere. It relies on two settings outside this repository's code:

- A trusted publisher on the PyPI project: owner `Northbridge-Capital`, repository
  `cli-interview-kit`, workflow `release.yml`, environment `pypi`.
- A GitHub environment named `pypi` on this repository (managed in the infrastructure repo's
  Terraform) with a required reviewer, limited to `main` and `v*` tags.

The `testpypi` dry run uploads to test.pypi.org, which is a separate site with separate accounts;
it has its own trusted publisher with the same values.

PyPI files are immutable: a version can be uploaded exactly once. If the publish step fails
before uploading (for example a misconfigured publisher), fix the setting and re-run only the
failed job; no new version is needed. If a bad release does get uploaded, yank it and cut a new
version.
