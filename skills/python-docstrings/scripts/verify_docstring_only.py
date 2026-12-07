#!/usr/bin/env python3
"""Check that edited Python files differ from a baseline only in docstrings.

Compares ASTs with module/class/function docstrings stripped, so formatting
and comments are ignored but any code change is caught. With ``--mode`` it
also enforces the skill's mode contract: ``add`` must not change existing
docstrings, ``rewrite`` must not add docstrings. Stdlib only; read-only.

Usage:
    verify_docstring_only.py FILE [FILE ...] [--ref REF] [--mode MODE]
    verify_docstring_only.py FILE --before OLD_FILE [--mode MODE]

Exit code 1 if any file has non-docstring changes, breaks the mode
contract or fails to parse.
"""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

DOC_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _is_placeholder(stmt: ast.stmt) -> bool:
    """`pass` or `...` — interchangeable with a docstring as a body."""
    return isinstance(stmt, ast.Pass) or (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and stmt.value.value is Ellipsis
    )


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """Remove docstrings in place; normalize placeholder-only bodies."""
    for node in ast.walk(tree):
        if not isinstance(node, DOC_OWNERS):
            continue
        body = node.body
        if body and _is_docstring(body[0]):
            body = body[1:]
        if all(_is_placeholder(s) for s in body):
            body = [] if isinstance(node, ast.Module) else [ast.Pass()]
        node.body = body
    return tree


def _defs(tree: ast.AST, prefix: str = "") -> dict[str, str]:
    """Map qualname -> AST dump for every def/class (for diff hints)."""
    out: dict[str, str] = {}
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            q = f"{prefix}{node.name}"
            out[q] = ast.dump(node)
            out.update(_defs(node, q + "."))
    return out


def docstrings(tree: ast.AST) -> dict[str, str | None]:
    """Map qualname -> docstring (None if absent), module as ``<module>``.

    Repeated qualnames (conditional or overloaded defs) get a ``#n`` suffix
    so they are compared in source order.
    """
    out: dict[str, str | None] = {}

    def add(key: str, node: ast.AST) -> None:
        n, unique = 1, key
        while unique in out:
            n += 1
            unique = f"{key}#{n}"
        body = getattr(node, "body", [])
        out[unique] = body[0].value.value if body and _is_docstring(body[0]) else None

    def walk(node: ast.AST, prefix: str) -> None:
        for child in getattr(node, "body", []):
            if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                q = f"{prefix}{child.name}"
                add(q, child)
                walk(child, q + ".")

    add("<module>", tree)
    walk(tree, "")
    return out


def mode_violations(old: ast.AST, new: ast.AST, mode: str) -> list[str]:
    """Objects whose docstring change breaks the ``add``/``rewrite`` contract."""
    before, after = docstrings(old), docstrings(new)
    if mode == "add":
        return sorted(
            q for q, doc in before.items()
            if doc is not None and after.get(q) != doc
        )
    return sorted(
        q for q, doc in after.items()
        if doc is not None and before.get(q) is None
    )


def compare(
    old_src: bytes | str, new_src: bytes | str, label: str, mode: str | None = None
) -> tuple[bool, str]:
    """Return (ok, message) for two versions of one file."""
    try:
        old = ast.parse(old_src)
    except SyntaxError as exc:
        return True, f"SKIP     {label}: baseline does not parse ({exc})"
    try:
        new = ast.parse(new_src)
    except SyntaxError as exc:
        return False, f"ERROR    {label}: does not parse: {exc}"
    if mode:
        broken = mode_violations(old, new, mode)
        if broken:
            what = ("existing docstring changed" if mode == "add"
                    else "docstring added")
            return False, (f"MODE     {label}: {what} in `{mode}` mode: "
                           + ", ".join(broken))
    old, new = strip_docstrings(old), strip_docstrings(new)
    if ast.dump(old) == ast.dump(new):
        return True, f"OK       {label}"
    old_defs, new_defs = _defs(old), _defs(new)
    changed = sorted(
        q for q in old_defs.keys() | new_defs.keys()
        if old_defs.get(q) != new_defs.get(q)
    )
    # Report the innermost changed objects only.
    leaves = [q for q in changed if not any(c.startswith(q + ".") for c in changed)]
    where = ", ".join(leaves) if leaves else "module-level code"
    return False, f"CHANGED  {label}: code differs in {where}"


def git_baseline(path: Path, ref: str) -> bytes | None:
    """Return the file content at REF, or None if git has no such file."""
    try:
        res = subprocess.run(
            ["git", "show", f"{ref}:./{path.name}"],
            cwd=path.parent, capture_output=True, check=False,
        )
    except FileNotFoundError:
        return None
    return res.stdout if res.returncode == 0 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--ref", default="HEAD", help="git revision (HEAD)")
    parser.add_argument("--before", type=Path,
                        help="baseline copy of a single FILE instead of git")
    parser.add_argument("--mode", choices=("add", "rewrite"),
                        help="also enforce the mode contract")
    args = parser.parse_args(argv)

    if args.before and len(args.files) != 1:
        parser.error("--before works with exactly one FILE")
    if args.ref.startswith("-"):
        parser.error("--ref must be a revision, not an option")

    ok = True
    for f in args.files:
        f = f.resolve()
        if not f.is_file():
            print(f"ERROR    {f}: no such file")
            ok = False
            continue
        new_src = f.read_bytes()
        if args.before:
            old_src = args.before.read_bytes()
        else:
            old_src = git_baseline(f, args.ref)
            if old_src is None:
                print(f"SKIP     {f}: no baseline in git ({args.ref})")
                continue
        same, msg = compare(old_src, new_src, str(f), args.mode)
        ok &= same
        print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
