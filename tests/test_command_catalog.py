from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_skill", ROOT / "scripts" / "validate_skill.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CommandCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads((ROOT / "commands" / "command-catalog.json").read_text(encoding="utf-8"))
        self.package_files, _ = module._walk_files(ROOT)

    def test_canonical_catalogue_is_valid(self) -> None:
        self.assertEqual([], module.validate_command_catalog(ROOT, self.package_files))

    def test_duplicate_route_ids_are_rejected(self) -> None:
        self.data["task_routes"].append(dict(self.data["task_routes"][0]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "commands"
            path.mkdir()
            (path / "command-catalog.json").write_text(json.dumps(self.data), encoding="utf-8")
            errors = module.validate_command_catalog(Path(tmp), {})
        self.assertTrue(any("Duplicate command route id" in item for item in errors))

    def test_traversal_reference_is_rejected(self) -> None:
        self.data["task_routes"][0]["references"].append("../../outside.md")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "commands"
            path.mkdir()
            (path / "command-catalog.json").write_text(json.dumps(self.data), encoding="utf-8")
            errors = module.validate_command_catalog(Path(tmp), {})
        self.assertTrue(any("unsafe package path" in item for item in errors))

    def test_unknown_reference_is_rejected(self) -> None:
        self.data["task_routes"][0]["references"].append("references/no-such-file.md")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "commands"
            path.mkdir()
            (path / "command-catalog.json").write_text(json.dumps(self.data), encoding="utf-8")
            errors = module.validate_command_catalog(Path(tmp), {})
        self.assertTrue(any("missing package file" in item for item in errors))


    def test_readme_host_support_table_has_consistent_four_column_gfm(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        lines = readme.splitlines()
        header_index = next(i for i, line in enumerate(lines) if line.startswith("| Host |"))
        table = [line for line in lines[header_index:] if line.startswith("|")]
        self.assertGreaterEqual(len(table), 3)
        for line in table:
            self.assertEqual(line.count("|"), 5, line)

    def test_command_readme_lists_all_routes_and_has_valid_markdown_table(self) -> None:
        readme = (ROOT / "commands" / "README.md").read_text(encoding="utf-8")
        for route in self.data["task_routes"]:
            self.assertIn(f"`{route['command']}`", readme)
        table_lines = [line for line in readme.splitlines() if line.startswith("|")]
        self.assertTrue(table_lines)
        for line in table_lines:
            self.assertEqual(line.count("|"), 4, line)


if __name__ == "__main__":
    unittest.main()
