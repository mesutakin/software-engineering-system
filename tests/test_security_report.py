import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_security_report", ROOT / "scripts/validate_security_report.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SecurityReportValidationTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((ROOT / "templates/security-findings.example.json").read_text(encoding="utf-8"))

    def test_shipped_example_is_valid(self):
        self.assertEqual([], module.validate_report(self.report))

    def test_pending_evidence_cannot_have_severity(self):
        data = json.loads(json.dumps(self.report))
        data["findings"][1]["severity"] = "high"
        self.assertTrue(any("must not assign severity" in x for x in module.validate_report(data)))

    def test_verified_requires_independent_verification_status(self):
        data = json.loads(json.dumps(self.report))
        data["findings"][0].pop("independent_verification")
        self.assertTrue(any("independent_verification.status" in x for x in module.validate_report(data)))

    def test_verified_requires_evidence(self):
        data = json.loads(json.dumps(self.report))
        data["findings"][0]["evidence"] = []
        self.assertTrue(any("non-empty array" in x for x in module.validate_report(data)))

    def test_disproved_requires_reason_and_no_severity(self):
        data = json.loads(json.dumps(self.report))
        item = dict(data["findings"][1])
        item["id"] = "SEC-003"
        item["verdict"] = "disproved"
        item["disproof_reason"] = "The route is not reachable under supported configuration."
        item.pop("open_question", None)
        data["findings"].append(item)
        self.assertEqual([], module.validate_report(data))
        item["severity"] = "medium"
        self.assertTrue(any("must not assign severity" in x for x in module.validate_report(data)))

    def test_duplicate_finding_ids_are_rejected(self):
        data = json.loads(json.dumps(self.report))
        data["findings"].append(dict(data["findings"][0]))
        self.assertTrue(any("Duplicate finding id" in x for x in module.validate_report(data)))

    def test_coverage_status_is_validated(self):
        data = json.loads(json.dumps(self.report))
        data["coverage"][0]["status"] = "maybe"
        self.assertTrue(any("status is invalid" in x for x in module.validate_report(data)))

    def test_planned_coverage_status_is_allowed(self):
        data = json.loads(json.dumps(self.report))
        data["coverage"][0]["status"] = "planned"
        self.assertEqual([], module.validate_report(data))

    def test_malformed_enum_types_return_validation_errors(self):
        data = json.loads(json.dumps(self.report))
        data["coverage"][0]["status"] = []
        data["findings"][0]["verdict"] = {}
        data["findings"][0]["severity"] = []
        errors = module.validate_report(data)
        self.assertTrue(any("status is invalid" in x for x in errors))
        self.assertTrue(any("verdict is invalid" in x for x in errors))
        self.assertTrue(any("severity is invalid" in x for x in errors))

    def test_verified_finding_cannot_have_failed_independent_verification(self):
        data = json.loads(json.dumps(self.report))
        data["findings"][0]["independent_verification"]["status"] = "failed"
        self.assertTrue(any("independent verification failed" in x for x in module.validate_report(data)))

    def test_verified_requires_remediation_and_impact(self):
        data = json.loads(json.dumps(self.report))
        data["findings"][0].pop("remediation")
        self.assertTrue(any("remediation is required" in x for x in module.validate_report(data)))

    def test_checked_coverage_requires_non_empty_evidence(self):
        data = json.loads(json.dumps(self.report))
        checked = next(item for item in data["coverage"] if item["status"] == "checked")
        checked["evidence"] = []
        self.assertTrue(any("when status is checked" in error for error in module.validate_report(data)))

    def test_checked_coverage_rejects_blank_evidence(self):
        data = json.loads(json.dumps(self.report))
        checked = next(item for item in data["coverage"] if item["status"] == "checked")
        checked["evidence"] = ["  "]
        self.assertTrue(any("non-empty strings" in error for error in module.validate_report(data)))
