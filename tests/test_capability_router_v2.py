from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "scripts"))
import capability_router  # noqa: E402


def entry(name: str = "sql-audit-helper", **overrides):
    value = {
        "id": name,
        "name": name,
        "type": "mcp",
        "compatible_hosts": ["codex"],
        "description": "SQL database injection security audit",
        "task_domains": ["sql", "security", "database"],
        "review_state": "approved-bounded-use",
        "scope": "external-catalog",
        "provenance": {"source_ref": "https://example.org/tool", "version_or_revision": "1.2.3", "complete": True},
        "permissions": ["filesystem-read"],
        "bounded_use_scope": {"purpose": "Read-only SQL injection review", "allowed_task_domains": ["sql", "security"], "allowed_paths": ["src/**"]},
        "dependencies": {"binaries": [], "environment": []},
    }
    value.update(overrides)
    return value


class CapabilityRouterV2Tests(unittest.TestCase):
    def test_approved_bounded_candidate_is_eligible_but_unreviewed_high_score_is_review_only(self):
        approved = entry()
        unreviewed = entry("sql-security-super-helper", review_state="unreviewed")
        result = capability_router.route_candidates("SQL injection security audit", [approved, unreviewed], "codex")
        self.assertEqual([x["name"] for x in result["eligible_candidates"]], ["sql-audit-helper"])
        self.assertEqual([x["name"] for x in result["review_only_candidates"]], ["sql-security-super-helper"])
        self.assertGreater(result["review_only_candidates"][0]["relevance_score"], 0)
        self.assertEqual(result["summary"]["eligible_count"], 1)
        self.assertEqual(result["summary"]["review_only_count"], 1)

    def test_rejected_candidate_is_excluded_even_when_relevant(self):
        result = capability_router.route_candidates(
            "SQL injection security audit", [entry(review_state="rejected")], "codex"
        )
        self.assertEqual(result["eligible_candidates"], [])
        self.assertEqual(result["review_only_candidates"], [])
        self.assertEqual(result["summary"]["excluded_rejected_count"], 1)

    def test_permission_outside_default_policy_requires_approval(self):
        candidate = entry(permissions=["filesystem-read", "process-execution"])
        result = capability_router.route_candidates("SQL security audit", [candidate], "codex")
        found = result["review_only_candidates"][0]
        self.assertEqual(found["eligibility_status"], "NEEDS_APPROVAL")
        self.assertEqual(found["requires_approval_permissions"], ["process-execution"])

    def test_dependencies_are_review_only_until_checked_and_missing_binary_is_ineligible(self):
        candidate = entry(dependencies={"binaries": ["ses-nonexistent-binary-xyz"], "environment": []})
        before = capability_router.route_candidates("SQL security audit", [candidate], "codex")
        self.assertEqual(before["review_only_candidates"][0]["eligibility_status"], "REQUIRES_MANUAL_REVIEW")
        after = capability_router.route_candidates("SQL security audit", [candidate], "codex", check_dependencies=True)
        self.assertEqual(after["ineligible_candidates"][0]["eligibility_status"], "INELIGIBLE")
        self.assertEqual(after["ineligible_candidates"][0]["unresolved_dependencies"], ["binary:ses-nonexistent-binary-xyz"])

    def test_v1_catalog_is_never_auto_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps({"schema_version": 1, "capabilities": [{
                "id": "legacy-skill", "name": "SQL Security Helper", "type": "skill",
                "platform": ["codex"], "description": "SQL security audit", "review_state": "approved-bounded-use",
                "source_ref": "https://example.org", "version_or_revision": "1.0", "permissions": ["filesystem-read"]
            }]}), encoding="utf-8")
            candidates = capability_router.read_catalog(str(path))
        result = capability_router.route_candidates("SQL security audit", candidates, "codex")
        self.assertEqual(result["eligible_candidates"], [])
        self.assertEqual(result["review_only_candidates"][0]["eligibility_status"], "REQUIRES_MANUAL_REVIEW")

    def test_duplicate_names_cannot_be_auto_eligible(self):
        result = capability_router.route_candidates("SQL security audit", [entry(), entry("sql-audit-helper")], "codex")
        self.assertEqual(result["eligible_candidates"], [])
        self.assertEqual(len(result["review_only_candidates"]), 2)
        self.assertTrue(all(item["duplicate_name"] for item in result["review_only_candidates"]))

    def test_deepseek_is_not_a_host_platform(self):
        with self.assertRaises(ValueError):
            capability_router.route_candidates("SQL security", [entry()], "deepseek")

    def test_unavailable_unknown_host_uses_manual_fallback(self):
        result = capability_router.route_candidates("SQL security", [entry()], "other")
        self.assertEqual(result["eligible_candidates"], [])
        self.assertIsNotNone(result["manual_fallback"])

    def test_v2_catalog_rejects_unhashable_or_duplicate_host_entries_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            payload = {"schema_version": 2, "capabilities": [entry(compatible_hosts=[{"bad": "value"}])]}
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                capability_router.read_catalog(str(path))

    def test_discovery_reports_shared_compatible_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / ".agents" / "skills" / "sample-skill"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: sample-skill\ndescription: SQL security review helper\n---\n# Skill\n",
                encoding="utf-8",
            )
            result = capability_router.discover(root, True)
        item = next(x for x in result["capabilities"] if x["name"] == "sample-skill")
        self.assertIn("antigravity", item["compatible_hosts"])
        self.assertIn("codex", item["compatible_hosts"])
        self.assertIn("cursor", item["compatible_hosts"])
        routed = capability_router.route_candidates("SQL security review", [item], "codex", discovery_coverage=result["discovery_coverage"])
        self.assertEqual(routed["review_only_candidates"][0]["eligibility_status"], "REQUIRES_MANUAL_REVIEW")


if __name__ == "__main__":
    unittest.main()
