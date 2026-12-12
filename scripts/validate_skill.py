#!/usr/bin/env python3
"""Validate package structure, metadata, links, text safety, and release manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SKILL_NAME = "ses"
REPOSITORY_ONLY_FILES = {"assets/repo-icon.png"}
MANIFEST_NAME = "PACKAGE_MANIFEST.json"
IGNORED_DIRS = {".git", ".hg", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".project-memory", ".codebase-memory", "build", "dist"}
IGNORED_FILE_PATTERNS = (".env", ".env.*", "*.pyc", "*.pyo", ".DS_Store", "*.swp", "*.swo")
REQUIRED_FILES = {
    "SKILL.md", "VERSION", "CHANGELOG.md", "README.md", "INSTALLATION.md", "PACKAGE_MANIFEST.json",
    "tests/test_install.py", "tests/test_security_hardening.py",
    "references/engineering-workflow.md", "references/architecture-and-design.md",
    "references/code-quality-and-review.md", "references/testing-and-verification.md",
    "references/maintainability-and-evolution.md", "references/security-and-threat-modeling.md",
    "references/project-memory-system.md", "references/cross-platform-capability-discovery.md",
    "references/cross-platform-compatibility.md", "references/github-research-and-adoption.md",
    "references/token-efficiency.md", "templates/engineering-report.md",
    "templates/architecture-decision-record.md", "templates/project-memory/INDEX.md",
    "templates/ui-qa-checklist.md", "examples/ui-review-sample.md",
    "examples/adr-sample.md", "examples/code-review-sample.md", "examples/clean-code-sample.md", "examples/engineering-report-sample.md",
    "scripts/project_memory.py", "scripts/project_bootstrap.py", "scripts/discover_capabilities.py",
    "scripts/capability_router.py", "scripts/update_manifest.py", "scripts/build_release.py",
    "scripts/install.py", "scripts/validate_skill.py", ".github/workflows/validate-skill.yml",
    "references/project-engine.md", "references/capability-routing-and-registry.md",
    "references/platform-adapters.md", "references/open-source-synthesis.md",
    "references/optional-capability-safety.md", "references/task-modes-and-proportionality.md",
    "references/frontend-ui-ux-and-mobile-standards.md", "references/design-quality-and-visual-qa.md",
    "references/security-audit-workflow.md", "profiles/README.md",
    "profiles/stacks/php-mysql.md", "profiles/stacks/react-typescript.md",
    "profiles/stacks/python-backend.md", "profiles/stacks/native-mobile.md",
    "evaluations/README.md", "evaluations/scenarios/scenarios.json", "evaluations/fixtures/README.md",
    "schemas/evaluation-result.schema.json", "schemas/evaluation-scenarios.schema.json", "schemas/security-findings.schema.json",
    "templates/evaluations/result-template.json", "templates/security-findings.example.json",
    "scripts/validate_evaluation.py", "scripts/validate_security_report.py",
    "scripts/compare_evaluations.py", "tests/test_evaluation.py",
    "tests/test_evaluation_comparison.py", "tests/test_security_report.py",
    "LICENSE", "CONTRIBUTING.md", "SECURITY.md",
    "SUPPORT.md", "CODE_OF_CONDUCT.md", "THIRD_PARTY_NOTICES.md",
    "schemas/capability-catalog.schema.json", "examples/capability-catalog.example.json", "tests/test_project_engine.py", "tests/test_release.py",
    "adapters/README.md", "adapters/antigravity.md", "adapters/claude-code.md", "adapters/codex.md",
    "adapters/cursor.md", "adapters/github-copilot.md", "adapters/windsurf.md", "adapters/deepseek-code.md",
    "commands/README.md", "commands/command-catalog.json", "scripts/ses_cli.py", "schemas/command-catalog.schema.json",
    "references/ai-platform-file-map.md", "templates/DESIGN.md",
    "scripts/_pathsafe.py", "scripts/_evidence.py", "scripts/verify_evidence.py",
    "scripts/migrate_evaluation.py", "scripts/migrate_security_report.py",
    "schemas/evidence.schema.json", "schemas/evaluation-result.v2.schema.json",
    "schemas/security-findings.v2.schema.json", "schemas/capability-router-output.schema.json",
    "examples/capability-catalog.v2.example.json",
    "templates/evaluations/result-template.v2.json", "templates/security-findings.v2.example.json",
    "evaluations/benchmark-methodology.md", "references/project-quality-gates-and-stack-profiles.md",
    "references/web-ui-visual-qa-automation.md", "references/native-mobile-verification.md", "references/evidence-provenance.md",
    "references/observability-performance-engineering.md",
    "plans/evaluation-result-integrity-v2-design.md", "plans/evidence-provenance-and-verifier-design.md",
    "plans/test-coverage-and-safe-script-modularization.md", "plans/architecture-fitness-and-evolution.md",
    "tests/test_paths_and_evidence.py", "tests/test_evaluation_v2_and_migration.py",
    "tests/test_security_v2_and_migration.py", "tests/test_capability_router_v2.py", "tests/test_schemas_and_templates.py",
    "bundles/ses-help/SKILL.md", "bundles/ses-help/VERSION", "bundles/ses-help/README.md",
    "bundles/ses-help/LICENSE", "bundles/ses-help/PACKAGE_MANIFEST.json", "bundles/ses-help/command-catalog.json",
    "bundles/ses-help/ai-platform-file-map.md", "tests/test_ses_cli.py", "tests/test_command_catalog.py", "CITATION.cff",
    ".github/workflows/release.yml", ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml", ".github/PULL_REQUEST_TEMPLATE.md",
}
LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")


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


def _ignored_file(name: str) -> bool:
    import fnmatch
    return any(fnmatch.fnmatch(name, pattern) for pattern in IGNORED_FILE_PATTERNS)


def _walk_files(root: Path) -> Tuple[Dict[str, Path], List[str]]:
    files: Dict[str, Path] = {}
    errors: List[str] = []

    def _on_walk_error(exc: OSError) -> None:
        target = exc.filename or str(root)
        try:
            rel = Path(target).relative_to(root).as_posix()
        except ValueError:
            rel = str(target)
        errors.append(f"Cannot inspect directory {rel}: {type(exc).__name__}")

    for base, dirnames, filenames in os.walk(root, followlinks=False, onerror=_on_walk_error):
        base_path = Path(base)
        kept_dirs = []
        for dirname in dirnames:
            candidate = base_path / dirname
            if _is_link_or_junction(candidate):
                errors.append(f"Symlink/junction directory is not allowed: {candidate.relative_to(root).as_posix()}")
            elif dirname not in IGNORED_DIRS and not _ignored_file(dirname):
                kept_dirs.append(dirname)
        dirnames[:] = kept_dirs
        for filename in filenames:
            candidate = base_path / filename
            rel = candidate.relative_to(root).as_posix()
            if _is_link_or_junction(candidate):
                errors.append(f"Symlink/junction file is not allowed: {rel}")
                continue
            if _ignored_file(filename):
                continue
            try:
                info = candidate.lstat()
            except OSError as exc:
                errors.append(f"Cannot stat {rel}: {type(exc).__name__}")
                continue
            if not stat.S_ISREG(info.st_mode):
                errors.append(f"Non-regular package entry is not allowed: {rel}")
                continue
            if info.st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH):
                if not (rel.startswith("scripts/") and rel.endswith(".py")):
                    errors.append(f"Unexpected executable bit: {rel}")
            files[rel] = candidate
    return files, errors


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(128 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _frontmatter(content: str) -> Optional[List[str]]:
    lines = content.splitlines()
    if not lines or lines[0] != "---":
        return None
    for end in range(1, len(lines)):
        if lines[end] == "---":
            return lines[1:end]
    return None


def _extract_scalar(lines: List[str], key: str) -> Optional[str]:
    index = 0
    while index < len(lines):
        match = re.match(r"^" + re.escape(key) + r"\s*:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        raw = match.group(1).strip()
        if re.fullmatch(r"[>|][+-]?(?:[1-9])?(?:\s+#.*)?", raw):
            block: List[str] = []
            index += 1
            while index < len(lines):
                line = lines[index]
                if line and not line[0].isspace():
                    break
                block.append(line.strip())
                index += 1
            return " ".join(part for part in block if part)
        if raw and raw[0:1] in {"'", '"'} and raw[-1:] == raw[0]:
            return raw[1:-1]
        return raw
    return None



def validate_command_catalog(root: Path, package_files: Dict[str, Path]) -> List[str]:
    """Validate the canonical SES task routes and all referenced package paths."""
    errors: List[str] = []
    catalog_path = root / "commands" / "command-catalog.json"
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return [f"Command catalogue cannot be read as UTF-8 JSON ({type(exc).__name__})"]
    if not isinstance(catalog, dict) or catalog.get("schema_version") != 1:
        return ["Command catalogue must be an object with schema_version=1."]
    main_skill = catalog.get("main_skill")
    help_skill = catalog.get("help_skill")
    if not isinstance(main_skill, dict) or main_skill.get("id") != "ses":
        errors.append("Command catalogue main_skill.id must be 'ses'.")
    if not isinstance(help_skill, dict) or help_skill.get("id") != "ses-help":
        errors.append("Command catalogue help_skill.id must be 'ses-help'.")
    if not isinstance(catalog.get("product"), str) or not catalog["product"].strip():
        errors.append("Command catalogue product must be a non-empty string.")

    invocation = main_skill.get("invocation") if isinstance(main_skill, dict) else None
    if not isinstance(invocation, dict):
        errors.append("Command catalogue main_skill.invocation must be an object.")
    else:
        allowed_slash_hosts = {"antigravity-app", "antigravity-cli", "claude-code"}
        slash_hosts = invocation.get("slash_hosts")
        if not isinstance(slash_hosts, list) or not slash_hosts or any(x not in allowed_slash_hosts for x in slash_hosts):
            errors.append("main_skill.invocation.slash_hosts contains an unsupported native slash-command host.")
        for host in ("codex", "copilot", "generic", "cursor", "deepseek", "windsurf"):
            if not isinstance(invocation.get(host), str) or not invocation[host].strip():
                errors.append(f"main_skill.invocation.{host} must document how to invoke or fall back to SES.")

    routes = catalog.get("task_routes")
    if not isinstance(routes, list) or not routes:
        return errors + ["Command catalogue task_routes must be a non-empty array."]
    seen_ids = set()
    seen_commands = set()
    for index, route in enumerate(routes):
        prefix = f"task_routes[{index}]"
        if not isinstance(route, dict):
            errors.append(f"{prefix} must be an object.")
            continue
        route_id = route.get("id")
        if not isinstance(route_id, str) or len(route_id) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", route_id):
            errors.append(f"{prefix}.id is not a valid stable route identifier.")
        elif route_id in seen_ids:
            errors.append(f"Duplicate command route id: {route_id}")
        else:
            seen_ids.add(route_id)
        command = route.get("command")
        if not isinstance(command, str) or not command.strip():
            errors.append(f"{prefix}.command must be non-empty.")
        else:
            normalized_cmd = command.strip().casefold()
            if normalized_cmd in seen_commands:
                errors.append(f"Duplicate command route command: {command}")
            else:
                seen_commands.add(normalized_cmd)
        for field in ("group", "summary"):
            if not isinstance(route.get(field), str) or not route[field].strip():
                errors.append(f"{prefix}.{field} must be a non-empty string.")
        for field in ("references", "scripts"):
            values = route.get(field, [])
            if not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values):
                errors.append(f"{prefix}.{field} must be an array of relative package paths.")
                continue
            for rel in values:
                pure = PurePosixPath(rel)
                if "\\" in rel or pure.is_absolute() or ".." in pure.parts or not pure.parts:
                    errors.append(f"{prefix}.{field} contains an unsafe package path: {rel!r}.")
                elif rel not in package_files:
                    errors.append(f"{prefix}.{field} references a missing package file: {rel}.")
    notes = catalog.get("notes", [])
    if not isinstance(notes, list) or any(not isinstance(x, str) or not x.strip() for x in notes):
        errors.append("Command catalogue notes must be an array of non-empty strings.")
    return errors

def validate_package(root: Path = ROOT) -> List[str]:
    errors: List[str] = []
    if not root.is_dir():
        return [f"Package root is not a directory: {root}"]
    files, walk_errors = _walk_files(root)
    errors.extend(walk_errors)

    for rel in sorted(REQUIRED_FILES):
        if rel not in files:
            errors.append(f"Missing required file: {rel}")

    if "commands/command-catalog.json" in files:
        errors.extend(validate_command_catalog(root, files))

    manifest_path = root / MANIFEST_NAME
    manifest: Optional[dict] = None
    if manifest_path.is_file() and not _is_link_or_junction(manifest_path):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"PACKAGE_MANIFEST.json cannot be read as valid UTF-8 JSON ({type(exc).__name__})")
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1 or manifest.get("skill_name") != EXPECTED_SKILL_NAME:
        errors.append("PACKAGE_MANIFEST.json is missing or has an unsupported schema/Skill name")
        manifest_files: Dict[str, str] = {}
    else:
        raw_files = manifest.get("files")
        if not isinstance(raw_files, dict):
            errors.append("PACKAGE_MANIFEST.json 'files' must be an object")
            manifest_files = {}
        else:
            manifest_files = raw_files
        if manifest.get("license") != "MIT":
            errors.append("PACKAGE_MANIFEST.json license must match the root MIT LICENSE")
        if manifest.get("minimum_python") != "3.9":
            errors.append("PACKAGE_MANIFEST.json minimum_python must be 3.9")

    actual_files = {rel for rel in files if rel != MANIFEST_NAME} - REPOSITORY_ONLY_FILES
    expected_files = set(manifest_files)
    for rel in sorted(expected_files):
        pure = PurePosixPath(rel) if isinstance(rel, str) else PurePosixPath(".")
        if not isinstance(rel, str) or "\\" in rel or pure.is_absolute() or ".." in pure.parts or not pure.parts:
            errors.append(f"Unsafe path in package manifest: {rel!r}")
            continue
        if rel not in files:
            errors.append(f"Manifest file is missing from package: {rel}")
            continue
        expected_hash = manifest_files.get(rel)
        if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
            errors.append(f"Invalid SHA-256 entry in package manifest: {rel}")
            continue
        try:
            if _sha256(files[rel]) != expected_hash:
                errors.append(f"Package file hash mismatch: {rel}")
        except OSError as exc:
            errors.append(f"Cannot hash {rel}: {type(exc).__name__}")
    for rel in sorted(actual_files - expected_files):
        errors.append(f"Unexpected package file not listed in manifest: {rel}")
    for rel in sorted(expected_files - actual_files):
        # Missing files are already reported above; avoid duplicate diagnostic.
        pass

    # Decode and inspect all Markdown files; malformed UTF-8 is a controlled validation error.
    markdown: Dict[str, str] = {}
    for rel, path in files.items():
        if not rel.lower().endswith(".md"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeError) as exc:
            errors.append(f"Markdown cannot be decoded as UTF-8: {rel} ({type(exc).__name__})")
            continue
        markdown[rel] = text
        for line_no, line in enumerate(text.splitlines(), 1):
            if "\x1b" in line:
                errors.append(f"Raw ANSI escape sequence in {rel}:{line_no}")
            if any(unicodedata.category(ch) == "Cf" or (unicodedata.category(ch) == "Cc" and ch not in "\t\r\n") for ch in line):
                errors.append(f"Hidden Unicode/control character in {rel}:{line_no}")

    skill_text = markdown.get("SKILL.md")
    if skill_text is not None:
        frontmatter = _frontmatter(skill_text)
        if frontmatter is None:
            errors.append("SKILL.md must have a closed YAML frontmatter block delimited by exact '---' lines")
        else:
            name = _extract_scalar(frontmatter, "name")
            description = _extract_scalar(frontmatter, "description")
            if not name or len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
                errors.append("Missing or invalid name field (expected 1-64 lowercase letters/digits/hyphens, no leading/trailing/consecutive hyphen)")
            elif name != EXPECTED_SKILL_NAME:
                errors.append(f"name '{name}' does not match expected Skill name '{EXPECTED_SKILL_NAME}'")
            # A Git repository may use a descriptive repository name (for example,
            # "software-engineering-system") while the installable Skill package
            # itself is named "ses". Keep the strict directory-name check for
            # standalone package directories that are not Git worktrees.
            elif root.name != name and not (root / ".git").exists():
                errors.append(f"Skill package directory '{root.name}' must match frontmatter name '{name}'")
            if not description:
                errors.append("Missing description field")
            elif len(description.strip()) > 1024:
                errors.append(f"description exceeds 1024 characters (actual: {len(description.strip())})")

    version_path = root / "VERSION"
    if version_path.is_file():
        try:
            version = version_path.read_text(encoding="utf-8", errors="strict").strip()
            if not re.fullmatch(r"\d+\.\d+\.\d+", version):
                errors.append("VERSION must contain a plain semantic version (MAJOR.MINOR.PATCH)")
            changelog = root / "CHANGELOG.md"
            changelog_text = changelog.read_text(encoding="utf-8", errors="strict") if changelog.is_file() else ""
            if not re.search(rf"(?m)^##?\s+{re.escape(version)}(?:\s|$|—|-)", changelog_text):
                errors.append(f"CHANGELOG.md does not contain a heading for VERSION {version}")
            if isinstance(manifest, dict) and manifest.get("version") != version:
                errors.append("PACKAGE_MANIFEST.json version does not match VERSION")
        except (OSError, UnicodeError) as exc:
            errors.append(f"Release metadata cannot be read as UTF-8 ({type(exc).__name__})")

    # Validate the independently installable ses-help companion package.
    help_root = root / "bundles" / "ses-help"
    if help_root.is_dir():
        help_files, help_walk_errors = _walk_files(help_root)
        errors.extend(f"ses-help: {item}" for item in help_walk_errors)
        try:
            help_skill = (help_root / "SKILL.md").read_text(encoding="utf-8")
            help_lines = _frontmatter(help_skill)
            help_name = _extract_scalar(help_lines, "name") if help_lines is not None else None
            help_description = _extract_scalar(help_lines, "description") if help_lines is not None else None
            if help_name != "ses-help" or not help_description or len(help_description.strip()) > 1024:
                errors.append("bundles/ses-help/SKILL.md has invalid Agent Skill frontmatter")
            elif help_root.name != help_name:
                errors.append("ses-help folder name must match its SKILL.md name")

            help_version = (help_root / "VERSION").read_text(encoding="utf-8").strip()
            if not re.fullmatch(r"\d+\.\d+\.\d+", help_version):
                errors.append("ses-help VERSION must contain a plain semantic version")
            if version_path.is_file() and help_version != version_path.read_text(encoding="utf-8").strip():
                errors.append("ses-help VERSION must match the main SES release version")

            help_manifest = json.loads((help_root / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
            if (not isinstance(help_manifest, dict) or help_manifest.get("schema_version") != 1
                    or help_manifest.get("skill_name") != "ses-help"
                    or help_manifest.get("version") != help_version
                    or help_manifest.get("license") != "MIT"
                    or help_manifest.get("minimum_python") != "3.9"):
                errors.append("ses-help PACKAGE_MANIFEST.json metadata is invalid")
            else:
                helper_entries = help_manifest.get("files")
                if not isinstance(helper_entries, dict):
                    errors.append("ses-help package manifest files must be an object")
                    helper_entries = {}
                expected_helper_paths = set()
                for rel, digest in helper_entries.items():
                    if not isinstance(rel, str):
                        errors.append(f"ses-help manifest contains a non-string path: {rel!r}")
                        continue
                    pure = PurePosixPath(rel)
                    if "\\" in rel or pure.is_absolute() or ".." in pure.parts or not pure.parts:
                        errors.append(f"ses-help manifest contains an unsafe path: {rel!r}")
                        continue
                    expected_helper_paths.add(rel)
                    candidate = help_files.get(rel)
                    if candidate is None or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                        errors.append(f"ses-help package file missing or manifest digest invalid: {rel}")
                    elif _sha256(candidate) != digest:
                        errors.append(f"ses-help package file hash mismatch: {rel}")
                present_helper_paths = set(help_files) - {MANIFEST_NAME}
                if present_helper_paths != expected_helper_paths:
                    errors.append("ses-help package file inventory does not match its manifest")

            canonical_catalog = root / "commands" / "command-catalog.json"
            helper_catalog = help_root / "command-catalog.json"
            if (not canonical_catalog.is_file() or not helper_catalog.is_file()
                    or canonical_catalog.read_bytes() != helper_catalog.read_bytes()):
                errors.append("ses-help bundled command-catalog.json is missing or differs from the canonical commands/command-catalog.json")
            helper_file_map = help_root / "ai-platform-file-map.md"
            if not helper_file_map.is_file():
                errors.append("ses-help bundled ai-platform-file-map.md is missing")
            else:
                helper_map_text = helper_file_map.read_text(encoding="utf-8")
                if "Minimum files" not in helper_map_text or "../ses/SKILL.md" not in helper_map_text or "not a fixed division of labor" not in helper_map_text:
                    errors.append("ses-help ai-platform-file-map.md must contain the compact sibling-path file map and flexible task assignment guidance")
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"ses-help companion package metadata is invalid ({type(exc).__name__})")

    for rel, text in markdown.items():
        previous = 0
        for line_no, line in enumerate(text.splitlines(), 1):
            match = re.match(r"^(#{1,6})\s+", line)
            if not match:
                continue
            level = len(match.group(1))
            if previous and level > previous + 1:
                errors.append(f"Heading level jump in {rel}:{line_no} (H{previous} to H{level})")
            previous = level
        link_base = root / rel
        for raw in LINK_RE.findall(text):
            target = raw.strip().split()[0].strip("<>")
            if not target or target.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            # The installed ses-help companion sits beside the main ses Skill.
            # Its ../ses/... links are therefore validated against the main package root.
            if rel.startswith("bundles/ses-help/") and target.startswith("../ses/"):
                resolved = (root / target[len("../ses/"):]).resolve()
            else:
                resolved = (link_base.parent / target).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                errors.append(f"Link escapes package root in {rel}: {raw}")
                continue
            current = root.resolve()
            try:
                lexical = resolved.relative_to(root.resolve())
                for part in lexical.parts:
                    current = current / part
                    if _is_link_or_junction(current):
                        errors.append(f"Markdown link traverses a symlink/junction in {rel}: {raw}")
                        break
            except ValueError:
                pass
            if not resolved.exists():
                errors.append(f"Broken Markdown link in {rel}: {raw}")
    return errors


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT), help="Package root to validate")
    args = parser.parse_args(argv)
    root = Path(args.root).expanduser().resolve()
    errors = validate_package(root)
    if errors:
        print("Skill validation: FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Skill validation: PASSED")
    print(f"Package: {root.name}")
    print("Required files, exact package manifest, metadata, relative links, text safety, and heading hierarchy are valid.")
    print("Integrity note: the local manifest detects drift; it is not a digital signature or authenticity proof.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
