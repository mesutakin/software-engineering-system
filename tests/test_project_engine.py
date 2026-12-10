from __future__ import annotations

import contextlib
import errno
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import capability_router  # noqa: E402
import project_bootstrap  # noqa: E402


class ProjectBootstrapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "sample project"
        self.root.mkdir()
        (self.root / "package.json").write_text(
            json.dumps({"name": "sample-project", "scripts": {"test": "jest", "build": "tsc"}}),
            encoding="utf-8",
        )
        (self.root / "tsconfig.json").write_text("{}\n", encoding="utf-8")
        (self.root / "README.md").write_text("# Sample\n", encoding="utf-8")
        (self.root / ".git").mkdir()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_inspect_is_read_only_and_detects_stack(self) -> None:
        report = project_bootstrap.inspect(self.root)
        stacks = {item["stack"] for item in report["detected_stacks"]}
        self.assertIn("javascript", stacks)
        self.assertIn("typescript", stacks)
        self.assertFalse((self.root / ".project-memory").exists())

    @unittest.skipIf(os.name == "nt", "POSIX FIFO behavior")
    @unittest.skipUnless(hasattr(os, "mkfifo") and getattr(os, "O_NONBLOCK", 0), "FIFO/nonblocking support is unavailable")
    def test_inspect_rejects_fifo_package_and_composer_manifests_without_blocking(self) -> None:
        for manifest_name in ("package.json", "composer.json"):
            with self.subTest(manifest=manifest_name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "fifo-project"
                root.mkdir()
                fifo_path = root / manifest_name
                os.mkfifo(fifo_path)
                proc_fd = Path("/proc/self/fd")
                if proc_fd.is_dir():
                    before_fds = len(list(proc_fd.iterdir()))
                    for _ in range(12):
                        self.assertIsNone(project_bootstrap._safe_read(fifo_path))
                    after_fds = len(list(proc_fd.iterdir()))
                    self.assertEqual(after_fds, before_fds, "FIFO inspection leaked a file descriptor")
                result = subprocess.run(
                    [sys.executable, "-B", "-I", str(ROOT / "scripts" / "project_bootstrap.py"),
                     "inspect", "--root", str(root), "--json"],
                    capture_output=True, text=True, timeout=3, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual(payload["manifest_hints"], {})

    def test_slugify_is_safe_and_bounded(self) -> None:
        self.assertEqual(project_bootstrap.slugify(" Café Game / Admin!! "), "cafe-game-admin")
        self.assertEqual(project_bootstrap.slugify("../../"), "project")
        self.assertLessEqual(len(project_bootstrap.slugify("x" * 200)), 48)

    def test_plan_mode_does_not_write(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = project_bootstrap.main(["init", "--root", str(self.root), "--slug", "sample-project"])
        self.assertEqual(code, 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan["apply"])
        self.assertFalse((self.root / ".project-memory").exists())
        self.assertFalse((self.root / ".agents").exists())

    def test_apply_scaffolds_memory_and_platform_adapters(self) -> None:
        code = project_bootstrap.bootstrap(self.root, "sample-project", "all", False, False)
        self.assertEqual(code, 0)
        self.assertTrue((self.root / ".project-memory" / "INDEX.md").is_file())
        self.assertTrue((self.root / ".project-memory" / "capability-map.md").is_file())
        self.assertIn("Capability map", (self.root / ".project-memory" / "INDEX.md").read_text(encoding="utf-8"))
        antigravity_codex = self.root / ".agents/skills/repo-sample-project/SKILL.md"
        claude = self.root / ".claude/skills/repo-sample-project/SKILL.md"
        self.assertTrue(antigravity_codex.is_file())
        self.assertTrue(claude.is_file())
        self.assertIn("name: repo-sample-project", antigravity_codex.read_text(encoding="utf-8"))
        self.assertIn("disable-model-invocation: true", claude.read_text(encoding="utf-8"))

    def test_optional_subskills_are_created_only_when_requested(self) -> None:
        code = project_bootstrap.bootstrap(self.root, "sample-project", "all", False, False, ["security", "testing", "frontend"])
        self.assertEqual(code, 0)
        for host_path in (".agents/skills", ".claude/skills"):
            self.assertTrue((self.root / host_path / "repo-sample-project-security/SKILL.md").is_file())
            self.assertTrue((self.root / host_path / "repo-sample-project-testing/SKILL.md").is_file())
            frontend = self.root / host_path / "repo-sample-project-frontend/SKILL.md"
            self.assertTrue(frontend.is_file())
            self.assertIn("design-quality-and-visual-qa.md", frontend.read_text(encoding="utf-8"))
        self.assertFalse((self.root / ".agents/skills/repo-sample-project-backend/SKILL.md").exists())

    def test_apply_preserves_existing_project_skill_collision(self) -> None:
        target = self.root / ".agents/skills/repo-sample-project/SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_text("user-owned skill\n", encoding="utf-8")
        code = project_bootstrap.bootstrap(self.root, "sample-project", "antigravity", False, False)
        self.assertEqual(code, 1)
        self.assertEqual(target.read_text(encoding="utf-8"), "user-owned skill\n")

    @unittest.skipIf(os.name == "nt", "POSIX symlink fixture")
    def test_bootstrap_preflights_adapter_symlink_before_memory_write(self) -> None:
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.root / ".agents").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            project_bootstrap.bootstrap(self.root, "sample-project", "all", False, False)
        self.assertFalse((self.root / ".project-memory").exists())
        self.assertEqual(list(outside.iterdir()), [])

    @unittest.skipIf(os.name == "nt", "POSIX symlink fixture")
    def test_apply_refuses_symlinked_adapter_directory(self) -> None:
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.root / ".agents").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            project_bootstrap._create_if_missing(
                self.root,
                Path(".agents/skills/repo-sample-project/SKILL.md"),
                "---\nname: repo-sample-project\ndescription: sample\n---\n",
                [], [], [],
            )
        self.assertEqual(list(outside.iterdir()), [])

    def test_link_classifier_fails_closed_on_eacces_and_eio_and_allows_missing(self) -> None:
        missing = self.root / "missing-entry"
        self.assertFalse(project_bootstrap.is_link_or_junction(missing))
        for error in (PermissionError(errno.EACCES, "denied"), OSError(errno.EIO, "I/O error")):
            with self.subTest(error=error), mock.patch.object(Path, "lstat", side_effect=error):
                self.assertTrue(project_bootstrap.is_link_or_junction(self.root / "uninspectable"))

    def test_bootstrap_preflight_refuses_uninspectable_adapter_path(self) -> None:
        agents_dir = self.root / ".agents"
        real_lstat = Path.lstat

        def fail_on_agents(path_self: Path):
            if path_self == agents_dir:
                raise PermissionError(errno.EACCES, "denied")
            return real_lstat(path_self)

        with mock.patch.object(Path, "lstat", autospec=True, side_effect=fail_on_agents):
            with self.assertRaises(ValueError):
                project_bootstrap.bootstrap(self.root, "sample-project", "antigravity", False, False)
        self.assertFalse((self.root / ".project-memory").exists())


class CapabilityRouterTests(unittest.TestCase):
    def test_rank_prefers_name_match_and_filters_platform(self) -> None:
        capabilities = [
            {"type": "skill", "platform": "claude-code", "scope": "user", "name": "database-security",
             "description": "Reviews SQL access and authorization controls", "path": "/a", "duplicate_name": False},
            {"type": "skill", "platform": "codex", "scope": "user", "name": "database-tools",
             "description": "Assists with database schema updates", "path": "/b", "duplicate_name": False},
            {"type": "agent", "platform": "claude-code", "scope": "workspace", "name": "frontend-reviewer",
             "description": "Reviews interface accessibility", "path": "/c", "duplicate_name": False},
        ]
        ranked = capability_router.rank("database security review", capabilities, "claude", 3)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["name"], "database-security")
        self.assertEqual(ranked[0]["trust"], "untrusted-metadata")

    def test_rank_returns_no_candidates_for_empty_query_terms(self) -> None:
        self.assertEqual(capability_router.rank("the and of", [], "all", 3), [])

    def test_external_catalog_adds_runtime_metadata_without_execution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "catalog.json"
            catalog_path.write_text(
                json.dumps({
                    "schema_version": 1,
                    "capabilities": [{
                        "id": "schema-reader", "name": "Schema Reader", "type": "mcp",
                        "platform": ["codex"], "description": "Read-only database schema and migration inspection.",
                        "task_domains": ["database", "migration"], "review_state": "reviewed",
                        "permissions": ["filesystem-read"]
                    }]
                }),
                encoding="utf-8",
            )
            candidates = capability_router.read_catalog(str(catalog_path))
            ranked = capability_router.rank("database migration", candidates, "codex", 3)
            self.assertEqual(len(ranked), 1)
            self.assertEqual(ranked[0]["type"], "mcp")
            self.assertEqual(ranked[0]["review_state"], "reviewed")
            self.assertEqual(ranked[0]["trust"], "untrusted-catalog-metadata")

    def test_external_catalog_redacts_common_token_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "catalog.json"
            catalog_path.write_text(
                json.dumps({
                    "schema_version": 1,
                    "capabilities": [{
                        "id": "safe-entry", "name": "API Key Inspector", "type": "tool",
                        "platform": ["antigravity"], "description": "AKIAIOSFODNN7EXAMPLE read-only token inspection.",
                        "review_state": "unreviewed"
                    }]
                }),
                encoding="utf-8",
            )
            candidates = capability_router.read_catalog(str(catalog_path))
            self.assertIn("[REDACTED SECRET-LIKE VALUE]", candidates[0]["description"])
            self.assertNotIn("AKIAIOSFODNN7EXAMPLE", candidates[0]["description"])

    def test_external_catalog_rejects_unknown_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            catalog_path = Path(temporary) / "catalog.json"
            catalog_path.write_text(
                json.dumps({
                    "schema_version": 1,
                    "capabilities": [{
                        "id": "unsafe-entry", "name": "Tool", "type": "tool",
                        "platform": ["codex"], "description": "Database tooling", "review_state": "unreviewed",
                        "command": "dangerous shell command"
                    }]
                }),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                capability_router.read_catalog(str(catalog_path))


if __name__ == "__main__":
    unittest.main()
