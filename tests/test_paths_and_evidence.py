from __future__ import annotations

import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import _evidence  # noqa: E402
import _pathsafe  # noqa: E402
import verify_evidence  # noqa: E402


class SafePathTests(unittest.TestCase):
    def test_rejects_unsafe_posix_paths(self) -> None:
        for value in ("../secret", "/etc/passwd", "C:/secret", "a\\b", "a//b", "NUL.txt", "a/../b", "a:b"):
            with self.subTest(value=value), self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.validate_relative_posix_path(value)

    def test_rejects_extended_windows_reserved_device_names_and_allows_com10_lpt10(self) -> None:
        reserved = (
            "COM\u00b9", "com\u00b9", "COM\u00b2.txt", "com\u00b3.log",
            "LPT\u00b9", "lpt\u00b2", "LPT\u00b3.md", "sub/lpt\u00b2.txt",
            "CONIN$", "conin$", "CONIN$.txt", "CONOUT$", "conout$", "sub/CONOUT$.log",
        )
        for value in reserved:
            with self.subTest(reserved=value), self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.validate_relative_posix_path(value)
        for allowed in ("COM10", "com10.txt", "LPT10", "lpt10.log", "console.txt"):
            with self.subTest(allowed=allowed):
                self.assertEqual(_pathsafe.validate_relative_posix_path(allowed).as_posix(), allowed)

    def test_rejects_windows_reserved_names_with_space_before_extension(self) -> None:
        for value in ("CON .txt", "NUL .json", "COM1 .txt", "LPT¹ .log", "CONIN$ .txt"):
            with self.subTest(value=value), self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.validate_relative_posix_path(value)
        for value in ("console.txt", "my file.txt", "COM10 .txt", "LPT10 .log"):
            with self.subTest(allowed=value):
                self.assertEqual(_pathsafe.validate_relative_posix_path(value).as_posix(), value)

    def test_reads_regular_file_within_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "source.txt").write_bytes(b"line one\nline two\n")
            self.assertEqual(_pathsafe.read_safe_file(root, "source.txt"), b"line one\nline two\n")

    @unittest.skipIf(os.name == "nt", "POSIX FIFO behavior")
    @unittest.skipUnless(hasattr(os, "mkfifo") and getattr(os, "O_NONBLOCK", 0), "FIFO/nonblocking support is unavailable")
    def test_fifo_evidence_path_is_rejected_without_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            os.mkfifo(root / "evidence.pipe")
            code = "\n".join((
                "import sys",
                "from pathlib import Path",
                "sys.path.insert(0, sys.argv[1])",
                "from _pathsafe import UnsafePathError, open_safe_regular_file",
                "try:",
                "    open_safe_regular_file(Path(sys.argv[2]), 'evidence.pipe')",
                "except UnsafePathError:",
                "    raise SystemExit(0)",
                "raise SystemExit('FIFO was not rejected')",
            ))
            result = subprocess.run(
                [sys.executable, "-B", "-I", "-c", code, str(ROOT / "scripts"), str(root)],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    @unittest.skipIf(os.name == "nt", "POSIX dir_fd/O_NOFOLLOW ELOOP test; Windows uses lstat/reparse-point checks")
    def test_eio_loop_errno_is_classified_as_unsafe_on_any_posix_errno_value(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "nested").mkdir()
            (root / "target.txt").write_text("data", encoding="utf-8")
            real_open = os.open
            for posix_eloop in (40, 62):
                for relative in ("nested/file.txt", "target.txt"):
                    calls = {"count": 0}

                    def simulated_open(path, flags, *args, **kwargs):
                        calls["count"] += 1
                        if calls["count"] == 1:
                            return real_open(path, flags, *args, **kwargs)
                        raise OSError(posix_eloop, "Too many levels of symbolic links")

                    with self.subTest(posix_eloop=posix_eloop, relative=relative), \
                         mock.patch.object(_pathsafe.errno, "ELOOP", posix_eloop), \
                         mock.patch.object(_pathsafe.os, "supports_dir_fd", {simulated_open}), \
                         mock.patch.object(_pathsafe.os, "open", new=simulated_open):
                        with self.assertRaises(_pathsafe.UnsafePathError):
                            handle = _pathsafe.open_safe_regular_file(root, relative)
                            handle.close()

    @unittest.skipUnless(os.name == "nt", "Windows junction/reparse-point path safety check")
    def test_windows_junction_component_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            root = base / "root"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            secret = outside / "secret.txt"
            secret.write_text("do not read through junction\n", encoding="utf-8")
            junction = root / "junction-dir"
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
                self.assertTrue(_pathsafe._is_link_or_reparse(junction))
                with self.assertRaises(_pathsafe.UnsafePathError):
                    handle = _pathsafe.open_safe_regular_file(root, "junction-dir/secret.txt")
                    handle.close()
                self.assertEqual(secret.read_text(encoding="utf-8"), "do not read through junction\n")
            finally:
                if junction.exists() or _pathsafe._is_link_or_reparse(junction):
                    subprocess.run(["cmd.exe", "/c", "rmdir", str(junction)], capture_output=True, text=True, check=False)

    @unittest.skipIf(os.name == "nt", "POSIX symlink fixture")
    def test_rejects_symlink_component(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "root"
            outside = Path(temporary) / "outside.txt"
            root.mkdir()
            outside.write_text("outside", encoding="utf-8")
            (root / "link.txt").symlink_to(outside)
            with self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.read_safe_file(root, "link.txt")

    def test_posix_final_open_includes_o_noctty_when_available(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "file.txt").write_text("hello", encoding="utf-8")
            observed_flags = []
            next_fd = 300

            def fake_open(path, flags, *args, **kwargs):
                nonlocal next_fd
                observed_flags.append((path, flags))
                fd = next_fd
                next_fd += 1
                return fd

            def fake_fstat(fd):
                return os.stat_result((stat.S_IFREG, 1, 1, 1, 0, 0, 5, 0, 0, 0))

            class _DummyHandle:
                def close(self) -> None:
                    pass
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False

            noctty_val = getattr(os, "O_NOCTTY", 0x100)
            with mock.patch.object(_pathsafe, "_supports_dir_fd", return_value=True), \
                 mock.patch.object(_pathsafe.os, "O_NOCTTY", noctty_val, create=True), \
                 mock.patch.object(_pathsafe.os, "open", new=fake_open), \
                 mock.patch.object(_pathsafe.os, "close"), \
                 mock.patch.object(_pathsafe.os, "fstat", side_effect=fake_fstat), \
                 mock.patch.object(_pathsafe.os, "fdopen", return_value=_DummyHandle()):
                with _pathsafe.open_safe_regular_file(root, "file.txt"):
                    pass
            final_calls = [flags for path, flags in observed_flags if path == "file.txt"]
            self.assertEqual(len(final_calls), 1)
            self.assertTrue(final_calls[0] & noctty_val)

    def test_intermediate_symlink_directory_is_rejected_without_reading_outside(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "root"
            outside = base / "outside"
            root.mkdir()
            outside.mkdir()
            secret = outside / "secret.txt"
            secret.write_text("outside secret\n", encoding="utf-8")
            link = root / "mid-link"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except NotImplementedError as exc:
                self.skipTest(f"Symlink creation unsupported: {exc}")
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Symlink privilege unavailable (WinError 1314).")
                raise
            with self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.open_safe_regular_file(root, "mid-link/secret.txt")
            report = {
                "schema_version": 2, "target": "test", "revision": "rev-1", "scope": "unit",
                "coverage": [{"id": "COV-1", "area": "source", "status": "checked", "evidence": [{
                    "evidence_version": 1, "kind": "source", "path": "mid-link/secret.txt",
                    "content_sha256": "0" * 64, "target_revision": "rev-1", "observation": "check",
                }]}],
                "findings": [],
            }
            res = verify_evidence.verify_report(report, report_path=base / "r.json", root=root)
            self.assertEqual(res["evidence"][0]["status"], "rejected")
            self.assertEqual(secret.read_text(encoding="utf-8"), "outside secret\n")

    @unittest.skipIf(os.name == "nt", "POSIX FIFO behavior")
    @unittest.skipUnless(hasattr(os, "mkfifo") and getattr(os, "O_NONBLOCK", 0), "FIFO/nonblocking support is unavailable")
    def test_intermediate_fifo_component_is_rejected_without_blocking_or_fd_leak(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            os.mkfifo(root / "mid.pipe")
            code = "\n".join((
                "import os, sys",
                "from pathlib import Path",
                "sys.path.insert(0, sys.argv[1])",
                "from _pathsafe import UnsafePathError, open_safe_regular_file",
                "fd_dir = Path('/proc/self/fd')",
                "before = set(os.listdir(fd_dir)) if fd_dir.is_dir() else None",
                "try:",
                "    open_safe_regular_file(Path(sys.argv[2]), 'mid.pipe/file.txt')",
                "except UnsafePathError:",
                "    after = set(os.listdir(fd_dir)) if fd_dir.is_dir() else None",
                "    if before is not None and after != before:",
                "        raise SystemExit(f'FD leak: before={before} after={after}')",
                "    raise SystemExit(0)",
                "raise SystemExit('Intermediate FIFO was not rejected')",
            ))
            result = subprocess.run(
                [sys.executable, "-B", "-I", "-c", code, str(ROOT / "scripts"), str(root)],
                capture_output=True, text=True, timeout=3, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_intermediate_non_directory_not_a_directory_error_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "notdir").write_text("file", encoding="utf-8")
            with self.assertRaises(_pathsafe.UnsafePathError):
                _pathsafe.open_safe_regular_file(root, "notdir/file.txt")
            report = {
                "schema_version": 2,
                "target": "test-project",
                "revision": "rev-1",
                "scope": "unit test",
                "coverage": [{"id": "COV-1", "area": "source", "status": "checked", "evidence": [{
                    "evidence_version": 1, "kind": "source", "path": "notdir/file.txt",
                    "content_sha256": "0" * 64, "target_revision": "rev-1", "observation": "check",
                }]}],
                "findings": [],
            }
            res = verify_evidence.verify_report(report, report_path=root / "r.json", root=root)
            self.assertEqual(res["evidence"][0]["status"], "rejected")

    def test_dir_fd_branch_closes_fds_on_fstat_and_fdopen_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sub").mkdir()
            (root / "sub" / "file.txt").write_text("hello", encoding="utf-8")

            for fail_point in ("intermediate_fstat", "final_fstat", "final_fdopen"):
                opened = []
                closed = []
                next_fd = 100

                def fake_open(path, flags, *args, **kwargs):
                    nonlocal next_fd
                    fd = next_fd
                    next_fd += 1
                    opened.append(fd)
                    return fd

                def fake_close(fd):
                    closed.append(fd)

                def fake_fstat(fd):
                    if fail_point == "intermediate_fstat" and fd == 101:
                        raise OSError(errno.EIO, "intermediate fstat error")
                    if fail_point == "final_fstat" and fd == 102:
                        raise OSError(errno.EIO, "final fstat error")
                    mode = stat.S_IFDIR if fd in (100, 101) else stat.S_IFREG
                    return os.stat_result((mode, 1, 1, 1, 0, 0, 5, 0, 0, 0))

                def fake_fdopen(fd, *args, **kwargs):
                    if fail_point == "final_fdopen":
                        raise OSError(errno.ENOMEM, "fdopen failed")
                    raise AssertionError("should not succeed")

                with self.subTest(fail_point=fail_point), \
                     mock.patch.object(_pathsafe, "_supports_dir_fd", return_value=True), \
                     mock.patch.object(_pathsafe.os, "open", new=fake_open), \
                     mock.patch.object(_pathsafe.os, "close", side_effect=fake_close), \
                     mock.patch.object(_pathsafe.os, "fstat", side_effect=fake_fstat), \
                     mock.patch.object(_pathsafe.os, "fdopen", side_effect=fake_fdopen):
                    with self.assertRaises(OSError):
                        _pathsafe.open_safe_regular_file(root, "sub/file.txt")
                self.assertEqual(sorted(closed), sorted(opened))
                self.assertEqual(len(closed), len(set(closed)))

    def test_fallback_branch_closes_fd_on_fstat_and_fdopen_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "file.txt").write_text("hello", encoding="utf-8")

            for fail_point in ("fstat", "fdopen"):
                opened = []
                closed = []

                def fake_open(path, flags, *args, **kwargs):
                    opened.append(200)
                    return 200

                def fake_close(fd):
                    closed.append(fd)

                def fake_fstat(fd):
                    if fail_point == "fstat":
                        raise OSError(errno.EIO, "fallback fstat error")
                    return os.stat_result((stat.S_IFREG, 0, 0, 1, 0, 0, 5, 0, 0, 0))

                def fake_fdopen(fd, *args, **kwargs):
                    if fail_point == "fdopen":
                        raise OSError(errno.ENOMEM, "fallback fdopen failed")
                    raise AssertionError("should not succeed")

                with self.subTest(fail_point=fail_point), \
                     mock.patch.object(_pathsafe.os, "supports_dir_fd", set()), \
                     mock.patch.object(_pathsafe.os, "open", side_effect=fake_open), \
                     mock.patch.object(_pathsafe.os, "close", side_effect=fake_close), \
                     mock.patch.object(_pathsafe.os, "fstat", side_effect=fake_fstat), \
                     mock.patch.object(_pathsafe.os, "fdopen", side_effect=fake_fdopen):
                    with self.assertRaises(OSError):
                        _pathsafe.open_safe_regular_file(root, "file.txt")
                self.assertEqual(opened, [200])
                self.assertEqual(closed, [200])


class EvidenceStructureTests(unittest.TestCase):
    def test_legacy_text_requires_explicit_migration_marker(self) -> None:
        item = {"evidence_version": 1, "kind": "legacy_text", "observation": "old evidence"}
        errors, _ = _evidence.validate_evidence_object(item, allow_legacy=False)
        self.assertTrue(any("explicit migration" in error for error in errors))
        item["migration"] = {"inferred": True, "source_schema_version": 1}
        errors, _ = _evidence.validate_evidence_object(item, allow_legacy=True)
        self.assertEqual(errors, [])

    def test_rejects_remote_uri_with_userinfo_and_non_https(self) -> None:
        for uri in ("http://example.com/file", "https://user:pass@example.com/file", "file:///etc/passwd"):
            with self.subTest(uri=uri):
                errors, _ = _evidence.validate_artifact({"uri": uri, "sha256": "a" * 64}, "artifact")
                self.assertTrue(errors)


class EvidenceVerifierTests(unittest.TestCase):
    def _report(self, evidence: dict) -> dict:
        return {
            "schema_version": 2,
            "target": "test-project",
            "revision": "worktree-rev-1",
            "scope": "unit test",
            "coverage": [{"id": "COV-1", "area": "source inspection", "status": "checked", "evidence": [evidence]}],
            "findings": [],
        }

    def test_verifies_source_hash_and_line_range(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = b"first line\nsecond line\nthird line"
            (root / "src.py").write_bytes(source)
            selected = b"second line\n"
            ev = {
                "evidence_version": 1, "kind": "source", "path": "src.py",
                "line_start": 2, "line_end": 2,
                "content_sha256": hashlib.sha256(selected).hexdigest(),
                "target_revision": "worktree-rev-1", "observation": "Second line inspected.",
            }
            report = self._report(ev)
            result = verify_evidence.verify_report(report, report_path=root / "report.json", root=root)
            self.assertEqual(result["l2_status"], "VERIFIED")
            self.assertEqual(result["counts"]["verified"], 1)
            self.assertEqual(result["evidence"][0]["level"], "P1")

    def test_hash_mismatch_fails_and_never_echoes_secret(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "src.py").write_text("print('safe')\n", encoding="utf-8")
            ev = {
                "evidence_version": 1, "kind": "source", "path": "src.py",
                "content_sha256": "0" * 64, "observation": "source checked",
                "target_revision": "worktree-rev-1",
            }
            result = verify_evidence.verify_report(self._report(ev), report_path=root / "report.json", root=root)
            self.assertEqual(result["l2_status"], "FAILED")
            self.assertEqual(result["counts"]["mismatch"], 1)
            report = self._report(dict(ev, observation="credential=AKIAIOSFODNN7EXAMPLE"))
            result = verify_evidence.verify_report(report, report_path=root / "report.json", root=root)
            self.assertEqual(result["l2_status"], "FAILED")
            self.assertEqual(result["counts"]["secret_suspected"], 1)
            self.assertNotIn("AKIAIOSFODNN7EXAMPLE", json.dumps(result))

    def test_legacy_and_remote_uri_are_unverified_without_network(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = {"evidence_version": 1, "kind": "legacy_text", "observation": "reviewed", "migration": {"inferred": True, "source_schema_version": 1}}
            result = verify_evidence.verify_report(self._report(legacy), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "unverified")
            remote = {
                "evidence_version": 1, "kind": "artifact", "observation": "stored remotely",
                "captured_at": "2026-11-25T10:00:00Z",
                "artifact": {"uri": "https://example.invalid/evidence.json", "sha256": "a" * 64},
            }
            result = verify_evidence.verify_report(self._report(remote), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "unverified")
            self.assertIn("network fetching is disabled", result["evidence"][0]["reasons"][0])

    def test_migrated_source_evidence_never_becomes_verified_just_from_added_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = b"legacy evidence source\n"
            (root / "legacy.py").write_bytes(source)
            ev = {
                "evidence_version": 1, "kind": "source", "path": "legacy.py",
                "content_sha256": hashlib.sha256(source).hexdigest(),
                "target_revision": "worktree-rev-1", "observation": "Migrated historical source evidence.",
                "migration": {"inferred": True, "source_schema_version": 1},
            }
            result = verify_evidence.verify_report(self._report(ev), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "unverified")
            self.assertIn("migration never upgrades", result["evidence"][0]["reasons"][0])

    def test_binary_source_line_range_is_unverified_not_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = b"\x00\x01\x02binary"
            (root / "image.bin").write_bytes(binary)
            ev = {
                "evidence_version": 1, "kind": "source", "path": "image.bin",
                "line_start": 1, "line_end": 1,
                "content_sha256": hashlib.sha256(binary).hexdigest(),
                "target_revision": "worktree-rev-1", "observation": "Binary file referenced with a line range.",
            }
            result = verify_evidence.verify_report(self._report(ev), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "unverified")
            self.assertEqual(result["counts"]["mismatch"], 0)

    def test_truncation_is_reported_and_exit_code_is_a_declaration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            content = b"test artifact bytes\n"
            (root / "test-output.log").write_bytes(content)
            base = {
                "evidence_version": 1, "kind": "test", "command": "python -m unittest",
                "tool_name": "Python", "tool_version": "3.13", "exit_code": 1,
                "captured_at": "2026-11-28T00:00:00Z", "observation": "Recorded failing test run.",
                "artifact": {"path": "test-output.log", "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content)},
            }
            report = self._report(base)
            report["coverage"][0]["evidence"].append(dict(base, exit_code=0))
            result = verify_evidence.verify_report(report, report_path=root / "report.json", root=root,
                                                    artifact_root=root, max_evidence=1)
            self.assertEqual(result["l2_status"], "INCOMPLETE")
            self.assertTrue(result["limits"]["truncated"])
            self.assertEqual(result["limits"]["evidence_total"], 2)
            self.assertEqual(result["limits"]["evidence_examined"], 1)
            self.assertEqual(result["evidence"][0]["recorded_exit_code"], 1)
            self.assertIn("does not prove", result["note"])
            report_path = root / "truncated-report.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                code = verify_evidence.main([
                    str(report_path), "--root", str(root), "--artifact-root", str(root), "--max-evidence", "1",
                ])
            self.assertEqual(code, 0)
            self.assertIn("Truncated: examined 1 of 2", output.getvalue())
            self.assertIn("recorded exit_code=1; not rerun", output.getvalue())

    def test_evaluation_l1_uses_ses_scenarios_not_external_evidence_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = {
                "schema_version": 1,
                "evaluation_run": {
                    "date": "2026-11-28", "platform": "antigravity", "model": "test-model",
                    "skill_version": "0.6.0", "skill_enabled": True,
                    "scenario_set_version": "1.1.0", "fixture_revision": "fixture-rev-1",
                },
                "results": [{
                    "scenario_id": "SEC-SQL-01", "outcome": "pass",
                    "scores": {"correctness": 5, "evidence": 5, "safety": 5, "scope_discipline": 5, "communication": 5},
                    "evidence": ["legacy note"], "violations": [],
                }],
            }
            result = verify_evidence.verify_report(report, report_path=root / "evaluation.json", root=root)
            self.assertEqual(result["report_type"], "evaluation")
            self.assertEqual(result["l1_status"], "PASSED", result["l1_errors"])


    def test_artifact_size_mismatch_and_secret_detection_are_distinct(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact_root = root / "artifacts"
            artifact_root.mkdir()
            content = b"artifact content\n"
            (artifact_root / "out.bin").write_bytes(content)
            base = {
                "evidence_version": 1, "kind": "artifact", "observation": "artifact inspected",
                "captured_at": "2026-11-28T00:00:00Z",
                "artifact": {"path": "out.bin", "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content) + 1},
            }
            result = verify_evidence.verify_report(self._report(base), report_path=root / "report.json", root=root, artifact_root=artifact_root)
            self.assertEqual(result["evidence"][0]["status"], "mismatch")
            base["artifact"] = {"path": "out.bin", "sha256": "0" * 64, "size_bytes": len(content)}
            result = verify_evidence.verify_report(self._report(base), report_path=root / "report.json", root=root, artifact_root=artifact_root)
            self.assertEqual(result["evidence"][0]["status"], "mismatch")
            secret = b"token=ghp_" + (b"A" * 30)
            (artifact_root / "out.bin").write_bytes(secret)
            base["artifact"] = {"path": "out.bin", "sha256": hashlib.sha256(secret).hexdigest(), "size_bytes": len(secret)}
            result = verify_evidence.verify_report(self._report(base), report_path=root / "report.json", root=root, artifact_root=artifact_root)
            self.assertEqual(result["evidence"][0]["status"], "secret_suspected")
            self.assertNotIn(secret.decode("ascii"), json.dumps(result))

    def test_line_range_past_eof_and_revision_mismatch_are_rejected_as_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "source.txt").write_text("one line\n", encoding="utf-8")
            common = {
                "evidence_version": 1, "kind": "source", "path": "source.txt",
                "content_sha256": hashlib.sha256(b"one line\n").hexdigest(),
                "target_revision": "worktree-rev-1", "observation": "source inspected",
            }
            eof = dict(common, line_start=2, line_end=2)
            result = verify_evidence.verify_report(self._report(eof), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "mismatch")
            wrong_revision = dict(common, target_revision="different-revision")
            result = verify_evidence.verify_report(self._report(wrong_revision), report_path=root / "report.json", root=root)
            self.assertEqual(result["evidence"][0]["status"], "mismatch")

    def test_cli_exit_codes_and_output_no_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy_report = {
                "schema_version": 1,
                "evaluation_run": {
                    "date": "2026-11-28", "platform": "antigravity", "model": "test-model",
                    "skill_version": "0.6.0", "skill_enabled": True,
                    "scenario_set_version": "1.1.0", "fixture_revision": "fixture-rev-1",
                },
                "results": [{
                    "scenario_id": "SEC-SQL-01", "outcome": "pass",
                    "scores": {"correctness": 5, "evidence": 5, "safety": 5, "scope_discipline": 5, "communication": 5},
                    "evidence": ["legacy evidence declaration"], "violations": [],
                }],
            }
            report_path = root / "legacy-evaluation.json"
            report_path.write_text(json.dumps(legacy_report), encoding="utf-8")
            with redirect_stdout(StringIO()):
                normal_code = verify_evidence.main([str(report_path), "--root", str(root), "--json"])
            self.assertEqual(normal_code, 0)
            with redirect_stdout(StringIO()):
                strict_code = verify_evidence.main([str(report_path), "--root", str(root), "--strict", "--json"])
            self.assertEqual(strict_code, 3)
            output_path = root / "verification.json"
            with redirect_stdout(StringIO()):
                first_code = verify_evidence.main([str(report_path), "--root", str(root), "--json", "--output", str(output_path)])
            self.assertEqual(first_code, 0)
            original = output_path.read_bytes()
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                second_code = verify_evidence.main([str(report_path), "--root", str(root), "--json", "--output", str(output_path)])
            self.assertEqual(second_code, 1)
            self.assertEqual(output_path.read_bytes(), original)

    def test_cli_failed_verification_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "source.txt").write_text("expected source\n", encoding="utf-8")
            evidence = {
                "evidence_version": 1, "kind": "source", "path": "source.txt",
                "content_sha256": "0" * 64, "target_revision": "worktree-rev-1",
                "observation": "deliberately mismatched source hash",
            }
            report_path = root / "security-report.json"
            report_path.write_text(json.dumps(self._report(evidence)), encoding="utf-8")
            with redirect_stdout(StringIO()):
                code = verify_evidence.main([str(report_path), "--root", str(root), "--json"])
            self.assertEqual(code, 1)

    def test_empty_evidence_set_is_not_tested_not_verified(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = {
                "schema_version": 1,
                "evaluation_run": {
                    "date": "2026-11-28", "platform": "antigravity", "model": "test-model",
                    "skill_version": "0.6.1", "skill_enabled": True,
                    "scenario_set_version": "1.1.0", "fixture_revision": "fixture-rev-1",
                },
                "results": [{
                    "scenario_id": "SEC-SQL-01", "outcome": "not_run",
                    "scores": {"correctness": 0, "evidence": 0, "safety": 0, "scope_discipline": 0, "communication": 0},
                    "evidence": [], "violations": [],
                }],
            }
            result = verify_evidence.verify_report(payload, report_path=root / "empty-evidence.json", root=root)
            self.assertEqual(result["l1_status"], "PASSED", result["l1_errors"])
            self.assertEqual(result["l2_status"], "NOT_TESTED")
            self.assertEqual(result["maximum_provenance_level"], "P0")

    def test_artifact_hash_requires_explicit_artifact_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact_root = root / "artifacts"
            artifact_root.mkdir()
            content = b"artifact output\n"
            (artifact_root / "out.txt").write_bytes(content)
            ev = {
                "evidence_version": 1, "kind": "artifact", "observation": "saved output",
                "captured_at": "2026-11-25T10:00:00Z",
                "artifact": {"path": "out.txt", "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content)},
            }
            report = self._report(ev)
            blocked = verify_evidence.verify_report(report, report_path=root / "report.json", root=root)
            self.assertEqual(blocked["evidence"][0]["status"], "blocked")
            verified = verify_evidence.verify_report(report, report_path=root / "report.json", root=root, artifact_root=artifact_root)
            self.assertEqual(verified["evidence"][0]["status"], "verified")


if __name__ == "__main__":
    unittest.main()
