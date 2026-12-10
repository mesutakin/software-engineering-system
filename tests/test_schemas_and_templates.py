from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import capability_router  # noqa: E402
import validate_evaluation  # noqa: E402
import validate_security_report  # noqa: E402
import verify_evidence  # noqa: E402


class SchemaAndTemplateTests(unittest.TestCase):
    def test_all_json_schemas_parse_and_have_draft_2020_12_declaration(self):
        for path in sorted((ROOT / "schemas").glob("*.json")):
            with self.subTest(schema=path.name):
                payload = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(payload.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
                if "$id" in payload:
                    self.assertIsInstance(payload["$id"], str)
                    self.assertTrue(payload["$id"])

    def test_evidence_schema_id_matches_relative_refs(self):
        evidence = json.loads((ROOT / "schemas/evidence.schema.json").read_text(encoding="utf-8"))
        eval_schema = json.loads((ROOT / "schemas/evaluation-result.v2.schema.json").read_text(encoding="utf-8"))
        security_schema = json.loads((ROOT / "schemas/security-findings.v2.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(evidence["$id"], "https://ses.dev/schemas/evidence.schema.json")
        self.assertIn("evidence.schema.json", json.dumps(eval_schema))
        self.assertIn("evidence.schema.json", json.dumps(security_schema))

    def test_evaluation_v2_template_is_valid_and_marks_all_scenarios_not_run(self):
        scenarios = json.loads((ROOT / "evaluations/scenarios/scenarios.json").read_text(encoding="utf-8"))
        template = json.loads((ROOT / "templates/evaluations/result-template.v2.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_evaluation.validate_scenarios(scenarios, ROOT), [])
        known = {item["id"] for item in scenarios["scenarios"]}
        errors = validate_evaluation.validate_results(template, known, scenario_payload=scenarios, package_root=ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(template["evaluation_run"]["run_profile"], "full")
        self.assertEqual({item["outcome"] for item in template["results"]}, {"not_run"})
        self.assertTrue(all("scores" not in item for item in template["results"]))

    def test_security_v2_example_passes_l1_and_l2_p1_verification(self):
        path = ROOT / "templates/security-findings.v2.example.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(validate_security_report.validate_report(report), [])
        result = verify_evidence.verify_report(report, report_path=path, root=ROOT, artifact_root=None,
                                               max_file_bytes=5 * 1024 * 1024, max_evidence=500)
        self.assertEqual(result["l1_status"], "PASSED")
        self.assertEqual(result["l2_status"], "VERIFIED")
        self.assertEqual(result["maximum_provenance_level"], "P1")

    def test_capability_catalog_v2_example_is_reviewed_and_bounded(self):
        with __import__("tempfile").TemporaryDirectory() as temporary:
            path = Path(temporary) / "catalog.json"
            path.write_bytes((ROOT / "examples/capability-catalog.v2.example.json").read_bytes())
            candidates = capability_router.read_catalog(str(path))
        output = capability_router.route_candidates("SQL database security audit", candidates, "codex")
        self.assertEqual(len(output["eligible_candidates"]), 1)
        self.assertEqual(output["eligible_candidates"][0]["eligibility_status"], "ELIGIBLE_BOUNDED")
        self.assertIn("authorization", output["notice"])

    def test_optional_jsonschema_engine_checks_schema_documents_when_installed(self):
        try:
            from jsonschema.validators import Draft202012Validator
            from referencing import Registry, Resource
        except ImportError:
            self.skipTest("Optional jsonschema tooling is not installed; core validators remain stdlib-only.")
        schemas = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in (ROOT / "schemas").glob("*.json")}
        registry = Registry()
        for schema in schemas.values():
            Draft202012Validator.check_schema(schema)
            if schema.get("$id"):
                registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
        eval_v2 = schemas["evaluation-result.v2.schema.json"]
        security_v2 = schemas["security-findings.v2.schema.json"]
        eval_instance = json.loads((ROOT / "templates/evaluations/result-template.v2.json").read_text(encoding="utf-8"))
        security_instance = json.loads((ROOT / "templates/security-findings.v2.example.json").read_text(encoding="utf-8"))
        Draft202012Validator(eval_v2, registry=registry).validate(eval_instance)
        Draft202012Validator(security_v2, registry=registry).validate(security_instance)
        catalog_path = ROOT / "examples/capability-catalog.v2.example.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        Draft202012Validator(schemas["capability-catalog.schema.json"], registry=registry).validate(catalog)
        with __import__("tempfile").TemporaryDirectory() as temporary:
            path = Path(temporary) / "catalog.json"
            path.write_text(json.dumps(catalog), encoding="utf-8")
            candidates = capability_router.read_catalog(str(path))
        output = capability_router.route_candidates("SQL database security audit", candidates, "codex")
        Draft202012Validator(schemas["capability-router-output.schema.json"], registry=registry).validate(output)

    def test_router_output_uses_schema_v2_contract(self):
        catalog_path = ROOT / "examples/capability-catalog.v2.example.json"
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
        with __import__("tempfile").TemporaryDirectory() as temporary:
            path = Path(temporary) / "catalog.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            candidates = capability_router.read_catalog(str(path))
        output = capability_router.route_candidates("SQL database security audit", candidates, "codex")
        schema = json.loads((ROOT / "schemas/capability-router-output.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(output["schema_version"], schema["properties"]["schema_version"]["const"])
        for key in ("eligible_candidates", "review_only_candidates", "ineligible_candidates", "discovery_coverage", "ranking_limitations"):
            self.assertIn(key, output)


if __name__ == "__main__":
    unittest.main()
