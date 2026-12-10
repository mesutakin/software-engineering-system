# SES v1.0.0 — release checklist

Use this checklist after uploading the repository and before creating the `v1.0.0` tag.

## Repository and CI

- [ ] Repository root contains the SES source files (not a ZIP nested inside an otherwise empty repository).
- [ ] `.github/workflows/validate-skill.yml` is visible in GitHub.
- [ ] The push-triggered `Validate Skill Package` workflow completed successfully.
- [ ] All nine jobs passed: Ubuntu/macOS/Windows × Python 3.9/3.11/3.13.
- [ ] No required test was silently skipped on Windows; Windows junction tests executed.

## Windows / Antigravity smoke check

- [ ] Run `scripts/verify_windows_release.ps1` from the repository root in Windows PowerShell.
- [ ] Confirm `test_safe_remove_cleans_broken_windows_junction_without_following` reports `ok` (not `skipped`).
- [ ] In Antigravity, reload skills and verify `/ses` and `/ses-help` discovery.
- [ ] Smoke-test `review`, `security audit`, `evidence verify`, and the plan/diff approval flow.

## Publish

- [ ] Review `reports/v1.0.0-release-gate.md` and replace remaining `NOT_RUN` items only with actual evidence.
- [ ] Confirm `VERSION` and `bundles/ses-help/VERSION` both read `1.0.0`.
- [ ] Do not publish if any P1/P2 defect or required CI failure remains.
- [ ] Once all required gates are green and the owner approves, push/create the `v1.0.0` tag. The release workflow will build and publish the release assets automatically.

A green local test run does not substitute for the GitHub Actions matrix or the final Windows junction/GUI checks.
