#!/usr/bin/env python3
"""Shared structural validation for versioned SES evidence records."""
from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import urlsplit
from typing import Any, Dict, List, Tuple

from _pathsafe import UnsafePathError, validate_relative_posix_path

EVIDENCE_KINDS = {
    "source", "test", "command", "scan", "screenshot", "device_record",
    "review", "artifact", "legacy_text",
}
VERIFIABLE_KINDS = {"source", "test", "command", "scan", "screenshot", "device_record", "artifact"}
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
RFC3339_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not RFC3339_RE.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validate_artifact(artifact: Any, prefix: str) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not isinstance(artifact, dict):
        return [f"{prefix} must be an object."], warnings
    path = artifact.get("path")
    uri = artifact.get("uri")
    if path is not None and uri is not None:
        errors.append(f"{prefix} must not contain both path and uri.")
    if path is None and uri is None:
        errors.append(f"{prefix} requires path or uri.")
    if path is not None:
        try:
            validate_relative_posix_path(path)
        except UnsafePathError as exc:
            errors.append(f"{prefix}.path is unsafe: {exc}.")
    if uri is not None:
        valid_uri = False
        if isinstance(uri, str):
            parsed_uri = urlsplit(uri)
            valid_uri = parsed_uri.scheme == "https" and bool(parsed_uri.netloc) and parsed_uri.username is None and parsed_uri.password is None
        if not valid_uri:
            errors.append(f"{prefix}.uri must be an HTTPS metadata URI without userinfo.")
    digest = artifact.get("sha256")
    if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
        errors.append(f"{prefix}.sha256 must be 64 lowercase hexadecimal characters.")
    size = artifact.get("size_bytes")
    if size is not None and (not isinstance(size, int) or isinstance(size, bool) or size < 0):
        errors.append(f"{prefix}.size_bytes must be a non-negative integer.")
    media_type = artifact.get("media_type")
    if media_type is not None and not _nonempty(media_type):
        errors.append(f"{prefix}.media_type must be a non-empty string when supplied.")
    allowed = {"path", "uri", "sha256", "size_bytes", "media_type"}
    for key in set(artifact) - allowed:
        warnings.append(f"{prefix} contains an unknown extension field: {key}.")
    return errors, warnings


def validate_evidence_object(value: Any, prefix: str = "evidence", *, allow_legacy: bool = False) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not isinstance(value, dict):
        return [f"{prefix} must be an evidence object."], warnings
    if value.get("evidence_version") != 1 or isinstance(value.get("evidence_version"), bool):
        errors.append(f"{prefix}.evidence_version must be integer 1.")
    kind = value.get("kind")
    if not isinstance(kind, str) or kind not in EVIDENCE_KINDS:
        errors.append(f"{prefix}.kind is invalid.")
        kind = ""
    observation = value.get("observation")
    if not _nonempty(observation):
        errors.append(f"{prefix}.observation must be a non-empty string.")
    elif len(observation) > 8192:
        errors.append(f"{prefix}.observation exceeds 8192 characters.")
    target_revision = value.get("target_revision")
    if target_revision is not None and not _nonempty(target_revision):
        errors.append(f"{prefix}.target_revision must be a non-empty string when supplied.")
    captured_at = value.get("captured_at")
    if captured_at is not None and not _valid_timestamp(captured_at):
        errors.append(f"{prefix}.captured_at must be an RFC 3339 timestamp with timezone.")

    path = value.get("path")
    if path is not None:
        try:
            validate_relative_posix_path(path)
        except UnsafePathError as exc:
            errors.append(f"{prefix}.path is unsafe: {exc}.")
    line_start = value.get("line_start")
    line_end = value.get("line_end")
    if (line_start is None) != (line_end is None):
        errors.append(f"{prefix}.line_start and line_end must be supplied together.")
    if line_start is not None and (not isinstance(line_start, int) or isinstance(line_start, bool) or line_start < 1):
        errors.append(f"{prefix}.line_start must be a positive integer.")
    if line_end is not None and (not isinstance(line_end, int) or isinstance(line_end, bool) or line_end < 1):
        errors.append(f"{prefix}.line_end must be a positive integer.")
    if isinstance(line_start, int) and isinstance(line_end, int) and line_end < line_start:
        errors.append(f"{prefix}.line_end must be greater than or equal to line_start.")

    content_hash = value.get("content_sha256")
    if content_hash is not None and (not isinstance(content_hash, str) or not HASH_RE.fullmatch(content_hash)):
        errors.append(f"{prefix}.content_sha256 must be 64 lowercase hexadecimal characters.")
    artifact = value.get("artifact")
    if artifact is not None:
        item_errors, item_warnings = validate_artifact(artifact, f"{prefix}.artifact")
        errors.extend(item_errors)
        warnings.extend(item_warnings)

    def require_string(field: str) -> None:
        if not _nonempty(value.get(field)):
            errors.append(f"{prefix}.{field} is required and must be a non-empty string for kind={kind}.")

    if kind == "source":
        if not _nonempty(path):
            errors.append(f"{prefix}.path is required for kind=source.")
    elif kind in {"test", "command"}:
        for field in ("command", "tool_name", "tool_version"):
            require_string(field)
        if not isinstance(value.get("exit_code"), int) or isinstance(value.get("exit_code"), bool):
            errors.append(f"{prefix}.exit_code must be an integer for kind={kind}.")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind={kind}.")
    elif kind == "scan":
        for field in ("command", "tool_name", "tool_version", "scope"):
            require_string(field)
        if not isinstance(value.get("exit_code"), int) or isinstance(value.get("exit_code"), bool):
            errors.append(f"{prefix}.exit_code must be an integer for kind=scan.")
        if not isinstance(value.get("config_sha256"), str) or not HASH_RE.fullmatch(value.get("config_sha256", "")):
            errors.append(f"{prefix}.config_sha256 must be a SHA-256 hash for kind=scan.")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind=scan.")
        if not isinstance(artifact, dict):
            errors.append(f"{prefix}.artifact is required for kind=scan.")
    elif kind == "screenshot":
        if not isinstance(artifact, dict):
            errors.append(f"{prefix}.artifact is required for kind=screenshot.")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind=screenshot.")
        if not _nonempty(target_revision):
            errors.append(f"{prefix}.target_revision is required for kind=screenshot.")
        viewport = value.get("viewport")
        if not isinstance(viewport, dict) or not all(isinstance(viewport.get(k), int) and not isinstance(viewport.get(k), bool) and viewport[k] > 0 for k in ("width", "height")):
            errors.append(f"{prefix}.viewport must contain positive integer width and height.")
        if not isinstance(value.get("redaction_applied"), bool):
            errors.append(f"{prefix}.redaction_applied must be boolean for kind=screenshot.")
    elif kind == "device_record":
        require_string("device")
        require_string("app_revision")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind=device_record.")
        if not isinstance(value.get("redaction_applied"), bool):
            errors.append(f"{prefix}.redaction_applied must be boolean for kind=device_record.")
    elif kind == "review":
        require_string("reviewer")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind=review.")
        if "independent" in value and not isinstance(value["independent"], bool):
            errors.append(f"{prefix}.independent must be boolean when supplied.")
    elif kind == "artifact":
        if not isinstance(artifact, dict):
            errors.append(f"{prefix}.artifact is required for kind=artifact.")
        if not _valid_timestamp(captured_at):
            errors.append(f"{prefix}.captured_at is required for kind=artifact.")
    elif kind == "legacy_text":
        migration = value.get("migration")
        if not allow_legacy or not isinstance(migration, dict) or migration.get("inferred") is not True:
            errors.append(f"{prefix}.kind=legacy_text is allowed only in explicit migration records.")

    known = {
        "evidence_version", "kind", "observation", "target_revision", "captured_at", "artifact",
        "path", "line_start", "line_end", "symbol", "content_sha256", "command", "tool_name",
        "tool_version", "exit_code", "config_sha256", "scope", "viewport", "device", "app_revision",
        "redaction_applied", "reviewer", "independent", "runner_id", "migration",
    }
    for key in set(value) - known:
        warnings.append(f"{prefix} contains an unknown extension field: {key}.")
    return errors, warnings
