#!/usr/bin/env python3
"""Verify evidence provenance without executing report commands or accessing the network."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from _pathsafe import UnsafePathError, open_safe_regular_file, read_safe_file, validate_relative_posix_path  # noqa: E402
from _evidence import validate_evidence_object  # noqa: E402
from validate_evaluation import validate_results, validate_scenarios  # noqa: E402
from validate_security_report import validate_report as validate_security_report  # noqa: E402

VERIFIER_VERSION = "1.0.0"
DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_EVIDENCE = 500
SECRET_PATTERNS = (
    ("private-key", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(rb"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("github-fine-grained-token", re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("slack-token", re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("generic-api-token", re.compile(rb"\bsk-[A-Za-z0-9_-]{24,}\b")),
)


def _canonical_report_sha256(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _line_range_bytes(data: bytes, start: int, end: int) -> bytes:
    if b"\x00" in data:
        raise ValueError("line ranges are not supported for binary files")
    offsets = [0]
    for index, byte in enumerate(data):
        if byte == 0x0A:
            offsets.append(index + 1)
    total_lines = len(offsets) - (1 if data.endswith(b"\n") else 0)
    if not data:
        total_lines = 0
    if start < 1 or end < start or end > total_lines:
        raise ValueError("line range is outside the file")
    begin = offsets[start - 1]
    if end < len(offsets):
        finish = offsets[end]
    else:
        finish = len(data)
    return data[begin:finish]


def _secret_hits(data: bytes) -> List[str]:
    hits = []
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(data):
            hits.append(name)
    return hits


def _load_l1(report: Any, report_path: Path, root: Path) -> Tuple[List[str], str, Optional[str]]:
    if not isinstance(report, dict):
        return ["Report root must be a JSON object."], "unknown", None
    version = report.get("schema_version")
    if version in {1, 2} and "evaluation_run" in report:
        package_root = Path(__file__).resolve().parents[1]
        scenario_path = package_root / "evaluations" / "scenarios" / "scenarios.json"
        try:
            scenarios = _read_json(scenario_path)
            errors = validate_scenarios(scenarios, package_root)
            if errors:
                return errors, "evaluation", None
            ids = {item["id"] for item in scenarios["scenarios"]}
            errors = validate_results(report, ids, scenarios.get("scenario_set_version"), scenario_payload=scenarios, package_root=package_root)
            return errors, "evaluation", scenarios.get("scenario_set_version")
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
            return [f"Cannot validate evaluation L1: {type(exc).__name__}: {exc}"], "evaluation", None
    if version in {1, 2} and "findings" in report:
        return validate_security_report(report), "security", None
    return ["Unsupported report type or schema_version."], "unknown", None


def _iter_evidence(report: Dict[str, Any], report_type: str):
    if report_type == "evaluation":
        for i, result in enumerate(report.get("results", [])):
            evidence_list = result.get("evidence", []) if isinstance(result, dict) else []
            if not isinstance(evidence_list, list):
                continue
            for j, evidence in enumerate(evidence_list):
                yield f"results[{i}].evidence[{j}]", evidence
    elif report_type == "security":
        for i, unit in enumerate(report.get("coverage", [])):
            evidence_list = unit.get("evidence", []) if isinstance(unit, dict) else []
            if isinstance(evidence_list, list):
                for j, evidence in enumerate(evidence_list):
                    yield f"coverage[{i}].evidence[{j}]", evidence
        for i, finding in enumerate(report.get("findings", [])):
            evidence_list = finding.get("evidence", []) if isinstance(finding, dict) else []
            if isinstance(evidence_list, list):
                for j, evidence in enumerate(evidence_list):
                    yield f"findings[{i}].evidence[{j}]", evidence


def _legacy_evidence(value: Any, report_type: str) -> Optional[dict]:
    if isinstance(value, str):
        return {"evidence_version": 1, "kind": "legacy_text", "observation": value,
                "migration": {"inferred": True, "source_schema_version": 1}}
    if report_type == "security" and isinstance(value, dict) and "path" in value and "observation" in value:
        legacy = {"evidence_version": 1, "kind": "source", "path": value.get("path"),
                  "observation": value.get("observation", "Legacy security evidence")}
        location = value.get("location")
        if isinstance(location, str) and location.strip():
            legacy["symbol"] = location
        return legacy
    return None


def _safe_hash_file(base: Path, relative: str, max_file_bytes: int) -> Tuple[str, int, bytes]:
    data = read_safe_file(base, relative, max_bytes=max_file_bytes)
    return hashlib.sha256(data).hexdigest(), len(data), data


def _verify_item(
    item: Any,
    *,
    report_revision: Optional[str],
    root: Path,
    artifact_root: Optional[Path],
    max_file_bytes: int,
    report_type: str,
) -> dict:
    status = "unverified"
    level = "P0"
    reasons: List[str] = []
    kind = "unknown"
    if isinstance(item, str):
        item = _legacy_evidence(item, report_type)
    if report_type == "security" and isinstance(item, dict) and "path" in item and "evidence_version" not in item:
        item = _legacy_evidence(item, report_type)
    if not isinstance(item, dict):
        return {"status": "rejected", "level": "P0", "kind": kind, "reasons": ["Evidence is not a supported object; not opened."]}

    kind = str(item.get("kind", "unknown"))
    errors, warnings = validate_evidence_object(item, "evidence", allow_legacy=True)
    if errors:
        return {"status": "rejected", "level": "P0", "kind": kind, "reasons": errors}
    if warnings:
        reasons.extend(warnings)
    migration = item.get("migration")
    if isinstance(migration, dict) and migration.get("inferred") is True:
        return {"status": "unverified", "level": "P0", "kind": kind,
                "reasons": ["Migrated evidence preserves a legacy declaration; migration never upgrades it to verified provenance."]}

    target_revision = item.get("target_revision") or report_revision
    if item.get("target_revision") and report_revision and item.get("target_revision") != report_revision:
        return {"status": "mismatch", "level": "P0", "kind": kind,
                "reasons": ["Evidence target_revision differs from report revision."]}

    if kind == "legacy_text":
        return {"status": "unverified", "level": "P0", "kind": kind,
                "reasons": ["Legacy free-text evidence is a declaration, not independently verifiable."]}
    if kind == "review":
        return {"status": "unverified", "level": "P0", "kind": kind,
                "reasons": ["Reviewer identity and independence are declarations and cannot be proven by this verifier."]}
    if kind == "source":
        relative = item.get("path")
        try:
            with open_safe_regular_file(root, relative) as handle:
                data = handle.read(max_file_bytes + 1)
        except UnsafePathError as exc:
            return {"status": "rejected", "level": "P0", "kind": kind, "reasons": [str(exc)]}
        except OverflowError:
            return {"status": "blocked", "level": "P0", "kind": kind, "reasons": ["Source file exceeds configured size limit."]}
        except FileNotFoundError:
            return {"status": "unverified", "level": "P0", "kind": kind, "reasons": ["Referenced source file does not exist under --root."]}
        except OSError as exc:
            return {"status": "blocked", "level": "P0", "kind": kind, "reasons": [f"Source file could not be safely read: {type(exc).__name__}."]}
        if len(data) > max_file_bytes:
            return {"status": "blocked", "level": "P0", "kind": kind, "reasons": ["Source file exceeds configured size limit."]}
        selected = data
        if b"\x00" in data and item.get("line_start") is not None:
            return {"status": "unverified", "level": "P0", "kind": kind,
                    "reasons": ["Binary source cannot support a text line-range claim; the range was not verified."]}
        if item.get("line_start") is not None:
            try:
                selected = _line_range_bytes(data, item["line_start"], item["line_end"])
            except ValueError as exc:
                return {"status": "mismatch", "level": "P0", "kind": kind, "reasons": [str(exc)]}
        observed_hash = item.get("content_sha256")
        if observed_hash:
            actual = hashlib.sha256(selected).hexdigest()
            if actual != observed_hash:
                return {"status": "mismatch", "level": "P0", "kind": kind,
                        "reasons": ["Source content SHA-256 does not match."]}
            status, level = "verified", "P1"
            reasons.append("Source path is safe, file exists, selected content hash matches the current worktree.")
        else:
            reasons.append("Source path resolved safely, but no content_sha256 is available; revision binding is unverified.")
        return {"status": status, "level": level, "kind": kind, "reasons": reasons}

    artifact = item.get("artifact")
    if isinstance(artifact, dict):
        if "uri" in artifact:
            return {"status": "unverified", "level": "P0", "kind": kind,
                    "reasons": ["Remote artifact URI is metadata only; network fetching is disabled."]}
        if artifact_root is None:
            return {"status": "blocked", "level": "P0", "kind": kind,
                    "reasons": ["Artifact path requires explicit --artifact-root; no artifact directory was opened."]}
        try:
            actual_hash, actual_size, artifact_bytes = _safe_hash_file(artifact_root, artifact.get("path"), max_file_bytes)
        except UnsafePathError as exc:
            return {"status": "rejected", "level": "P0", "kind": kind, "reasons": [str(exc)]}
        except FileNotFoundError:
            return {"status": "unverified", "level": "P0", "kind": kind, "reasons": ["Artifact file does not exist under --artifact-root."]}
        except OverflowError:
            return {"status": "blocked", "level": "P0", "kind": kind, "reasons": ["Artifact exceeds configured size limit."]}
        except OSError as exc:
            return {"status": "blocked", "level": "P0", "kind": kind, "reasons": [f"Artifact could not be safely read: {type(exc).__name__}."]}
        if actual_hash != artifact.get("sha256"):
            return {"status": "mismatch", "level": "P0", "kind": kind, "reasons": ["Artifact SHA-256 does not match."]}
        if artifact.get("size_bytes") is not None and actual_size != artifact.get("size_bytes"):
            return {"status": "mismatch", "level": "P0", "kind": kind, "reasons": ["Artifact byte size does not match."]}
        secret_hits = _secret_hits(artifact_bytes)
        if secret_hits:
            return {"status": "secret_suspected", "level": "P0", "kind": kind,
                    "secret_patterns": secret_hits, "reasons": ["Secret-like value detected in bounded artifact text; value was not emitted."]}
        if kind in {"screenshot", "device_record"} and item.get("redaction_applied") is not True:
            return {"status": "unverified", "level": "P0", "kind": kind,
                    "reasons": ["Artifact hash matches, but redaction_applied is not true."]}
        return {"status": "verified", "level": "P1", "kind": kind,
                "reasons": ["Artifact path is safe and SHA-256/optional size match the current artifact root."]}

    if kind in {"test", "command", "scan", "screenshot", "device_record", "artifact"}:
        return {"status": "unverified", "level": "P0", "kind": kind,
                "reasons": ["Evidence metadata is structurally valid, but no local artifact was provided for hash verification."]}
    return {"status": status, "level": level, "kind": kind, "reasons": reasons or ["No supported provenance check applies."]}


def _scan_string_values(value: Any, path: str = "report") -> List[dict]:
    hits: List[dict] = []
    if isinstance(value, str):
        patterns = _secret_hits(value.encode("utf-8", errors="replace"))
        for pattern in patterns:
            hits.append({"location": path, "pattern": pattern})
    elif isinstance(value, dict):
        for key, child in value.items():
            hits.extend(_scan_string_values(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            hits.extend(_scan_string_values(child, f"{path}[{index}]"))
    return hits


def verify_report(
    report: Any,
    *,
    report_path: Path,
    root: Path,
    artifact_root: Optional[Path] = None,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_evidence: int = DEFAULT_MAX_EVIDENCE,
) -> Dict[str, Any]:
    errors, report_type, _ = _load_l1(report, report_path, root)
    l1_status = "PASSED" if not errors else "FAILED"
    report_revision = None
    if isinstance(report, dict):
        report_revision = report.get("revision") if report_type == "security" else (report.get("evaluation_run") or {}).get("fixture_revision")
    evidence_items = list(_iter_evidence(report, report_type)) if isinstance(report, dict) else []
    evidence_total = len(evidence_items)
    truncated = evidence_total > max_evidence
    if truncated:
        evidence_items = evidence_items[:max_evidence]
    results = []
    for location, evidence in evidence_items:
        checked = _verify_item(evidence, report_revision=report_revision, root=root,
                               artifact_root=artifact_root, max_file_bytes=max_file_bytes,
                               report_type=report_type)
        checked["location"] = location
        if isinstance(evidence, dict) and isinstance(evidence.get("exit_code"), int) and not isinstance(evidence.get("exit_code"), bool):
            checked["recorded_exit_code"] = evidence["exit_code"]
        results.append(checked)

    report_secret_hits = _scan_string_values(report)
    counts = {name: sum(1 for item in results if item["status"] == name)
              for name in ("verified", "unverified", "mismatch", "rejected", "blocked", "secret_suspected")}
    counts["secret_suspected"] += len(report_secret_hits)
    if errors or counts["mismatch"] or counts["rejected"] or counts["secret_suspected"]:
        overall = "FAILED"
    elif not results:
        overall = "NOT_TESTED"
    elif counts["unverified"] or counts["blocked"] or truncated:
        overall = "INCOMPLETE"
    else:
        overall = "VERIFIED"
    return {
        "verification_schema_version": 1,
        "verifier_version": VERIFIER_VERSION,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "report_path": report_path.name,
        "report_sha256": _canonical_report_sha256(report),
        "report_type": report_type,
        "l1_status": l1_status,
        "l1_errors": errors,
        "l2_status": overall,
        "status": overall,
        "revision_source": "worktree",
        "maximum_provenance_level": "P1" if counts["verified"] else "P0",
        "note": (
            "P1 verifies current-worktree content provenance only; it does not prove commit/revision authenticity "
            "or that a referenced test/command/scan succeeded. Recorded exit_code values are declarations, not rerun results. "
            "No commands are executed and no network requests are made."
        ),
        "limits": {
            "max_file_bytes": max_file_bytes, "max_evidence": max_evidence, "truncated": truncated,
            "evidence_total": evidence_total, "evidence_examined": len(results),
        },
        "counts": counts,
        "evidence": results,
        "report_secret_findings": report_secret_hits,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Evaluation or security report JSON")
    parser.add_argument(
        "--root", required=True,
        help="Trusted project/worktree root for evidence paths (Evaluation L1 uses the canonical scenarios bundled with SES).",
    )
    parser.add_argument("--artifact-root", help="Separate trusted root for artifact.path values")
    parser.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES)
    parser.add_argument("--max-evidence", type=int, default=DEFAULT_MAX_EVIDENCE)
    parser.add_argument("--strict", action="store_true", help="Return exit 3 when evidence remains unverified/blocked")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output", help="Write a new verification-result JSON file; existing files are never overwritten")
    args = parser.parse_args(argv)
    if not 1 <= args.max_file_bytes <= 100 * 1024 * 1024 or not 1 <= args.max_evidence <= 10000:
        parser.error("Limits are out of range.")
    report_path = Path(args.report).expanduser().resolve()
    root = Path(args.root).expanduser().resolve()
    artifact_root = Path(args.artifact_root).expanduser().resolve() if args.artifact_root else None
    if not report_path.is_file() or not root.is_dir() or (artifact_root is not None and not artifact_root.is_dir()):
        parser.error("Report and root directories/files must exist.")
    try:
        report = _read_json(report_path)
        result = verify_report(report, report_path=report_path, root=root, artifact_root=artifact_root,
                               max_file_bytes=args.max_file_bytes, max_evidence=args.max_evidence)
        serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            out = Path(args.output).expanduser().resolve()
            if out.exists():
                raise FileExistsError("Refusing to overwrite an existing verification output.")
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(serialized)
        if args.json:
            print(serialized, end="")
        else:
            print(f"Evidence verification: {result['l2_status']} (L2); L1: {result['l1_status']}")
            print("Counts: " + ", ".join(f"{k}={v}" for k, v in result["counts"].items()))
            print(f"Maximum provenance: {result['maximum_provenance_level']} (worktree only; no P2 claim)")
            if result["limits"]["truncated"]:
                print(
                    f"Truncated: examined {result['limits']['evidence_examined']} of "
                    f"{result['limits']['evidence_total']} evidence items; remaining entries were not inspected."
                )
            print(result["note"])
            for item in result["evidence"]:
                exit_note = f" (recorded exit_code={item['recorded_exit_code']}; not rerun)" if "recorded_exit_code" in item else ""
                print(f"{item['location']}: {item['kind']} -> {item['status']}{exit_note}: {'; '.join(item['reasons'])}")
            for error in result["l1_errors"]:
                print("L1: " + error)
        if result["l2_status"] == "FAILED":
            return 1
        if args.strict and result["l2_status"] in {"INCOMPLETE", "NOT_TESTED"}:
            return 3
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"Evidence verification failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
