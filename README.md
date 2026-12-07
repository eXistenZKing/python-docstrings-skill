# Python Docstrings

An [Agent Skill](https://agentskills.io) that makes AI coding agents write
Google-style Python docstrings that are **accurate, short and safe to
apply**. This is the free, MIT-licensed edition.

## The problem

Ask an agent to "add docstrings" and you often get:

- **plausible but invented facts**: retries, exceptions or guarantees the
  code does not have, guessed from a function's name;
- **filler**: "This function is used to…", `user_id: The user ID.`,
  types repeated from annotations;
- **churn**: good docstrings rewritten, private helpers documented, lines
  wider than the project allows;
- **collateral edits**: code reformatted or changed along the way.

This skill gives the agent a workflow and rules that prevent those
failures, plus two small scripts that build the work list and prove that
only docstrings changed.

## What it does

| Mode | Does | Never does |
|---|---|---|
| `add` | Writes docstrings for modules, classes, functions, methods and properties that have none | Touches existing docstrings |
| `rewrite` | Fixes existing docstrings: stale parameters, exceptions that are never raised, filler | Adds docstrings to undocumented objects |

```text
/python-docstrings add app/services/billing.py
/python-docstrings rewrite UserService
/python-docstrings add app/api/v1.py::create_order
```

Or ask in plain language ("document the billing module"); the agent loads
the skill on its own.

Rules the agent follows:

- **Evidence only.** Every claim must be traceable to code it read.
  Anything it cannot establish is left out and listed as "Unverified" in
  its report.
- **Docstrings only.** Code is never changed. Suggested code changes,
  such as missing type hints, go into the report.
- **Google style, PEP 257.** Summary line, `Args:` / `Returns:` /
  `Yields:` / `Raises:` only when they add information, 72-character
  lines (or your configured `max-doc-length`). In a project that already
  uses NumPy, Sphinx or prose docstrings, the agent stops and asks
  instead of mixing styles.
- **Mismatches are reported.** A docstring that contradicts the code may
  point to a bug; the agent lists each one.

Covered constructs: functions, methods, classes and constructors,
properties, dataclasses, exception classes, async functions, generators,
`*args`/`**kwargs`, parameters without type annotations.

## Before / after

```python
# Before
def find_user(users: list[User], email: str) -> User | None:
    """
    This function is used to find a user.

    Args:
        users (list[User]): The list of users.
        email (str): The email.
        case_sensitive (bool): Whether to match case.

    Returns:
        User: The user.

    Raises:
        ValueError: If the user is not found.
    """
    needle = email.strip().lower()
    for user in users:
        if user.email.lower() == needle:
            return user
    return None

# After `rewrite`
def find_user(users: list[User], email: str) -> User | None:
    """Return the first user with this email, or None if there is none.

    Matching ignores case and whitespace around ``email``.
    """
```

The agent's report adds: "`find_user` documented a non-existent
`case_sensitive` parameter and a `ValueError` that is never raised; it
returns None instead."

More examples, including what not to write:
[skills/python-docstrings/references/examples.md](skills/python-docstrings/references/examples.md).

## Installation

### Claude Code — plugin

```text
/plugin marketplace add eXistenZKing/python-docstrings-skill
/plugin install python-docstrings@python-docstrings
```

Plugin skills are namespaced: `/python-docstrings:python-docstrings add src/`.

### Claude Code — plain skill

```bash
git clone https://github.com/eXistenZKing/python-docstrings-skill.git
cp -r python-docstrings-skill/skills/python-docstrings ~/.claude/skills/   # all projects
cp -r python-docstrings-skill/skills/python-docstrings .claude/skills/     # one project
```

### Claude apps and the Claude API

Download `python-docstrings.zip` from the
[latest release](https://github.com/eXistenZKing/python-docstrings-skill/releases/latest),
or build it with `python3 tools/package_skill.py`, then upload it as a
custom skill. The archive contains a single `python-docstrings/` folder
with `SKILL.md` inside. The scripts need a code execution environment
with Python 3.9+.

### Other agents

The skill uses only standard [Agent Skills](https://agentskills.io/specification)
frontmatter fields. Copy `skills/python-docstrings` to the skills
directory your agent reads. It was tested with Claude Code only.

## Scripts

Both use only the Python 3.9+ standard library. They never write files
and make no network calls; the only subprocess is `git show`.

```bash
S=skills/python-docstrings/scripts
python3 $S/docstring_inventory.py src --missing             # what needs a docstring
python3 $S/verify_docstring_only.py src/app.py --mode add   # only docstrings changed?
```

`verify_docstring_only.py` compares each file's syntax tree, with
docstrings removed, against git `HEAD`. `--mode` also enforces each
mode's rule: `add` must not edit existing docstrings, and `rewrite` must
not add new ones.

## Free and Pro

Python Docstrings Pro is a commercial edition, available on
[Agensi](https://agensi.io). It is for teams with established
conventions and larger codebases.

| | Free | Pro |
|---|---|---|
| `add` and `rewrite` modes | ✓ | ✓ |
| Evidence-only rules, "Unverified" report | ✓ | ✓ |
| Google style | ✓ | ✓ |
| NumPy, Sphinx/reST, prose styles | | ✓ |
| Convention detection from ruff, pydocstyle, numpydoc, Sphinx, mkdocstrings | | ✓ |
| Functions, classes, properties, async, generators | ✓ | ✓ |
| Deep analysis: exception tracing, edge cases, business rules, class hierarchies, decorators, concurrency | | ✓ |
| Framework rules: FastAPI, Django/DRF, Flask, Click/Typer, Pydantic, pytest and more | | ✓ |
| Work list and "only docstrings changed" check | ✓ | ✓ |
| Claim checker (`check_docstrings.py`): phantom parameters, unraised exceptions, style and mood consistency | | ✓ |
| `audit` mode and whole-project workflow | | ✓ |

## Development

```bash
python3 -m unittest discover -s tests
python3 tools/validate_skill.py
python3 tools/package_skill.py        # dist/python-docstrings.zip
```

## Limitations

- **Google style only.** Projects using another style need to adopt
  Google style or use Pro.
- **Self-checked claims.** The agent re-reads its own docstrings against
  a checklist. No script verifies the claims mechanically.
- **Model-dependent results.** A strong model without the skill already
  avoids most invented behavior. The main gains are concise,
  consistent output, a safe scope and a guaranteed no-code-change diff.

## License

MIT, see [LICENSE](LICENSE).
