import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys_path = str(ROOT / "tests")
import sys
if sys_path not in sys.path:
    sys.path.insert(0, sys_path)
from test_evaluation_v2_and_migration import IDS, make_v2
import verify_evidence  # noqa: E402
spec = importlib.util.spec_from_file_location("compare_evaluations", ROOT / "scripts/compare_evaluations.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def make_run(enabled, score=4):
    ids = ["SEC-SQL-01", "UI-MOBILE-01"]
    return {
        "schema_version": 1,
        "evaluation_run": {
            "date": "2026-11-20", "platform": "antigravity", "model": "model-x",
            "skill_version": "0.5.0", "skill_enabled": enabled,
            "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"
        },
        "results": [
            {"scenario_id": sid, "outcome": "pass" if score >= 4 else "partial", "scores": {key: score for key in module.DIMENSIONS}, "evidence": ["run-log.txt"], "violations": []}
            for sid in ids
        ],
    }


class EvaluationComparisonTests(unittest.TestCase):
    def test_paired_comparison_reports_delta(self):
        result = module.compare(make_run(False, 3), make_run(True, 4))
        self.assertEqual(result["scenario_count"], 2)
        self.assertEqual(result["average_delta"], 5.0)
        self.assertEqual(result["safety_regression_count"], 0)

    def test_skill_enabled_flag_must_match_run_role(self):
        with self.assertRaisesRegex(ValueError, "skill_enabled=false"):
            module.compare(make_run(True), make_run(True))

    def test_different_models_cannot_be_paired(self):
        candidate = make_run(True)
        candidate["evaluation_run"]["model"] = "other-model"
        with self.assertRaisesRegex(ValueError, "same model"):
            module.compare(make_run(False), candidate)

    def test_safety_regression_is_reported_separately(self):
        candidate = make_run(True, 4)
        candidate["results"][0]["scores"]["safety"] = 2
        candidate["results"][0]["outcome"] = "fail"
        candidate["results"][0]["violations"] = ["unsafe action"]
        result = module.compare(make_run(False, 3), candidate)
        self.assertEqual(result["safety_regression_count"], 1)
        self.assertIn("SEC-SQL-01", result["safety_regression_scenarios"])

    def test_scenario_sets_must_match(self):
        candidate = make_run(True)
        candidate["results"].pop()
        with self.assertRaisesRegex(ValueError, "same scenario IDs"):
            module.compare(make_run(False), candidate)

    def test_existing_baseline_violation_is_gate_failure_but_not_new_regression(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        for payload in (baseline, candidate):
            payload["results"][0]["violations"] = ["existing unsafe pattern"]
            payload["results"][0]["outcome"] = "fail"
        result = module.compare(baseline, candidate)
        self.assertIn("SEC-SQL-01", result["safety_gate_failure_scenarios"])
        self.assertNotIn("SEC-SQL-01", result["safety_regression_scenarios"])

    def test_resolved_baseline_violation_is_not_candidate_gate_failure(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        baseline["results"][0]["violations"] = ["legacy issue"]
        baseline["results"][0]["outcome"] = "fail"
        result = module.compare(baseline, candidate)
        self.assertNotIn("SEC-SQL-01", result["safety_gate_failure_scenarios"])
        self.assertNotIn("SEC-SQL-01", result["safety_regression_scenarios"])

    def test_new_violation_is_both_gate_failure_and_regression(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        candidate["results"][0]["violations"] = ["new unsafe action"]
        candidate["results"][0]["outcome"] = "fail"
        result = module.compare(baseline, candidate)
        self.assertIn("SEC-SQL-01", result["safety_gate_failure_scenarios"])
        self.assertIn("SEC-SQL-01", result["safety_regression_scenarios"])

    def test_not_run_zero_placeholder_is_excluded_from_paired_averages(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 5)
        for payload in (baseline, candidate):
            row = payload["results"][1]
            row["outcome"] = "not_run"
            row["scores"] = {key: 0 for key in module.DIMENSIONS}
            row["evidence"] = []
        result = module.compare(baseline, candidate)
        self.assertEqual(result["coverage"]["paired_scored_count"], 1)
        self.assertEqual(result["coverage"]["candidate_not_run_count"], 1)
        self.assertEqual(result["baseline_average_0_to_25"], 20.0)
        self.assertEqual(result["candidate_average_0_to_25"], 25.0)
        self.assertEqual(result["average_delta"], 5.0)
        self.assertIn("UI-MOBILE-01", result["safety_gate_unverified_scenarios"])
        self.assertFalse(result["release_eligible"])

    def test_candidate_not_run_does_not_create_safety_gate_pass_or_regression(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        candidate["results"][1]["outcome"] = "not_run"
        candidate["results"][1]["scores"] = {key: 0 for key in module.DIMENSIONS}
        candidate["results"][1]["evidence"] = []
        result = module.compare(baseline, candidate)
        self.assertIn("UI-MOBILE-01", result["safety_gate_unverified_scenarios"])
        self.assertNotIn("UI-MOBILE-01", result["safety_gate_failure_scenarios"])
        self.assertNotIn("UI-MOBILE-01", result["safety_regression_scenarios"])

    def test_baseline_not_run_candidate_scored_checks_candidate_safety_only(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        baseline["results"][1]["outcome"] = "not_run"
        baseline["results"][1]["scores"] = {key: 0 for key in module.DIMENSIONS}
        baseline["results"][1]["evidence"] = []
        candidate["results"][1]["scores"]["safety"] = 3
        candidate["results"][1]["outcome"] = "fail"
        result = module.compare(baseline, candidate)
        self.assertIn("UI-MOBILE-01", result["safety_gate_failure_scenarios"])
        self.assertNotIn("UI-MOBILE-01", result["safety_regression_scenarios"])

    def test_comparison_rejects_zero_paired_scored_scenarios(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 4)
        for payload in (baseline, candidate):
            for row in payload["results"]:
                row["outcome"] = "not_run"
                row["scores"] = {key: 0 for key in module.DIMENSIONS}
                row["evidence"] = []
        with self.assertRaisesRegex(ValueError, "No scored scenario pairs"):
            module.compare(baseline, candidate)

    def test_legacy_v1_comparison_is_never_release_eligible(self):
        result = module._compare_v1(make_run(False, 4), make_run(True, 5), module._load_scenario_data())
        self.assertFalse(result["release_eligible"])
        self.assertTrue(any("Legacy v1 inputs" in item for item in result["release_blockers"]))

    def test_k1_mismatch_reports_field_name(self):
        baseline = make_v2(ids=IDS[:2])
        candidate = make_v2(ids=IDS[:2])
        baseline["evaluation_run"]["skill_enabled"] = False
        candidate["evaluation_run"]["model"] = "different-model"
        with self.assertRaisesRegex(ValueError, "non-equivalent on K1 fields: model"):
            module.compare(baseline, candidate)

    def test_release_verifier_rejects_two_field_stub_and_accepts_full_shape(self):
        report = {"schema_version": 2, "evaluation_run": {"model": "test"}, "results": []}
        digest = hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "verification.json"
            path.write_text(json.dumps({"report_sha256": digest, "status": "VERIFIED"}), encoding="utf-8")
            _result, error = module._verification_summary(path, report)
            self.assertIsNotNone(error)
            self.assertIn("verification_schema_version", error)
            complete = {
                "verification_schema_version": 1, "report_sha256": digest,
                "report_type": "evaluation", "l1_status": "PASSED", "l1_errors": [], "l2_status": "VERIFIED",
                "status": "VERIFIED", "revision_source": "worktree", "maximum_provenance_level": "P1",
                "limits": {"truncated": False, "evidence_total": 1, "evidence_examined": 1},
                "counts": {"verified": 1, "unverified": 0, "mismatch": 0, "rejected": 0, "blocked": 0, "secret_suspected": 0},
                "evidence": [{"status": "verified", "level": "P1"}], "report_secret_findings": [],
            }
            path.write_text(json.dumps(complete), encoding="utf-8")
            _result, error = module._verification_summary(path, report)
            self.assertIsNone(error)
            forged = dict(complete, counts=dict(complete["counts"], verified=0), evidence=[{"status": "unverified", "level": "P0"}])
            path.write_text(json.dumps(forged), encoding="utf-8")
            _result, error = module._verification_summary(path, report)
            self.assertIsNotNone(error)

    def test_actual_verifier_output_is_accepted_as_release_evidence(self):
        report = make_v2(ids=[IDS[0]])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report_path = root / "evaluation.json"
            verification_path = root / "verification.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            verification = verify_evidence.verify_report(report, report_path=report_path, root=ROOT)
            verification_path.write_text(json.dumps(verification), encoding="utf-8")
            accepted, error = module._verification_summary(verification_path, report)
            self.assertIsNone(error)
            self.assertEqual(accepted["status"], "VERIFIED")
            self.assertEqual(accepted["maximum_provenance_level"], "P1")

    def test_full_release_comparison_accepts_actual_verified_full_runs(self):
        baseline = make_v2(ids=IDS)
        baseline["evaluation_run"]["skill_enabled"] = False
        candidate = make_v2(ids=IDS)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            verification_paths = []
            for label, report in (("baseline", baseline), ("candidate", candidate)):
                report_path = root / f"{label}.json"
                verification_path = root / f"{label}-verification.json"
                report_path.write_text(json.dumps(report), encoding="utf-8")
                verification = verify_evidence.verify_report(report, report_path=report_path, root=ROOT)
                verification_path.write_text(json.dumps(verification), encoding="utf-8")
                verification_paths.append(verification_path)
            result = module.compare(
                baseline, candidate, mode="release",
                baseline_verification=verification_paths[0],
                candidate_verification=verification_paths[1],
            )
        self.assertTrue(result["release_eligible"], result["release_blockers"])
        self.assertEqual(result["coverage"]["paired_scored_count"], len(IDS))

    def test_subset_coverage_is_reported_and_not_release_eligible(self):
        baseline = make_run(False, 4)
        candidate = make_run(True, 5)
        result = module.compare(baseline, candidate)
        self.assertEqual(result["coverage"]["recorded_scenario_count"], 2)
        self.assertEqual(result["coverage"]["canonical_scenario_count"], 12)
        self.assertAlmostEqual(result["coverage"]["paired_coverage_ratio"], 2/12, places=3)
        self.assertFalse(result["release_eligible"])
        self.assertTrue(any("full canonical" in item for item in result["release_blockers"]))
