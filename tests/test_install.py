from __future__ import annotations

import errno
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import install  # noqa: E402
import _pathsafe  # noqa: E402
import validate_skill  # noqa: E402


def _create_symlink_or_skip(test_case: unittest.TestCase, link: Path, target: Path, **kwargs: object) -> None:
    """Create a symlink fixture, skipping only when the OS explicitly lacks privilege/support."""
    try:
        link.symlink_to(target, **kwargs)
    except NotImplementedError as exc:
        test_case.skipTest(f"Symlink creation is not implemented on this platform: {exc}")
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            test_case.skipTest("Symlink privilege unavailable (WinError 1314).")
        raise


class FakeStream(io.StringIO):
    def __init__(self, value: str = "", is_tty: bool = False) -> None:
        super().__init__(value)
        self._is_tty = is_tty

    def isatty(self) -> bool:
        return self._is_tty


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "ses"
        self._make_source(self.source, "0.3.0")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _make_source(self, root: Path, version: str) -> None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "SKILL.md").write_text(
            "---\nname: ses\ndescription: Test Skill\n---\n# Test\n",
            encoding="utf-8",
        )
        (root / "VERSION").write_text(version + "\n", encoding="utf-8")
        (root / "README.md").write_text("# README\n", encoding="utf-8")
        (root / "INSTALLATION.md").write_text("# Installation\n", encoding="utf-8")
        for name in ("references", "examples", "scripts", "templates", "tests"):
            (root / name).mkdir(exist_ok=True)
        (root / "references" / "engineering-workflow.md").write_text("# Workflow\n", encoding="utf-8")
        (root / "scripts" / "validate_skill.py").write_text("# Validator\n", encoding="utf-8")
        help_root = root / "bundles" / "ses-help"
        help_root.mkdir(parents=True, exist_ok=True)
        (help_root / "SKILL.md").write_text("---\nname: ses-help\ndescription: Help for SES test package.\n---\n# Help\n", encoding="utf-8")
        (help_root / "VERSION").write_text(version + "\n", encoding="utf-8")
        (help_root / "README.md").write_text("# Help\n", encoding="utf-8")
        (help_root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        helper_files = {path.relative_to(help_root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                        for path in help_root.rglob("*") if path.is_file()}
        (help_root / "PACKAGE_MANIFEST.json").write_text(json.dumps({"schema_version": 1, "skill_name": "ses-help", "version": version, "files": helper_files}, indent=2) + "\n", encoding="utf-8")
        self._refresh_source_manifest(root)

    def _refresh_source_manifest(self, root: Optional[Path] = None) -> None:
        source = root or self.source
        entries = install._entry_map(source)
        files = {rel: install._sha256(path) for rel, (kind, path) in entries.items()
                 if kind == "file" and rel != install.PACKAGE_MANIFEST_NAME}
        skill_text = (source / "SKILL.md").read_text(encoding="utf-8")
        skill_name = next(line.split(":", 1)[1].strip() for line in skill_text.splitlines() if line.startswith("name:"))
        payload = {"schema_version": 1, "skill_name": skill_name,
                   "version": (source / "VERSION").read_text(encoding="utf-8").strip(),
                   "files": files}
        (source / install.PACKAGE_MANIFEST_NAME).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def _run(
        self,
        arguments: List[str],
        *,
        input_text: str = "",
        tty: bool = False,
        env: Optional[Dict[str, str]] = None,
        with_help: bool = False,
    ) -> Tuple[int, str, str]:
        stdout = FakeStream(is_tty=tty)
        stderr = FakeStream(is_tty=tty)
        stdin = FakeStream(input_text, is_tty=tty)
        # Test fixtures are intentionally modified in some cases; regenerate the
        # fixture-only manifest unless a symlink makes the fixture deliberately unsafe.
        try:
            self._refresh_source_manifest()
        except (OSError, ValueError):
            pass
        installer_args = ["--source", str(self.source)]
        if not with_help:
            installer_args.append("--no-help")
        code = install.run_installer(
            [*installer_args, *arguments],
            stdout=stdout,
            stderr=stderr,
            stdin=stdin,
            environ=env if env is not None else {},
        )
        return code, stdout.getvalue(), stderr.getvalue()

    def _install(self, target: Path) -> None:
        code, _out, err = self._run([str(target)])
        self.assertEqual(code, install.EXIT_SUCCESS, err)

    def test_repository_branding_assets_are_not_copied_into_installed_skill(self) -> None:
        assets = self.source / "assets"
        assets.mkdir()
        (assets / "repo-icon.png").write_bytes(b"repository-only-image")
        self._refresh_source_manifest()
        target = self.root / "installed-with-assets"
        self._install(target)
        self.assertFalse((target / "assets").exists())
        self.assertTrue((target / "SKILL.md").is_file())

    def test_root_integrity_manifest_covers_companion_manifest(self) -> None:
        helper_manifest = self.source / "bundles" / "ses-help" / "PACKAGE_MANIFEST.json"
        root_manifest = json.loads((self.source / install.PACKAGE_MANIFEST_NAME).read_text(encoding="utf-8"))
        relative = "bundles/ses-help/PACKAGE_MANIFEST.json"
        self.assertIn(relative, root_manifest["files"])
        helper_manifest.write_text('{"tampered":true}\n', encoding="utf-8")
        with self.assertRaises(install.InstallerError) as caught:
            install.verify_package_manifest(self.source)
        self.assertIn("failed integrity verification", caught.exception.message)

    def test_fresh_copy_install_creates_integrity_manifest(self) -> None:
        target = self.root / "installed"
        code, out, err = self._run([str(target)])
        self.assertEqual(code, 0, err)
        self.assertIn("[SUCCESS]", out)
        manifest = json.loads((target / install.MANIFEST_FILENAME).read_text(encoding="utf-8"))
        self.assertEqual(manifest["skill_name"], install.SKILL_NAME)
        self.assertEqual(manifest["version"], "0.3.0")
        self.assertIn("SKILL.md", manifest["files"])
        self.assertTrue((target / "SKILL.md").is_file())

    def test_real_install_progress_message_does_not_say_would(self) -> None:
        target = self.root / "actual-install-wording"
        code, out, err = self._run([str(target)])
        self.assertEqual(code, install.EXIT_SUCCESS, err)
        self.assertIn("Installing ses", out)
        self.assertNotIn("Would install", out)

    def test_default_mode_never_overwrites_existing_target(self) -> None:
        target = self.root / "installed"
        self._install(target)
        before = (target / "README.md").read_text(encoding="utf-8")
        code, _out, err = self._run([str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Destination already exists", err)
        self.assertEqual((target / "README.md").read_text(encoding="utf-8"), before)

    def test_update_preserves_user_added_files_and_keeps_backup(self) -> None:
        target = self.root / "installed"
        self._install(target)
        extra_dir = target / "my-notes"
        extra_dir.mkdir()
        (extra_dir / "note.md").write_text("keep this\n", encoding="utf-8")
        (self.source / "README.md").write_text("# Updated README\n", encoding="utf-8")

        code, out, err = self._run(["--update", str(target)])
        self.assertEqual(code, 0, err)
        self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "# Updated README\n")
        self.assertEqual((target / "my-notes" / "note.md").read_text(encoding="utf-8"), "keep this\n")
        self.assertIn("Preserving user-added entries", err)
        backups = list(self.root.glob(".installed.backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "my-notes" / "note.md").read_text(encoding="utf-8"), "keep this\n")

    @unittest.skipIf(os.name == "nt", "POSIX symlink fixture; dedicated Windows junction test runs in CI")
    def test_update_refuses_symlinked_user_added_entry(self) -> None:
        target = self.root / "installed-link-extra"
        code, _out, err = self._run([str(target)])
        self.assertEqual(code, 0, err)
        external = self.root / "outside-user-data.txt"
        external.write_text("do not copy through link\n", encoding="utf-8")
        (target / "user-link.txt").symlink_to(external)
        code, _out, err = self._run(["--update", str(target)])
        self.assertNotEqual(code, 0)
        self.assertIn("Refusing to preserve symlinked or junction", err)
        self.assertEqual(external.read_text(encoding="utf-8"), "do not copy through link\n")
        self.assertTrue((target / "user-link.txt").is_symlink())

    @unittest.skipUnless(os.name == "nt", "Windows junction behavior is covered on Windows")
    def test_update_refuses_junctioned_user_added_entry(self) -> None:
        target = self.root / "installed-junction-extra"
        code, _out, err = self._run([str(target)])
        self.assertEqual(code, 0, err)
        outside = self.root / "outside-user-data"
        outside.mkdir()
        user_data = outside / "user-data.txt"
        user_data.write_text("do not copy or delete through junction\n", encoding="utf-8")
        user_junction = target / "user-junction"
        created = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(user_junction), str(outside)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            created.returncode,
            0,
            f"mklink /J failed (rc={created.returncode}): stdout={created.stdout!r}, stderr={created.stderr!r}",
        )
        try:
            code, _out, err = self._run(["--update", str(target)])
            self.assertNotEqual(code, 0)
            self.assertIn("Refusing to preserve symlinked or junction", err)
            self.assertEqual(user_data.read_text(encoding="utf-8"), "do not copy or delete through junction\n")
            self.assertTrue(install._is_link_or_junction(user_junction))
            backups = list(self.root.glob(".installed-junction-extra.backup-*"))
            for backup in backups:
                self.assertFalse((backup / "user-junction").exists())
        finally:
            if install._lexists(user_junction):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(user_junction)], capture_output=True, text=True, check=False)

    def test_update_refuses_user_file_collision_with_new_package_path(self) -> None:
        target = self.root / "installed"
        self._install(target)
        new_rel = Path("examples") / "new-example.md"
        (target / new_rel).write_text("user data must not be overwritten\n", encoding="utf-8")
        (self.source / new_rel).write_text("new package content\n", encoding="utf-8")

        code, _out, err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("user-added entries collide", err)
        self.assertEqual(
            (target / new_rel).read_text(encoding="utf-8"),
            "user data must not be overwritten\n",
        )

    def test_update_refuses_unmanaged_directory(self) -> None:
        target = self.root / "unrelated"
        target.mkdir()
        precious = target / "important.txt"
        precious.write_text("precious\n", encoding="utf-8")
        code, _out, err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("unmanaged directory", err)
        self.assertEqual(precious.read_text(encoding="utf-8"), "precious\n")

    def test_force_unmanaged_requires_interactive_exact_confirmation(self) -> None:
        target = self.root / "photos"
        target.mkdir()
        image = target / "photo.bin"
        image.write_bytes(b"keep")
        code, _out, err = self._run(["--force", "--yes", "--non-interactive", str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Refusing non-interactive replacement", err)
        self.assertEqual(image.read_bytes(), b"keep")

    def test_force_unmanaged_interactive_creates_recoverable_backup(self) -> None:
        target = self.root / "legacy-folder"
        target.mkdir()
        (target / "user-data.txt").write_text("preserve\n", encoding="utf-8")
        code, out, err = self._run(
            ["--force", str(target)],
            input_text="replace legacy-folder\n",
            tty=True,
        )
        self.assertEqual(code, 0, err)
        self.assertTrue((target / "SKILL.md").is_file())
        backups = list(self.root.glob(".legacy-folder.backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "user-data.txt").read_text(encoding="utf-8"), "preserve\n")

    def test_manifest_tampering_blocks_unattended_update(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "README.md").write_text("manually changed\n", encoding="utf-8")
        code, _out, err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("manifest is present but invalid", err)
        self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "manually changed\n")

    def test_legacy_v02_structure_can_be_updated(self) -> None:
        target = self.root / "legacy-v02"
        shutil.copytree(self.source, target)
        (target / "VERSION").write_text("0.2.0\n", encoding="utf-8")
        code, out, err = self._run(["--update", str(target)])
        self.assertEqual(code, 0, err)
        self.assertIn("0.3.0", (target / "VERSION").read_text(encoding="utf-8"))
        self.assertIn("Recoverable backup retained", out)
        backups = list(self.root.glob(".legacy-v02.backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "VERSION").read_text(encoding="utf-8").strip(), "0.2.0")

    def test_symlink_install_then_update_to_copy_does_not_remove_source(self) -> None:
        probe = self.root / "symlink-probe"
        _create_symlink_or_skip(self, probe, self.source, target_is_directory=True)
        probe.unlink()
        target = self.root / "linked"
        code, _out, err = self._run(["--mode", "symlink", str(target)])
        self.assertEqual(code, 0, err)
        self.assertTrue(target.is_symlink())
        code, _out, err = self._run(["--update", "--mode", "copy", str(target)])
        self.assertEqual(code, 0, err)
        self.assertFalse(target.is_symlink())
        self.assertTrue((self.source / "SKILL.md").is_file())

    def test_manifest_validation_rejects_symlinked_parent_escape(self) -> None:
        target = self.root / "installed"
        self._install(target)
        external = self.root / "external-references"
        external.mkdir()
        shutil.copy2(target / "references" / "engineering-workflow.md", external / "engineering-workflow.md")
        shutil.rmtree(target / "references")
        _create_symlink_or_skip(self, target / "references", external, target_is_directory=True)
        inspection = install.inspect_target(target, self.source)
        self.assertFalse(inspection.is_managed)
        self.assertIn("manifest is present but invalid", inspection.managed_reason)

    def test_target_inside_or_overlapping_source_is_rejected(self) -> None:
        inside = self.source / "nested-target"
        code, _out, err = self._run([str(inside)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("unsafe destination", err)
        parent = self.root
        code2, _out2, err2 = self._run([str(parent)])
        self.assertEqual(code2, install.EXIT_ERROR)
        self.assertIn("unsafe destination", err2)

    def test_backup_directory_inside_target_is_rejected(self) -> None:
        target = self.root / "installed"
        self._install(target)
        code, _out, err = self._run(["--update", "--backup-dir", str(target), str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Backup destination overlaps", err)
        self.assertTrue((target / "SKILL.md").is_file())

    def test_backup_directory_inside_source_is_rejected(self) -> None:
        target = self.root / "installed"
        self._install(target)
        backup_dir = self.source / "backups"
        code, _out, err = self._run(["--update", "--backup-dir", str(backup_dir), str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Backup destination overlaps the Skill source", err)
        self.assertTrue((target / "SKILL.md").is_file())

    def test_cross_device_exdev_copy_is_verified_before_target_move(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "local-note.txt").write_text("original\n", encoding="utf-8")
        backup_dir = self.root / "separate-backups"
        real_replace = os.replace
        injected = {"done": False}

        def exdev_once(src: object, dst: object) -> None:
            if Path(src) == target and Path(dst).parent == backup_dir and not injected["done"]:
                injected["done"] = True
                raise OSError(errno.EXDEV, "cross-device link")
            real_replace(src, dst)

        with mock.patch.object(install.os, "replace", side_effect=exdev_once):
            code, out, err = self._run(["--update", "--backup-dir", str(backup_dir), str(target)])
        self.assertEqual(code, 0, err)
        self.assertTrue(injected["done"])
        backups = list(backup_dir.glob(".installed.backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "local-note.txt").read_text(encoding="utf-8"), "original\n")
        self.assertEqual((target / "VERSION").read_text(encoding="utf-8").strip(), "0.3.0")
        self.assertFalse(list(self.root.glob(".installed.rollback-*")))

    def test_cross_device_backup_detects_change_before_quarantine_and_restores(self) -> None:
        target = self.root / "installed"
        self._install(target)
        note = target / "local-note.txt"
        note.write_text("before concurrent change\n", encoding="utf-8")
        backup_dir = self.root / "backup-race"
        real_replace = os.replace
        exdev_triggered = {"value": False}
        race_triggered = {"value": False}

        def injected_replace(src: object, dst: object) -> None:
            source = Path(src)
            destination = Path(dst)
            if source == target and destination.parent == backup_dir and not exdev_triggered["value"]:
                exdev_triggered["value"] = True
                raise OSError(errno.EXDEV, "cross-device link")
            if source == target and ".rollback-" in destination.name and not race_triggered["value"]:
                race_triggered["value"] = True
                note.write_text("changed during backup\n", encoding="utf-8")
            real_replace(src, dst)

        with mock.patch.object(install.os, "replace", side_effect=injected_replace):
            code, _out, err = self._run(["--update", "--backup-dir", str(backup_dir), str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Backup verification changed", err)
        self.assertTrue(race_triggered["value"])
        self.assertEqual(note.read_text(encoding="utf-8"), "changed during backup\n")
        self.assertTrue((target / "SKILL.md").is_file())
        self.assertFalse(list(backup_dir.glob(".installed.backup-*")))

    def test_eacces_does_not_trigger_copy_fallback_and_target_stays_intact(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "local-note.txt").write_text("original\n", encoding="utf-8")
        real_replace = os.replace

        def deny_backup(src: object, dst: object) -> None:
            if Path(src) == target and ".backup-" in Path(dst).name:
                raise PermissionError(errno.EACCES, "permission denied")
            real_replace(src, dst)

        with mock.patch.object(install.os, "replace", side_effect=deny_backup):
            code, _out, err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Could not create a recoverable backup", err)
        self.assertEqual((target / "local-note.txt").read_text(encoding="utf-8"), "original\n")
        self.assertFalse(list(self.root.glob(".installed.backup-*")))

    def test_corrupt_backup_copy_is_rejected_before_original_moves(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "local-note.txt").write_text("original\n", encoding="utf-8")
        backup_dir = self.root / "backups"
        real_replace = os.replace
        real_copy = install._copy_path_no_follow

        def exdev_once(src: object, dst: object) -> None:
            if Path(src) == target and Path(dst).parent == backup_dir:
                raise OSError(errno.EXDEV, "cross-device link")
            real_replace(src, dst)

        def corrupt_copy(src: Path, dst: Path) -> None:
            real_copy(src, dst)
            (dst / "corrupt.txt").write_text("corruption", encoding="utf-8")

        with mock.patch.object(install.os, "replace", side_effect=exdev_once):
            with mock.patch.object(install, "_copy_path_no_follow", side_effect=corrupt_copy):
                code, _out, err = self._run(["--update", "--backup-dir", str(backup_dir), str(target)])
        self.assertEqual(code, install.EXIT_ERROR)
        self.assertIn("Backup verification failed", err)
        self.assertEqual((target / "local-note.txt").read_text(encoding="utf-8"), "original\n")
        self.assertFalse(list(backup_dir.glob(".installed.backup-*")))

    def test_keyboard_interrupt_during_activation_restores_original(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "local-note.txt").write_text("original before interrupt\n", encoding="utf-8")
        real_replace = os.replace

        def interrupt_activation(src: object, dst: object) -> None:
            if ".staging-" in Path(src).name and Path(dst) == target:
                raise KeyboardInterrupt()
            real_replace(src, dst)

        with mock.patch.object(install.os, "replace", side_effect=interrupt_activation):
            code, _out, _err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_USAGE_OR_CONFIRMATION)
        self.assertEqual(
            (target / "local-note.txt").read_text(encoding="utf-8"),
            "original before interrupt\n",
        )
        self.assertFalse(list(self.root.glob(".installed.rollback-*")))

    def test_failed_rollback_keeps_recoverable_backup(self) -> None:
        target = self.root / "installed"
        self._install(target)
        (target / "local-note.txt").write_text("original safe copy\n", encoding="utf-8")
        real_replace = os.replace
        calls = {"activation": False, "rollback": False}

        def fail_activation_and_rollback(src: object, dst: object) -> None:
            source = Path(src)
            destination = Path(dst)
            if ".staging-" in source.name and destination == target and not calls["activation"]:
                calls["activation"] = True
                raise KeyboardInterrupt()
            if ".backup-" in source.name and destination == target and not calls["rollback"]:
                calls["rollback"] = True
                raise OSError(errno.EIO, "simulated rollback failure")
            real_replace(src, dst)

        with mock.patch.object(install.os, "replace", side_effect=fail_activation_and_rollback):
            code, _out, err = self._run(["--update", str(target)])
        self.assertEqual(code, install.EXIT_USAGE_OR_CONFIRMATION)
        self.assertTrue(calls["activation"])
        backups = list(self.root.glob(".installed.backup-*"))
        self.assertTrue(backups)
        self.assertEqual((backups[0] / "local-note.txt").read_text(encoding="utf-8"), "original safe copy\n")
        self.assertIn("Automatic rollback failed", err)

    def test_cursor_uses_shared_project_skill_directory_to_avoid_duplicate_discovery(self) -> None:
        project = self.root / "cursor-project"
        project.mkdir()
        targets = install.destinations("cursor", "project", project, environ={})
        self.assertEqual(targets, [project / ".agents" / "skills" / "ses"])

    def test_cursor_user_scope_uses_shared_agents_skill_directory(self) -> None:
        targets = install.destinations("cursor", "user", Path.cwd(), environ={})
        self.assertEqual(targets, [Path.home() / ".agents" / "skills" / "ses"])

    def test_cursor_user_scope_ignores_codex_home_override(self) -> None:
        custom_codex_home = self.root / "custom-codex-home"
        targets = install.destinations(
            "cursor", "user", Path.cwd(), environ={"CODEX_HOME": str(custom_codex_home)}
        )
        self.assertEqual(targets, [Path.home() / ".agents" / "skills" / "ses"])
        self.assertNotIn(custom_codex_home, targets[0].parents)

    def test_deepseek_and_codex_deduplicate_to_same_user_skill_directory(self) -> None:
        env = {"CODEX_HOME": str(self.root / "codex-home")}
        codex = install.destinations("codex", "user", Path.cwd(), environ=env)
        deepseek = install.destinations("deepseek", "user", Path.cwd(), environ=env)
        self.assertEqual(codex, deepseek)

    def test_backward_compatible_cli_platform_scope_project_root(self) -> None:
        project = self.root / "project"
        project.mkdir()
        code, out, err = self._run(
            ["--target", "claude", "--scope", "project", "--project-root", str(project), "--dry-run"]
        )
        self.assertEqual(code, 0, err)
        self.assertIn(str(project / ".claude" / "skills" / install.SKILL_NAME), out)

    def test_backward_compatible_all_deduplicates_shared_project_path(self) -> None:
        project = self.root / "project"
        project.mkdir()
        code, out, err = self._run(
            ["--target", "all", "--scope", "project", "--project-root", str(project), "--dry-run"]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("Would install"), 3)
        normalized_out = out.replace("\\", "/")
        agents_suffix = str(Path(".agents") / "skills" / install.SKILL_NAME).replace("\\", "/")
        claude_suffix = str(Path(".claude") / "skills" / install.SKILL_NAME).replace("\\", "/")
        self.assertIn(agents_suffix, normalized_out)
        self.assertIn(claude_suffix, normalized_out)
        copilot_suffix = str(Path(".github") / "skills" / install.SKILL_NAME).replace("\\", "/")
        self.assertIn(copilot_suffix, normalized_out)

    def test_installs_ses_help_companion_by_default(self) -> None:
        target = self.root / "native" / ".agents" / "skills" / "ses"
        code, out, err = self._run([str(target)], with_help=True)
        self.assertEqual(code, 0, err)
        self.assertTrue((target / "SKILL.md").is_file())
        self.assertTrue((target.parent / "ses-help" / "SKILL.md").is_file())
        helper_manifest = json.loads((target.parent / "ses-help" / install.MANIFEST_FILENAME).read_text(encoding="utf-8"))
        self.assertEqual(helper_manifest["skill_name"], "ses-help")

    def test_no_help_flag_skips_companion_install(self) -> None:
        target = self.root / "no-help"
        code, _out, err = self._run(["--no-help", str(target)], with_help=True)
        self.assertEqual(code, 0, err)
        self.assertTrue((target / "SKILL.md").is_file())
        self.assertFalse((target.parent / "ses-help").exists())


    def test_release_manifest_rejects_unlisted_source_file(self) -> None:
        (self.source / "scripts" / "unexpected.py").write_text("print('unexpected')\n", encoding="utf-8")
        with self.assertRaises(install.InstallerError) as caught:
            install.validate_source_root(self.source)
        self.assertIn("does not match its release manifest", caught.exception.message)

    def test_source_symlinks_are_rejected_and_local_env_files_are_not_copied(self) -> None:
        target = self.root / "installed"
        (self.source / ".env").write_text("SECRET=do-not-copy\n", encoding="utf-8")
        link_target = self.root / "outside-secret.txt"
        link_target.write_text("SHOULD NOT BE INSTALLED\n", encoding="utf-8")
        _create_symlink_or_skip(self, self.source / "references" / "external-note.md", link_target)
        code, _out, err = self._run([str(target)])
        self.assertNotEqual(code, 0)
        self.assertIn("Symlink or junction in Skill source", err)
        self.assertFalse(target.exists())

    def test_local_environment_files_are_not_installed(self) -> None:
        target = self.root / "installed-without-local-config"
        (self.source / ".env").write_text("SECRET=must-not-copy\n", encoding="utf-8")
        (self.source / ".env.local").write_text("TOKEN=must-not-copy\n", encoding="utf-8")
        (self.source / "nested").mkdir()
        (self.source / "nested" / ".env.production").write_text("KEY=must-not-copy\n", encoding="utf-8")
        code, _out, err = self._run([str(target)])
        self.assertEqual(code, install.EXIT_SUCCESS, err)
        self.assertFalse((target / ".env").exists())
        self.assertFalse((target / ".env.local").exists())
        self.assertFalse((target / "nested" / ".env.production").exists())

    def test_project_scope_refuses_symlinked_agent_directory(self) -> None:
        project = self.root / "project"
        outside = self.root / "outside"
        project.mkdir()
        outside.mkdir()
        _create_symlink_or_skip(self, project / ".claude", outside, target_is_directory=True)
        code, _out, err = self._run(["--target", "claude", "--scope", "project",
                                    "--project-root", str(project), "--dry-run"])
        self.assertNotEqual(code, 0)
        self.assertIn("symlink or junction", err)
        self.assertFalse((outside / "skills" / install.SKILL_NAME).exists())

    @unittest.skipUnless(os.name == "nt", "Windows junction behavior is covered on Windows CI")
    def test_windows_junction_is_rejected_by_install_and_path_guards(self) -> None:
        project = self.root / "junction-project"
        outside = self.root / "outside-junction-target"
        junction = project / ".claude"
        project.mkdir()
        outside.mkdir()
        created = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(junction), str(outside)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            created.returncode,
            0,
            f"mklink /J failed (rc={created.returncode}): stdout={created.stdout!r}, stderr={created.stderr!r}",
        )
        try:
            self.assertTrue(install._is_link_or_junction(junction))
            self.assertTrue(validate_skill._is_link_or_junction(junction))
            self.assertTrue(_pathsafe._is_link_or_reparse(junction))
            code, _out, err = self._run([
                "--target", "claude", "--scope", "project", "--project-root", str(project), "--dry-run"
            ])
            self.assertNotEqual(code, 0)
            self.assertIn("symlink or junction", err.lower())
            self.assertFalse((outside / "skills" / install.SKILL_NAME).exists())
        finally:
            if install._lexists(junction):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(junction)], capture_output=True, text=True, check=False)

    def test_link_classifier_fails_closed_on_unexpected_oserror(self) -> None:
        candidate = self.root / "uninspectable-target"
        for error in (PermissionError(errno.EACCES, "permission denied"), OSError(errno.EIO, "I/O error")):
            with self.subTest(error=error), mock.patch.object(Path, "lstat", side_effect=error):
                self.assertTrue(install._is_link_or_junction(candidate))

    def test_link_classifier_treats_missing_path_as_non_link(self) -> None:
        candidate = self.root / "does-not-exist"
        self.assertFalse(install._is_link_or_junction(candidate))

    def test_symlink_fixture_helper_skips_only_missing_privilege(self) -> None:
        denied = OSError("privilege unavailable")
        denied.winerror = 1314
        with mock.patch.object(Path, "symlink_to", side_effect=denied):
            with self.assertRaises(unittest.SkipTest):
                _create_symlink_or_skip(self, self.root / "link", self.root / "target")
        with mock.patch.object(Path, "symlink_to", side_effect=NotImplementedError("unsupported")):
            with self.assertRaises(unittest.SkipTest):
                _create_symlink_or_skip(self, self.root / "link", self.root / "target")
        with mock.patch.object(Path, "symlink_to", side_effect=OSError(errno.EIO, "disk failure")):
            with self.assertRaises(OSError) as caught:
                _create_symlink_or_skip(self, self.root / "link", self.root / "target")
            self.assertEqual(caught.exception.errno, errno.EIO)

    def test_project_scope_disallows_symlink_install_mode(self) -> None:
        project = self.root / "project"
        project.mkdir()
        code, _out, err = self._run(["--target", "claude", "--scope", "project",
                                    "--project-root", str(project), "--mode", "symlink", "--dry-run"])
        self.assertNotEqual(code, 0)
        self.assertIn("disabled for project scope", err)

    def test_new_target_path_option_is_supported(self) -> None:
        target = self.root / "via-target-option"
        code, _out, err = self._run(["--target", str(target)])
        self.assertEqual(code, 0, err)
        self.assertTrue((target / "SKILL.md").is_file())

    def test_dry_run_does_not_create_target_or_backup_directories(self) -> None:
        target = self.root / "not-created"
        backup_dir = self.root / "also-not-created"
        code, out, err = self._run(["--dry-run", "--backup-dir", str(backup_dir), str(target)])
        self.assertEqual(code, 0, err)
        self.assertIn("Dry-run completed", out)
        self.assertFalse(target.exists())
        self.assertFalse(backup_dir.exists())

    def test_no_color_is_authoritative_even_with_color_always(self) -> None:
        target = self.root / "no-color"
        code, out, _err = self._run(
            ["--color", "always", str(target)],
            tty=True,
            env={"NO_COLOR": "1"},
        )
        self.assertEqual(code, 0)
        self.assertNotIn("\033[", out)

    def test_walk_scandir_errors_fail_closed_and_leave_target_unchanged(self) -> None:
        target = self.root / "installed-walk-fail"
        self._install(target)
        notes = target / "notes"
        notes.mkdir()
        (notes / "keep.md").write_text("keep\n", encoding="utf-8")
        real_scandir = os.scandir

        for exc in (PermissionError(errno.EACCES, "denied", str(notes)), OSError(errno.EIO, "I/O error", str(notes))):
            def failing_scandir(path=None, *args, **kwargs):
                if path is not None and Path(path) == notes:
                    raise exc
                return real_scandir(path, *args, **kwargs)

            with self.subTest(exc=type(exc).__name__), mock.patch("os.scandir", side_effect=failing_scandir):
                with self.assertRaises(install.InstallerError):
                    install._entry_map(target)
                with self.assertRaises(install.InstallerError):
                    install._tree_snapshot(target)
                code, _out, err = self._run(["--update", str(target)])
                self.assertEqual(code, install.EXIT_ERROR)
                self.assertIn("Cannot inspect directory", err)
            self.assertEqual((notes / "keep.md").read_text(encoding="utf-8"), "keep\n")

    def test_special_file_is_rejected_by_entry_map_snapshot_and_exdev_backup(self) -> None:
        target = self.root / "installed-special"
        self._install(target)
        pipe_path = target / "special.pipe"
        pipe_path.write_text("placeholder", encoding="utf-8")
        real_lstat = Path.lstat

        def fake_fifo_lstat(path_self: Path):
            if path_self == pipe_path:
                return os.stat_result((stat.S_IFIFO | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))
            return real_lstat(path_self)

        backup_dir = self.root / "exdev-backups"
        real_replace = os.replace

        def exdev_once(src: object, dst: object) -> None:
            if Path(src) == target and Path(dst).parent == backup_dir:
                raise OSError(errno.EXDEV, "cross-device link")
            real_replace(src, dst)

        with mock.patch.object(Path, "lstat", autospec=True, side_effect=fake_fifo_lstat):
            with self.assertRaises(install.InstallerError):
                install._entry_map(target)
            with self.assertRaises(install.InstallerError):
                install._tree_snapshot(target)
            with mock.patch.object(install.os, "replace", side_effect=exdev_once):
                with self.assertRaises(install.InstallerError):
                    install.move_to_backup(target, backup_dir / "b", "20261205T000000Z")
        self.assertTrue((target / "SKILL.md").is_file())
        self.assertFalse(list(backup_dir.glob("*")) if backup_dir.exists() else [])

    @unittest.skipIf(os.name == "nt", "POSIX FIFO behavior")
    @unittest.skipUnless(hasattr(os, "mkfifo"), "mkfifo unavailable")
    def test_posix_fifo_in_target_is_rejected_without_blocking(self) -> None:
        target = self.root / "installed-posix-fifo"
        self._install(target)
        fifo = target / "user.pipe"
        os.mkfifo(fifo)
        backup_dir = self.root / "posix-exdev-backups"
        code = "\n".join((
            "import errno, os, sys",
            "from pathlib import Path",
            "from unittest import mock",
            "sys.path.insert(0, sys.argv[1])",
            "import install",
            "target = Path(sys.argv[2])",
            "backup_dir = Path(sys.argv[3])",
            "for fn in (install._entry_map, install._tree_snapshot):",
            "    try:",
            "        fn(target)",
            "    except install.InstallerError:",
            "        pass",
            "    else:",
            "        raise SystemExit(f'{fn.__name__} did not reject FIFO')",
            "real_replace = os.replace",
            "def exdev(src, dst):",
            "    if Path(src) == target and Path(dst).parent == backup_dir:",
            "        raise OSError(errno.EXDEV, 'cross-device')",
            "    real_replace(src, dst)",
            "with mock.patch.object(install.os, 'replace', side_effect=exdev):",
            "    try:",
            "        install.move_to_backup(target, backup_dir / 'b', '20261205T000000Z')",
            "    except install.InstallerError:",
            "        pass",
            "    else:",
            "        raise SystemExit('move_to_backup EXDEV did not reject FIFO')",
        ))
        result = subprocess.run(
            [sys.executable, "-B", "-I", "-c", code, str(REPO_ROOT / "scripts"), str(target), str(backup_dir)],
            capture_output=True, text=True, timeout=3, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertTrue((target / "SKILL.md").is_file())

    @unittest.skipUnless(os.name == "nt", "Windows broken-junction cleanup check")
    def test_safe_remove_cleans_broken_windows_junction_without_following(self) -> None:
        target = self.root / "broken-junction-target"
        target.mkdir()
        (target / "payload.txt").write_text("external data", encoding="utf-8")
        junction = self.root / "broken-junction"
        created = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(junction), str(target)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
        shutil.rmtree(target)
        try:
            self.assertTrue(install._is_link_or_junction(junction))
            install._safe_remove(junction)
            self.assertFalse(install._lexists(junction))
        finally:
            if install._lexists(junction):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(junction)], capture_output=True, text=True, check=False)

    @unittest.skipUnless(os.name == "nt", "Windows junction deep-defense checks")
    def test_preserve_safe_remove_and_legacy_reject_windows_junctions(self) -> None:
        outside = self.root / "outside-preserve-remove"
        outside.mkdir()
        keep_file = outside / "precious.txt"
        keep_file.write_text("must survive", encoding="utf-8")

        # 1) _preserve_extra_entries direct call refuses junctioned entry
        target = self.root / "preserve-target"
        target.mkdir()
        stage = self.root / "preserve-stage"
        stage.mkdir()
        j_preserve = target / "j-extra"
        r1 = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(j_preserve), str(outside)], capture_output=True, text=True, check=False)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        try:
            with self.assertRaises(install.InstallerError):
                install._preserve_extra_entries(target, stage, ["j-extra"])
        finally:
            if install._lexists(j_preserve):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(j_preserve)], capture_output=True, text=True, check=False)

        # 2) _safe_remove on a directory containing a nested junction removes junction without deleting external target
        container = self.root / "remove-container"
        container.mkdir()
        nested_j = container / "nested-junction"
        r2 = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(nested_j), str(outside)], capture_output=True, text=True, check=False)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        install._safe_remove(container)
        self.assertFalse(container.exists())
        self.assertEqual(keep_file.read_text(encoding="utf-8"), "must survive")

        # 3) legacy v0.1/v0.2 detection refuses junctioned references directory
        legacy = self.root / "legacy-junctioned"
        shutil.copytree(self.source, legacy)
        (legacy / install.MANIFEST_FILENAME).unlink(missing_ok=True)
        shutil.rmtree(legacy / "references")
        j_ref = legacy / "references"
        (outside / "engineering-workflow.md").write_text("# External\n", encoding="utf-8")
        r3 = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(j_ref), str(outside)], capture_output=True, text=True, check=False)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        try:
            inspection = install.inspect_target(legacy, self.source)
            self.assertFalse(inspection.is_managed)
        finally:
            if install._lexists(j_ref):
                subprocess.run(["cmd.exe", "/c", "rmdir", str(j_ref)], capture_output=True, text=True, check=False)


if __name__ == "__main__":
    unittest.main()
