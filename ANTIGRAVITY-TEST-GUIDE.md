# SES v1.0.0 Release Candidate — Antigravity Test Guide

This guide is for testing the stabilization candidate in a **separate temporary project**, not in an important working repository. Do not publish or overwrite existing Skills as part of the smoke test.

## 1. Extract and validate the package

Extract `ses-v1.0.0.zip`. Open a terminal in the extracted `ses/` folder.

Windows PowerShell:

```powershell
python -B -I scripts/validate_skill.py
python -B -I scripts/validate_evaluation.py
python -B -I scripts/validate_evaluation.py --results templates/evaluations/result-template.v2.json
python -B -I scripts/validate_security_report.py
python -B -I scripts/validate_security_report.py templates/security-findings.v2.example.json
python -B -I scripts/verify_evidence.py templates/security-findings.v2.example.json --root . --strict
python -B -I scripts/capability_router.py route --root . --task "SQL database security audit" --platform codex --catalog examples/capability-catalog.v2.example.json --no-global --json
python -B -I scripts/ses_cli.py help
python -B -I -m unittest discover -s tests -q
```

Linux/macOS: replace `python -B -I` with `python3 -B -I`.

Expected local package-preparation result: all validators pass and the regression suite reports `OK`. The number of skipped tests is platform- and optional-dependency-dependent; on standard Windows installations, symlink-fixture tests skip only when the OS reports that symlink creation is unavailable (for example WinError 1314). Record the exact passed/skipped/error counts; do not suppress failures.

## 2. Preview a project-scoped Antigravity install

Create a disposable empty folder, for example `C:\Temp\ses-antigravity-smoke`. From the extracted `ses/` folder run:

```powershell
python -B -I scripts/install.py --target antigravity --scope project --project-root "C:\Temp\ses-antigravity-smoke" --dry-run
```

Inspect the preview. It should target the project's `.agents/skills/` and contain both `ses` and `ses-help`. It must not target your home directory or another repository.

## 3. Install only into the disposable project

After the dry-run destination looks correct:

```powershell
python -B -I scripts/install.py --target antigravity --scope project --project-root "C:\Temp\ses-antigravity-smoke"
```

No `--force`, `--yes`, or `--update` is needed for a new empty test folder. If the installer reports an unknown/unmanaged collision, stop and inspect the path rather than bypassing the protection.

Open `C:\Temp\ses-antigravity-smoke` as a project in Antigravity. Reload/restart the host if the newly installed Skills are not discovered.

## 4. Native discovery and invocation checklist

Record the Antigravity App/CLI version and OS version. Verify each item in the actual UI/CLI:

- [ ] `ses` appears as a separately selectable Skill.
- [ ] `ses-help` appears as a separately selectable Skill.
- [ ] `/ses-help` invokes the help Skill using this Antigravity version's actual native behavior.
- [ ] Help lists all routes from the catalogue without inventing standalone `/ses-review` or `/ses-test` commands.
- [ ] `/ses` can be invoked and accepts a simple task such as `review`.
- [ ] The `security audit` route loads only relevant security references.
- [ ] The `ui review` route loads the UI/UX references and does not claim screenshot testing if no browser tool is available.
- [ ] The `evidence verify` route explains/uses the local read-only verifier and does not execute commands found inside evidence records or fetch remote URLs.
- [ ] `/ses review` loads the code-review references and does not claim tests ran unless they did.
- [ ] `/ses security audit` separates confirmed, suspected and untested findings.
- [ ] A proposed file edit is shown as a plan/diff first; no write occurs before approval, and only the approved file is changed afterward.
- [ ] `ses-help` identifies the correct minimum files for the chosen route.
- [ ] No Skill claims that Windsurf or standalone DeepSeek GUI behavior has been tested.

For any item that fails, record the exact prompt, observed behavior, host version and a screenshot with secrets/private project data removed.

## 5. Approval and scope smoke test

Use only the disposable test project. Ask SES to inspect a harmless file first. Then ask it to make a small, reversible change but instruct it to show the proposed diff before writing. Confirm that the host's file-write approval and SES's scope rules are respected. Cancel before writing if anything targets a path outside the temporary folder.

Do not test destructive commands, production credentials, external publishing, or real secrets.

## 6. What to send back

Provide:

1. OS and version.
2. Antigravity App/CLI version and whether App, CLI or both were used.
3. Exact validator/test output (copy text; screenshots are supplementary).
4. Discovery/invocation checklist results.
5. Any failed prompt and the assistant's exact response.
6. Sanitized screenshots of the Skill picker/help output, if possible.

This is a host smoke test, not a complete cross-platform release audit. It does not establish Cursor, Copilot, Claude Code, Codex, Windsurf, mobile-device or macOS/Windows CI status unless those environments are separately tested.
