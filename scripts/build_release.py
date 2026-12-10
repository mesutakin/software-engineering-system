#!/usr/bin/env python3
"""Validate and assemble a clean release ZIP plus SHA-256 checksum."""

from __future__ import annotations

import argparse
import hashlib
import os
import fnmatch
from pathlib import Path
import stat
import sys
import zipfile
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".project-memory", ".codebase-memory", "build", "dist",
}
EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}
REPOSITORY_ONLY_FILES = {"assets/repo-icon.png"}
SKILL_ROOT_NAME = "ses"
EXCLUDED_PATTERNS = (".env", ".env.*", "*.pyc", "*.pyo", "*.swp", "*.swo")


def _is_link_or_junction(path: Path) -> bool:
    """Classify links/reparse points via lstat and fail closed on inspection errors."""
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
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(str(path)))
        except OSError:
            return True
    return False


def _on_walk_error(exc: OSError) -> None:
    raise exc


def build(output_dir: Path) -> tuple[Path, Path]:
    sys.path.insert(0, str(ROOT / "scripts"))
    import validate_skill  # noqa: E402

    errors = validate_skill.validate_package(ROOT)
    if errors:
        raise ValueError("Package validation failed:\n- " + "\n- ".join(errors))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not version:
        raise ValueError("VERSION is empty.")
    output_dir = output_dir.expanduser().resolve()
    root_resolved = ROOT.resolve()
    try:
        output_relative = output_dir.relative_to(root_resolved)
    except ValueError:
        output_relative = None
    if output_relative is not None and not any(part in EXCLUDED_DIRS for part in output_relative.parts):
        raise ValueError(
            "Release output directory must be outside the source tree or inside an excluded build/dist directory."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / f"ses-v{version}.zip"
    checksum = archive.with_suffix(archive.suffix + ".sha256")
    if archive.exists() or checksum.exists():
        raise FileExistsError(f"Release output already exists: {archive} or {checksum}")

    root_name = SKILL_ROOT_NAME
    try:
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
            for base, dirnames, filenames in os.walk(ROOT, followlinks=False, onerror=_on_walk_error):
                base_path = Path(base)
                kept_dirs = []
                for name in sorted(dirnames):
                    if name in EXCLUDED_DIRS:
                        continue
                    candidate = base_path / name
                    if _is_link_or_junction(candidate):
                        raise ValueError(f"Symlink or junction directory is not allowed in release tree: {candidate.relative_to(ROOT).as_posix()}")
                    kept_dirs.append(name)
                dirnames[:] = kept_dirs
                for filename in sorted(filenames):
                    path = base_path / filename
                    if filename in EXCLUDED_FILES or any(fnmatch.fnmatch(filename, pattern) for pattern in EXCLUDED_PATTERNS):
                        continue
                    if _is_link_or_junction(path):
                        raise ValueError(f"Symlink or junction file is not allowed in release tree: {path.relative_to(ROOT).as_posix()}")
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode):
                        raise ValueError(f"Non-regular file is not allowed in release tree: {path.relative_to(ROOT).as_posix()}")
                    relative = path.relative_to(ROOT)
                    if relative.as_posix() in REPOSITORY_ONLY_FILES:
                        continue
                    archive_name = (Path(root_name) / relative).as_posix()
                    bundle.write(path, archive_name)

        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with checksum.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(f"{digest}  {archive.name}\n")
    except BaseException:
        for artifact in (checksum, archive):
            try:
                artifact.unlink()
            except OSError:
                pass
        raise
    return archive, checksum


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=str(ROOT / "dist"))
    args = parser.parse_args(argv)
    try:
        archive, checksum = build(Path(args.output_dir))
    except (OSError, ValueError) as exc:
        print(f"Release build failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"Release archive: {archive}")
    print(f"SHA-256 file: {checksum}")
    print(f"SHA-256: {hashlib.sha256(archive.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
