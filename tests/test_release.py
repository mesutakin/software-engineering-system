from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_release  # noqa: E402
import update_manifest  # noqa: E402


class ManifestUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "example"
        self.root.mkdir()
        (self.root / "VERSION").write_text("1.2.3\n", encoding="utf-8")
        (self.root / "SKILL.md").write_text("---\nname: example\n---\n", encoding="utf-8")
        (self.root / "LICENSE").write_text("MIT License\nPermission is hereby granted", encoding="utf-8")
        (self.root / "README.md").write_text("package readme\n", encoding="utf-8")
        (self.root / ".env").write_text("TOKEN=do-not-package\n", encoding="utf-8")
        (self.root / ".project-memory").mkdir()
        (self.root / ".project-memory" / "private.md").write_text("private", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_manifest_link_classifier_fails_closed_on_unexpected_oserror(self) -> None:
        candidate = self.root / "uninspectable.txt"
        with mock.patch.object(Path, "lstat", side_effect=OSError(5, "I/O error")):
            self.assertTrue(update_manifest._is_link_or_junction(candidate))

    def test_manifest_link_classifier_allows_missing_path(self) -> None:
        self.assertFalse(update_manifest._is_link_or_junction(self.root / "missing"))

    def test_manifest_includes_hashes_and_excludes_local_state(self) -> None:
        manifest_path = update_manifest.create_manifest(self.root)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["license"], "MIT")
        self.assertIn("README.md", manifest["files"])
        self.assertNotIn(".env", manifest["files"])
        self.assertNotIn(".project-memory/private.md", manifest["files"])

    def test_root_manifest_covers_nested_companion_manifest(self) -> None:
        helper = self.root / "bundles" / "ses-help"
        helper.mkdir(parents=True)
        nested_manifest = helper / "PACKAGE_MANIFEST.json"
        nested_manifest.write_text('{"skill_name":"ses-help"}\n', encoding="utf-8")
        manifest_path = update_manifest.create_manifest(self.root)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        rel = "bundles/ses-help/PACKAGE_MANIFEST.json"
        self.assertIn(rel, manifest["files"])
        self.assertEqual(manifest["files"][rel], __import__("hashlib").sha256(nested_manifest.read_bytes()).hexdigest())

    @unittest.skipIf(os.name == "nt", "POSIX symlink fixture")
    def test_manifest_refuses_symlink_entries(self) -> None:
        target = self.root / "outside.txt"
        target.write_text("outside", encoding="utf-8")
        (self.root / "linked.txt").symlink_to(target)
        with self.assertRaises(ValueError):
            update_manifest.create_manifest(self.root)

    def test_manifest_walk_fails_closed_and_preserves_existing_manifest(self) -> None:
        existing = update_manifest.create_manifest(self.root)
        before = existing.read_bytes()
        sub = self.root / "subdir"
        sub.mkdir()
        (sub / "note.md").write_text("note\n", encoding="utf-8")
        real_scandir = os.scandir

        for exc in (PermissionError(13, "denied", str(sub)), OSError(5, "I/O error", str(sub))):
            def failing_scandir(path=None, *args, **kwargs):
                if path is not None and Path(path) == sub:
                    raise exc
                return real_scandir(path, *args, **kwargs)

            with self.subTest(exc=type(exc).__name__), mock.patch("os.scandir", side_effect=failing_scandir):
                with self.assertRaises(OSError):
                    update_manifest.create_manifest(self.root)
            self.assertEqual(existing.read_bytes(), before)


class ReleaseBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.temp.name) / "ses"
        shutil.copytree(
            ROOT,
            self.pkg,
            ignore=shutil.ignore_patterns("__pycache__", ".git", ".project-memory", "dist", "build", "*.pyc"),
        )
        self.dist = Path(self.temp.name) / "dist"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_build_release_creates_valid_zip_and_lf_checksum(self) -> None:
        with mock.patch.object(build_release, "ROOT", self.pkg):
            archive, checksum = build_release.build(self.dist)
        self.assertTrue(archive.is_file())
        self.assertTrue(checksum.is_file())
        raw_checksum = checksum.read_bytes()
        self.assertNotIn(b"\r\n", raw_checksum)
        self.assertTrue(raw_checksum.endswith(b"\n"))
        expected_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(raw_checksum.decode("utf-8"), f"{expected_digest}  {archive.name}\n")

    def test_build_release_rejects_source_root_output_directory_before_creation(self) -> None:
        with mock.patch.object(build_release, "ROOT", self.pkg):
            with self.assertRaisesRegex(ValueError, "outside the source tree"):
                build_release.build(self.pkg)
        self.assertFalse((self.pkg / "ses-v1.2.3.zip").exists())
        self.assertFalse((self.pkg / "ses-v1.2.3.zip.sha256").exists())

    def test_build_release_rejects_unexcluded_nested_output_directory_before_creation(self) -> None:
        output = self.pkg / "references" / "out"
        with mock.patch.object(build_release, "ROOT", self.pkg):
            with self.assertRaisesRegex(ValueError, "outside the source tree"):
                build_release.build(output)
        self.assertFalse(output.exists())
        self.assertFalse((output / "ses-v1.2.3.zip").exists())

    def test_build_release_fails_closed_on_scandir_error_without_leaving_archive(self) -> None:
        real_scandir = os.scandir
        target_sub = self.pkg / "references"

        for exc in (PermissionError(13, "denied", str(target_sub)), OSError(5, "I/O error", str(target_sub))):
            def failing_scandir(path=None, *args, **kwargs):
                if path is not None and Path(path) == target_sub:
                    raise exc
                return real_scandir(path, *args, **kwargs)

            with self.subTest(exc=type(exc).__name__), mock.patch.object(build_release, "ROOT", self.pkg):
                with mock.patch("os.scandir", side_effect=failing_scandir):
                    with self.assertRaises((OSError, ValueError)):
                        build_release.build(self.dist)
            self.assertFalse(list(self.dist.glob("*.zip")))
            self.assertFalse(list(self.dist.glob("*.sha256")))

    @unittest.skipUnless(os.name == "nt", "Windows junction build rejection test")
    def test_build_release_rejects_windows_junction(self) -> None:
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (outside / "secret.txt").write_text("outside\n", encoding="utf-8")
        junction = self.pkg / "references" / "linked-dir"
        created = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(junction), str(outside)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        try:
            with mock.patch.object(build_release, "ROOT", self.pkg):
                with self.assertRaises(ValueError):
                    build_release.build(self.dist)
            self.assertFalse(list(self.dist.glob("*.zip")))
        finally:
            if junction.exists() or build_release._is_link_or_junction(junction):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(junction)], capture_output=True, text=True, check=False)


if __name__ == "__main__":
    unittest.main()
