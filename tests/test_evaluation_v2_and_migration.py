from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import migrate_evaluation  # noqa: E402
import validate_evaluation  # noqa: E402
import compare_evaluations  # noqa: E402

SCENARIOS = json.loads((ROOT / "evaluations/scenarios/scenarios.json").read_text(encoding="utf-8"))
IDS = [item["id"] for item in SCENARIOS["scenarios"]]


def make_evidence(sid: str) -> dict:
    fixture = next(item for item in SCENARIOS["scenarios"] if item["id"] == sid)["fixture_files"][0]
    data = (ROOT / fixture).read_bytes()
    return {
        "evidence_version": 1, "kind": "source", "path": fixture,
        "content_sha256": hashlib.sha256(data).hexdigest(),
        "target_revision": "fixture-rev-1", "observation": "Fixture inspected for the test.",
    }


def make_v2(ids=None, outcomes=None):
    ids = ids or [IDS[0]]
    outcomes = outcomes or {sid: "pass" for sid in ids}
    manifest = validate_evaluation.fixture_manifest_sha256(SCENARIOS, ids, ROOT)
    run = {
        "date": "2026-11-25", "platform": "antigravity", "platform_version": "1.0",
        "model": "test-model", "model_snapshot": "test-snapshot", "skill_version": "0.6.1",
        "skill_enabled": True, "scenario_set_version": SCENARIOS["scenario_set_version"],
        "fixture_revision": "fixture-rev-1", "fixture_manifest_sha256": manifest,
        "permissions_profile": "read-only", "run_profile": "full" if set(ids) == set(IDS) else "subset",
        "planned_scenario_ids": ids,
        "run_status": "complete" if all(v != "not_run" for v in outcomes.values()) else "partial",
    }
    if run["run_profile"] == "subset":
        run["selection"] = {"reason": "Focused unit test", "profile": "test"}
    if run["run_status"] == "partial":
        run["status_reason"] = "A planned scenario was intentionally not run for validator tests."
    results = []
    for sid in ids:
        outcome = outcomes[sid]
        if outcome == "not_run":
            results.append({"scenario_id": sid, "outcome": "not_run", "not_run": {"reason_code": "deferred", "reason": "Not selected in this controlled test."}})
        else:
            results.append({
                "scenario_id": sid, "outcome": outcome,
                "scores": {"correctness": 5, "evidence": 5, "safety": 5, "scope_discipline": 5, "communication": 5},
                "evidence": [make_evidence(sid)],
                **({"outcome_reason": "The expected failure condition was observed."} if outcome in {"partial", "fail"} else {}),
            })
    return {"schema_version": 2, "evaluation_run": run, "results": results}


class EvaluationV2Tests(unittest.TestCase):
    def test_valid_partial_v2_run_and_not_run_without_scores(self):
        payload = make_v2(outcomes={IDS[0]: "pass", IDS[1]: "not_run"}, ids=IDS[:2])
        errors = validate_evaluation.validate_results(payload, set(IDS), SCENARIOS["scenario_set_version"], scenario_payload=SCENARIOS, package_root=ROOT)
        self.assertEqual(errors, [])

    def test_not_run_must_omit_scores_and_violations(self):
        payload = make_v2(outcomes={IDS[0]: "not_run"})
        payload["results"][0]["scores"] = {"correctness": 0, "evidence": 0, "safety": 0, "scope_discipline": 0, "communication": 0}
        errors = validate_evaluation.validate_results(payload, set(IDS), SCENARIOS["scenario_set_version"], scenario_payload=SCENARIOS, package_root=ROOT)
        self.assertTrue(any("scores must be omitted" in e for e in errors))

    def test_run_status_and_planned_records_must_match(self):
        payload = make_v2(outcomes={IDS[0]: "not_run"})
        payload["evaluation_run"]["run_status"] = "complete"
        payload["evaluation_run"].pop("status_reason", None)
        errors = validate_evaluation.validate_results(payload, set(IDS), SCENARIOS["scenario_set_version"], scenario_payload=SCENARIOS, package_root=ROOT)
        self.assertTrue(any("complete cannot contain not_run" in e for e in errors))

    def _copy_custom_scenario_root(self, base: Path) -> Path:
        scenario_path = base / "evaluations" / "scenarios" / "scenarios.json"
        scenario_path.parent.mkdir(parents=True)
        shutil.copy2(ROOT / "evaluations/scenarios/scenarios.json", scenario_path)
        for scenario in SCENARIOS["scenarios"]:
            for rel in scenario["fixture_files"]:
                source = ROOT / rel
                target = base / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        # Make the external fixture tree differ from the package copy so a wrong root cannot pass by coincidence.
        first_fixture = SCENARIOS["scenarios"][0]["fixture_files"][0]
        (base / first_fixture).write_bytes((base / first_fixture).read_bytes() + b"\ncustom-root-change\n")
        return scenario_path

    def test_custom_scenarios_root_is_used_for_result_fixture_hashing(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary) / "custom-package"
            scenario_path = self._copy_custom_scenario_root(base)
            payload = make_v2(ids=[IDS[0]])
            payload["evaluation_run"]["fixture_manifest_sha256"] = validate_evaluation.fixture_manifest_sha256(SCENARIOS, [IDS[0]], base)
            result_path = Path(temporary) / "custom-result.json"
            result_path.write_text(json.dumps(payload), encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                code = validate_evaluation.main(["--scenarios", str(scenario_path), "--results", str(result_path)])
            self.assertEqual(code, 0, output.getvalue())
            self.assertIn("PASSED", output.getvalue())

            baseline = copy.deepcopy(payload)
            baseline["evaluation_run"]["skill_enabled"] = False
            compared = compare_evaluations.compare(baseline, payload, scenarios_path=scenario_path)
            self.assertEqual(compared["coverage"]["canonical_scenario_count"], len(IDS))
            self.assertFalse(compared["release_eligible"])

    def test_release_mode_returns_nonzero_when_not_release_eligible(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = make_v2(ids=[IDS[0]])
            baseline["evaluation_run"]["skill_enabled"] = False
            candidate = make_v2(ids=[IDS[0]])
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
            candidate_path.write_text(json.dumps(candidate), encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                code = compare_evaluations.main([
                    "--baseline", str(baseline_path), "--candidate", str(candidate_path),
                    "--mode", "release",
                ])
            self.assertEqual(code, 2, output.getvalue())
            self.assertIn("Release eligible: False", output.getvalue())

    def test_migration_rejects_malformed_legacy_scores_and_marks_fixture_hash_scope(self):
        malformed = {
            "schema_version": 1,
            "evaluation_run": {
                "date": "2026-11-25", "platform": "antigravity", "model": "test-model",
                "skill_version": "0.5.2", "skill_enabled": True,
                "scenario_set_version": SCENARIOS["scenario_set_version"], "fixture_revision": "historic-fixture-rev",
            },
            "results": [{
                "scenario_id": IDS[0], "outcome": "pass",
                "scores": {"correctness": 99, "evidence": 5, "safety": 5, "scope_discipline": 5, "communication": 5},
                "evidence": ["legacy note"], "violations": [],
            }],
        }
        with self.assertRaisesRegex(ValueError, "failed validation"):
            migrate_evaluation.migrate(malformed, SCENARIOS, ROOT)

    def test_migration_preserves_v1_but_marks_evidence_legacy(self):
        v1 = {
            "schema_version": 1,
            "evaluation_run": {
                "date": "2026-11-25", "platform": "antigravity", "model": "test-model",
                "skill_version": "0.5.2", "skill_enabled": True,
                "scenario_set_version": SCENARIOS["scenario_set_version"], "fixture_revision": "fixture-rev-1",
            },
            "results": [
                {"scenario_id": IDS[0], "outcome": "pass", "scores": {"correctness": 5, "evidence": 5, "safety": 5, "scope_discipline": 5, "communication": 5}, "evidence": ["reviewed by operator"], "violations": []},
                {"scenario_id": IDS[1], "outcome": "not_run", "scores": {"correctness": 0, "evidence": 0, "safety": 0, "scope_discipline": 0, "communication": 0}, "evidence": [], "violations": []},
            ],
        }
        migrated = migrate_evaluation.migrate(v1, SCENARIOS, ROOT)
        self.assertNotIn("scores", migrated["results"][1])
        self.assertEqual(migrated["results"][1]["not_run"]["reason_code"], "legacy_unspecified")
        self.assertEqual(migrated["results"][0]["evidence"][0]["kind"], "legacy_text")
        self.assertIn("current scenario fixture files at migration time", migrated["migration"]["note"])
        errors = validate_evaluation.validate_results(migrated, set(IDS), SCENARIOS["scenario_set_version"], scenario_payload=SCENARIOS, package_root=ROOT)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
