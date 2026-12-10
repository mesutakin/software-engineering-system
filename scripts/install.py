#!/usr/bin/env python3
"""Safely install the SES Agent Skill and its optional companion help Skill.

Supports documented host directories, explicit destinations, copy/symlink modes,
managed updates, guarded replacement, dry runs, and recoverable backups.
Uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
from datetime import datetime, timezone
import errno
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
from typing import Dict, Iterator, List, Optional, Sequence, Set, Tuple

SKILL_NAME = "ses"
MANIFEST_FILENAME = ".skill-install-manifest.json"
MANIFEST_SCHEMA_VERSION = 1
SUPPORTED_TARGETS = ("antigravity", "claude", "codex", "cursor", "windsurf", "copilot", "deepseek", "all")
IGNORED_COPY_NAMES = {
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
    ".mypy_cache",
    ".ruff_cache",
    ".codebase-memory",
    ".DS_Store",
    ".git",
    ".hg",
    ".svn",
    ".project-memory",
}
IGNORED_COPY_PATTERNS = (".env", ".env.*", "*.pyc", "*.pyo", "*.swp", "*.swo")
# Repository branding and embedded companion packages are installed separately.
IGNORED_INSTALL_ONLY_NAMES = {"assets", "bundles"}
PACKAGE_MANIFEST_NAME = "PACKAGE_MANIFEST.json"
REPOSITORY_ONLY_FILES = {"assets/repo-icon.png"}

REQUIRED_SOURCE_ITEMS = ("SKILL.md", "VERSION", PACKAGE_MANIFEST_NAME)
LEGACY_SIGNATURE_ITEMS = (
    "SKILL.md",
    "VERSION",
    "references/engineering-workflow.md",
    "scripts/validate_skill.py",
)
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_USAGE_OR_CONFIRMATION = 2


class InstallerError(Exception):
    """An expected, actionable installation error."""

    def __init__(
        self,
        message: str,
        *,
        reason: Optional[str] = None,
        recovery: Optional[str] = None,
        exit_code: int = EXIT_ERROR,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.reason = reason
        self.recovery = recovery
        self.exit_code = exit_code


class ConsoleReporter:
    """Small terminal reporter that respects NO_COLOR and non-TTY streams."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    COLORS = {
        "info": "\033[36m",
        "success": "\033[32m",
        "warn": "\033[33m",
        "error": "\033[31m",
    }

    def __init__(
        self,
        color_mode: str = "auto",
        stdout: object = None,
        stderr: object = None,
        environ: Optional[Dict[str, str]] = None,
    ) -> None:
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        self.environ = dict(os.environ) if environ is None else environ
        self.color_mode = color_mode

    def _colored(self, label: str, stream: object) -> str:
        plain_label = f"[{label.upper()}]"
        if self.color_mode == "never":
            return plain_label
        # NO_COLOR is intentionally authoritative, including --color=always.
        if "NO_COLOR" in self.environ or self.environ.get("TERM", "").lower() == "dumb":
            return plain_label
        if self.color_mode == "auto":
            isatty = getattr(stream, "isatty", None)
            if not (callable(isatty) and isatty()):
                return plain_label
        color = self.COLORS.get(label.lower(), "")
        return f"{self.BOLD}{color}{plain_label}{self.RESET}" if color else plain_label

    def info(self, message: str) -> None:
        print(f"{self._colored('info', self.stdout)} {message}", file=self.stdout)

    def success(self, message: str) -> None:
        print(f"{self._colored('success', self.stdout)} {message}", file=self.stdout)

    def warn(self, message: str) -> None:
        print(f"{self._colored('warn', self.stderr)} {message}", file=self.stderr)

    def error(
        self,
        message: str,
        *,
        reason: Optional[str] = None,
        recovery: Optional[str] = None,
    ) -> None:
        print(f"{self._colored('error', self.stderr)} {message}", file=self.stderr)
        if reason:
            print(f"  Reason:   {reason}", file=self.stderr)
        if recovery:
            print(f"  Recovery: {recovery}", file=self.stderr)


def _lexists(path: Path) -> bool:
    return path.exists() or _is_link_or_junction(path)


def _is_within(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def _paths_overlap(first: Path, second: Path) -> bool:
    return _is_within(first, second) or _is_within(second, first)


def _resolve_leaf(path_text: str) -> Path:
    """Resolve parents but not the final symlink, preserving safe lstat semantics."""
    if not path_text or not path_text.strip() or "\x00" in path_text:
        raise InstallerError(
            "Invalid filesystem path.",
            reason="A path must be non-empty and cannot contain NUL bytes.",
            recovery="Provide a valid absolute or relative path.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    expanded = Path(os.path.expandvars(os.path.expanduser(path_text.strip())))
    if not expanded.is_absolute():
        expanded = Path.cwd() / expanded
    if expanded == Path(expanded.anchor):
        return expanded
    try:
        return expanded.parent.resolve(strict=False) / expanded.name
    except OSError as exc:
        raise InstallerError(
            f"Cannot resolve path '{expanded}'.",
            reason=str(exc),
            recovery="Check parent directory permissions and path components.",
        ) from exc


def skill_name_from_root(source_root: Path, *, enforce_dir: bool = True) -> str:
    """Read and validate the canonical Skill ID from YAML frontmatter."""
    skill_file = source_root / "SKILL.md"
    try:
        text = skill_file.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeError) as exc:
        raise InstallerError("Cannot read Skill frontmatter.", reason=f"{type(exc).__name__}: {exc}") from exc
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise InstallerError("Skill SKILL.md must start with YAML frontmatter.")
    name = None
    for line in lines[1:]:
        if line == "---":
            break
        match = re.fullmatch(r"name:\s*([a-z0-9]+(?:-[a-z0-9]+)*)\s*", line)
        if match:
            name = match.group(1)
            break
    if not name or len(name) > 64:
        raise InstallerError("Skill frontmatter has a missing or invalid name (expected 1-64 lowercase letters, digits or single hyphens).")
    if enforce_dir and source_root.name != name:
        raise InstallerError(
            f"Skill directory '{source_root.name}' must match SKILL.md name '{name}'.",
            recovery=f"Place this Skill in a directory named '{name}' before installation.",
        )
    return name


def _is_skill_root(candidate: Path, expected_name: Optional[str] = None) -> bool:
    skill_file = candidate / "SKILL.md"
    if _is_link_or_junction(skill_file):
        return False
    try:
        if not stat.S_ISREG(skill_file.lstat().st_mode):
            return False
        name = skill_name_from_root(candidate, enforce_dir=False)
    except (OSError, InstallerError):
        return False
    return expected_name is None or name == expected_name


def _is_safe_regular_relative_file(root: Path, relative_posix: str) -> bool:
    pure = PurePosixPath(relative_posix)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        return False
    current = root
    for part in pure.parts[:-1]:
        current = current / part
        if _is_link_or_junction(current):
            return False
        try:
            if not stat.S_ISDIR(current.lstat().st_mode):
                return False
        except OSError:
            return False
    leaf = current / pure.parts[-1]
    if _is_link_or_junction(leaf):
        return False
    try:
        return stat.S_ISREG(leaf.lstat().st_mode)
    except OSError:
        return False


def validate_source_root(source_root: Path) -> Path:
    source_root = source_root.resolve(strict=False)
    if not source_root.exists() or not source_root.is_dir():
        raise InstallerError(
            f"Skill source directory is unavailable: '{source_root}'.",
            reason="The source path must be a directory containing a valid Agent Skill package.",
            recovery="Run the installer from an extracted Skill root or pass --source <path>.",
        )
    missing = [name for name in REQUIRED_SOURCE_ITEMS if not (source_root / name).is_file()]
    if missing:
        raise InstallerError(
            "The Skill source directory is incomplete.",
            reason=f"Missing required files: {', '.join(missing)}.",
            recovery="Restore SKILL.md, VERSION and PACKAGE_MANIFEST.json, then regenerate the package manifest.",
        )
    skill_name_from_root(source_root)

    # Release packages must be self-contained. Reject every source symlink, even
    # package-local links, so copy/install behavior cannot dereference or preserve
    # content that is absent from the reviewed file manifest.
    def _on_source_walk_error(exc: OSError) -> None:
        raise InstallerError(
            f"Cannot inspect Skill source directory '{exc.filename or source_root}'.",
            reason=f"{type(exc).__name__}: {exc}",
            recovery="Check directory permissions and filesystem health in the Skill source package.",
        ) from exc

    for base, dirnames, filenames in os.walk(source_root, followlinks=False, onerror=_on_source_walk_error):
        base_path = Path(base)
        for name in list(dirnames) + filenames:
            candidate = base_path / name
            if _is_link_or_junction(candidate):
                raise InstallerError(
                    f"Symlink or junction in Skill source is not allowed: '{candidate.relative_to(source_root)}'.",
                    reason="A package link can expose external or mutable content and bypass release-file review.",
                    recovery="Replace the link with a regular file/directory included in the release, then regenerate PACKAGE_MANIFEST.json.",
                )

    verify_package_manifest(source_root)
    return source_root


def _unsafe_target_reason(target: Path, source_root: Path) -> Optional[str]:
    root = Path(target.anchor) if target.anchor else Path("/")
    if target == root:
        return "The filesystem root cannot be an installation destination."
    try:
        if target == Path.home().resolve():
            return "The user's home directory cannot be an installation destination."
    except (OSError, RuntimeError):
        pass
    if target == Path.cwd().resolve():
        return "The current working directory cannot be an installation destination."
    if _paths_overlap(target, source_root):
        return "The destination overlaps the Skill source tree."
    if any(part in {".git", ".hg", ".svn"} for part in target.parts):
        return "Version-control metadata directories cannot be installation destinations."
    return None


def _is_link_or_junction(path: Path) -> bool:
    """Classify links using lstat; fail closed when the filesystem cannot be inspected."""
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        # An inaccessible or unreadable path is not safe to treat as an ordinary file.
        return True

    if stat.S_ISLNK(info.st_mode):
        return True
    if os.name == "nt":
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        if (getattr(info, "st_file_attributes", 0) or 0) & reparse_flag:
            return True
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(str(path)))
        except OSError:
            return True
    return False


def _lexical_absolute(path_text: str) -> Path:
    expanded = Path(os.path.expandvars(os.path.expanduser(path_text.strip())))
    if not expanded.is_absolute():
        expanded = Path.cwd() / expanded
    return Path(os.path.abspath(str(expanded)))


def validate_target_path(raw_target: str, source_root: Path, allowed_root: Optional[Path] = None) -> Path:
    if allowed_root is not None:
        allowed_root = allowed_root.resolve(strict=True)
        lexical_target = _lexical_absolute(raw_target)
        try:
            relative = lexical_target.relative_to(allowed_root)
        except ValueError as exc:
            raise InstallerError(
                f"Refusing destination outside the selected project root: '{lexical_target}'.",
                reason=f"The intended project root is '{allowed_root}'.",
                recovery="Remove symlinked path components and choose a destination inside the project root.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            ) from exc
        current = allowed_root
        for part in relative.parts:
            current = current / part
            if _is_link_or_junction(current):
                raise InstallerError(
                    f"Refusing destination path containing a symlink or junction: '{current}'.",
                    reason="A workspace discovery path could redirect the installation outside the project root.",
                    recovery="Replace the symlink/junction with a real directory and retry.",
                    exit_code=EXIT_USAGE_OR_CONFIRMATION,
                )

    target = _resolve_leaf(raw_target)
    reason = _unsafe_target_reason(target, source_root)
    if reason:
        raise InstallerError(
            f"Refusing unsafe destination path: '{target}'.",
            reason=reason,
            recovery=f"Choose a dedicated Skill directory, e.g. '{Path.home() / '.agents' / 'skills' / SKILL_NAME}'.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    if allowed_root is not None and not _is_within(target, allowed_root):
        raise InstallerError(
            f"Refusing resolved destination outside project root: '{target}'.",
            reason=f"The intended project root is '{allowed_root}'.",
            recovery="Choose a real, non-symlinked destination inside the project root.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    return target


def _entry_map(root: Path, include_manifest: bool = False) -> Dict[str, Tuple[str, Path]]:
    """Return a no-follow tree map of relative paths to (kind, absolute path)."""
    entries: Dict[str, Tuple[str, Path]] = {}
    if _is_link_or_junction(root):
        kind = "symlink" if root.is_symlink() else "junction"
        return {".": (kind, root)}
    try:
        root_info = root.lstat()
    except FileNotFoundError:
        return entries
    except OSError as exc:
        raise InstallerError(
            f"Cannot inspect directory '{root}'.",
            reason=f"{type(exc).__name__}: {exc}",
            recovery="Check directory permissions and filesystem health before retrying.",
        ) from exc
    if stat.S_ISREG(root_info.st_mode):
        return {".": ("file", root)}
    if not stat.S_ISDIR(root_info.st_mode):
        raise InstallerError(
            f"Unsupported special file at '{root}'.",
            reason="Only regular files, directories, symlinks, and junctions are supported.",
            recovery="Remove the special file (FIFO, socket, or device node) and retry.",
        )

    def _on_walk_error(exc: OSError) -> None:
        raise InstallerError(
            f"Cannot inspect directory '{exc.filename or root}'.",
            reason=f"{type(exc).__name__}: {exc}",
            recovery="Check directory permissions and filesystem health before retrying.",
        ) from exc

    for base, dirnames, filenames in os.walk(root, followlinks=False, onerror=_on_walk_error):
        base_path = Path(base)
        kept_dirs: List[str] = []
        for name in sorted(dirnames):
            if name in IGNORED_COPY_NAMES or any(fnmatch.fnmatch(name, pattern) for pattern in IGNORED_COPY_PATTERNS):
                continue
            path = base_path / name
            rel = path.relative_to(root).as_posix()
            if _is_link_or_junction(path):
                entries[rel] = ("symlink" if path.is_symlink() else "junction", path)
            else:
                try:
                    info = path.lstat()
                except OSError as exc:
                    raise InstallerError(
                        f"Cannot inspect directory '{rel}' under '{root}'.",
                        reason=f"{type(exc).__name__}: {exc}",
                    ) from exc
                if not stat.S_ISDIR(info.st_mode):
                    raise InstallerError(
                        f"Unsupported special directory entry at '{rel}'.",
                        reason="Only real directories, symlinks, and junctions are supported.",
                        recovery="Remove the special entry and retry.",
                    )
                entries[rel] = ("dir", path)
                kept_dirs.append(name)
        dirnames[:] = kept_dirs
        for name in sorted(filenames):
            path = base_path / name
            rel = path.relative_to(root).as_posix()
            if (name in IGNORED_COPY_NAMES
                    or any(fnmatch.fnmatch(name, pattern) for pattern in IGNORED_COPY_PATTERNS)
                    or (rel == MANIFEST_FILENAME and not include_manifest)
                    or rel in REPOSITORY_ONLY_FILES):
                continue
            if _is_link_or_junction(path):
                entries[rel] = ("symlink" if path.is_symlink() else "junction", path)
            else:
                try:
                    info = path.lstat()
                except OSError as exc:
                    raise InstallerError(
                        f"Cannot inspect entry '{rel}' under '{root}'.",
                        reason=f"{type(exc).__name__}: {exc}",
                    ) from exc
                if stat.S_ISREG(info.st_mode):
                    entries[rel] = ("file", path)
                else:
                    raise InstallerError(
                        f"Unsupported special file type at '{rel}'.",
                        reason="FIFOs, sockets, and device nodes cannot be hashed, copied, or backed up safely.",
                        recovery="Remove the special file from the directory and retry.",
                    )
    return entries


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(str(path), flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise InstallerError(
                f"Refusing to hash non-regular file '{path}'.",
                reason="Only regular files can be hashed safely.",
                recovery="Remove the special file or link and retry.",
            )
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            for chunk in iter(lambda: handle.read(1024 * 128), b""):
                digest.update(chunk)
    finally:
        if fd >= 0:
            os.close(fd)
    return digest.hexdigest()


def verify_package_manifest(source_root: Path) -> None:
    """Detect accidental drift, missing files, and unreviewed additions to the release tree."""
    manifest_path = source_root / PACKAGE_MANIFEST_NAME
    if not manifest_path.is_file() or _is_link_or_junction(manifest_path):
        raise InstallerError(
            "The Skill package integrity manifest is missing or unsafe.",
            recovery="Restore PACKAGE_MANIFEST.json from the verified release package.",
        )
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InstallerError(
            "The Skill package integrity manifest cannot be read.",
            reason=f"{type(exc).__name__}: {exc}",
            recovery="Re-extract a verified release archive and retry.",
        ) from exc
    expected_skill_name = skill_name_from_root(source_root)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1 or manifest.get("skill_name") != expected_skill_name:
        raise InstallerError("The Skill package integrity manifest has an unsupported schema or Skill name.")
    version = (source_root / "VERSION").read_text(encoding="utf-8").strip()
    if manifest.get("version") != version or not isinstance(manifest.get("files"), dict):
        raise InstallerError("The Skill package manifest version or file map is invalid.")

    actual = _entry_map(source_root)
    actual_files = {rel: path for rel, (kind, path) in actual.items() if kind == "file" and rel != PACKAGE_MANIFEST_NAME and rel not in REPOSITORY_ONLY_FILES}
    expected = manifest["files"]
    if set(actual_files) != set(expected):
        missing = sorted(set(expected) - set(actual_files))[:8]
        extra = sorted(set(actual_files) - set(expected))[:8]
        raise InstallerError(
            "The Skill source tree does not match its release manifest.",
            reason=f"Missing files: {missing or 'none'}; unexpected files: {extra or 'none'}.",
            recovery="Use a clean, verified release package. Do not install from a modified working tree.",
        )
    for rel, path in sorted(actual_files.items()):
        digest = expected.get(rel)
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or _sha256(path) != digest:
            raise InstallerError(
                f"Skill source file failed integrity verification: '{rel}'.",
                recovery="Restore the file from a verified release package before installing.",
            )


def _fingerprint(kind: str, path: Path) -> str:
    if kind == "symlink":
        return "symlink:" + os.readlink(path)
    if kind == "junction":
        try:
            return "junction:" + os.readlink(path)
        except OSError:
            info = path.lstat()
            return f"junction:{info.st_dev}:{info.st_ino}"
    if kind == "file":
        return "sha256:" + _sha256(path)
    raise ValueError(f"Unsupported manifest entry kind: {kind}")


def _source_fingerprints(source_root: Path) -> Dict[str, str]:
    return {
        rel: _fingerprint(kind, path)
        for rel, (kind, path) in sorted(_entry_map(source_root).items())
        if kind in {"file", "symlink"} and PurePosixPath(rel).parts[0] not in IGNORED_INSTALL_ONLY_NAMES
    }


class TargetInspection:
    def __init__(
        self,
        *,
        exists: bool,
        is_symlink: bool = False,
        is_managed: bool = False,
        managed_reason: str = "",
        installed_version: Optional[str] = None,
        extra_entries: Optional[List[str]] = None,
        conflicting_entries: Optional[List[str]] = None,
        modified_files: Optional[List[str]] = None,
    ) -> None:
        self.exists = exists
        self.is_symlink = is_symlink
        self.is_managed = is_managed
        self.managed_reason = managed_reason
        self.installed_version = installed_version
        self.extra_entries = extra_entries or []
        self.conflicting_entries = conflicting_entries or []
        self.modified_files = modified_files or []


def _safe_manifest(manifest_path: Path, target_path: Path, expected_skill_name: str) -> Optional[dict]:
    if _is_link_or_junction(manifest_path) or not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("schema_version") != MANIFEST_SCHEMA_VERSION or data.get("skill_name") != expected_skill_name:
        return None
    files = data.get("files")
    if not isinstance(files, dict) or not isinstance(data.get("version"), str):
        return None
    target_root = target_path.resolve(strict=False)
    for rel, fingerprint in files.items():
        if not isinstance(rel, str) or not isinstance(fingerprint, str) or "\\" in rel:
            return None
        pure = PurePosixPath(rel)
        if pure.is_absolute() or ".." in pure.parts or not pure.parts:
            return None
        if not (fingerprint.startswith("sha256:") and re.fullmatch(r"sha256:[0-9a-f]{64}", fingerprint)) and not fingerprint.startswith("symlink:"):
            return None
        candidate = target_path.joinpath(*pure.parts)
        # Never follow a symlink in an intermediate directory while validating
        # package-owned files; otherwise a forged tree could make the installer
        # read outside the installation root.
        current = target_path
        for part in pure.parts[:-1]:
            current = current / part
            if _is_link_or_junction(current) or not current.is_dir():
                return None
        if not _lexists(candidate):
            return None
        try:
            if _is_link_or_junction(candidate):
                if not candidate.is_symlink():
                    return None
                resolved_link = candidate.resolve(strict=True)
                if not _is_within(resolved_link, target_root):
                    return None
                kind = "symlink"
            else:
                kind = "file" if candidate.is_file() else "dir"
            if kind == "dir" or _fingerprint(kind, candidate) != fingerprint:
                return None
        except OSError:
            return None
    if "SKILL.md" not in files or "VERSION" not in files:
        return None
    return data


def inspect_target(target_path: Path, source_root: Path) -> TargetInspection:
    expected_skill_name = skill_name_from_root(source_root)
    is_link = _is_link_or_junction(target_path)
    exists = _lexists(target_path)
    if not exists:
        return TargetInspection(exists=False, managed_reason="Target does not exist.")

    if is_link:
        try:
            resolved = target_path.resolve(strict=True)
        except OSError:
            return TargetInspection(
                exists=True,
                is_symlink=True,
                managed_reason="Target is a broken symbolic link.",
            )
        if resolved.is_dir() and _is_skill_root(resolved, expected_skill_name):
            return TargetInspection(
                exists=True,
                is_symlink=True,
                is_managed=True,
                managed_reason="Symlink resolves to a Skill directory with matching metadata.",
                installed_version=(resolved / "VERSION").read_text(encoding="utf-8").strip(),
            )
        return TargetInspection(
            exists=True,
            is_symlink=True,
            managed_reason="Symbolic link does not resolve to this Skill package.",
        )

    if not target_path.is_dir():
        return TargetInspection(
            exists=True,
            managed_reason="Target is not a directory or managed Skill symlink.",
        )

    entries = _entry_map(target_path)
    manifest_path = target_path / MANIFEST_FILENAME
    manifest_present = _lexists(manifest_path)
    manifest = _safe_manifest(manifest_path, target_path, expected_skill_name)
    if manifest_present and manifest is None:
        # Fail closed: a damaged or modified manifest must not silently fall back
        # to the weaker legacy signature and become eligible for unattended update.
        return TargetInspection(
            exists=True,
            managed_reason="Installer manifest is present but invalid or its tracked files do not match.",
            extra_entries=sorted(entries),
        )
    if manifest is not None:
        source_entries = _entry_map(source_root)
        managed_files = set(manifest["files"])
        conflicts = []
        for rel, (source_kind, _source_path) in source_entries.items():
            target_entry = entries.get(rel)
            if target_entry is None:
                continue
            target_kind, _target_path = target_entry
            if source_kind in {"file", "symlink"} and rel not in managed_files:
                conflicts.append(rel)
            elif source_kind == "dir" and target_kind != "dir" and rel not in managed_files:
                conflicts.append(rel)
        known = set(source_entries) | managed_files
        extras = sorted(set(entries) - known - {MANIFEST_FILENAME})
        return TargetInspection(
            exists=True,
            is_managed=True,
            managed_reason=f"Valid {MANIFEST_FILENAME} with verified file fingerprints.",
            installed_version=manifest.get("version", "unknown"),
            extra_entries=extras,
            conflicting_entries=sorted(set(conflicts)),
        )

    legacy_ok = all(_is_safe_regular_relative_file(target_path, rel) for rel in LEGACY_SIGNATURE_ITEMS)
    if legacy_ok and _is_skill_root(target_path, expected_skill_name):
        extras = sorted(set(entries) - set(_entry_map(source_root)) - {MANIFEST_FILENAME})
        installed_version = (target_path / "VERSION").read_text(encoding="utf-8").strip()
        return TargetInspection(
            exists=True,
            is_managed=True,
            managed_reason="Legacy v0.1/v0.2 Skill structure recognized (no installer manifest).",
            installed_version=installed_version,
            extra_entries=extras,
        )

    return TargetInspection(
        exists=True,
        managed_reason="No valid installer manifest or recognized legacy Skill structure was found.",
        extra_entries=sorted(entries),
    )


def _copy_source_to_stage(source_root: Path, staging_dir: Path) -> None:
    shutil.copytree(
        source_root,
        staging_dir,
        symlinks=True,
        ignore=shutil.ignore_patterns(*IGNORED_COPY_NAMES, *IGNORED_INSTALL_ONLY_NAMES, *IGNORED_COPY_PATTERNS, MANIFEST_FILENAME),
    )


def _preserve_extra_entries(
    target_path: Path,
    staging_dir: Path,
    extra_entries: Sequence[str],
) -> List[str]:
    preserved: List[str] = []
    for rel in sorted(extra_entries, key=lambda item: (len(PurePosixPath(item).parts), item)):
        pure = PurePosixPath(rel)
        if pure.is_absolute() or ".." in pure.parts or not pure.parts:
            continue
        current = target_path
        for part in pure.parts[:-1]:
            current = current / part
            if _is_link_or_junction(current):
                raise InstallerError(
                    f"Refusing to traverse symlinked or junction user-added directory: '{rel}'.",
                    reason="Traversing links can carry external paths into the updated installation.",
                    recovery="Remove or replace the link with a real directory and retry.",
                )
        source = target_path.joinpath(*pure.parts)
        destination = staging_dir.joinpath(*pure.parts)
        if not _lexists(source) or _lexists(destination):
            continue
        if _is_link_or_junction(source):
            raise InstallerError(
                f"Refusing to preserve symlinked or junction user-added entry: '{rel}'.",
                reason="Preserving links can carry paths outside the managed Skill directory into the updated installation.",
                recovery="Review and replace this entry with a regular file or directory before retrying.",
            )
        info = source.lstat()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if stat.S_ISDIR(info.st_mode):
            destination.mkdir(exist_ok=True)
        elif stat.S_ISREG(info.st_mode):
            shutil.copy2(source, destination, follow_symlinks=False)
        else:
            raise InstallerError(
                f"Refusing to preserve unsupported special file '{rel}'.",
                reason="FIFOs, sockets, and device nodes cannot be preserved safely.",
                recovery="Remove the special file and retry.",
            )
        preserved.append(rel)
    return preserved


def write_install_manifest(staging_dir: Path, source_root: Path, version: str, mode: str) -> None:
    payload = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "skill_name": skill_name_from_root(source_root),
        "version": version,
        "install_mode": mode,
        "installed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Hash only package-owned files. User-added files are retained but are not
        # mistaken for installer-owned files on subsequent updates.
        "files": _source_fingerprints(source_root),
    }
    manifest = staging_dir / MANIFEST_FILENAME
    manifest.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _tree_snapshot(path: Path) -> Dict[str, str]:
    if _is_link_or_junction(path):
        kind = "symlink" if path.is_symlink() else "junction"
        return {".": _fingerprint(kind, path)}
    try:
        info = path.lstat()
    except OSError as exc:
        raise InstallerError(f"Cannot snapshot backup source '{path}'.", reason=f"{type(exc).__name__}: {exc}") from exc
    if stat.S_ISREG(info.st_mode):
        return {".": "sha256:" + _sha256(path)}
    result: Dict[str, str] = {}
    if not stat.S_ISDIR(info.st_mode):
        raise InstallerError(
            f"Unsupported special file at '{path}'.",
            reason="FIFOs, sockets, and device nodes cannot be snapshotted or backed up safely.",
            recovery="Remove the special file and retry.",
        )
    for rel, (kind, entry) in sorted(_entry_map(path, include_manifest=True).items()):
        if kind == "dir":
            result[rel] = "dir"
        else:
            result[rel] = _fingerprint(kind, entry)
    return result


def _contains_junction(root: Path) -> bool:
    if _is_link_or_junction(root) and not root.is_symlink():
        return True
    try:
        root_info = root.lstat()
    except OSError as exc:
        raise InstallerError(
            f"Cannot inspect directory '{root}' for junctions.",
            reason=f"{type(exc).__name__}: {exc}",
        ) from exc
    if not stat.S_ISDIR(root_info.st_mode):
        return False

    def _on_walk_error(exc: OSError) -> None:
        raise InstallerError(
            f"Cannot inspect directory '{exc.filename or root}' for junctions.",
            reason=f"{type(exc).__name__}: {exc}",
            recovery="Check directory permissions and filesystem health before retrying.",
        ) from exc

    for base, dirnames, filenames in os.walk(root, followlinks=False, onerror=_on_walk_error):
        base_path = Path(base)
        for name in list(dirnames) + list(filenames):
            candidate = base_path / name
            if _is_link_or_junction(candidate) and not candidate.is_symlink():
                return True
    return False


def _ensure_backup_tree_safe(root: Path) -> None:
    """Reject Windows junctions and unsupported special files before cross-device copy."""
    if _contains_junction(root):
        raise InstallerError(
            f"Cannot perform cross-device backup of a tree containing a Windows junction: '{root}'.",
            reason="A junction could redirect a copy outside the directory tree.",
            recovery="Use a same-volume backup location or remove the junction after reviewing it.",
        )

    def _on_walk_error(exc: OSError) -> None:
        raise InstallerError(
            f"Cannot inspect backup source '{exc.filename or root}'.",
            reason=f"{type(exc).__name__}: {exc}",
        ) from exc

    for base, dirnames, filenames in os.walk(root, followlinks=False, onerror=_on_walk_error):
        base_path = Path(base)
        for name in list(dirnames) + list(filenames):
            candidate = base_path / name
            if _is_link_or_junction(candidate):
                if not candidate.is_symlink():
                    raise InstallerError(
                        f"Cannot perform cross-device backup of a tree containing a Windows junction: '{root}'.",
                        reason="A junction could redirect a copy outside the directory tree.",
                        recovery="Use a same-volume backup location or remove the junction after reviewing it.",
                    )
                continue
            info = candidate.lstat()
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise InstallerError(
                    f"Unsupported special file type in backup source: '{candidate.relative_to(root).as_posix()}'.",
                    reason="FIFOs, sockets, and device nodes cannot be copied safely.",
                    recovery="Remove the special file and retry.",
                )


def _copy_path_no_follow(source: Path, destination: Path) -> None:
    if _is_link_or_junction(source) and not source.is_symlink():
        raise InstallerError(
            f"Cannot perform cross-device backup of a Windows junction: '{source}'.",
            reason="Copying a junction safely across filesystems is not supported by this installer.",
            recovery="Move the backup to the same volume as the target, or remove/replace the junction after reviewing its target.",
        )
    try:
        info = source.lstat()
    except OSError as exc:
        raise InstallerError(f"Cannot inspect backup source '{source}'.", reason=f"{type(exc).__name__}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode):
        os.symlink(os.readlink(source), destination, target_is_directory=source.is_dir())
    elif stat.S_ISDIR(info.st_mode):
        _ensure_backup_tree_safe(source)
        shutil.copytree(source, destination, symlinks=True)
    elif stat.S_ISREG(info.st_mode):
        shutil.copy2(source, destination, follow_symlinks=False)
    else:
        raise InstallerError(f"Unsupported backup target type: '{source}'.")


def _safe_rmtree(directory: Path) -> None:
    """Recursively remove a real directory without descending into symlinks or junctions."""
    with os.scandir(directory) as scan:
        entries = list(scan)
    for entry in entries:
        child = Path(entry.path)
        info = child.lstat()
        if stat.S_ISLNK(info.st_mode):
            child.unlink()
        elif _is_link_or_junction(child):
            if os.name == "nt" and stat.S_ISDIR(info.st_mode):
                os.rmdir(child)
            else:
                child.unlink()
        elif stat.S_ISDIR(info.st_mode):
            _safe_rmtree(child)
        else:
            child.unlink()
    os.rmdir(directory)


def _safe_remove(path: Path) -> None:
    if not _lexists(path):
        return
    if path.is_symlink():
        path.unlink()
    elif _is_link_or_junction(path):
        # Windows directory junctions are removed as links with rmdir; never recurse.
        if os.name == "nt" and path.is_dir():
            os.rmdir(path)
        else:
            path.unlink()
    else:
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            _safe_rmtree(path)
        else:
            path.unlink()


def generate_unique_path(parent: Path, prefix: str, timestamp: str) -> Path:
    parent = parent.resolve(strict=False)
    candidate = parent / f"{prefix}-{timestamp}-{os.getpid()}"
    counter = 1
    while _lexists(candidate):
        candidate = parent / f"{prefix}-{timestamp}-{os.getpid()}-{counter}"
        counter += 1
    return candidate


def move_to_backup(target_path: Path, backup_path: Path, timestamp: str) -> Path:
    """Back up target; return the same-filesystem path used for automatic rollback.

    EXDEV is the only error that triggers a copy fallback. The copy is fully
    fingerprint-verified before the original is moved to a local quarantine path.
    """
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    if _lexists(backup_path):
        raise InstallerError(f"Backup destination already exists: '{backup_path}'.")

    try:
        os.replace(target_path, backup_path)
        return backup_path
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            # A signal can be delivered after the rename syscall has completed.
            # Inspect the filesystem and restore if the target entry already moved.
            if not _lexists(target_path) and _lexists(backup_path):
                try:
                    os.replace(backup_path, target_path)
                except OSError:
                    pass
            raise
    except BaseException:
        if not _lexists(target_path) and _lexists(backup_path):
            try:
                os.replace(backup_path, target_path)
            except OSError:
                pass
        raise

    # Cross-device fallback: retain the original until the backup copy is verified.
    try:
        _copy_path_no_follow(target_path, backup_path)
        if _tree_snapshot(target_path) != _tree_snapshot(backup_path):
            raise InstallerError(
                f"Backup verification failed for '{backup_path}'.",
                reason="The copied backup does not match the original tree.",
                recovery="The original target was left in place; inspect disk space and retry.",
            )
    except BaseException:
        if _lexists(backup_path):
            try:
                _safe_remove(backup_path)
            except OSError:
                pass
        raise

    quarantine = generate_unique_path(target_path.parent, f".{target_path.name}.rollback", timestamp)
    try:
        os.replace(target_path, quarantine)
    except BaseException:
        # A signal may arrive after the rename syscall completed but before Python
        # returned. Detect that state and restore before propagating the interruption.
        if not _lexists(target_path) and _lexists(quarantine):
            try:
                os.replace(quarantine, target_path)
            except OSError:
                pass
        raise

    # Re-check after the original has been moved out of the live path. This catches
    # changes made by another process between the copy verification and quarantine.
    try:
        if _tree_snapshot(quarantine) != _tree_snapshot(backup_path):
            raise InstallerError(
                f"Backup verification changed while moving '{target_path}'.",
                reason="The target changed between the copy and the final quarantine move.",
                recovery="The original directory will be restored; stop concurrent writers and retry.",
            )
    except BaseException:
        try:
            os.replace(quarantine, target_path)
        except BaseException as restore_exc:
            raise InstallerError(
                f"The original target remains recoverable at '{quarantine}'.",
                reason=f"Post-copy verification failed and automatic restoration failed: {restore_exc}",
                recovery="Do not retry over this path. Restore the quarantine directory manually after checking it.",
            )
        if _lexists(backup_path):
            try:
                _safe_remove(backup_path)
            except OSError:
                pass
        raise
    return quarantine


def restore_from_backup(rollback_path: Path, target_path: Path) -> None:
    """Restore the original entry from a local, same-filesystem rollback path."""
    if _lexists(target_path):
        _safe_remove(target_path)
    try:
        os.replace(rollback_path, target_path)
    except BaseException:
        # Account for an interrupt delivered just after the rename completed.
        if not _lexists(rollback_path) and _lexists(target_path):
            return
        raise


def perform_atomic_swap(
    *,
    target_path: Path,
    staging_dir: Optional[Path],
    symlink_source: Optional[Path],
    backup_path: Optional[Path],
    timestamp: str,
    reporter: ConsoleReporter,
) -> None:
    rollback_path: Optional[Path] = None
    activation_attempted = False
    try:
        if backup_path is not None and _lexists(target_path):
            try:
                rollback_path = move_to_backup(target_path, backup_path, timestamp)
            except InstallerError:
                raise
            except KeyboardInterrupt:
                raise
            except OSError as exc:
                raise InstallerError(
                    f"Could not create a recoverable backup for '{target_path}'.",
                    reason=str(exc),
                    recovery="The installation was not activated. Verify destination and backup directory permissions, then retry.",
                ) from exc

        activation_attempted = True
        if symlink_source is not None:
            os.symlink(str(symlink_source), str(target_path), target_is_directory=True)
        elif staging_dir is not None:
            os.replace(staging_dir, target_path)
        else:
            raise RuntimeError("Neither a staging directory nor a symlink source was supplied.")
    except BaseException as exc:
        rollback_message = "No previous target needed restoration."
        if rollback_path is None and not _lexists(target_path):
            local_candidates = sorted(
                target_path.parent.glob(f".{target_path.name}.rollback-{timestamp}-*")
            )
            if local_candidates:
                rollback_path = local_candidates[0]
            elif backup_path is not None and _lexists(backup_path):
                rollback_path = backup_path
        try:
            # Never remove the pre-existing installation when backup creation itself
            # failed. Only clean the target after activation was actually attempted.
            if activation_attempted and _lexists(target_path):
                _safe_remove(target_path)
            if rollback_path is not None and _lexists(rollback_path):
                restore_from_backup(rollback_path, target_path)
                rollback_message = f"Previous target restored from '{rollback_path}'."
            elif backup_path is not None and _lexists(backup_path):
                rollback_message = f"Original backup remains available at '{backup_path}'."
        except BaseException as rollback_exc:
            rollback_message = (
                f"Automatic rollback failed ({rollback_exc}); inspect the original backup at "
                f"'{backup_path}' and rollback entry '{rollback_path}'."
            )
        if staging_dir is not None and _lexists(staging_dir):
            try:
                _safe_remove(staging_dir)
            except OSError:
                reporter.warn(f"Could not remove temporary staging directory '{staging_dir}'.")
        if isinstance(exc, KeyboardInterrupt):
            reporter.error("Installation interrupted; rollback was attempted.", recovery=rollback_message)
            raise
        if symlink_source is not None and isinstance(exc, (OSError, NotImplementedError)):
            raise InstallerError(
                f"Could not create a directory symlink at '{target_path}'.",
                reason=f"{exc}. {rollback_message}",
                recovery="Use --mode copy, or enable the required symlink permission (for example Windows Developer Mode).",
            ) from exc
        raise InstallerError(
            f"Could not activate Skill at '{target_path}'.",
            reason=f"{exc}. {rollback_message}",
            recovery="Inspect the destination and backup paths before retrying.",
        ) from exc

    # With a cross-device backup, rollback_path is a temporary sibling quarantine;
    # the verified requested backup is retained at backup_path.
    if rollback_path is not None and backup_path is not None and rollback_path != backup_path:
        try:
            _safe_remove(rollback_path)
        except OSError as exc:
            reporter.warn(f"The install succeeded, but temporary rollback data remains at '{rollback_path}': {exc}")


@contextmanager
def installation_lock(target_path: Path) -> Iterator[None]:
    """Prevent two installer processes from mutating the same destination at once."""
    lock_path = target_path.parent / f".{target_path.name}.install.lock"
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    try:
        descriptor = os.open(str(lock_path), flags, 0o600)
    except FileExistsError as exc:
        raise InstallerError(
            f"Another installation appears to be operating on '{target_path}'.",
            reason=f"Lock file already exists: '{lock_path}'.",
            recovery="Confirm no installer is running. Remove the stale lock only after verifying that it is abandoned.",
        ) from exc
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"pid={os.getpid()}\n")
        yield
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def destinations(
    target: str,
    scope: str,
    project_root: Path,
    environ: Optional[Dict[str, str]] = None,
    skill_name: str = SKILL_NAME,
) -> List[Path]:
    """Resolve host-specific Skill directories and deduplicate shared roots."""
    targets = ("antigravity", "claude", "codex", "cursor", "windsurf", "copilot", "deepseek") if target == "all" else (target,)
    home = Path.home()
    env = os.environ if environ is None else environ
    result: List[Path] = []
    for item in targets:
        if scope == "project":
            roots = {
                "antigravity": project_root / ".agents" / "skills",
                "claude": project_root / ".claude" / "skills",
                "codex": project_root / ".agents" / "skills",
                # Cursor discovers the shared Agent Skills path as well as .cursor/skills.
                # Prefer the shared path so `--target all` does not create duplicate Skills in Cursor.
                "cursor": project_root / ".agents" / "skills",
                "windsurf": project_root / ".agents" / "skills",
                "copilot": project_root / ".github" / "skills",
                "deepseek": project_root / ".agents" / "skills",
            }
        else:
            codex_home = Path(env.get("CODEX_HOME", str(home / ".agents"))).expanduser()
            roots = {
                "antigravity": home / ".gemini" / "config" / "skills",
                "claude": home / ".claude" / "skills",
                "codex": codex_home / "skills",
                # Cursor has its own ~/.agents/skills discovery root; CODEX_HOME
                # is a Codex-only override and must not redirect Cursor installs.
                "cursor": home / ".agents" / "skills",
                "windsurf": home / ".agents" / "skills",
                "copilot": home / ".copilot" / "skills",
                "deepseek": codex_home / "skills",
            }
        if item not in roots:
            raise InstallerError(f"Unsupported platform target: {item}")
        destination = roots[item] / skill_name
        if destination not in result:
            result.append(destination)
    return result


def _validate_backup_location(
    raw_backup_dir: Optional[str],
    target_path: Path,
    source_root: Path,
    timestamp: str,
) -> Optional[Path]:
    if not raw_backup_dir:
        base = target_path.parent
    else:
        base = _resolve_leaf(raw_backup_dir)
        if _is_link_or_junction(base):
            raise InstallerError(
                f"Backup directory must not be a symlink or junction: '{base}'.",
                recovery="Choose a real directory for backups.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        if _lexists(base) and not base.is_dir():
            raise InstallerError(f"Backup location is not a directory: '{base}'.")
    candidate = generate_unique_path(base, f".{target_path.name}.backup", timestamp)
    if _paths_overlap(candidate, target_path):
        raise InstallerError(
            f"Backup destination overlaps the installation target: '{candidate}'.",
            reason="A backup nested inside its target can cause recursive copying or destructive operations.",
            recovery="Choose a separate backup directory outside the Skill target.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    if _paths_overlap(candidate, source_root):
        raise InstallerError(
            f"Backup destination overlaps the Skill source: '{candidate}'.",
            reason="Backups must never be created inside or over the source package.",
            recovery="Choose a backup directory outside the source package.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    return candidate


def prompt_destructive_confirmation(
    target_path: Path,
    inspection: TargetInspection,
    *,
    non_interactive: bool,
    assume_yes: bool,
    stdin_stream: object,
    stdout_stream: object,
) -> bool:
    is_tty = bool(callable(getattr(stdin_stream, "isatty", None)) and stdin_stream.isatty())
    if not inspection.is_managed and (non_interactive or not is_tty):
        raise InstallerError(
            f"Refusing non-interactive replacement of unmanaged path '{target_path}'.",
            reason=inspection.managed_reason,
            recovery="Inspect and move the directory manually, or run --force in an interactive terminal for explicit confirmation.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    if inspection.is_managed and assume_yes:
        return True
    if non_interactive or not is_tty:
        raise InstallerError(
            f"Confirmation is required to replace '{target_path}'.",
            recovery="For a verified managed install, use --force --yes --non-interactive; otherwise confirm in a terminal.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    token = f"replace {target_path.name}"
    print(
        f"Replacement will create a recoverable backup of '{target_path}'.\nType '{token}' to continue: ",
        end="",
        file=stdout_stream,
        flush=True,
    )
    return stdin_stream.readline().strip() == token


def _read_version(source_root: Path) -> str:
    return (source_root / "VERSION").read_text(encoding="utf-8").strip()


def _install_one(
    target_path: Path,
    *,
    source_root: Path,
    args: argparse.Namespace,
    reporter: ConsoleReporter,
    stdin: object,
    stdout: object,
) -> int:
    source_skill_name = skill_name_from_root(source_root)
    target_path = validate_target_path(str(target_path), source_root)
    if not args.dry_run:
        target_path.parent.mkdir(parents=True, exist_ok=True)

    lock_context = _null_context() if args.dry_run else installation_lock(target_path)
    with lock_context:
        inspection = inspect_target(target_path, source_root)
        if not inspection.exists and args.update:
            raise InstallerError(
                f"Cannot update because the target does not exist: '{target_path}'.",
                recovery="Run a fresh install without --update.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        if inspection.exists and not args.update and not args.force:
            advice = "Use --update for a verified managed Skill installation or choose a new directory."
            raise InstallerError(
                f"Destination already exists: '{target_path}'.",
                reason=inspection.managed_reason,
                recovery=advice,
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        if args.update and inspection.exists and not inspection.is_managed:
            raise InstallerError(
                f"Refusing to update an unmanaged directory: '{target_path}'.",
                reason=inspection.managed_reason,
                recovery="Use a dedicated destination or explicitly review and replace the path interactively.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        if args.update and inspection.exists and not inspection.is_symlink:
            linked_extras = [
                rel for rel in inspection.extra_entries
                if _is_link_or_junction(target_path.joinpath(*PurePosixPath(rel).parts))
            ]
            if linked_extras:
                raise InstallerError(
                    "Refusing to preserve symlinked or junction user-added entries: " + ", ".join(linked_extras[:8]),
                    reason="Preserving links can carry paths outside the managed Skill directory into the updated installation.",
                    recovery="Review and replace these entries with regular files or directories before retrying the update.",
                    exit_code=EXIT_USAGE_OR_CONFIRMATION,
                )
        if args.update and inspection.conflicting_entries:
            preview = ", ".join(inspection.conflicting_entries[:8])
            raise InstallerError(
                f"Refusing update because user-added entries collide with new package paths: {preview}.",
                reason="The installer cannot safely decide whether these existing entries are user data or new package files.",
                recovery="Move or rename the conflicting entries, or use an explicitly confirmed --force operation after reviewing the backup and diff.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        if args.force and inspection.exists:
            confirmed = prompt_destructive_confirmation(
                target_path,
                inspection,
                non_interactive=args.non_interactive,
                assume_yes=args.yes,
                stdin_stream=stdin,
                stdout_stream=stdout,
            )
            if not confirmed:
                raise InstallerError(
                    f"Replacement of '{target_path}' was cancelled.",
                    recovery="No installation files were intentionally changed.",
                    exit_code=EXIT_USAGE_OR_CONFIRMATION,
                )

        version = _read_version(source_root)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = None
        if inspection.exists:
            backup_path = _validate_backup_location(args.backup_dir, target_path, source_root, timestamp)

        action = "update" if args.update else "replace" if args.force and inspection.exists else "install"
        actual_verbs = {"install": "Installing", "update": "Updating", "replace": "Replacing"}
        verb = f"Would {action}" if args.dry_run else actual_verbs[action]
        reporter.info(f"{verb} {source_skill_name} v{version} at '{target_path}' (mode={args.mode}).")
        if inspection.extra_entries and args.update:
            reporter.warn(
                "Preserving user-added entries: " + ", ".join(inspection.extra_entries[:8])
            )

        if args.dry_run:
            if backup_path is not None:
                reporter.info(f"[DRY-RUN] Backup would be created at '{backup_path}'.")
            reporter.success("Dry-run completed; no filesystem changes were made.")
            return EXIT_SUCCESS

        stage_path: Optional[Path] = None
        if args.mode == "copy":
            stage_path = generate_unique_path(target_path.parent, f".{target_path.name}.staging", timestamp)
            try:
                _copy_source_to_stage(source_root, stage_path)
                if args.update and inspection.exists and not inspection.is_symlink:
                    _preserve_extra_entries(target_path, stage_path, inspection.extra_entries)
                write_install_manifest(stage_path, source_root, version, args.mode)
            except BaseException:
                if _lexists(stage_path):
                    try:
                        _safe_remove(stage_path)
                    except OSError:
                        pass
                raise

        perform_atomic_swap(
            target_path=target_path,
            staging_dir=stage_path,
            symlink_source=source_root if args.mode == "symlink" else None,
            backup_path=backup_path,
            timestamp=timestamp,
            reporter=reporter,
        )
        if backup_path is not None and _lexists(backup_path):
            reporter.info(f"Recoverable backup retained at '{backup_path}'.")
        reporter.success(f"Successfully completed {action} at '{target_path}'.")
        return EXIT_SUCCESS


@contextmanager
def _null_context() -> Iterator[None]:
    yield


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="install.py",
        description="Install or safely update SES and its companion ses-help Skill.",
    )
    parser.add_argument(
        "destination",
        nargs="?",
        help="Explicit installation path (alternative to --target PATH).",
    )
    parser.add_argument(
        "--target",
        dest="target_option",
        help="Platform target (antigravity/claude/codex/cursor/windsurf/copilot/deepseek/all) or an explicit destination path. Windsurf uses a documented cross-agent Skill path but SES has not been smoke-tested there; DeepSeek is via Codex provider.",
    )
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--project-root", default=".", help="Project root used with --scope project.")
    parser.add_argument("--source", default=None, help="Skill source root; defaults to the parent of scripts/.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mode", choices=("copy", "symlink"), default="copy")
    mode.add_argument("--symlink", "--link", action="store_const", const="symlink", dest="mode")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--update", "-u", action="store_true", help="Update an existing managed installation.")
    operation.add_argument("--force", "-f", action="store_true", help="Replace an existing target after backup and confirmation.")
    parser.add_argument("--backup-dir", default=None, help="Directory in which recoverable backups are stored.")
    parser.add_argument("--yes", "-y", action="store_true", help="Approve replacement of verified managed installations.")
    parser.add_argument("--non-interactive", action="store_true", help="Fail instead of prompting for confirmation.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without changing the filesystem.")
    parser.add_argument("--no-help", action="store_true", help="Install only the main ses Skill; skip the ses-help companion Skill.")
    color = parser.add_mutually_exclusive_group()
    color.add_argument("--color", choices=("auto", "always", "never"), default="auto")
    color.add_argument("--no-color", action="store_const", const="never", dest="color")
    return parser


def _resolve_destinations(args: argparse.Namespace, environ: Dict[str, str]) -> List[Path]:
    if args.destination and args.target_option in SUPPORTED_TARGETS:
        raise InstallerError(
            "Do not combine a positional destination with a legacy --target platform.",
            recovery="Use either --target claude/antigravity/codex/all or one explicit destination path.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )

    if args.target_option in SUPPORTED_TARGETS:
        project_root = Path(args.project_root).expanduser().resolve()
        if args.scope == "project" and not project_root.is_dir():
            raise InstallerError(
                f"Project root is not a directory: '{project_root}'.",
                recovery="Create the project root or pass an existing directory via --project-root.",
                exit_code=EXIT_USAGE_OR_CONFIRMATION,
            )
        return destinations(args.target_option, args.scope, project_root, environ=environ)

    raw_path = args.destination or args.target_option
    if not raw_path:
        raise InstallerError(
            "Missing installation destination.",
            recovery="Use --target all --scope user or pass an explicit path such as ~/.agents/skills/ses.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    if args.scope != "user" or args.project_root != ".":
        raise InstallerError(
            "--scope and --project-root are only valid with legacy platform targets.",
            recovery="For an explicit path, omit --scope and --project-root.",
            exit_code=EXIT_USAGE_OR_CONFIRMATION,
        )
    return [Path(os.path.expandvars(os.path.expanduser(raw_path)))]


def run_installer(
    argv: Optional[Sequence[str]] = None,
    *,
    stdout: object = None,
    stderr: object = None,
    stdin: object = None,
    environ: Optional[Dict[str, str]] = None,
) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    env = dict(os.environ) if environ is None else environ
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    inp = stdin if stdin is not None else sys.stdin
    reporter = ConsoleReporter(args.color, out, err, env)

    try:
        source_candidate = Path(args.source).expanduser() if args.source else Path(__file__).resolve().parent.parent
        source_root = validate_source_root(source_candidate)
        target_paths = _resolve_destinations(args, env)
        project_allowed_root: Optional[Path] = None
        if args.target_option in SUPPORTED_TARGETS and args.scope == "project":
            project_allowed_root = Path(args.project_root).expanduser().resolve(strict=True)
            if args.mode == "symlink":
                raise InstallerError(
                    "Symlink installation is disabled for project scope.",
                    reason="A project-level symlink can be committed and silently track mutable source instructions on other machines.",
                    recovery="Use --mode copy for project scope. Symlink mode remains available for user-level development installs.",
                    exit_code=EXIT_USAGE_OR_CONFIRMATION,
                )
        if args.target_option in {"windsurf", "all"}:
            reporter.warn("Windsurf/Cascade uses a documented cross-agent .agents/skills path; SES-specific discovery/invocation has not been smoke-tested. Do not assume a /ses slash alias.")
        if args.target_option in {"deepseek", "all"}:
            reporter.warn("DeepSeek target uses Codex Skill directories and requires DeepSeek to be configured as the model provider in Codex; standalone DeepSeek Chat Skill loading is not included.")
        failures = 0
        for raw_target in target_paths:
            try:
                target_path = validate_target_path(str(raw_target), source_root, allowed_root=project_allowed_root)
                if args.mode == "symlink" and project_allowed_root is None:
                    reporter.warn(
                        "User-scope symlink installation tracks a mutable source tree; source changes immediately alter installed instructions."
                    )
                result = _install_one(
                    target_path,
                    source_root=source_root,
                    args=args,
                    reporter=reporter,
                    stdin=inp,
                    stdout=out,
                )
                failures += int(result != EXIT_SUCCESS)
                if result == EXIT_SUCCESS and not args.no_help:
                    help_source_candidate = source_root / "bundles" / "ses-help"
                    if not help_source_candidate.is_dir():
                        reporter.error("The ses-help companion package is missing.", recovery="Restore bundles/ses-help from the verified release package or use --no-help.")
                        failures += 1
                    else:
                        try:
                            help_source = validate_source_root(help_source_candidate)
                            help_target = target_path.parent / "ses-help"
                            if project_allowed_root is not None:
                                help_target = validate_target_path(str(help_target), help_source, allowed_root=project_allowed_root)
                            helper_args = copy.copy(args)
                            helper_args.update = _lexists(help_target) and not args.force
                            helper_result = _install_one(
                                help_target, source_root=help_source, args=helper_args,
                                reporter=reporter, stdin=inp, stdout=out,
                            )
                            failures += int(helper_result != EXIT_SUCCESS)
                        except InstallerError as exc:
                            reporter.error(exc.message, reason=exc.reason, recovery=exc.recovery)
                            failures += 1
            except InstallerError as exc:
                reporter.error(exc.message, reason=exc.reason, recovery=exc.recovery)
                failures += 1
            except OSError as exc:
                reporter.error(
                    f"Filesystem operation failed for '{raw_target}'.",
                    reason=str(exc),
                    recovery="Check permissions, available disk space, and the selected destination/backup filesystem.",
                )
                failures += 1
        if failures:
            reporter.error(f"Completed with {failures} failed or skipped destination(s).")
            return EXIT_ERROR
        return EXIT_SUCCESS
    except InstallerError as exc:
        reporter.error(exc.message, reason=exc.reason, recovery=exc.recovery)
        return exc.exit_code
    except KeyboardInterrupt:
        reporter.error(
            "Installation interrupted by the operator.",
            recovery="The active transaction attempted rollback. Inspect the destination and any printed backup path before retrying.",
        )
        return EXIT_USAGE_OR_CONFIRMATION


def main() -> int:
    return run_installer()


if __name__ == "__main__":
    raise SystemExit(main())
