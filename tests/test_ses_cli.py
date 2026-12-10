from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "ses_cli.py"
sys.path.insert(0, str(ROOT / "scripts"))
import ses_cli  # noqa: E402


class SesCliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-I", str(CLI), *args], cwd=ROOT, capture_output=True, text=True, check=False)

    def test_help_lists_main_and_helper_entries_and_routes(self) -> None:
        result = self.run_cli("help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ses-help", result.stdout)
        self.assertIn("security audit", result.stdout)
        self.assertIn("visual qa", result.stdout)
        self.assertIn("UI / Mobile", result.stdout)

    def test_help_aligns_long_routes_and_catalog_summaries(self) -> None:
        result = self.run_cli("help")
        self.assertEqual(result.returncode, 0, result.stderr)
        catalog = json.loads((ROOT / "commands" / "command-catalog.json").read_text(encoding="utf-8"))
        for route in catalog["task_routes"]:
            pattern = r"^  " + re.escape(route["command"]) + r" {2,}" + re.escape(route["summary"]) + r"$"
            self.assertRegex(result.stdout, re.compile(pattern, re.MULTILINE), route["command"])

    def test_help_topic_filters_to_matching_command_not_sibling_routes(self) -> None:
        result = self.run_cli("help", "review")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("  review", result.stdout)
        self.assertNotIn("quality gates", result.stdout)
        self.assertNotIn("observability review", result.stdout)

    def test_json_topic_filters_task_routes(self) -> None:
        result = self.run_cli("help", "security", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        catalog = json.loads(result.stdout)
        self.assertEqual({item["command"] for item in catalog["task_routes"]}, {"security audit", "evidence verify"})

    def test_malformed_route_is_reported_without_traceback(self) -> None:
        malformed = {
            "schema_version": 1,
            "task_routes": [{"id": "broken-route", "command": "broken", "group": "quality", "references": []}],
        }
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "command-catalog.json"
            catalog_path.write_text(json.dumps(malformed), encoding="utf-8")
            stderr = StringIO()
            with mock.patch.object(ses_cli, "CATALOG", catalog_path), redirect_stderr(stderr):
                result = ses_cli.main(["help"])
            self.assertEqual(result, 1)
            self.assertIn("summary must be a non-empty string", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_help_accepts_common_topic_aliases(self) -> None:
        result = self.run_cli("help", "accessibility")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ui review", result.stdout)

    def test_unknown_help_topic_is_explained_without_crashing(self) -> None:
        result = self.run_cli("help", "no-such-route")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No task route matched", result.stdout)
        self.assertIn("observability", result.stdout)
        self.assertIn("evaluation", result.stdout)

    def test_json_mode_prints_valid_catalogue(self) -> None:
        result = self.run_cli("help", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"schema_version": 1', result.stdout)

    def test_empty_task_routes_is_rejected(self) -> None:
        malformed = {"schema_version": 1, "task_routes": []}
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "command-catalog.json"
            catalog_path.write_text(json.dumps(malformed), encoding="utf-8")
            stderr = StringIO()
            with mock.patch.object(ses_cli, "CATALOG", catalog_path), redirect_stderr(stderr):
                result = ses_cli.main(["help"])
            self.assertEqual(result, 1)
            self.assertIn("malformed structure", stderr.getvalue())

    def test_case_insensitive_duplicate_command_is_rejected(self) -> None:
        malformed = {
            "schema_version": 1,
            "task_routes": [
                {"id": "one", "command": "review", "group": "quality", "summary": "First", "references": []},
                {"id": "two", "command": " Review ", "group": "quality", "summary": "Second", "references": []},
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "command-catalog.json"
            catalog_path.write_text(json.dumps(malformed), encoding="utf-8")
            stderr = StringIO()
            with mock.patch.object(ses_cli, "CATALOG", catalog_path), redirect_stderr(stderr):
                result = ses_cli.main(["help"])
            self.assertEqual(result, 1)
            self.assertIn("duplicate route", stderr.getvalue())

    def test_unsafe_reference_path_is_rejected(self) -> None:
        for bad_ref in ("../secret.md", "/etc/passwd", "a\\b.md"):
            malformed = {
                "schema_version": 1,
                "task_routes": [
                    {"id": "one", "command": "review", "group": "quality", "summary": "First", "references": [bad_ref]},
                ],
            }
            with self.subTest(bad_ref=bad_ref), tempfile.TemporaryDirectory() as temporary:
                catalog_path = Path(temporary) / "command-catalog.json"
                catalog_path.write_text(json.dumps(malformed), encoding="utf-8")
                stderr = StringIO()
                with mock.patch.object(ses_cli, "CATALOG", catalog_path), redirect_stderr(stderr):
                    result = ses_cli.main(["help"])
                self.assertEqual(result, 1)
                self.assertIn("unsafe path", stderr.getvalue())

    def test_ansi_and_control_characters_are_sanitized_in_terminal_output(self) -> None:
        catalog = {
            "schema_version": 1,
            "task_routes": [
                {
                    "id": "one",
                    "command": "review",
                    "group": "quality",
                    "summary": "Review\x1b[31m safe\u202e text",
                    "references": ["references/code-quality-and-review.md"],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "command-catalog.json"
            catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
            with mock.patch.object(ses_cli, "CATALOG", catalog_path):
                all_text = ses_cli.render_help("")
                unknown_text = ses_cli.render_help("no-such\x1b[31m\u202etopic")
        self.assertNotIn("\x1b", all_text + unknown_text)
        self.assertNotIn("\u202e", all_text + unknown_text)
        self.assertIn("Review safe text", all_text)
        self.assertIn("no-suchtopic", unknown_text)

    def test_terminal_sanitizer_preserves_word_boundaries_for_line_separators(self) -> None:
        value = "a\tb\rc\nd\u2028e\u2029f"
        self.assertEqual(ses_cli._sanitize_terminal_text(value), "a b c d e f")

    def test_unknown_topic_json_output_is_explicit(self) -> None:
        result = self.run_cli("help", "no-such-route", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["task_routes"], [])
        self.assertFalse(payload["matched"])
        self.assertIn("No task route matched topic", payload["message"])


if __name__ == "__main__":
    unittest.main()
