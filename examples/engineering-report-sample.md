# Engineering Report Sample: Managed Skill Installer

> **Illustrative report format only.** This sample demonstrates how to report scope, evidence, and limitations. Any commands and outcomes shown in a real report must be replaced with outputs actually produced by that run. This document is not evidence that the current Skill installer was tested in every listed environment.

- **Report ID:** ENG-EXAMPLE-01
- **Task:** Add safe managed installation and update behavior to a local Skill package
- **Status:** Example — verification status must be completed by the engineer running the work

## 1. Objective and Scope

Provide a no-overwrite default install, a guarded managed update path, backup/rollback behavior, and accessible CLI output without changing unrelated application files.

## 2. Changes to Record

| Area | What to describe | Evidence to attach |
|---|---|---|
| Installer | Source validation, target classification, backup, staging, activation, and rollback behavior. | Diff and relevant test cases. |
| Compatibility | Preserved platform targets, scope flags, project root, copy/symlink modes, and existing defaults. | CLI help and invocation tests. |
| Security | Path containment, symlink handling, manifest validation, permissions, and error behavior. | Negative tests and review findings. |
| Documentation | Updated install, update, recovery, and platform limitations. | Link/path validation output. |

## 3. Verification Record

Complete this table only after executing the commands in the target checkout.

| Check | Exact command | Result | Environment / notes |
|---|---|---|---|
| Package validation | `python3 -I "$SKILL_DIR/scripts/validate_skill.py"` | `Not run in this example` | Replace with actual output. |
| Installer tests | `python3 -I -m unittest discover -s "$SKILL_DIR/tests" -v` | `Not run in this example` | Include pass/fail/skip counts. |
| Syntax compilation | `python3 -I -m py_compile "$SKILL_DIR"/scripts/*.py "$SKILL_DIR"/tests/*.py` | `Not run in this example` | Record Python version. |
| CLI smoke test | `python3 -I "$SKILL_DIR/scripts/install.py" --help` | `Not run in this example` | Record exit code. |
| Cross-platform checks | CI workflow URL/run ID | `Not run in this example` | Do not infer from workflow configuration alone. |

## 4. Risks and Unverified Items

List platform-specific behavior, untested filesystems, unavailable credentials or hardware, skipped tests, and any security review findings that remain open. State the impact and a concrete verification action for each item.

## 5. Delivery and Recovery

Record the exact package/archive filename and checksum if one was produced, the backup/rollback procedure, and any user action required. Distinguish clearly between source changes, tested changes, packaged artifacts, and deployed changes.
