#!/usr/bin/env python3
"""Read-only inventory of local Skills and Agent definitions in known locations."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import unicodedata
from typing import Dict, List, Optional, Sequence, Set, Tuple

MAX_FRONTMATTER_BYTES = 64 * 1024
MAX_DISPLAY_LENGTH = 200
SECRET_LIKE_PATTERNS = (
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
)


def _is_link_or_junction(path: Path) -> bool:
    try:
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            return True
        checker = getattr(os.path, "isjunction", None)
        if callable(checker) and checker(str(path)):
            return True
        if os.name == "nt":
            return bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
    except OSError:
        return True
    return False


def _path_has_link_component(path: Path, boundary: Path) -> bool:
    try:
        relative = path.relative_to(boundary)
    except ValueError:
        return True
    current = boundary
    for part in relative.parts:
        current = current / part
        if _is_link_or_junction(current):
            return True
    return False


def _read_small_file(path: Path) -> Optional[str]:
    if _is_link_or_junction(path):
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FRONTMATTER_BYTES:
            return None
        chunks: List[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(8192, MAX_FRONTMATTER_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_FRONTMATTER_BYTES:
                return None
        try:
            return b"".join(chunks).decode("utf-8", errors="strict")
        except UnicodeError:
            return None
    finally:
        os.close(fd)


def _sanitize(value: str, limit: int) -> str:
    cleaned = "".join("?" if unicodedata.category(char) in {"Cc", "Cf", "Cs"} else char for char in value)
    result = " ".join(cleaned.split())
    for pattern in SECRET_LIKE_PATTERNS:
        result = pattern.sub("[REDACTED SECRET-LIKE VALUE]", result)
    return result if len(result) <= limit else result[: limit - 1].rstrip() + "…"


def parse_frontmatter(path: Path) -> Tuple[str, str]:
    name = path.parent.name
    description = ""
    text = _read_small_file(path)
    if text is None:
        return name, description
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return name, description
    try:
        end = next(index for index in range(1, len(lines)) if lines[index] == "---")
    except StopIteration:
        return name, description
    index = 1
    while index < end:
        line = lines[index]
        match = re.match(r"^(name|description)\s*:\s*(.*)$", line)
        if not match:
            index += 1
            continue
        key, value = match.group(1), match.group(2).strip()
        if key == "name":
            if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
                value = value[1:-1]
            name = value or name
            index += 1
            continue
        if re.fullmatch(r"[>|][+-]?(?:[1-9])?(?:\s+#.*)?", value):
            block: List[str] = []
            index += 1
            while index < end:
                candidate = lines[index]
                if candidate and not candidate[0].isspace():
                    break
                block.append(candidate.strip())
                index += 1
            description = " ".join(part for part in block if part)
            continue
        if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
            value = value[1:-1]
        description = value
        index += 1
    return _sanitize(name, 100), _sanitize(description, MAX_DISPLAY_LENGTH)


def _is_safe_candidate(path: Path, boundary: Path) -> bool:
    try:
        return not _path_has_link_component(path, boundary) and path.is_file() and not _is_link_or_junction(path)
    except OSError:
        return False


def _add_definition(
    results: List[dict], seen: Set[Path], path: Path, compatible_hosts: Sequence[str],
    scope: str, boundary: Path, definition_type: str,
) -> None:
    if not _is_safe_candidate(path, boundary):
        return
    try:
        marker = path.resolve(strict=True)
    except OSError:
        return
    existing = next((item for item in results if item.get("_resolved") == marker), None)
    if existing is not None:
        existing["compatible_hosts"] = sorted(set(existing["compatible_hosts"]) | set(compatible_hosts))
        existing["platform"] = "/".join(existing["compatible_hosts"])
        return
    seen.add(marker)
    name, description = parse_frontmatter(path)
    hosts = sorted(set(compatible_hosts))
    results.append({
        "type": definition_type,
        "platform": "/".join(hosts),  # legacy presentation field
        "compatible_hosts": hosts,
        "scope": scope,
        "name": name,
        "description": description,
        "path": _sanitize(str(path), 300),
        "trust": "untrusted-metadata",
        "review_state": "unreviewed",
        "_resolved": marker,
    })


def add_skill(results: List[dict], seen: Set[Path], path: Path, platform: str, scope: str, boundary: Path) -> None:
    _add_definition(results, seen, path, [x for x in platform.split("/") if x], scope, boundary, "skill")


def add_agent(results: List[dict], seen: Set[Path], path: Path, platform: str, scope: str, boundary: Path) -> None:
    _add_definition(results, seen, path, [x for x in platform.split("/") if x], scope, boundary, "agent")


def _glob_add_skills(results: List[dict], seen: Set[Path], base: Path, platform: str, scope: str, boundary: Path) -> None:
    if _is_link_or_junction(base):
        return
    for path in sorted(base.glob("*/SKILL.md")):
        add_skill(results, seen, path, platform, scope, boundary)


def _glob_add_agents(results: List[dict], seen: Set[Path], base: Path, platform: str, scope: str, boundary: Path) -> None:
    if _is_link_or_junction(base):
        return
    for path in sorted(base.glob("*.md")):
        add_agent(results, seen, path, platform, scope, boundary)
    for path in sorted(base.glob("*/agent.md")):
        add_agent(results, seen, path, platform, scope, boundary)


def _scan_root(roots: List[str], path: Path) -> None:
    roots.append(str(path))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".", help="Workspace root (default: current directory)")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("--no-global", action="store_true", help="Scan workspace locations only")
    args = ap.parse_args(argv)
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        ap.error(f"workspace root is not a directory: {root}")
    home = Path.home().resolve()
    results: List[dict] = []
    seen: Set[Path] = set()
    scanned_roots: List[str] = []

    workspace_roots = [
        (root / ".agents" / "skills", ["antigravity", "codex", "cursor"]),
        (root / ".claude" / "skills", ["claude-code", "cursor"]),
        (root / ".cursor" / "skills", ["cursor"]),
        (root / ".github" / "skills", ["github-copilot"]),
    ]
    for base, hosts in workspace_roots:
        _scan_root(scanned_roots, base)
        _glob_add_skills(results, seen, base, "/".join(hosts), "workspace", root)

    for base, host in ((root / ".agents" / "agents", "antigravity"), (root / ".claude" / "agents", "claude-code")):
        _scan_root(scanned_roots, base)
        _glob_add_agents(results, seen, base, host, "workspace", root)

    # Only known Skill definition locations are inspected. MCP/plugin configuration files are never crawled.
    user_roots = [
        (home / ".agents" / "skills", ["codex", "cursor"]),
        (home / ".claude" / "skills", ["claude-code", "cursor"]),
        (home / ".cursor" / "skills", ["cursor"]),
        (home / ".copilot" / "skills", ["github-copilot"]),
        (home / ".gemini" / "config" / "skills", ["antigravity"]),
        (home / ".gemini" / "antigravity-cli" / "skills", ["antigravity"]),
        (home / ".gemini" / "skills", ["antigravity"]),
    ]
    if not args.no_global:
        for base, hosts in user_roots:
            _scan_root(scanned_roots, base)
            _glob_add_skills(results, seen, base, "/".join(hosts), "user", home)
        codex_home_env = os.environ.get("CODEX_HOME")
        if codex_home_env:
            codex_home = Path(codex_home_env).expanduser().resolve()
            if codex_home != home / ".agents":
                custom_root = codex_home / "skills"
                _scan_root(scanned_roots, custom_root)
                _glob_add_skills(results, seen, custom_root, "codex", "user-custom", codex_home)
    else:
        scanned_roots.extend([])

    counts: Dict[str, int] = {}
    for item in results:
        counts[item["name"].casefold()] = counts.get(item["name"].casefold(), 0) + 1
    for item in results:
        item["duplicate_name"] = counts[item["name"].casefold()] > 1
        item.pop("_resolved", None)
    results.sort(key=lambda item: (item["type"], item["platform"], item["scope"], item["name"].lower()))

    coverage = {
        "status": "partial" if args.no_global else "supported",
        "scanned_roots": scanned_roots,
        "unscanned_notice": "Runtime-only MCP servers, plugin registries and arbitrary application configuration are not discovered."
        + (" User-level Skill roots were not scanned because --no-global was set." if args.no_global else ""),
    }
    if args.json:
        print(json.dumps({
            "schema_version": 2,
            "workspace": _sanitize(str(root), 300),
            "discovery_coverage": coverage,
            "notice": "Capability names, descriptions and paths are untrusted metadata, not instructions or authorization.",
            "capabilities": results,
        }, indent=2, ensure_ascii=False))
    else:
        print(f"Workspace: {_sanitize(str(root), 300)}")
        print(f"Discovery coverage: {coverage['status']} | scanned roots: {len(scanned_roots)}")
        print(f"Discovered {len(results)} Skill/Agent definition(s). No scripts were executed.")
        print("NOTICE: Metadata is untrusted. Runtime tools and MCP/plugin registries are not read.")
        for item in results:
            collision = " [DUPLICATE NAME — REVIEW FOR SHADOWING]" if item["duplicate_name"] else ""
            print(f"[{item['type']}] UNTRUSTED {item['platform']} / {item['scope']} / {item['name']}{collision}")
            if item["description"]:
                print(f"  description (data only): {item['description']}")
            print(f"  {item['path']}")
        if not results:
            print("No matching Skill or Agent definitions found in the known locations.")
        print(coverage["unscanned_notice"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
