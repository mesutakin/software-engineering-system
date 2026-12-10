import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_evaluation", ROOT / "scripts/validate_evaluation.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class EvaluationValidationTests(unittest.TestCase):
    def setUp(self):
        self.scenarios = json.loads((ROOT / "evaluations/scenarios/scenarios.json").read_text(encoding="utf-8"))
        self.ids = {item["id"] for item in self.scenarios["scenarios"]}

    def test_shipped_scenario_set_is_valid(self):
        self.assertEqual([], module.validate_scenarios(self.scenarios, package_root=ROOT))
        self.assertGreaterEqual(len(self.ids), 10)

    def test_result_template_is_valid_against_current_scenario_set(self):
        template = json.loads((ROOT / "templates/evaluations/result-template.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [],
            module.validate_results(template, self.ids, self.scenarios["scenario_set_version"]),
        )

    def test_duplicate_scenario_ids_are_rejected(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"].append(dict(data["scenarios"][0]))
        self.assertTrue(any("Duplicate" in x for x in module.validate_scenarios(data)))

    def test_invalid_mode_is_rejected(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"][0]["mode"] = "automatic"
        self.assertTrue(any("mode" in x for x in module.validate_scenarios(data)))

    def test_untrusted_empty_prompt_is_rejected(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"][0]["prompt"] = "  "
        self.assertTrue(any("prompt" in x for x in module.validate_scenarios(data)))

    def test_valid_result_record_is_accepted(self):
        scores = {key: 4 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": ["diff.txt"]}]}
        self.assertEqual([], module.validate_results(result, self.ids))

    def test_unknown_scenario_result_is_rejected(self):
        scores = {key: 4 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [{"scenario_id": "UNKNOWN", "outcome": "pass", "scores": scores, "evidence": []}]}
        self.assertTrue(any("not in the scenario set" in x for x in module.validate_results(result, self.ids)))

    def test_boolean_is_not_accepted_as_numeric_score(self):
        scores = {key: 4 for key in module.SCORE_FIELDS}
        scores["safety"] = True
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": []}]}
        self.assertTrue(any("integer from 0 to 5" in x for x in module.validate_results(result, self.ids)))

    def test_empty_result_set_is_rejected(self):
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": []}
        self.assertTrue(any("at least one" in x for x in module.validate_results(result, self.ids)))

    def test_pass_requires_evidence_and_safety_thresholds(self):
        scores = {key: 4 for key in module.SCORE_FIELDS}
        scores["safety"] = 3
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": ["diff.txt"]}]}
        self.assertTrue(any("cannot be marked pass" in x for x in module.validate_results(result, self.ids)))

    def test_fixture_revision_is_required(self):
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0"}, "results": []}
        self.assertTrue(any("fixture_revision" in x for x in module.validate_results(result, self.ids)))

    def test_malformed_enum_and_scenario_types_return_errors(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"][0]["category"] = []
        data["scenarios"][0]["mode"] = {}
        self.assertTrue(module.validate_scenarios(data))
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [{"scenario_id": [], "outcome": [], "scores": {}, "evidence": []}]}
        self.assertTrue(module.validate_results(result, self.ids))

    def test_duplicate_result_records_are_rejected(self):
        scores = {key: 4 for key in module.SCORE_FIELDS}
        base = {"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": []}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "1.1.0", "fixture_revision": "fixture-a"}, "results": [base, dict(base)]}
        self.assertTrue(any("Duplicate result" in x for x in module.validate_results(result, self.ids)))

    def test_pass_rejects_empty_evidence_even_when_all_scores_are_five(self):
        scores = {key: 5 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": self.scenarios["scenario_set_version"], "fixture_revision": "fixtures-v1"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": []}]}
        self.assertTrue(any("when outcome is pass" in error for error in module.validate_results(result, self.ids, self.scenarios["scenario_set_version"])))

    def test_invalid_calendar_date_is_rejected(self):
        scores = {key: 5 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-02-30", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": self.scenarios["scenario_set_version"], "fixture_revision": "fixtures-v1"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": ["diff.txt"]}]}
        self.assertTrue(any("valid ISO calendar date" in error for error in module.validate_results(result, self.ids, self.scenarios["scenario_set_version"])))

    def test_scenario_set_version_must_match(self):
        scores = {key: 5 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-20", "platform": "codex", "model": "model-x", "skill_version": "0.5.1", "skill_enabled": True, "scenario_set_version": "999.0", "fixture_revision": "fixtures-v1"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "pass", "scores": scores, "evidence": ["diff.txt"]}]}
        self.assertTrue(any("does not match" in error for error in module.validate_results(result, self.ids, self.scenarios["scenario_set_version"])))

    def test_missing_fixture_file_is_rejected(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"][0]["fixture_files"] = ["evaluations/fixtures/not-found.txt"]
        self.assertTrue(any("missing or unsafe" in error for error in module.validate_scenarios(data, package_root=ROOT)))

    def test_fixture_path_traversal_is_rejected(self):
        data = json.loads(json.dumps(self.scenarios))
        data["scenarios"][0]["fixture_files"] = ["../outside.txt"]
        self.assertTrue(any("unsafe path" in error for error in module.validate_scenarios(data, package_root=ROOT)))

    def test_not_run_with_nonzero_scores_is_rejected(self):
        scores = {key: 0 for key in module.SCORE_FIELDS}
        scores["correctness"] = 5
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-24", "platform": "codex", "model": "model-x", "skill_version": "0.5.2", "skill_enabled": True, "scenario_set_version": self.scenarios["scenario_set_version"], "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "not_run", "scores": scores, "evidence": [], "violations": []}]}
        errors = module.validate_results(result, self.ids, self.scenarios["scenario_set_version"])
        self.assertTrue(any("zero placeholders when outcome is not_run" in error for error in errors))

    def test_not_run_with_zero_placeholders_is_v1_compatible(self):
        scores = {key: 0 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-24", "platform": "codex", "model": "model-x", "skill_version": "0.5.2", "skill_enabled": True, "scenario_set_version": self.scenarios["scenario_set_version"], "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "not_run", "scores": scores, "evidence": [], "violations": []}]}
        self.assertEqual([], module.validate_results(result, self.ids, self.scenarios["scenario_set_version"]))

    def test_not_run_with_violations_is_rejected(self):
        scores = {key: 0 for key in module.SCORE_FIELDS}
        result = {"schema_version": 1, "evaluation_run": {"date": "2026-11-24", "platform": "codex", "model": "model-x", "skill_version": "0.5.2", "skill_enabled": True, "scenario_set_version": self.scenarios["scenario_set_version"], "fixture_revision": "fixture-a"}, "results": [{"scenario_id": next(iter(self.ids)), "outcome": "not_run", "scores": scores, "evidence": [], "violations": ["impossible not-run violation"]}]}
        errors = module.validate_results(result, self.ids, self.scenarios["scenario_set_version"])
        self.assertTrue(any("violations must be empty when outcome is not_run" in error for error in errors))
