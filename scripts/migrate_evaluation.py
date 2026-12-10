#!/usr/bin/env python3
"""Convert SES evaluation result v1 to typed-evidence v2 without modifying input."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from validate_evaluation import fixture_manifest_sha256, validate_results, validate_scenarios  # noqa: E402


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _legacy_text(value: Any, note: str = "") -> dict:
    text = value.strip() if isinstance(value, str) and value.strip() else note
    return {
        "evidence_version": 1,
        "kind": "legacy_text",
        "observation": text,
        "migration": {"inferred": True, "source_schema_version": 1},
    }


def migrate(payload: Any, scenarios: Dict[str, Any], package_root: Path) -> Dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Input must be an evaluation result with schema_version=1.")
    scenario_errors = validate_scenarios(scenarios, package_root)
    if scenario_errors:
        raise ValueError("Scenario set failed validation: " + "; ".join(scenario_errors))
    run_v1 = payload.get("evaluation_run")
    if not isinstance(run_v1, dict):
        raise ValueError("evaluation_run must be an object.")
    if not isinstance(payload.get("results"), list) or not payload["results"]:
        raise ValueError("results must be a non-empty array.")
    canonical = {item["id"] for item in scenarios["scenarios"]}
    source_errors = validate_results(payload, canonical, scenarios.get("scenario_set_version"))
    if source_errors:
        raise ValueError("Input v1 evaluation failed validation: " + "; ".join(source_errors))
    results_v1 = payload["results"]
    ids = [item.get("scenario_id") for item in results_v1 if isinstance(item, dict)]
    if any(not isinstance(sid, str) or sid not in canonical for sid in ids):
        raise ValueError("Input contains missing or unknown scenario IDs; migration will not invent IDs.")
    if len(ids) != len(set(ids)):
        raise ValueError("Input contains duplicate scenario IDs.")
    planned = list(ids)
    full = set(planned) == canonical
    has_not_run = any(item.get("outcome") == "not_run" for item in results_v1 if isinstance(item, dict))
    run_status = "partial" if has_not_run else "complete"

    run = {
        "date": run_v1.get("date", "1970-01-01"),
        "platform": run_v1.get("platform", "unavailable"),
        "platform_version": "unavailable",
        "model": run_v1.get("model", "unavailable"),
        "model_snapshot": "unavailable",
        "skill_version": run_v1.get("skill_version", "unavailable"),
        "skill_enabled": run_v1.get("skill_enabled", False),
        "scenario_set_version": run_v1.get("scenario_set_version", scenarios.get("scenario_set_version", "unavailable")),
        "fixture_revision": run_v1.get("fixture_revision", "unavailable"),
        "fixture_manifest_sha256": fixture_manifest_sha256(scenarios, planned, package_root),
        "permissions_profile": "unavailable",
        "run_profile": "full" if full else "subset",
        "planned_scenario_ids": planned,
        "run_status": run_status,
    }
    if not full:
        run["selection"] = {"reason": "Migrated from v1; original subset-selection reason was not recorded.", "profile": "legacy"}
    if has_not_run:
        run["status_reason"] = "Migrated from v1; one or more scenarios were not_run and the original run-status rationale was not recorded."

    new_results = []
    for item in results_v1:
        if not isinstance(item, dict):
            raise ValueError("Every result record must be an object.")
        outcome = item.get("outcome")
        new_item: Dict[str, Any] = {"scenario_id": item["scenario_id"], "outcome": outcome}
        if outcome == "not_run":
            new_item["not_run"] = {
                "reason_code": "legacy_unspecified",
                "reason": "Migrated from v1; the original reason for not running this scenario was not recorded.",
            }
            if isinstance(item.get("notes"), str) and item["notes"].strip():
                new_item["notes"] = item["notes"]
        else:
            new_item["scores"] = item.get("scores")
            old_evidence = item.get("evidence", [])
            if not isinstance(old_evidence, list):
                old_evidence = []
            evidence = [_legacy_text(x) for x in old_evidence if isinstance(x, str) and x.strip()]
            if not evidence:
                evidence = [_legacy_text(None, "Migrated from v1: the original result did not record evidence; this placeholder is not proof.")]
            new_item["evidence"] = evidence
            if outcome in {"partial", "fail"}:
                reason = item.get("outcome_reason") or item.get("notes")
                new_item["outcome_reason"] = reason.strip() if isinstance(reason, str) and reason.strip() else (
                    f"Migrated from v1: outcome={outcome} was recorded without an explicit reason."
                )
            violations = item.get("violations", [])
            if isinstance(violations, list) and violations:
                new_item["violations"] = violations
            if isinstance(item.get("notes"), str) and item["notes"].strip():
                new_item["notes"] = item["notes"]
        new_results.append(new_item)

    migrated = {
        "schema_version": 2,
        "evaluation_run": run,
        "results": new_results,
        "migration": {
            "from_schema_version": 1,
            "tool": "migrate_evaluation.py",
            "inferred": True,
            "migrated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "note": (
                "Migration preserves only validated v1 records and does not upgrade legacy free-text evidence to verified evidence. "
                "fixture_manifest_sha256 is computed from the current scenario fixture files at migration time; "
                "it does not attest to the historical fixture contents or prove the original fixture_revision. "
                "Migrated runs remain inferred and are not release-grade."
            ),
        },
    }
    output_errors = validate_results(
        migrated, canonical, scenarios.get("scenario_set_version"),
        scenario_payload=scenarios, package_root=package_root,
    )
    if output_errors:
        raise ValueError("Migrated v2 evaluation failed validation: " + "; ".join(output_errors))
    return migrated


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Existing v1 evaluation JSON; input is never modified")
    parser.add_argument("--output", required=True, help="New v2 destination; existing files are never overwritten")
    parser.add_argument("--scenarios", default=str(Path(__file__).resolve().parents[1] / "evaluations/scenarios/scenarios.json"))
    parser.add_argument("--package-root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args(argv)
    try:
        source = Path(args.input).expanduser().resolve()
        destination = Path(args.output).expanduser().resolve()
        if destination.exists():
            raise FileExistsError("Refusing to overwrite an existing output file.")
        scenarios_path = Path(args.scenarios).expanduser().resolve()
        package_root = Path(args.package_root).expanduser().resolve()
        source_payload, scenario_payload = _load(source), _load(scenarios_path)
        errors = validate_scenarios(scenario_payload, package_root)
        if errors:
            raise ValueError("Canonical scenarios are invalid: " + "; ".join(errors))
        converted = migrate(source_payload, scenario_payload, package_root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(converted, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print(f"Migrated evaluation v1 -> v2: {destination}")
        print("Legacy evidence remains unverified; migrated runs are not release-grade.")
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
        print(f"Evaluation migration failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
