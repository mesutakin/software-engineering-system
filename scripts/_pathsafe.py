#!/usr/bin/env python3
"""Bounded, read-only POSIX-relative path handling for untrusted report metadata."""
from __future__ import annotations

import errno
import os
from pathlib import Path, PurePosixPath
import re
import stat
from typing import BinaryIO, Optional


class UnsafePathError(ValueError):
    """Raised when a report path is not safe to inspect."""


_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"COM{sup}" for sup in ("\u00b9", "\u00b2", "\u00b3")),
    *(f"LPT{i}" for i in range(1, 10)),
    *(f"LPT{sup}" for sup in ("\u00b9", "\u00b2", "\u00b3")),
}
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def validate_relative_posix_path(value: object, *, max_length: int = 4096) -> PurePosixPath:
    """Validate an untrusted package/report path without touching the filesystem."""
    if not isinstance(value, str) or not value or not value.strip():
        raise UnsafePathError("path must be a non-empty string")
    if len(value) > max_length:
        raise UnsafePathError("path exceeds the configured length limit")
    if _CONTROL_RE.search(value):
        raise UnsafePathError("path contains a control character")
    if "\\" in value:
        raise UnsafePathError("path must use POSIX '/' separators")
    if value.startswith("/") or value.startswith("//") or re.match(r"^[A-Za-z]:", value):
        raise UnsafePathError("absolute, drive-qualified, and UNC paths are not allowed")
    if ":" in value:
        raise UnsafePathError("colon is not allowed in path components")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise UnsafePathError("empty, dot, and parent path components are not allowed")
    for part in parts:
        if part.endswith((".", " ")):
            raise UnsafePathError("Windows path components may not end in a dot or space")
        stem = part.split(".", 1)[0].rstrip(" ").upper()
        if stem in _WINDOWS_RESERVED:
            raise UnsafePathError("Windows reserved device names are not allowed")
    pure = PurePosixPath(value)
    if pure.is_absolute() or not pure.parts:
        raise UnsafePathError("path is not a relative file path")
    return pure


def _is_link_or_reparse(path: Path, info: Optional[os.stat_result] = None) -> bool:
    try:
        info = info or os.lstat(path)
        if stat.S_ISLNK(info.st_mode):
            return True
        isjunction = getattr(os.path, "isjunction", None)
        if callable(isjunction) and isjunction(str(path)):
            return True
        if os.name == "nt":
            reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
            return bool((getattr(info, "st_file_attributes", 0) or 0) & reparse_flag)
    except OSError:
        return True
    return False


def _supports_dir_fd() -> bool:
    return os.name != "nt" and os.open in getattr(os, "supports_dir_fd", set())


def open_safe_regular_file(root: Path, relative: object) -> BinaryIO:
    """Open a regular file below root without following symlink/junction components.

    POSIX uses directory file descriptors and O_NOFOLLOW where supported. Windows
    performs lstat/reparse-point checks plus a final resolved-containment check.
    This narrows but cannot completely eliminate every platform's TOCTOU window.
    """
    pure = validate_relative_posix_path(relative)
    root_path = Path(root).expanduser().resolve(strict=True)
    if not root_path.is_dir():
        raise UnsafePathError("trusted root must be an existing directory")

    if _supports_dir_fd():
        dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        current_fd: Optional[int] = os.open(str(root_path), dir_flags)
        final_fd: Optional[int] = None
        try:
            for part in pure.parts[:-1]:
                try:
                    next_fd = os.open(part, dir_flags | nofollow, dir_fd=current_fd)
                except OSError as exc:
                    if exc.errno == errno.ELOOP:
                        raise UnsafePathError("symlink or junction path component is not allowed") from exc
                    if exc.errno == errno.ENOTDIR:
                        raise UnsafePathError("intermediate path component is not a directory") from exc
                    raise
                try:
                    info = os.fstat(next_fd)
                    if not stat.S_ISDIR(info.st_mode):
                        raise UnsafePathError("intermediate path component is not a directory")
                except BaseException:
                    os.close(next_fd)
                    raise
                old_fd = current_fd
                current_fd = next_fd
                os.close(old_fd)
            try:
                # O_NONBLOCK prevents a malicious or accidental FIFO from hanging the verifier
                # before fstat can reject it; O_NOCTTY prevents a device from becoming a controlling TTY.
                nonblock = getattr(os, "O_NONBLOCK", 0)
                noctty = getattr(os, "O_NOCTTY", 0)
                final_fd = os.open(pure.parts[-1], os.O_RDONLY | nofollow | nonblock | noctty, dir_fd=current_fd)
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    raise UnsafePathError("symlink or junction path component is not allowed") from exc
                if exc.errno == errno.ENOTDIR:
                    raise UnsafePathError("intermediate path component is not a directory") from exc
                raise
        finally:
            if current_fd is not None:
                os.close(current_fd)
        try:
            info = os.fstat(final_fd)
            if not stat.S_ISREG(info.st_mode):
                raise UnsafePathError("target is not a regular file")
            handle = os.fdopen(final_fd, "rb")
        except BaseException:
            os.close(final_fd)
            raise
        return handle

    current = root_path
    for index, part in enumerate(pure.parts):
        current = current / part
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            raise
        except NotADirectoryError as exc:
            raise UnsafePathError("intermediate path component is not a directory") from exc
        if _is_link_or_reparse(current, info):
            raise UnsafePathError("symlink or junction path component is not allowed")
        if index < len(pure.parts) - 1 and not stat.S_ISDIR(info.st_mode):
            raise UnsafePathError("intermediate path component is not a directory")
    resolved = current.resolve(strict=True)
    try:
        resolved.relative_to(root_path)
    except ValueError as exc:
        raise UnsafePathError("resolved path escapes the trusted root") from exc
    info = os.lstat(current)
    if not stat.S_ISREG(info.st_mode):
        raise UnsafePathError("target is not a regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NOCTTY", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(str(current), flags)
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or (info.st_ino and opened.st_ino and (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino)):
            raise UnsafePathError("target changed during safe-open validation")
        handle = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    return handle


def read_safe_file(root: Path, relative: object, *, max_bytes: int = 5 * 1024 * 1024) -> bytes:
    """Read a bounded regular file under root."""
    with open_safe_regular_file(root, relative) as handle:
        chunks = []
        total = 0
        while True:
            chunk = handle.read(min(64 * 1024, max_bytes + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise OverflowError("file exceeds the configured read limit")
            chunks.append(chunk)
        return b"".join(chunks)


def safe_file_exists(root: Path, relative: object) -> bool:
    """Return true only when a safely opened regular file exists below root."""
    try:
        with open_safe_regular_file(root, relative):
            return True
    except (OSError, UnsafePathError):
        return False
