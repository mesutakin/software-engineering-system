#!/usr/bin/env python3
"""Convert SES security report v1 to typed-evidence v2 without modifying input."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any, Dict, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))


def _legacy_text(value: Any, note: str = "") -> dict:
    text = value.strip() if isinstance(value, str) and value.strip() else note
    return {"evidence_version": 1, "kind": "legacy_text", "observation": text,
            "migration": {"inferred": True, "source_schema_version": 1}}


def migrate(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Input must be a security report with schema_version=1.")
    if not isinstance(payload.get("coverage"), list) or not isinstance(payload.get("findings"), list):
        raise ValueError("coverage and findings must be arrays.")
    result = dict(payload)
    result["schema_version"] = 2
    new_coverage = []
    for unit in payload["coverage"]:
        if not isinstance(unit, dict) or not isinstance(unit.get("evidence"), list):
            raise ValueError("Every coverage unit must have an evidence array.")
        converted = dict(unit)
        converted["evidence"] = [_legacy_text(value) for value in unit["evidence"] if isinstance(value, str) and value.strip()]
        if not converted["evidence"]:
            converted["evidence"] = [_legacy_text(None, "Migrated from v1: no evidence text was recorded.")]
        new_coverage.append(converted)
    result["coverage"] = new_coverage

    new_findings = []
    for finding in payload["findings"]:
        if not isinstance(finding, dict) or not isinstance(finding.get("evidence"), list):
            raise ValueError("Every finding must have an evidence array.")
        converted = dict(finding)
        converted_evidence = []
        for evidence in finding["evidence"]:
            if not isinstance(evidence, dict) or not isinstance(evidence.get("path"), str) or not evidence.get("path", "").strip():
                raise ValueError(f"Finding {finding.get('id', '<unknown>')} has evidence without a valid path; refusing to invent provenance.")
            if not isinstance(evidence.get("observation"), str) or not evidence["observation"].strip():
                raise ValueError(f"Finding {finding.get('id', '<unknown>')} has evidence without an observation.")
            item = {
                "evidence_version": 1,
                "kind": "source",
                "path": evidence["path"],
                "observation": evidence["observation"],
                "target_revision": payload.get("revision"),
                "migration": {"inferred": True, "source_schema_version": 1},
            }
            location = evidence.get("location")
            if isinstance(location, str) and location.strip():
                item["symbol"] = location
            elif finding.get("verdict") == "verified":
                raise ValueError(f"Verified finding {finding.get('id', '<unknown>')} has no line range or symbol in legacy evidence; refusing to invent one.")
            converted_evidence.append(item)
        if not converted_evidence:
            converted_evidence.append(_legacy_text(None, "Migrated from v1: no evidence was recorded."))
        converted["evidence"] = converted_evidence
        new_findings.append(converted)
    result["findings"] = new_findings
    result["migration"] = {
        "from_schema_version": 1,
        "tool": "migrate_security_report.py",
        "inferred": True,
        "migrated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "note": "Evidence paths and observations were preserved as declarations; migration does not prove file or revision provenance.",
    }
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Existing v1 security report; input is never modified")
    parser.add_argument("--output", required=True, help="New v2 destination; existing files are never overwritten")
    args = parser.parse_args(argv)
    try:
        source = Path(args.input).expanduser().resolve()
        destination = Path(args.output).expanduser().resolve()
        if destination.exists():
            raise FileExistsError("Refusing to overwrite an existing output file.")
        converted = migrate(json.loads(source.read_text(encoding="utf-8")))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(converted, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print(f"Migrated security report v1 -> v2: {destination}")
        print("Legacy coverage remains unverified; inspect all migrated findings before relying on them.")
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
        print(f"Security report migration failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
