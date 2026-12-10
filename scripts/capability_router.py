#!/usr/bin/env python3
"""Eligibility-first, read-only capability routing; relevance never grants trust or authority."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import stat
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

STOP_WORDS = {
    "the", "and", "for", "with", "from", "into", "this", "that", "when", "where", "what", "how",
    "a", "an", "to", "of", "in", "on", "at", "by", "is", "are", "be", "it", "my", "our", "project",
    "task", "please", "need", "help", "use", "make", "build", "fix", "work", "code", "ve", "bir", "veya",
    "ile", "için", "nasıl", "gibi", "şu", "bu",
}
VALID_PLATFORMS = {"all", "antigravity", "claude-code", "codex", "cursor", "github-copilot", "windsurf", "other"}
MAX_CATALOG_BYTES = 1024 * 1024
MAX_CATALOG_ITEMS = 500
ALLOWED_PERMISSION_VALUES = {
    "filesystem-read", "filesystem-write", "process-execution", "network", "credentials",
    "persistent-storage", "browser-state", "cost-incurring",
}
DEFAULT_ALLOWED_PERMISSIONS = {"filesystem-read"}
SECRET_PATTERNS = (
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
)


def _sanitize(value: object, limit: int) -> str:
    raw = str(value)
    cleaned = "".join("?" if unicodedata.category(ch) in {"Cc", "Cf", "Cs"} else ch for ch in raw)
    cleaned = " ".join(cleaned.split())
    for pattern in SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED SECRET-LIKE VALUE]", cleaned)
    return cleaned[:limit]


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


def _read_catalog_bytes(path: Path) -> bytes:
    if _is_link_or_junction(path) or not path.is_file():
        raise ValueError("Catalog must be a regular, non-symlink JSON file.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise ValueError(f"Cannot safely open catalog ({type(exc).__name__}).") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CATALOG_BYTES:
            raise ValueError("Catalog is not a regular file or exceeds the 1 MiB size limit.")
        chunks, total = [], 0
        while True:
            chunk = os.read(fd, min(16384, MAX_CATALOG_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_CATALOG_BYTES:
                raise ValueError("Catalog exceeds the 1 MiB size limit.")
        return b"".join(chunks)
    finally:
        os.close(fd)


def read_catalog(raw_path: str) -> list:
    path = Path(raw_path).expanduser()
    try:
        payload = json.loads(_read_catalog_bytes(path).decode("utf-8", errors="strict"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot parse catalog safely ({type(exc).__name__}).") from exc
    if not isinstance(payload, dict) or set(payload) != {"schema_version", "capabilities"} or payload.get("schema_version") not in {1, 2}:
        raise ValueError("Catalog schema version or root fields are unsupported (expected v1 or v2).")
    if not isinstance(payload.get("capabilities"), list) or len(payload["capabilities"]) > MAX_CATALOG_ITEMS:
        raise ValueError(f"Catalog capabilities must be an array with at most {MAX_CATALOG_ITEMS} entries.")
    normalized = []
    allowed_types = {"plugin", "mcp", "hook", "workflow", "tool", "skill", "agent"}
    allowed_states = {"unreviewed", "reviewed", "approved-bounded-use", "rejected"}
    legacy_platforms = {"antigravity", "claude", "codex", "other"}
    for index, item in enumerate(payload["capabilities"]):
        if not isinstance(item, dict):
            raise ValueError(f"Catalog entry {index} is not an object.")
        if payload["schema_version"] == 1:
            required = ("id", "name", "type", "platform", "description", "review_state")
            allowed = set(required) | {"task_domains", "source_ref", "version_or_revision", "permissions"}
            if any(key not in item for key in required) or set(item) - allowed:
                raise ValueError(f"Catalog v1 entry {index} has missing or unsupported fields.")
            hosts = item.get("platform")
            if not isinstance(hosts, list) or not hosts or len(hosts) > 4 or any(x not in legacy_platforms for x in hosts):
                raise ValueError(f"Catalog v1 entry {index} has an invalid platform list.")
            # v1 lacks scope/provenance completeness and therefore cannot become eligible.
            review_state = item.get("review_state")
            scope = "external-catalog"
            provenance = {"source_ref": item.get("source_ref", ""), "version_or_revision": item.get("version_or_revision", ""), "complete": False}
            bounded_scope = None
            dependencies = {"binaries": [], "environment": []}
        else:
            required = ("id", "name", "type", "compatible_hosts", "description", "review_state", "scope", "provenance", "permissions", "bounded_use_scope")
            allowed = set(required) | {"task_domains", "dependencies"}
            if any(key not in item for key in required) or set(item) - allowed:
                raise ValueError(f"Catalog v2 entry {index} has missing or unsupported fields.")
            hosts = item.get("compatible_hosts")
            if (not isinstance(hosts, list) or not hosts or len(hosts) > 8
                    or any(not isinstance(x, str) or x not in VALID_PLATFORMS - {"all", "other"} for x in hosts)
                    or len(set(hosts)) != len(hosts)) :
                raise ValueError(f"Catalog v2 entry {index} has invalid compatible_hosts.")
            review_state = item.get("review_state")
            scope = item.get("scope")
            provenance = item.get("provenance")
            bounded_scope = item.get("bounded_use_scope")
            dependencies = item.get("dependencies", {"binaries": [], "environment": []})
            if scope not in {"workspace", "user", "external-catalog"}:
                raise ValueError(f"Catalog v2 entry {index} has invalid scope.")
            if not isinstance(provenance, dict) or set(provenance) - {"source_ref", "version_or_revision", "complete"}:
                raise ValueError(f"Catalog v2 entry {index} has invalid provenance.")
            if not isinstance(provenance.get("complete"), bool):
                raise ValueError(f"Catalog v2 entry {index} provenance.complete must be boolean.")
            if not isinstance(bounded_scope, dict) or set(bounded_scope) - {"purpose", "allowed_task_domains", "allowed_paths"}:
                raise ValueError(f"Catalog v2 entry {index} has invalid bounded_use_scope.")
            if not isinstance(bounded_scope.get("purpose"), str) or not bounded_scope["purpose"].strip():
                raise ValueError(f"Catalog v2 entry {index} bounded_use_scope.purpose is required.")
        if not isinstance(item.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9._:-]{1,95}", item["id"]):
            raise ValueError(f"Catalog entry {index} has an invalid id.")
        if not isinstance(item.get("name"), str) or not 1 <= len(item["name"]) <= 100:
            raise ValueError(f"Catalog entry {index} has an invalid name.")
        if not isinstance(item.get("description"), str) or len(item["description"]) > 300:
            raise ValueError(f"Catalog entry {index} has an invalid description.")
        if item.get("type") not in allowed_types or review_state not in allowed_states:
            raise ValueError(f"Catalog entry {index} has an invalid type or review_state.")
        permissions = item.get("permissions", [])
        domains = item.get("task_domains", [])
        if (not isinstance(permissions, list) or len(permissions) > 12
                or any(not isinstance(p, str) or p not in ALLOWED_PERMISSION_VALUES for p in permissions)
                or len(set(permissions)) != len(permissions)) :
            raise ValueError(f"Catalog entry {index} has invalid permissions.")
        if not isinstance(domains, list) or len(domains) > 30 or any(not isinstance(x, str) or len(x) > 60 for x in domains):
            raise ValueError(f"Catalog entry {index} has invalid task_domains.")
        if not isinstance(dependencies, dict) or set(dependencies) - {"binaries", "environment"}:
            raise ValueError(f"Catalog entry {index} has invalid dependencies.")
        for dependency_type in ("binaries", "environment"):
            values = dependencies.get(dependency_type, [])
            if not isinstance(values, list) or len(values) > 20 or any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", x) for x in values):
                raise ValueError(f"Catalog entry {index} dependencies.{dependency_type} is invalid.")
        if not isinstance(bounded_scope, dict) and review_state == "approved-bounded-use":
            review_state = "reviewed"
        normalized.append({
            "type": item["type"], "platform": hosts, "platforms": hosts,
            "compatible_hosts": hosts, "scope": scope,
            "name": _sanitize(item["name"], 100), "description": _sanitize(item["description"], 300),
            "path": "", "trust": "untrusted-catalog-metadata", "duplicate_name": False,
            "catalog_id": _sanitize(item["id"], 100), "source_ref": _sanitize(provenance.get("source_ref", ""), 300),
            "version_or_revision": _sanitize(provenance.get("version_or_revision", ""), 120),
            "provenance": provenance, "review_state": review_state,
            "permissions": [_sanitize(value, 60) for value in permissions],
            "task_domains": [_sanitize(value, 60) for value in domains],
            "bounded_use_scope": bounded_scope, "dependencies": dependencies,
            "catalog_schema_version": payload["schema_version"],
        })
    return normalized


def tokens(text: str) -> Set[str]:
    return {part.casefold() for part in re.findall(r"[^\W_]{2,}", text, flags=re.UNICODE) if part.casefold() not in STOP_WORDS}


def platform_matches(candidate: object, platform: str) -> bool:
    if platform == "all":
        return True
    aliases = {"claude": "claude-code", "copilot": "github-copilot"}
    wanted = aliases.get(platform, platform)
    candidates = candidate if isinstance(candidate, list) else [candidate]
    values = {str(value).casefold() for value in candidates}
    for value in values:
        parts = {part for part in re.split(r"[/, ]+", value) if part}
        normalized = {aliases.get(part, part) for part in parts}
        if wanted in normalized:
            return True
    return False


def discover(root: Path, no_global: bool) -> dict:
    script = Path(__file__).resolve().with_name("discover_capabilities.py")
    command = [sys.executable, "-I", str(script), "--root", str(root), "--json"]
    if no_global:
        command.append("--no-global")
    result = subprocess.run(command, capture_output=True, text=True, timeout=20, check=False, shell=False)
    if result.returncode != 0:
        raise ValueError("Capability inventory failed: " + (result.stderr or result.stdout)[-1000:])
    if len(result.stdout.encode("utf-8")) > 4 * 1024 * 1024:
        raise ValueError("Capability inventory output exceeds the 4 MiB safety limit.")
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict) or not isinstance(payload.get("capabilities"), list):
        raise ValueError("Capability inventory has an unsupported structure.")
    return payload


def rank(task: str, capabilities: list, platform: str, limit: int) -> List[dict]:
    """Legacy relevance-only ranking. New routing uses route_candidates() with eligibility first."""
    query = tokens(task)
    if not query:
        return []
    results: List[dict] = []
    duplicate_counts: Dict[str, int] = {}
    for candidate in capabilities:
        if isinstance(candidate, dict):
            name = str(candidate.get("name", "")).casefold()
            if name:
                duplicate_counts[name] = duplicate_counts.get(name, 0) + 1
    for item in capabilities:
        if not isinstance(item, dict):
            continue
        candidate_platform = item.get("compatible_hosts", item.get("platforms", item.get("platform", "")))
        if not platform_matches(candidate_platform, platform):
            continue
        name = str(item.get("name", ""))[:100]
        description = str(item.get("description", ""))[:300]
        extra_terms = " ".join(str(value) for value in item.get("task_domains", [])) if isinstance(item.get("task_domains", []), list) else ""
        name_tokens = tokens(name)
        description_tokens = tokens(description + " " + extra_terms)
        overlap_name = query & name_tokens
        overlap_description = query & description_tokens
        if not overlap_name and not overlap_description:
            continue
        score = 5 * len(overlap_name) + 2 * len(overlap_description)
        if len(query) and len(query & (name_tokens | description_tokens)) == len(query):
            score += 3
        results.append({
            "type": str(item.get("type", "unknown")),
            "platform": item.get("platform", item.get("platforms", "unknown")),
            "compatible_hosts": item.get("compatible_hosts", item.get("platforms", [])),
            "scope": str(item.get("scope", "unknown")),
            "name": name,
            "description": description,
            "path": str(item.get("path", ""))[:300],
            "trust": str(item.get("trust", "untrusted-metadata")),
            "duplicate_name": bool(item.get("duplicate_name")) or duplicate_counts.get(name.casefold(), 0) > 1,
            "relevance_score": score,
            "matched_terms": sorted(overlap_name | overlap_description),
            "action": "Inspect the candidate definition and referenced files; never execute or authorize it automatically.",
            **({key: item[key] for key in ("catalog_id", "source_ref", "version_or_revision", "review_state", "permissions") if key in item}),
        })
    results.sort(key=lambda item: (-item["relevance_score"], item["duplicate_name"], item["name"].casefold(), item["path"]))
    return results[:limit]


def _eligibility(item: dict, host: str, allowed_permissions: Set[str], check_dependencies: bool) -> Tuple[str, List[str], List[str], List[str]]:
    reasons: List[str] = []
    approval: List[str] = []
    unresolved: List[str] = []
    state = item.get("review_state", "unreviewed")
    if state == "rejected":
        return "REJECTED", ["rejected-state"], [], []
    hosts = item.get("compatible_hosts", item.get("platforms", item.get("platform", [])))
    if not platform_matches(hosts, host):
        return "INELIGIBLE", ["platform-mismatch"], [], []
    if state in {"unreviewed", "reviewed"}:
        return "REQUIRES_MANUAL_REVIEW", [f"review-state-{state}"], [], []
    if state != "approved-bounded-use":
        return "REQUIRES_MANUAL_REVIEW", ["unknown-review-state"], [], []

    provenance = item.get("provenance")
    if not isinstance(provenance, dict) or provenance.get("complete") is not True:
        reasons.append("provenance-incomplete")
    elif not all(isinstance(provenance.get(key), str) and provenance[key].strip() for key in ("source_ref", "version_or_revision")):
        reasons.append("provenance-source-or-revision-missing")
    bounded = item.get("bounded_use_scope")
    if not isinstance(bounded, dict) or not isinstance(bounded.get("purpose"), str) or not bounded["purpose"].strip():
        reasons.append("bounded-use-scope-missing")

    permissions = item.get("permissions", [])
    for permission in permissions if isinstance(permissions, list) else []:
        if permission not in allowed_permissions:
            approval.append(permission)
    if approval:
        reasons.append("permissions-require-explicit-approval")

    dependencies = item.get("dependencies", {})
    if isinstance(dependencies, dict):
        binary_names = dependencies.get("binaries", [])
        env_names = dependencies.get("environment", [])
        if binary_names or env_names:
            if not check_dependencies:
                reasons.append("dependencies-not-checked")
            else:
                for binary in binary_names:
                    if shutil.which(binary) is None:
                        unresolved.append(f"binary:{binary}")
                for env_name in env_names:
                    if not os.environ.get(env_name):
                        unresolved.append(f"environment:{env_name}")
                if unresolved:
                    reasons.append("dependencies-unresolved")
    if unresolved:
        return "INELIGIBLE", reasons, approval, unresolved
    if approval:
        return "NEEDS_APPROVAL", reasons, approval, unresolved
    if reasons:
        return "REQUIRES_MANUAL_REVIEW", reasons, approval, unresolved
    reasons.extend(["platform-match", "approved-bounded-use", "permissions-within-policy", "dependencies-satisfied", "provenance-complete"])
    return "ELIGIBLE_BOUNDED", reasons, approval, unresolved


def _relevance(task: str, item: dict) -> Optional[dict]:
    query = tokens(task)
    if not query:
        return None
    name_tokens = tokens(str(item.get("name", "")))
    domain_text = " ".join(item.get("task_domains", [])) if isinstance(item.get("task_domains"), list) else ""
    description_tokens = tokens(str(item.get("description", "")) + " " + domain_text)
    name_matches = query & name_tokens
    description_matches = query & description_tokens
    if not name_matches and not description_matches:
        return None
    score = 5 * len(name_matches) + 2 * len(description_matches)
    full_query_bonus = len(query & (name_tokens | description_tokens)) == len(query)
    if full_query_bonus:
        score += 3
    return {
        "relevance_score": score,
        "relevance_explanation": {
            "matched_terms": sorted(name_matches | description_matches),
            "name_matches": sorted(name_matches),
            "domain_matches": sorted(query & tokens(domain_text)),
            "description_matches": sorted(description_matches),
            "full_query_bonus": full_query_bonus,
        },
    }


def route_candidates(task: str, capabilities: list, host: str, *, limit: int = 5,
                     allowed_permissions: Optional[Set[str]] = None, check_dependencies: bool = False,
                     discovery_coverage: Optional[dict] = None, workspace: str = "") -> dict:
    if host not in VALID_PLATFORMS:
        raise ValueError(f"Unknown host platform: {host}")
    allowed = set(DEFAULT_ALLOWED_PERMISSIONS if allowed_permissions is None else allowed_permissions)
    if not allowed <= ALLOWED_PERMISSION_VALUES:
        raise ValueError("Allowed permission policy contains an unsupported permission.")
    eligible: List[dict] = []
    review_only: List[dict] = []
    ineligible: List[dict] = []
    excluded_rejected = 0
    duplicate_counts: Dict[str, int] = {}
    for item in capabilities:
        if isinstance(item, dict) and item.get("name"):
            key = str(item["name"]).casefold()
            duplicate_counts[key] = duplicate_counts.get(key, 0) + 1
    for item in capabilities:
        if not isinstance(item, dict):
            continue
        eligibility, reasons, needs_approval, unresolved = _eligibility(item, host, allowed, check_dependencies)
        if eligibility == "REJECTED":
            excluded_rejected += 1
            continue
        relevance = _relevance(task, item)
        if relevance is None:
            continue
        name = _sanitize(item.get("name", "unknown"), 100)
        candidate = {
            "name": name,
            "type": _sanitize(item.get("type", "unknown"), 30),
            "compatible_hosts": item.get("compatible_hosts", item.get("platforms", item.get("platform", []))),
            "scope": _sanitize(item.get("scope", "unknown"), 40),
            "path": _sanitize(item.get("path", ""), 300),
            "description": _sanitize(item.get("description", ""), 300),
            "trust": "untrusted-catalog-metadata" if item.get("scope") == "external-catalog" else "untrusted-local-metadata",
            "review_state": item.get("review_state", "unreviewed"),
            "eligibility_status": eligibility,
            "eligibility_reasons": reasons,
            "required_permissions": sorted(item.get("permissions", [])) if isinstance(item.get("permissions", []), list) else [],
            "requires_approval_permissions": sorted(needs_approval),
            "unresolved_dependencies": sorted(unresolved),
            "provenance": {
                "source_ref": _sanitize((item.get("provenance") or {}).get("source_ref", item.get("source_ref", "")), 300),
                "version_or_revision": _sanitize((item.get("provenance") or {}).get("version_or_revision", item.get("version_or_revision", "")), 120),
                "complete": bool((item.get("provenance") or {}).get("complete", False)),
            },
            "duplicate_name": bool(item.get("duplicate_name")) or duplicate_counts.get(name.casefold(), 0) > 1,
            "manual_review_required": eligibility != "ELIGIBLE_BOUNDED" or bool(item.get("duplicate_name")) or duplicate_counts.get(name.casefold(), 0) > 1,
            "relevance_score": relevance["relevance_score"],
            "relevance_explanation": relevance["relevance_explanation"],
            "action": "Inspect candidate definition and referenced files before relying on it; router never loads, executes, installs, or authorizes.",
        }
        if candidate["duplicate_name"]:
            candidate["eligibility_reasons"].append("duplicate-name-shadowing-review-required")
            candidate["manual_review_required"] = True
        if eligibility == "ELIGIBLE_BOUNDED" and not candidate["duplicate_name"]:
            eligible.append(candidate)
        elif eligibility in {"REQUIRES_MANUAL_REVIEW", "NEEDS_APPROVAL"} or candidate["duplicate_name"]:
            review_only.append(candidate)
        else:
            ineligible.append(candidate)
    key = lambda item: (-item["relevance_score"], item["duplicate_name"], item["name"].casefold(), item["path"])
    eligible.sort(key=key); review_only.sort(key=key); ineligible.sort(key=key)
    coverage = discovery_coverage or {"status": "unsupported", "scanned_roots": [], "unscanned_notice": "Discovery coverage was not supplied."}
    return {
        "schema_version": 2,
        "workspace": _sanitize(workspace, 300),
        "task": _sanitize(task, 500),
        "host_platform": host,
        "discovery_coverage": coverage,
        "ranking_method": "lexical-token-overlap",
        "ranking_limitations": ["Lexical token overlap does not resolve synonyms, typos, or cross-language equivalents.",
                                "Ranking expresses relevance only; eligibility, trust and authorization are separate.",
                                "Local frontmatter and catalog metadata are untrusted data."],
        "summary": {
            "inventory_count": len(capabilities), "excluded_rejected_count": excluded_rejected,
            "eligible_count": len(eligible), "review_only_count": len(review_only), "ineligible_count": len(ineligible),
        },
        "eligible_candidates": eligible[:limit],
        "review_only_candidates": review_only[:limit],
        "ineligible_candidates": ineligible[:limit],
        "manual_fallback": None if eligible else {
            "status": "available",
            "instructions": ["Use the host's native Skill selector or inspect the SES Skill files directly.",
                             "Do not grant permissions or execute a candidate based only on discovery metadata.",
                             "Run `python -I scripts/ses_cli.py help` from the SES Skill folder for the task/reference map."],
        },
        "notice": "Relevance score is not trust, approval, authorization, or execution permission. The router never executes candidates.",
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_args = list(argv) if argv is not None else sys.argv[1:]
    if raw_args and raw_args[0] == "route":
        raw_args = raw_args[1:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project or workspace root")
    parser.add_argument("--task", required=True, help="Short natural-language task description")
    parser.add_argument("--platform", choices=tuple(sorted(VALID_PLATFORMS)), default="other", help="Host platform (DeepSeek model provider is not a host)")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--no-global", action="store_true")
    parser.add_argument("--catalog", help="Optional v1/v2 metadata-only capability catalog; never executed")
    parser.add_argument("--allow-permissions", default="filesystem-read", help="Comma-separated permission policy explicitly allowed for this routing decision")
    parser.add_argument("--check-dependencies", action="store_true", help="Check declared binary/environment dependency presence without executing binaries")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(raw_args)
    if not 1 <= args.limit <= 5:
        parser.error("--limit must be between 1 and 5")
    allowed = {value.strip() for value in args.allow_permissions.split(",") if value.strip()}
    if not allowed <= ALLOWED_PERMISSION_VALUES:
        parser.error("--allow-permissions contains unsupported permission values")
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        parser.error(f"workspace root is not a directory: {root}")
    try:
        inventory = discover(root, args.no_global)
        candidates = list(inventory["capabilities"])
        if args.catalog:
            candidates.extend(read_catalog(args.catalog))
        output = route_candidates(args.task, candidates, args.platform, limit=args.limit,
                                  allowed_permissions=allowed, check_dependencies=args.check_dependencies,
                                  discovery_coverage=inventory.get("discovery_coverage"), workspace=str(root))
    except (OSError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(f"Capability routing unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print(f"Task: {output['task']} | Host: {output['host_platform']}")
        print(f"Inventory: {output['summary']['inventory_count']} | Discovery: {output['discovery_coverage']['status']}")
        for bucket in ("eligible_candidates", "review_only_candidates", "ineligible_candidates"):
            print(f"{bucket}: {len(output[bucket])}")
            for item in output[bucket]:
                print(f"  {item['name']} — {item['eligibility_status']} — relevance {item['relevance_score']}")
                print(f"    reasons: {', '.join(item['eligibility_reasons'])}")
        if output["manual_fallback"]:
            print("Manual fallback available: use the host Skill selector or `ses_cli.py help`.")
        print(output["notice"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
