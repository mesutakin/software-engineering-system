#!/usr/bin/env python3
"""Regenerate the package file-hash manifest for a reviewed source tree."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Dict, Optional, Sequence

IGNORED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".project-memory", ".codebase-memory", "build", "dist",
}
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
REPOSITORY_ONLY_FILES = {"assets/repo-icon.png"}


def _is_link_or_junction(path: Path) -> bool:
    """Return true for links/reparse points and fail closed on inspection errors."""
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    if stat.S_ISLNK(info.st_mode):
        return True
    if os.name == "nt":
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        if (getattr(info, "st_file_attributes", 0) or 0) & reparse_flag:
            return True
    checker = getattr(os.path, "isjunction", None)
    if callable(checker):
        try:
            return bool(checker(str(path)))
        except OSError:
            return True
    return False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(128 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def create_manifest(root: Path) -> Path:
    # Keep the caller's absolute path spelling for directory traversal.
    # Path.resolve() rewrites valid platform aliases (for example, /var to
    # /private/var on macOS), which can make path-based error handling and
    # callers' filesystem identity checks disagree. abspath normalizes `..`
    # without dereferencing symlinks in the path.
    root = Path(os.path.abspath(os.fspath(root.expanduser())))
    if not root.is_dir():
        raise ValueError("Package root must be an existing directory.")
    version_path = root / "VERSION"
    skill_path = root / "SKILL.md"
    license_path = root / "LICENSE"
    if any(_is_link_or_junction(path) or not path.is_file() for path in (version_path, skill_path, license_path)):
        raise ValueError("VERSION, SKILL.md, and LICENSE must be regular files.")
    version = version_path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("VERSION must be a plain semantic version.")
    if "MIT License" not in license_path.read_text(encoding="utf-8")[:200]:
        raise ValueError("LICENSE does not appear to be the expected MIT license text.")

    files: Dict[str, str] = {}
    pending_dirs = [root]
    while pending_dirs:
        base_path = pending_dirs.pop()
        # Use Path objects directly with scandir. Besides avoiding os.walk's
        # string-only traversal, this makes every directory inspection
        # explicit: any scandir failure aborts before the manifest is written.
        with os.scandir(base_path) as iterator:
            entries = sorted(iterator, key=lambda entry: entry.name)

        child_dirs = []
        for entry in entries:
            name = entry.name
            path = base_path / name
            if entry.is_dir():
                if _is_link_or_junction(path):
                    raise ValueError(
                        f"Package contains a symlinked/junction directory: "
                        f"{path.relative_to(root).as_posix()}"
                    )
                if name not in IGNORED_DIRS and not name.startswith(".env"):
                    child_dirs.append(path)
                continue

            rel = path.relative_to(root).as_posix()
            if (
                rel in REPOSITORY_ONLY_FILES
                or rel == "PACKAGE_MANIFEST.json"
                or name in IGNORED_FILES
                or name == ".env"
                or name.startswith(".env.")
                or name.endswith((".pyc", ".pyo", ".swp", ".swo"))
            ):
                continue
            if _is_link_or_junction(path):
                raise ValueError(f"Package contains a symlinked/junction file: {rel}")
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"Package contains a non-regular entry: {rel}")
            if info.st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH):
                if not (rel.startswith("scripts/") and rel.endswith(".py")):
                    raise ValueError(f"Unexpected executable bit: {rel}")
            files[rel] = _sha256(path)

        # Reverse the sorted list because this is a LIFO stack.
        pending_dirs.extend(reversed(child_dirs))

    frontmatter = skill_path.read_text(encoding="utf-8").splitlines()
    if not frontmatter or frontmatter[0] != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter.")
    skill_name = None
    for line in frontmatter[1:]:
        if line == "---":
            break
        match = re.fullmatch(r"name:\s*([a-z0-9]+(?:-[a-z0-9]+)*)\s*", line)
        if match:
            skill_name = match.group(1)
            break
    if not skill_name or len(skill_name) > 64 or (root.name != skill_name and not (root / ".git").is_dir()):
        raise ValueError("SKILL.md name must be a valid Agent Skill ID and match the package directory name (or be the root of a Git repository).")

    payload = {
        "schema_version": 1,
        "skill_name": skill_name,
        "version": version,
        "license": "MIT",
        "minimum_python": "3.9",
        "files": files,
    }
    target = root / "PACKAGE_MANIFEST.json"
    if _is_link_or_junction(target):
        raise ValueError("Refusing a symlinked/junction PACKAGE_MANIFEST.json.")
    fd, temp_name = tempfile.mkstemp(prefix=".PACKAGE_MANIFEST.", suffix=".tmp", dir=str(root))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        os.replace(temp_name, target)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return target


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args(argv)
    try:
        path = create_manifest(Path(args.root))
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Manifest update refused: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"Updated: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
