"""Tests for docstring_inventory.py and verify_docstring_only.py.

Works in the development repository (scripts in shared/scripts) and in a
published edition (scripts in skills/*/scripts). Run:
python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = next(
    p for p in [ROOT / "scripts", *sorted(ROOT.glob("skills/*/scripts"))]
    if (p / "docstring_inventory.py").is_file()
)
sys.path.insert(0, str(SCRIPTS))

import docstring_inventory as inv  # noqa: E402
import verify_docstring_only as vd  # noqa: E402


def run_script(name: str, *args: str, cwd: Path | None = None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True, text=True, cwd=cwd, timeout=60,
    )


class TempDir(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, source: str, encoding: str = "utf-8") -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(source), encoding=encoding)
        return path


class InventoryTest(TempDir):
    SOURCE = '''
        import contextlib
        from abc import ABC, abstractmethod
        from functools import wraps


        class Base(ABC):
            def __init__(self):
                pass

            @abstractmethod
            def run(self): ...

            @property
            def size(self):
                return 1

            @size.setter
            def size(self, value):
                pass

            def _private(self):
                pass


        class Thing:
            def __init__(self, x):
                self.x = x

            def __repr__(self):
                return "Thing"


        class AppError(Exception):
            pass


        def gen():
            yield 1


        async def agen():
            yield 1


        def deco(func):
            @wraps(func)
            def wrapper(*a):
                return func(*a)
            return wrapper


        @contextlib.contextmanager
        def ctx():
            yield


        def outer():
            def inner():
                pass
            return 1
        '''

    def items(self, *args: str) -> dict[str, list[str]]:
        """Map qualname -> flags; a property and its setter share a key."""
        path = self.write("m.py", self.SOURCE)
        found = inv.collect(path)
        keep_all = "--all" in args
        name = next((a.split("=", 1)[1] for a in args if a.startswith("name=")), None)
        out: dict[str, list[str]] = {}
        for i in inv.select(found, name, keep_all):
            out[i.qualname] = sorted(set(out.get(i.qualname, [])) | set(i.flags))
        return out

    def test_flags(self) -> None:
        items = self.items("--all")
        self.assertIn("abstract", items["Base.run"])
        self.assertIn("stub", items["Base.run"])
        self.assertIn("property", items["Base.size"])
        self.assertIn("generator", items["gen"])
        self.assertEqual({"async", "generator"} & set(items["agen"]),
                         {"async", "generator"})
        self.assertIn("decorator", items["deco"])
        self.assertIn("contextmanager", items["ctx"])
        self.assertIn("exception", items["AppError"])
        self.assertIn("init", items["Thing.__init__"])
        self.assertIn("init-no-params", items["Base.__init__"])
        self.assertIn("nested", items["outer.inner"])

    def test_default_skip(self) -> None:
        items = self.items()
        for skipped in ("Base._private", "Base.__init__", "Thing.__repr__",
                        "outer.inner", "deco.wrapper"):
            self.assertNotIn(skipped, items)
        self.assertIn("Thing.__init__", items)
        # The setter shares the getter's qualname; only the getter remains.
        self.assertEqual(items["Base.size"], ["property"])
        self.assertIn("setter", self.items("--all")["Base.size"])

    def test_name_keeps_target_but_skips_private_members(self) -> None:
        items = self.items("name=Base")
        self.assertIn("Base", items)
        self.assertIn("Base.run", items)
        self.assertNotIn("Base._private", items)
        self.assertIn("Base._private", self.items("name=Base", "--all"))
        self.assertIn("Base._private", self.items("name=Base._private"))

    def test_per_path_names(self) -> None:
        a = self.write("a.py", "def f(): pass\ndef g(): pass\n")
        b = self.write("b.py", "def f(): pass\ndef h(): pass\n")
        res = run_script("docstring_inventory.py", f"{a}::g", f"{b}::h", "--json")
        names = {(Path(i["path"]).name, i["qualname"]) for i in json.loads(res.stdout)}
        self.assertEqual(names, {("a.py", "g"), ("b.py", "h")})

    def test_encodings_and_runtime_doc(self) -> None:
        self.write("latin.py", '# -*- coding: latin-1 -*-\n"""Caf\xe9."""\n'
                   'print(__doc__)\n', encoding="latin-1")
        self.write("ru.py", '"""Модуль."""\n\ndef f():\n    """Вернуть."""\n')
        res = run_script("docstring_inventory.py", str(self.tmp), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = {i["qualname"]: i for i in json.loads(res.stdout)}
        self.assertIn("uses-__doc__", data["latin"]["flags"])
        self.assertTrue(data["f"]["has_docstring"])
        self.assertIn("0 unparsable", res.stderr)

    def test_skips_vendored_dirs(self) -> None:
        self.write(".venv/lib/x.py", "def f(): pass\n")
        self.write("pkg/y_pb2.py", "def f(): pass\n")
        self.write("pkg/z.py", "def f(): pass\n")
        files = [p.name for p in inv.iter_files([self.tmp])]
        self.assertEqual(files, ["z.py"])


class VerifyTest(TempDir):
    OLD = textwrap.dedent('''
        """Module."""


        def f(x):
            """Old."""
            return x


        def g():
            pass
        ''')

    def compare(self, new: str, mode: str | None = None) -> tuple[bool, str]:
        return vd.compare(self.OLD, new, "m", mode)

    def test_docstring_only_change_is_ok(self) -> None:
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New.\n\n    More.\n    """'))
        self.assertTrue(ok, msg)

    def test_placeholder_replaced_by_docstring_is_ok(self) -> None:
        ok, msg = self.compare(self.OLD.replace("pass", '"""Doc."""'))
        self.assertTrue(ok, msg)

    def test_code_change_is_reported(self) -> None:
        ok, msg = self.compare(self.OLD.replace("return x", "return x + 1"))
        self.assertFalse(ok)
        self.assertIn("CHANGED", msg)
        self.assertIn("f", msg)

    def test_add_mode_rejects_edited_docstring(self) -> None:
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New."""'), "add")
        self.assertFalse(ok)
        self.assertIn("MODE", msg)
        ok, msg = self.compare(self.OLD.replace("    pass", '    """Doc."""'), "add")
        self.assertTrue(ok, msg)

    def test_rewrite_mode_rejects_new_docstring(self) -> None:
        ok, msg = self.compare(self.OLD.replace("    pass", '    """Doc."""'), "rewrite")
        self.assertFalse(ok)
        self.assertIn("g", msg)
        ok, msg = self.compare(self.OLD.replace('"""Old."""', '"""New."""'), "rewrite")
        self.assertTrue(ok, msg)

    def test_unparsable_new_file(self) -> None:
        ok, msg = self.compare("def f(:\n")
        self.assertFalse(ok)
        self.assertIn("ERROR", msg)

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_git_baseline_with_non_ascii(self) -> None:
        path = self.write("m.py", 'def f():\n    """Вернуть."""\n    return 1\n')
        git = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)
        subprocess.run([*git, "add", "."], cwd=self.tmp, check=True)
        subprocess.run([*git, "commit", "-qm", "x"], cwd=self.tmp, check=True)
        path.write_text('def f():\n    """Вернуть единицу."""\n    return 1\n',
                        encoding="utf-8")
        res = run_script("verify_docstring_only.py", str(path), "--mode", "rewrite")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        path.write_text('def f():\n    """Вернуть."""\n    return 2\n', encoding="utf-8")
        res = run_script("verify_docstring_only.py", str(path))
        self.assertEqual(res.returncode, 1)
        self.assertIn("CHANGED", res.stdout)

    def test_missing_file(self) -> None:
        res = run_script("verify_docstring_only.py", str(self.tmp / "nope.py"))
        self.assertEqual(res.returncode, 1)
        self.assertIn("no such file", res.stdout)


if __name__ == "__main__":
    unittest.main()
