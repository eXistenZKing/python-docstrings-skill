#!/usr/bin/env python3
"""Validate the skill package against the Agent Skills specification.

Checks SKILL.md frontmatter (allowed keys, name and description rules from
agentskills.io/specification and the Claude API limits), Markdown links and
anchors between the skill's files, script references, that scripts
compile, and the Claude Code plugin manifests. Stdlib only.

Usage:
    python3 tools/validate_skill.py [SKILL_DIR]   # default: the one skills/*/

Exit code 1 on errors; warnings are printed but do not fail.
"""

from __future__ import annotations

import json
import py_compile
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_KEYS = {"name", "description", "license", "compatibility",
                "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
MAX_BODY_LINES = 500


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Split SKILL.md into frontmatter and body.

    Supports the YAML subset skills use: ``key: value``, folded/literal
    block scalars (``>-``, ``|``) and one level of nested mapping.

    Raises:
        ValueError: The file does not start with a ``---`` block.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter line")
    try:
        end = next(i for i, ln in enumerate(lines[1:], 1) if ln.strip() == "---")
    except StopIteration:
        raise ValueError("frontmatter is not closed with '---'") from None
    data: dict = {}
    i = 1
    while i < end:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            raise ValueError(f"cannot parse frontmatter line: {line!r}")
        key, value = m.group(1), m.group(2).strip()
        i += 1
        block: list[str] = []
        while i < end and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
            block.append(lines[i])
            i += 1
        if value in (">", ">-", "|", "|-"):
            parts = [b.strip() for b in block]
            joiner = " " if value.startswith(">") else "\n"
            data[key] = joiner.join(p for p in parts if p) if joiner == " " \
                else "\n".join(parts).strip("\n")
        elif value == "" and block:
            nested = {}
            for b in block:
                if b.strip():
                    k, _, v = b.strip().partition(":")
                    nested[k.strip()] = v.strip().strip("'\"")
            data[key] = nested
        else:
            data[key] = value.strip("'\"")
    return data, "\n".join(lines[end + 1:])


def github_slug(heading: str) -> str:
    """Anchor GitHub generates for a Markdown heading."""
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\- ]", "", slug)
    return slug.replace(" ", "-")


def anchors(md: Path) -> set[str]:
    out = set()
    in_code = False
    for line in md.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        elif not in_code and line.startswith("#"):
            out.add(github_slug(line.lstrip("#")))
    return out


def check_links(md: Path, skill_dir: Path, errors: list[str]) -> None:
    text = md.read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for target in LINK_RE.findall(text):
        if re.match(r"^[a-z]+://", target) or target.startswith("mailto:"):
            continue
        path, _, frag = target.partition("#")
        dest = (md.parent / path).resolve() if path else md
        rel = md.relative_to(skill_dir)
        if not dest.exists():
            errors.append(f"{rel}: broken link {target}")
            continue
        try:
            dest.relative_to(skill_dir)
        except ValueError:
            errors.append(f"{rel}: link {target} leaves the skill folder "
                          "(it will be missing from the package)")
        if frag and dest.suffix == ".md" and frag not in anchors(dest):
            errors.append(f"{rel}: missing anchor #{frag} in {dest.name}")


def validate(skill_dir: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one skill directory."""
    errors: list[str] = []
    warnings: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_md} not found"], warnings
    try:
        meta, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [str(exc)], warnings

    unknown = set(meta) - ALLOWED_KEYS
    if unknown:
        errors.append(f"unknown frontmatter keys: {', '.join(sorted(unknown))} "
                      f"(allowed: {', '.join(sorted(ALLOWED_KEYS))})")
    name = meta.get("name", "")
    if not isinstance(name, str) or not 1 <= len(name) <= 64 \
            or not NAME_RE.match(name):
        errors.append(f"invalid name {name!r}: 1-64 chars, a-z, 0-9, "
                      "single hyphens")
    if name != skill_dir.name:
        errors.append(f"name {name!r} must match the directory "
                      f"{skill_dir.name!r}")
    if any(word in str(name) for word in ("anthropic", "claude")):
        errors.append("name must not contain 'anthropic' or 'claude'")
    desc = meta.get("description", "")
    if not isinstance(desc, str) or not 1 <= len(desc) <= 1024:
        errors.append(f"description must be 1-1024 chars (has {len(desc)})")
    if re.search(r"[<>]", str(desc)):
        errors.append("description must not contain '<' or '>'")
    if len(str(meta.get("compatibility", ""))) > 500:
        errors.append("compatibility must be at most 500 chars")
    if "metadata" in meta and not isinstance(meta["metadata"], dict):
        errors.append("metadata must be a mapping")

    body_lines = len(body.splitlines())
    if body_lines > MAX_BODY_LINES:
        warnings.append(f"SKILL.md body has {body_lines} lines "
                        f"(recommended < {MAX_BODY_LINES})")

    for md in sorted(skill_dir.rglob("*.md")):
        check_links(md, skill_dir, errors)
    for ref in sorted(set(re.findall(r"scripts/([\w.-]+\.py)", body))):
        if not (skill_dir / "scripts" / ref).is_file():
            errors.append(f"SKILL.md references missing scripts/{ref}")
    for script in sorted(skill_dir.rglob("*.py")):
        try:
            py_compile.compile(str(script), doraise=True,
                               cfile=str(ROOT / ".validate.pyc"))
        except py_compile.PyCompileError as exc:
            errors.append(f"{script.name} does not compile: {exc.msg}")
    (ROOT / ".validate.pyc").unlink(missing_ok=True)
    return errors, warnings


def validate_plugin(skill_name: str) -> list[str]:
    """Check the Claude Code plugin and marketplace manifests."""
    errors = []
    plugin_dir = ROOT / ".claude-plugin"
    if not plugin_dir.is_dir():
        return errors
    try:
        plugin = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads(
            (plugin_dir / "marketplace.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"plugin manifest: {exc}"]
    if plugin.get("name") != skill_name:
        errors.append("plugin.json name differs from the skill name")
    if not re.match(r"^\d+\.\d+\.\d+$", str(plugin.get("version", ""))):
        errors.append("plugin.json version must be MAJOR.MINOR.PATCH")
    for key in ("name", "owner", "plugins"):
        if key not in market:
            errors.append(f"marketplace.json lacks '{key}'")
    names = [p.get("name") for p in market.get("plugins", [])]
    if plugin.get("name") not in names:
        errors.append("marketplace.json does not list the plugin")
    return errors


def default_skill_dir() -> Path:
    """The only ``skills/*/SKILL.md`` folder of this repository.

    Raises:
        SystemExit: There is no such folder or more than one.
    """
    found = sorted(p.parent for p in ROOT.glob("skills/*/SKILL.md"))
    if len(found) != 1:
        raise SystemExit(f"pass SKILL_DIR: found {len(found)} skills under "
                         f"{ROOT / 'skills'}")
    return found[0]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    skill_dir = (Path(argv[0]) if argv else default_skill_dir()).resolve()
    errors, warnings = validate(skill_dir)
    errors += validate_plugin(skill_dir.name)
    for w in warnings:
        print(f"WARNING  {w}")
    for e in errors:
        print(f"ERROR    {e}")
    print(f"{skill_dir.name}: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
