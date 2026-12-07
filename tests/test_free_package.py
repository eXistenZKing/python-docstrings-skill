"""Tests for the skill package: metadata, examples, ZIP layout, content."""

from __future__ import annotations

import ast
import doctest
import re
import shutil
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "python-docstrings"
sys.path.insert(0, str(ROOT / "tools"))

import package_skill  # noqa: E402
import validate_skill  # noqa: E402

FENCE = re.compile(r"^[ \t]*```python\n(.*?)^[ \t]*```", re.S | re.M)


class FreePackageTest(unittest.TestCase):
    def test_skill_is_valid(self) -> None:
        errors, warnings = validate_skill.validate(SKILL)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(validate_skill.validate_plugin(SKILL.name), [])

    def test_metadata(self) -> None:
        meta, body = validate_skill.parse_frontmatter(
            (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(meta["name"], "python-docstrings")
        self.assertEqual(meta["metadata"]["edition"], "free")
        self.assertEqual(meta["license"], "MIT")
        self.assertIn("$ARGUMENTS", body)

    def test_examples_parse_and_doctests_pass(self) -> None:
        md = SKILL / "references" / "examples.md"
        blocks = [textwrap.dedent(b) for b in FENCE.findall(md.read_text(encoding="utf-8"))]
        self.assertGreater(len(blocks), 10)
        for code in blocks:
            with self.subTest(code=code[:50]):
                try:
                    ast.parse(code)
                except SyntaxError:
                    ast.parse("def _():\n" + textwrap.indent(code, "    "))
                if ">>>" in code:
                    globs: dict = {}
                    exec(compile(code, "examples.md", "exec"), globs)
                    runner = doctest.DocTestRunner()
                    for obj in list(globs.values()):
                        if callable(obj) and ">>>" in (getattr(obj, "__doc__", "") or ""):
                            for test in doctest.DocTestFinder().find(obj, globs=globs):
                                runner.run(test)
                    self.assertEqual(runner.failures, 0)

    def test_no_pro_content(self) -> None:
        """The public edition must not ship files or text from Pro."""
        for path in ROOT.rglob("*"):
            skip = {".git", "__pycache__", ".ruff_cache", ".pytest_cache"}
            if skip.intersection(path.parts) or not path.is_file():
                continue
            text = path.read_bytes().decode("utf-8", errors="replace")
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertNotIn("edition: " + "pro", text)
                self.assertNotIn("python-docstrings-" + "pro", text)

    def test_zip_layout(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            target = package_skill.build(SKILL, tmp)
            with zipfile.ZipFile(target) as zf:
                names = zf.namelist()
                self.assertIsNone(zf.testzip())
            self.assertEqual(target.name, "python-docstrings.zip")
            self.assertIn("python-docstrings/SKILL.md", names)
            self.assertIn("python-docstrings/LICENSE", names)
            self.assertTrue(all(n.startswith("python-docstrings/") for n in names))
            self.assertFalse([n for n in names if "__pycache__" in n])
            again = package_skill.build(SKILL, tmp / "again")
            self.assertEqual(target.read_bytes(), again.read_bytes())
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
