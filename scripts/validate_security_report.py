#!/usr/bin/env python3
"""Validate SES security audit reports using schema v1 or typed-evidence v2."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, List, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from _evidence import VERIFIABLE_KINDS, validate_evidence_object  # noqa: E402

SEVERITIES = {"critical", "high", "medium", "low", "info"}
VERDICTS = {"verified", "pending_evidence", "disproved"}
COVERAGE = {"planned", "checked", "blocked", "not_applicable"}
VERIFICATION = {"verified", "failed", "not_independent", "not_available"}


def _validate_v1(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return ["Report must be an object with schema_version=1."]
    for key in ("target", "revision", "scope"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{key} must be a non-empty string.")
    coverage = data.get("coverage")
    if not isinstance(coverage, list):
        errors.append("coverage must be an array.")
        coverage = []
    seen_coverage = set()
    for i, item in enumerate(coverage):
        p = f"coverage[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{p} must be an object.")
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"{p}.id must be a non-empty string.")
        elif cid in seen_coverage:
            errors.append(f"Duplicate coverage id: {cid}")
        seen_coverage.add(cid)
        if not isinstance(item.get("area"), str) or not item["area"].strip():
            errors.append(f"{p}.area must be a non-empty string.")
        status = item.get("status")
        if not isinstance(status, str) or status not in COVERAGE:
            errors.append(f"{p}.status is invalid.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or any(not isinstance(x, str) or not x.strip() for x in evidence):
            errors.append(f"{p}.evidence must be an array of non-empty strings.")
        elif status == "checked" and not evidence:
            errors.append(f"{p}.evidence must contain at least one item when status is checked.")
    findings = data.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be an array.")
        findings = []
    seen_findings = set()
    for i, item in enumerate(findings):
        p = f"findings[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{p} must be an object.")
            continue
        fid = item.get("id")
        if not isinstance(fid, str) or not fid.strip():
            errors.append(f"{p}.id must be a non-empty string.")
        elif fid in seen_findings:
            errors.append(f"Duplicate finding id: {fid}")
        seen_findings.add(fid)
        for key in ("title", "component"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f"{p}.{key} must be a non-empty string.")
        verdict = item.get("verdict")
        if not isinstance(verdict, str) or verdict not in VERDICTS:
            errors.append(f"{p}.verdict is invalid.")
        severity = item.get("severity")
        if severity is not None and (not isinstance(severity, str) or severity not in SEVERITIES):
            errors.append(f"{p}.severity is invalid.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"{p}.evidence must be a non-empty array.")
        else:
            for j, ev in enumerate(evidence):
                if not isinstance(ev, dict) or not isinstance(ev.get("path"), str) or not ev.get("path", "").strip() or not isinstance(ev.get("observation"), str) or not ev.get("observation", "").strip():
                    errors.append(f"{p}.evidence[{j}] requires non-empty path and observation.")
        if verdict == "verified":
            for key in ("severity", "impact", "preconditions", "remediation"):
                if not isinstance(item.get(key), str) or not item[key].strip():
                    errors.append(f"{p}.{key} is required for verified findings.")
            iv = item.get("independent_verification")
            iv_status = iv.get("status") if isinstance(iv, dict) else None
            if not isinstance(iv_status, str) or iv_status not in VERIFICATION:
                errors.append(f"{p}.independent_verification.status is required and must be explicit.")
            elif iv_status == "failed":
                errors.append(f"{p} cannot remain verified when independent verification failed; downgrade or resolve the finding.")
        elif verdict == "pending_evidence":
            if "severity" in item:
                errors.append(f"{p} must not assign severity before validation.")
            if not isinstance(item.get("open_question"), str) or not item["open_question"].strip():
                errors.append(f"{p}.open_question is required for pending_evidence findings.")
        elif verdict == "disproved":
            if "severity" in item:
                errors.append(f"{p} must not assign severity to disproved candidates.")
            if not isinstance(item.get("disproof_reason"), str) or not item["disproof_reason"].strip():
                errors.append(f"{p}.disproof_reason is required for disproved candidates.")
    return errors


def _validate_v2(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict) or data.get("schema_version") != 2:
        return ["Report must be an object with schema_version=2."]
    for key in ("target", "revision", "scope"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{key} must be a non-empty string.")
    migration = data.get("migration")
    allow_legacy = isinstance(migration, dict) and migration.get("from_schema_version") == 1 and migration.get("inferred") is True
    for field in ("coverage", "findings"):
        if not isinstance(data.get(field), list):
            errors.append(f"{field} must be an array.")
    coverage = data.get("coverage") if isinstance(data.get("coverage"), list) else []
    seen_coverage = set()
    for i, item in enumerate(coverage):
        prefix = f"coverage[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object.")
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"{prefix}.id must be a non-empty string.")
        elif cid in seen_coverage:
            errors.append(f"Duplicate coverage id: {cid}")
        seen_coverage.add(cid)
        if not isinstance(item.get("area"), str) or not item["area"].strip():
            errors.append(f"{prefix}.area must be a non-empty string.")
        status = item.get("status")
        if status not in COVERAGE:
            errors.append(f"{prefix}.status is invalid.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            errors.append(f"{prefix}.evidence must be an array of typed evidence objects.")
            continue
        typed_kinds = set()
        for j, ev in enumerate(evidence):
            ev_errors, _ = validate_evidence_object(ev, f"{prefix}.evidence[{j}]", allow_legacy=allow_legacy)
            errors.extend(ev_errors)
            if isinstance(ev, dict):
                typed_kinds.add(ev.get("kind"))
        if status == "checked" and (not evidence or (not (typed_kinds & VERIFIABLE_KINDS) and not (allow_legacy and "legacy_text" in typed_kinds))):
            errors.append(f"{prefix}.status=checked requires at least one typed, verifiable evidence item (or an explicitly migrated legacy declaration).")

    findings = data.get("findings") if isinstance(data.get("findings"), list) else []
    seen_findings = set()
    for i, item in enumerate(findings):
        prefix = f"findings[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object.")
            continue
        fid = item.get("id")
        if not isinstance(fid, str) or not fid.strip():
            errors.append(f"{prefix}.id must be a non-empty string.")
        elif fid in seen_findings:
            errors.append(f"Duplicate finding id: {fid}")
        seen_findings.add(fid)
        for key in ("title", "component"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f"{prefix}.{key} must be a non-empty string.")
        verdict = item.get("verdict")
        if verdict not in VERDICTS:
            errors.append(f"{prefix}.verdict is invalid.")
        severity = item.get("severity")
        if severity is not None and severity not in SEVERITIES:
            errors.append(f"{prefix}.severity is invalid.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"{prefix}.evidence must be a non-empty array of typed evidence objects.")
            evidence = []
        evidence_kinds = set()
        for j, ev in enumerate(evidence):
            ev_errors, _ = validate_evidence_object(ev, f"{prefix}.evidence[{j}]", allow_legacy=allow_legacy)
            errors.extend(ev_errors)
            if isinstance(ev, dict):
                evidence_kinds.add(ev.get("kind"))
        if verdict == "verified":
            for key in ("severity", "impact", "preconditions", "remediation"):
                if not isinstance(item.get(key), str) or not item[key].strip():
                    errors.append(f"{prefix}.{key} is required for verified findings.")
            iv = item.get("independent_verification")
            iv_status = iv.get("status") if isinstance(iv, dict) else None
            if iv_status not in {"verified", "not_independent", "not_available"}:
                errors.append(f"{prefix}.independent_verification.status is required and must be explicit.")
            if "source" not in evidence_kinds:
                errors.append(f"{prefix} verified finding requires at least one source evidence item.")
            else:
                for ev in evidence:
                    if isinstance(ev, dict) and ev.get("kind") == "source":
                        if not (ev.get("line_start") and ev.get("line_end") or ev.get("symbol")):
                            errors.append(f"{prefix} source evidence requires a line range or symbol for a verified finding.")
                        target_revision = ev.get("target_revision", data.get("revision"))
                        if target_revision != data.get("revision"):
                            errors.append(f"{prefix} source evidence target_revision must match report revision.")
            if iv_status == "failed":
                errors.append(f"{prefix} cannot remain verified when independent verification failed.")
        elif verdict == "pending_evidence":
            if "severity" in item:
                errors.append(f"{prefix} must not assign severity before validation.")
            if not isinstance(item.get("open_question"), str) or not item["open_question"].strip():
                errors.append(f"{prefix}.open_question is required for pending_evidence findings.")
        elif verdict == "disproved":
            if "severity" in item:
                errors.append(f"{prefix} must not assign severity to disproved candidates.")
            if not isinstance(item.get("disproof_reason"), str) or not item["disproof_reason"].strip():
                errors.append(f"{prefix}.disproof_reason is required for disproved candidates.")
    return errors


def validate_report(data: Any) -> List[str]:
    if isinstance(data, dict) and data.get("schema_version") == 1:
        return _validate_v1(data)
    if isinstance(data, dict) and data.get("schema_version") == 2:
        return _validate_v2(data)
    return ["Report must be an object with schema_version=1 or 2."]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", default=str(Path(__file__).resolve().parents[1] / "templates/security-findings.example.json"))
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.report).read_text(encoding="utf-8"))
        errors = validate_report(data)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"Security report validation failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if errors:
        print("Security report validation: FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Security report validation: PASSED")
    print(f"Schema v{data['schema_version']} | Findings: {len(data['findings'])}; coverage units: {len(data['coverage'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
