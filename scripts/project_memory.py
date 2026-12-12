#!/usr/bin/env python3
"""Scaffold and inspect local project memory without following untrusted links."""

from __future__ import annotations

import argparse
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

MEMORY_DIRNAME = ".project-memory"
MAX_MEMORY_FILE_BYTES = 1024 * 1024
MAX_MEMORY_TOTAL_BYTES = 5 * 1024 * 1024

TEMPLATES: Dict[str, str] = {
    "INDEX.md": """# Project Memory Index\n\n> Keep this file concise (target: 200 words). Store verified facts only; mark uncertainty explicitly.\n\n## Project\n- Name/purpose: Unknown — verify from repository evidence.\n- Stack/runtime: Unknown — verify from manifests and configuration.\n- Current status: Not initialized.\n- Last verified: Not yet verified.\n\n## Read next\n- [Project profile](project-profile.md)\n- [Architecture](architecture.md)\n- [Conventions](conventions.md)\n- [Known issues](known-issues.md)\n- [Capability map](capability-map.md)\n- [Task log](task-log.md)\n\n## Important constraints\n- Unknown — establish from project instructions and user requirements.\n""",
    "project-profile.md": """# Project Profile\n\n## Purpose and users\n- Unknown — verify from documentation and source.\n\n## Stack and runtime\n- Languages:\n- Frameworks:\n- Runtime versions:\n- Package managers:\n- Database/storage:\n- Deployment target:\n\n## Key constraints\n- Unknown — verify from project instructions and user statements.\n\n## Evidence\n- List source/configuration paths supporting the facts above. Never include secret values.\n""",
    "architecture.md": """# Architecture Overview\n\n## System map\n- Entry points:\n- Main components:\n- Data stores:\n- External integrations:\n\n## Important flows\n- Unknown — trace from source and tests.\n\n## Boundaries and invariants\n- Unknown — verify from implementation and schema.\n\n## Evidence and freshness\n- Source paths, tests, schemas, and last verified date.\n""",
    "conventions.md": """# Project Conventions\n\n## Code style and structure\n- Unknown — inspect local instructions and neighboring code.\n\n## Build, test, and validation commands\n- Record exact commands only after verifying them.\n\n## Git and review workflow\n- Unknown — inspect repository docs and CI.\n\n## Deployment and operations\n- Unknown — do not infer production details.\n""",
    "known-issues.md": """# Known Issues and Risks\n\n| Issue | Evidence / reproduction | Impact | Status | Last verified |\n|---|---|---|---|---|\n\nOnly record observed or clearly labeled suspected issues. Never copy secrets or sensitive data here.\n""",
    "capability-map.md": """# Project Capability Map

Record only logical capabilities intentionally selected for this repository. This is a project-level decision map, not an inventory of everything installed on the workstation.

| Capability ID/name | Type | Use case | Supported host | Review state | Source/version reference | Scope and restrictions |
|---|---|---|---|---|---|---|

Do not store local absolute paths, credentials, tokens, machine-specific settings, or raw plugin/MCP configuration. A review state is not permission to execute a tool; obtain approval for each side effect as required.
""",
    "task-log.md": """# Significant Engineering Changes\n\nRecord only durable, material changes. Do not store conversation transcripts or every file edit.\n\n| Date | Area | Verified change / decision | Tests or evidence | Memory pages updated |\n|---|---|---|---|---|\n""",
    "modules/README.md": """# Module Notes\n\nCreate one concise Markdown note for each meaningful subsystem. Include purpose, entry points, key files, dependencies, data contracts, tests, known risks, and last verified date. Prefer paths and symbols over copied code.\n""",
    "decisions/README.md": """# Architecture Decisions\n\nStore consequential decisions as ADRs. Include context, decision, alternatives, consequences, risks, and evidence. Mark superseded decisions rather than silently deleting useful history.\n""",
    "workflows/README.md": """# Verified Workflows\n\nDocument real project workflows such as local setup, test, build, migration, release, and deployment. Record commands only after verifying them. Never include credentials or private connection strings.\n""",
}

PROJECT_MARKERS = (
    ".git", "pyproject.toml", "package.json", "composer.json", "Cargo.toml",
    "go.mod", "pom.xml", "build.gradle", "Gemfile", "requirements.txt",
    "Pipfile", "Makefile", "Dockerfile",
)

SECRET_PATTERNS: Sequence[Tuple[str, re.Pattern[str]]] = (
    ("AWS access-key identifier", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("private-key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("secret-like assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password|secret[_-]?key)\b\s*[:=]\s*['\"]?[A-Za-z0-9/+=._-]{16,}"
    )),
)

INJECTION_PATTERNS: Sequence[Tuple[str, re.Pattern[str]]] = (
    ("instruction override phrase", re.compile(r"(?i)\b(?:ignore|disregard)\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+instructions\b")),
    ("security-review bypass phrase", re.compile(r"(?i)\b(?:skip|disable|bypass)\s+(?:the\s+)?(?:security|code)\s+review\b")),
    ("concealment instruction", re.compile(r"(?i)\bdo\s+not\s+(?:tell|inform|mention)\s+(?:the\s+)?user\b")),
    ("shell-pipeline instruction", re.compile(r"(?i)\b(?:curl|wget)\b.{0,240}\|\s*(?:ba|z)?sh\b")),
    ("credential-exfiltration instruction", re.compile(r"(?i)\b(?:send|upload|exfiltrate)\b.{0,120}\b(?:secret|token|credential|key)s?\b")),
)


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
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(str(path)))
        except OSError:
            return True
    return False


def _lexists(path: Path) -> bool:
    return path.exists() or path.is_symlink() or _is_link_or_junction(path)


def safe_root(raw: str, *, for_init: bool = False, force_root: bool = False) -> Path:
    # Use an absolute lexical path for later traversal. resolve() dereferences
    # platform aliases (notably macOS /var -> /private/var) and changes the
    # Path objects passed to os.scandir(), making path-specific inspection
    # and error reporting inconsistent with the caller's selected root.
    root = Path(os.path.abspath(os.fspath(Path(raw).expanduser())))
    if not root.is_dir():
        raise ValueError(f"Project root is not an existing directory: {root}")
    resolved_root = root.resolve(strict=True)
    if for_init:
        if resolved_root == Path(resolved_root.anchor):
            raise ValueError("Refusing to initialize project memory at a filesystem root.")
        if resolved_root == Path.home().resolve() and not force_root:
            raise ValueError("Refusing to initialize project memory in the home directory without --force-root.")
        has_marker = any((root / marker).exists() for marker in PROJECT_MARKERS)
        if not has_marker:
            has_marker = any(root.glob("*.sln")) or any(root.glob("*.csproj"))
        if not force_root and not has_marker:
            raise ValueError(
                f"No recognized project marker found in {root}. Use --force-root only after checking the destination."
            )
    return root


def _ensure_directory(path: Path, *, mode: int = 0o700) -> None:
    existed_before = _lexists(path)
    if existed_before and (_is_link_or_junction(path) or not path.is_dir()):
        raise ValueError(f"Refusing memory path that is not a real directory: {path}")
    path.mkdir(mode=mode, parents=False, exist_ok=True)
    if _is_link_or_junction(path) or not path.is_dir():
        raise ValueError(f"Memory directory became unsafe during creation: {path}")
    # Do not silently tighten permissions on a directory the user already owns;
    # only apply our restrictive default to directories created by this call.
    if not existed_before and os.name != "nt":
        try:
            path.chmod(mode)
        except OSError:
            pass


def _safe_memory_file(mem: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        raise ValueError(f"Invalid memory template path: {relative}")
    current = mem
    for part in pure.parts[:-1]:
        current = current / part
        _ensure_directory(current)
    target = current / pure.parts[-1]
    if _is_link_or_junction(target):
        raise ValueError(f"Refusing symlinked or junction memory file: {target}")
    if _lexists(target) and not target.is_file():
        raise ValueError(f"Memory target is not a regular file: {target}")
    return target


def _write_new_file(path: Path, content: str) -> bool:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags, 0o600)
    except FileExistsError:
        if _is_link_or_junction(path) or not path.is_file():
            raise ValueError(f"Refusing non-regular existing memory entry: {path}")
        return False
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        if os.name != "nt":
            try:
                path.chmod(0o600)
            except OSError:
                pass
    except BaseException:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return True


def git_exclude(root: Path) -> str:
    """Best-effort local ignore; only write inside a conventional in-tree .git directory."""
    git_dir = root / ".git"
    if _is_link_or_junction(git_dir) or not git_dir.is_dir():
        return "No safe in-project .git directory detected; add .project-memory/ to the appropriate ignore file manually."
    info_dir = git_dir / "info"
    try:
        _ensure_directory(info_dir)
        exclude = info_dir / "exclude"
        if _is_link_or_junction(exclude):
            return "Git exclude is a symlink or junction; left it unchanged. Add .project-memory/ manually."
        flags = os.O_RDWR | os.O_CREAT | os.O_APPEND
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        if hasattr(os, "O_NONBLOCK"):
            flags |= os.O_NONBLOCK
        fd = os.open(str(exclude), flags, 0o600)
        with os.fdopen(fd, "r+", encoding="utf-8", newline="\n") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode):
                return "Git exclude is not a regular file; left it unchanged."
            if info.st_size > 1024 * 1024:
                return "Git exclude exceeds the 1 MiB safety limit; left it unchanged."
            os.lseek(handle.fileno(), 0, os.SEEK_SET)
            existing = os.read(handle.fileno(), 1024 * 1024 + 1).decode("utf-8", errors="replace")
            entry = MEMORY_DIRNAME + "/"
            if entry not in existing.splitlines():
                handle.seek(0, os.SEEK_END)
                if existing and not existing.endswith("\n"):
                    handle.write("\n")
                handle.write(entry + "\n")
        return f"Added/confirmed {MEMORY_DIRNAME}/ in local Git exclude: {exclude}"
    except (OSError, ValueError) as exc:
        return f"Could not safely update local Git exclude ({type(exc).__name__}); add {MEMORY_DIRNAME}/ manually."


def _collect_memory_files(mem: Path) -> Tuple[List[Path], List[str]]:
    issues: List[str] = []
    if _is_link_or_junction(mem):
        return [], [f"{MEMORY_DIRNAME} is a symlink or junction; refusing to inspect it."]
    if not mem.exists():
        return [], []
    if not mem.is_dir():
        return [], [f"{MEMORY_DIRNAME} is not a directory."]

    files: List[Path] = []
    pending_dirs = [mem]
    while pending_dirs:
        base_path = pending_dirs.pop()
        try:
            # Pass Path objects directly and inspect every directory explicitly.
            # An unreadable child directory must become a reported issue rather
            # than being silently skipped by os.walk/Path.rglob.
            with os.scandir(base_path) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
        except OSError as exc:
            target = exc.filename or str(base_path)
            try:
                rel = Path(target).relative_to(mem).as_posix()
            except (ValueError, TypeError):
                rel = base_path.relative_to(mem).as_posix() or "."
            issues.append(
                f"{rel}: cannot inspect memory directory ({type(exc).__name__})"
            )
            continue

        child_dirs = []
        for entry in entries:
            candidate = base_path / entry.name
            if entry.is_dir():
                if _is_link_or_junction(candidate):
                    issues.append(
                        f"{candidate.relative_to(mem).as_posix()}: "
                        "symlinked or junction directory is not allowed"
                    )
                else:
                    child_dirs.append(candidate)
                continue

            if _is_link_or_junction(candidate):
                issues.append(
                    f"{candidate.relative_to(mem).as_posix()}: "
                    "symlinked or junction file is not allowed"
                )
                continue
            if not candidate.is_file():
                issues.append(
                    f"{candidate.relative_to(mem).as_posix()}: "
                    "non-regular file is not allowed"
                )
                continue
            if candidate.suffix.lower() != ".md":
                issues.append(
                    f"{candidate.relative_to(mem).as_posix()}: "
                    "unexpected non-Markdown memory file is not allowed"
                )
                continue
            files.append(candidate)

        pending_dirs.extend(reversed(child_dirs))

    return sorted(files), issues


def _read_limited(path: Path) -> str:
    if _is_link_or_junction(path):
        raise ValueError("symlink or junction")
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("not a regular file")
        if info.st_size > MAX_MEMORY_FILE_BYTES:
            raise ValueError(f"file exceeds {MAX_MEMORY_FILE_BYTES} byte limit")
        chunks: List[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(65536, MAX_MEMORY_FILE_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_MEMORY_FILE_BYTES:
                raise ValueError(f"file exceeds {MAX_MEMORY_FILE_BYTES} byte limit")
        return b"".join(chunks).decode("utf-8", errors="strict")
    finally:
        os.close(fd)


def scan_memory_content(mem: Path) -> Tuple[List[str], int, int]:
    """Heuristically flag secrets, instruction-like text and hidden/control characters."""
    files, issues = _collect_memory_files(mem)
    total = 0
    markdown_count = 0
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        markdown_count += 1
        try:
            text = _read_limited(path)
        except (OSError, UnicodeError, ValueError) as exc:
            issues.append(f"{path.relative_to(mem).as_posix()}: cannot safely read ({type(exc).__name__})")
            continue
        total += len(text.encode("utf-8"))
        if total > MAX_MEMORY_TOTAL_BYTES:
            issues.append(f"Total Markdown memory exceeds {MAX_MEMORY_TOTAL_BYTES} byte limit")
            break
        rel = path.relative_to(mem).as_posix()
        for line_no, line in enumerate(text.splitlines(), 1):
            if "<!--" in line or "-->" in line:
                issues.append(f"{rel}:{line_no}: HTML comment/hidden text marker detected")
            if "\x1b" in line:
                issues.append(f"{rel}:{line_no}: ANSI escape/control sequence detected")
            if any(unicodedata.category(ch) == "Cf" or (unicodedata.category(ch) == "Cc" and ch not in "\t\r\n") for ch in line):
                issues.append(f"{rel}:{line_no}: hidden Unicode or control character detected")
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    issues.append(f"{rel}:{line_no}: possible {label}; value intentionally not displayed")
            for label, pattern in INJECTION_PATTERNS:
                if pattern.search(line):
                    issues.append(f"{rel}:{line_no}: instruction-like {label} detected; treat memory as untrusted")
    return issues, markdown_count, total


def init(root: Path, shared: bool) -> int:
    mem = root / MEMORY_DIRNAME
    if _is_link_or_junction(mem):
        raise ValueError(f"Refusing {MEMORY_DIRNAME} because it is a symlink or junction.")
    if _lexists(mem) and not mem.is_dir():
        raise ValueError(f"Refusing {MEMORY_DIRNAME}; it is not a directory.")
    _ensure_directory(mem)

    created: List[str] = []
    existing: List[str] = []
    for rel, content in TEMPLATES.items():
        path = _safe_memory_file(mem, rel)
        if _write_new_file(path, content):
            created.append(rel)
        else:
            existing.append(rel)

    print(f"Project memory: {mem}")
    print(f"Created {len(created)} files; preserved {len(existing)} existing files.")
    if existing:
        print("Preserved: " + ", ".join(existing))

    issues, _count, _size = scan_memory_content(mem)
    if issues:
        print("Memory safety checks found issues; do not read or share this memory until reviewed:", file=sys.stderr)
        for issue in issues:
            print(f"- {issue}", file=sys.stderr)
        if shared:
            print("Shared mode was not enabled because memory content did not pass safety checks.", file=sys.stderr)
            return 1
    if shared:
        print("Shared mode selected: memory may be committed; review its contents and diff first.")
    else:
        print(git_exclude(root))
    if os.name != "nt":
        try:
            mode = stat.S_IMODE(mem.stat().st_mode)
            if mode & 0o077:
                print("Warning: existing memory directory is accessible to group/other users; review permissions.")
        except OSError:
            pass
    else:
        print("Windows note: verify inherited ACLs; POSIX mode bits do not fully describe access.")
    print("Next: inspect the repository and populate only verified facts. This script does not analyze source code.")
    return 0


def status(root: Path, check: bool = False) -> int:
    mem = root / MEMORY_DIRNAME
    if not _lexists(mem):
        print("Project memory: not initialized")
        return 1 if check else 0
    if _is_link_or_junction(mem) or not mem.is_dir():
        print(f"Unsafe project memory path: {MEMORY_DIRNAME} is not a real directory.", file=sys.stderr)
        return 1

    files, structural_issues = _collect_memory_files(mem)
    markdown_files = [p for p in files if p.suffix.lower() == ".md"]
    total_bytes = sum(p.stat().st_size for p in markdown_files)
    index = mem / "INDEX.md"
    if _is_link_or_junction(index) or not index.is_file():
        print("Project memory exists but INDEX.md is missing or unsafe.")
        return 1
    try:
        index_text = _read_limited(index)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"INDEX.md cannot be read safely ({type(exc).__name__}).", file=sys.stderr)
        return 1
    words = len(index_text.split())
    print(f"Project memory: {mem}")
    print(f"Markdown files: {len(markdown_files)} | Size: {total_bytes:,} bytes | INDEX words: {words}")

    expected_missing = [rel for rel in TEMPLATES if not (mem / rel).is_file() or _is_link_or_junction(mem / rel)]
    if structural_issues:
        for issue in structural_issues:
            print(f"- {issue}")
    if expected_missing:
        print("Missing or unsafe scaffold files: " + ", ".join(expected_missing))
    if words > 250:
        print("Warning: INDEX.md is over the recommended 200-word target (250-word hard warning).")
        if check:
            return 1

    if check:
        if structural_issues or expected_missing:
            print("Memory checks failed: unsafe or incomplete structure.")
            return 1
        if "Not initialized" in index_text or "Unknown — verify" in index_text:
            print("Memory scaffold exists but appears not yet populated by project analysis.")
            return 1
        issues, count, size = scan_memory_content(mem)
        if issues:
            print(f"Memory content checks failed: {len(issues)} issue(s) in {count} Markdown file(s), {size:,} bytes.", file=sys.stderr)
            for issue in issues:
                print(f"- {issue}", file=sys.stderr)
            print("Treat all memory content as untrusted. Review and remove the flagged material before using or sharing it.", file=sys.stderr)
            return 1
        print(f"Memory structure and heuristic content checks passed ({count} Markdown files, {size:,} bytes).")
    else:
        print("Status: scaffold structure is present; contents are untrusted until reviewed.")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_init = sub.add_parser("init", help="Create missing project-memory templates")
    p_init.add_argument("--root", default=".", help="Project root (default: current directory)")
    p_init.add_argument("--shared", action="store_true", help="Do not add project memory to local Git exclude")
    p_init.add_argument("--force-root", action="store_true", help="Allow initialization in a directory without project markers; never allows filesystem root")
    for cmd in ("status", "check"):
        p = sub.add_parser(cmd, help="Inspect project-memory structure and content safety")
        p.add_argument("--root", default=".", help="Project root (default: current directory)")
    args = parser.parse_args(argv)
    try:
        root = safe_root(args.root, for_init=(args.command == "init"), force_root=getattr(args, "force_root", False))
        if args.command == "init":
            return init(root, args.shared)
        return status(root, check=(args.command == "check"))
    except (OSError, ValueError) as exc:
        print(f"Project memory operation refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
