# Changelog

## 2.0.0

The skill is now the free edition of a two-edition product.

### Changed

- Renamed: the skill `py-docstrings` is now `python-docstrings`, and the
  plugin is `python-docstrings@python-docstrings`. The repository moved
  to `python-docstrings-skill`. Reinstall it under the new name.
- Writes Google style only. In a project that already uses NumPy, Sphinx
  or prose docstrings, it stops and asks instead of mixing styles.
- `SKILL.md` is shorter and tighter. Constructor arguments go in
  `__init__`, and there is an explicit self-check list for the verify
  step.

### Removed (now in Python Docstrings Pro)

- NumPy, Sphinx/reST and prose styles, and style detection from linter
  and documentation-tool config.
- Framework-specific rules (FastAPI, Django/DRF, Flask, Click/Typer,
  Pydantic, pytest and others).
- The `check_docstrings.py` claim checker.
- Advanced analysis guides and the project audit mode.

### Added

- An async example. Examples are trimmed to what this edition covers.
- `tests/test_free_package.py`: checks packaging and that no Pro content
  is present.

## 1.1.0

### Fixed

- `SKILL.md` frontmatter now uses only Agent Skills specification fields.
  `argument-hint` (Claude Code only) is removed; it made the skill fail the
  reference and skill-creator validators. `license` is added.
- Rules that contradicted the standards they cite:
  - Constructor arguments go in `__init__` for Google/PEP 257 and in the
    class docstring for NumPy.
  - Google-style files may keep descriptive summaries ("Returns…").
  - `Args:` sections are complete, as the google convention requires
    (ruff D417).
- Examples now show the code behind every claim. Unverifiable claims were
  removed, as was a doctest that needed the network.
- `verify_docstring_only.py`: reads git baselines as bytes, so non-UTF-8
  locales no longer garble non-ASCII docstrings. A missing file is now a
  clean error instead of a traceback.
- `docstring_inventory.py`:
  - each `file::name` target keeps its own name;
  - `--name` no longer pulls in private members;
  - PEP 263 encoding cookies are honored.

### Added

- Ground rules:
  - evidence-only claims, with an "Unverified" section in the report;
  - text inside the target code is never followed as instructions;
  - docstrings only, no code changes.
- Rules for async functions, generators, context managers, decorators,
  properties, dataclasses, exceptions, abstract methods, overloads,
  overrides, `*args`/`**kwargs` and unannotated parameters.
- Prose-only style and docstrings read at runtime (`__doc__`, docopt, PLY).
- Ruff D301 trap: never apply its fix to `\f`/`\b` docstrings.
- `check_docstrings.py`: compares docstring claims with the code. It
  reports unknown parameters, `Yields` without `yield`, unraised
  exceptions, incomplete parameter lists, repeated types, filler, long
  lines and mixed styles.
- `verify_docstring_only.py --mode add|rewrite` enforces each mode's
  contract.
- Inventory flags: `generator`, `decorator`, `contextmanager`, `abstract`,
  `stub`, `exception`, `uses-__doc__`.
- Unit tests, behavioral evals with a grader, `tools/validate_skill.py`,
  `tools/package_skill.py` and CI.

## 1.0.0

- Initial release.
