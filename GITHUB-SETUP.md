# SES — GitHub repository setup

This folder is the **repository source tree**. Upload its contents to the root of a new GitHub repository; do not upload the outer ZIP as a single repository file.

## Recommended upload path (Windows)

1. Create an empty GitHub repository. Do not initialize it with a README, `.gitignore`, or license because these files are already included here.
2. Download and extract `SES-v1.0.0-GitHub-Repository.zip`.
3. Install/open GitHub Desktop and clone the empty repository to your computer.
4. Copy **all contents** of the extracted SES folder into the cloned repository folder. Include hidden files and folders, especially `.github/` and `.gitignore`.
5. In GitHub Desktop, review the changed-file list. Confirm that both workflow files appear:
   - `.github/workflows/validate-skill.yml`
   - `.github/workflows/release.yml`
6. Commit the files with a message such as `Prepare SES v1.0.0 release candidate` and push to GitHub.
7. Open the repository's **Actions** tab. The `Validate Skill Package` workflow starts on the push and runs Ubuntu, macOS, and Windows with Python 3.9, 3.11, and 3.13 (nine matrix jobs).

The `.gitignore` in this package keeps generated archives, checksums, caches, secrets, and local project memory out of source control. It does **not** ignore the GitHub workflows.

## What belongs in the repository

- Product source: `SKILL.md`, `bundles/`, `scripts/`, `references/`, `adapters/`, `commands/`, `schemas/`, `templates/`, `evaluations/`, `examples/`, and `tests/`.
- Project governance: `LICENSE`, `SECURITY.md`, `SUPPORT.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `THIRD_PARTY_NOTICES.md`.
- GitHub automation: `.github/workflows/` and `.github/PULL_REQUEST_TEMPLATE.md`.
- Release documentation: `CHANGELOG.md`, `reports/v1.0.0-release-gate.md`, `RELEASE-NOTES-v1.0.0.md`, and this guide.

Do not add local `.env` files, secrets, personal project-memory data, `.git/`, Python caches, or generated ZIPs to the repository.

## Release workflow — important

`validate-skill.yml` runs on pushes and pull requests. Fix any failed matrix job before considering a stable release.

`release.yml` runs only when a `v*` tag is pushed. After its nine verification jobs pass, it builds the distribution ZIP and publishes the GitHub Release automatically. **Do not create or push `v1.0.0` until the Actions matrix is green and the final Windows/Antigravity smoke check is complete.** Do not create a manual draft release first; the workflow is designed to publish it.

## Distribution asset versus repository archive

- `SES-v1.0.0-GitHub-Repository.zip` is for preparing the GitHub source repository.
- `ses-v1.0.0.zip` in the release-assets folder is the Agent Skill distribution artifact produced by `scripts/build_release.py`.
- The `.sha256` sidecar verifies the exact distribution ZIP bytes. It is not a digital signature.

See `RELEASE-CHECKLIST.md` before tagging.
