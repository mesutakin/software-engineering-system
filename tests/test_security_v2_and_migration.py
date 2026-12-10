from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import migrate_security_report  # noqa: E402
import validate_security_report  # noqa: E402


class SecurityV2Tests(unittest.TestCase):
    def _report(self):
        return {
            "schema_version": 2, "target": "ses", "revision": "worktree-r1", "scope": "validator tests",
            "coverage": [{"id": "C1", "area": "source", "status": "checked", "evidence": [{
                "evidence_version": 1, "kind": "source", "path": "scripts/verify_evidence.py",
                "symbol": "main", "target_revision": "worktree-r1", "observation": "CLI entry inspected.",
            }]}],
            "findings": [{
                "id": "F1", "verdict": "verified", "title": "Test finding", "component": "test module",
                "severity": "low", "impact": "No production impact.", "preconditions": "Test only.",
                "remediation": "Remove test finding.",
                "evidence": [{"evidence_version": 1, "kind": "source", "path": "scripts/verify_evidence.py",
                    "symbol": "main", "target_revision": "worktree-r1", "observation": "Source entry found."}],
                "independent_verification": {"status": "not_available"},
            }],
        }

    def test_valid_v2_report(self):
        self.assertEqual(validate_security_report.validate_report(self._report()), [])

    def test_checked_coverage_rejects_legacy_without_migration(self):
        data = self._report()
        data["coverage"][0]["evidence"] = [{"evidence_version": 1, "kind": "legacy_text", "observation": "checked"}]
        errors = validate_security_report.validate_report(data)
        self.assertTrue(any("checked requires" in e for e in errors))

    def test_v1_migration_keeps_legacy_coverage_unverified(self):
        legacy = json.loads((ROOT / "templates/security-findings.example.json").read_text(encoding="utf-8"))
        migrated = migrate_security_report.migrate(legacy)
        self.assertEqual(migrated["schema_version"], 2)
        self.assertEqual(migrated["coverage"][0]["evidence"][0]["kind"], "legacy_text")
        self.assertEqual(migrated["findings"][0]["evidence"][0]["kind"], "source")
        self.assertEqual(validate_security_report.validate_report(migrated), [])


if __name__ == "__main__":
    unittest.main()
