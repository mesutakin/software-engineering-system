# Changelog

## 1.0.0 — 2026-12-01 (release candidate; public tag pending external CI and final independent review)

- Prevented project inspection from blocking on FIFO `package.json` or `composer.json` entries by using non-blocking, non-controlling-terminal file opens where supported, followed by regular-file validation and descriptor cleanup.
- Rejected release output directories inside non-excluded source-tree paths before creating the directory or archive, preventing archive self-inclusion and unbounded growth.
- Corrected terminal text sanitization so tabs, carriage returns, line feeds, and Unicode line/paragraph separators become spaces before remaining control/format characters are removed.
- Rejected Windows reserved device names whose pre-extension stem contains trailing spaces (for example, `CON .txt`) while preserving ordinary names such as `COM10`.
- Added a Windows-only regression test for removing a broken directory junction. The test is included but must execute on Windows CI; it is not claimed as locally verified in this build.

- Hardened POSIX evidence verification against FIFO/named-pipe hangs by opening candidate files non-blockingly before regular-file validation; added a timeout-bounded FIFO regression test.
- Made link/junction classification fail closed on unexpected filesystem inspection errors across the installer, package validator, project-memory tooling and manifest generator, while retaining explicit handling for missing paths.
- Strengthened terminal help catalogue validation so malformed or duplicate route records produce controlled errors instead of uncaught exceptions.
- Corrected focused topic filtering for text and JSON help output; exact command topics no longer display unrelated sibling routes.
- Updated the Evidence verifier's reported version to 1.0.0.
- Expanded regression coverage for FIFO handling, fail-closed filesystem checks, malformed help catalogues and topic filtering.
- Standardized CI and validation commands on bytecode-free isolated Python execution; syntax checks compile sources in memory and do not create `__pycache__` files.
- Recorded the completed Windows 10 / Python 3.13.14 regression run and owner-performed Antigravity GUI smoke tests. Linux/macOS and the complete GitHub Actions matrix remain external release gates; this candidate must not be tagged/published until those gates pass.
- Made all security/integrity directory walks (`validate_skill.py`, `update_manifest.py`, `install.py`, `project_memory.py`, `build_release.py`) fail closed on `os.scandir` errors (`EACCES`, `EIO`) and added fault-injection regression tests.
- Classified every entry in `install.py` (`_entry_map`, `_tree_snapshot`, `_copy_path_no_follow`, `_preserve_extra_entries`) via `lstat()` so FIFOs, sockets, and device nodes are rejected before hashing, copying, or cross-device (`EXDEV`) backup fallback.
- Made `project_bootstrap.is_link_or_junction()` fail closed on unexpected `OSError` while keeping missing paths as non-links.
- Fixed Python 3.9 compatibility in `build_release.py` by replacing `Path.write_text(..., newline="\n")` with `Path.open(..., newline="\n")`, added Windows junction/reparse-point rejection, and cleaned up partial archives on failure.
- Closed POSIX `dir_fd` and fallback file descriptors in `_pathsafe.py` across `fstat`/`fdopen` exception paths without double-closing, and mapped intermediate `NotADirectoryError` entries to `UnsafePathError`.
- Replaced `shutil.rmtree` in `install.py` `_safe_remove` with junction-safe `_safe_rmtree` (protecting Python 3.9–3.11 on Windows), guarded legacy `v0.1/v0.2` detection against junctioned subdirectories, and tightened `ses_cli.py` catalogue/path/ANSI/unknown-topic JSON handling.
- Split multi-command validation steps in `.github/workflows/validate-skill.yml` and `.github/workflows/release.yml` into single-command steps so PowerShell on Windows cannot mask earlier non-zero exit codes.
- Extended `_pathsafe.py` Windows reserved device-name rejection to cover superscript `COM¹`–`COM³`, `LPT¹`–`LPT³`, `CONIN$`, and `CONOUT$` (case-insensitive, with or without extensions), added `O_NOCTTY` on final POSIX opens, added real intermediate symlink/FIFO path tests, and clarified `compare_evaluations.py` verifier-result trust boundaries in documentation.

## 0.6.2 — 2026-11-28 (stabilization candidate; Windows regression fixes, external CI and host smoke tests pending)

- Fixed `SafePathTests.test_eio_loop_errno_is_classified_as_unsafe_on_any_posix_errno_value` (WIN-001) to skip on Windows where `lstat`/reparse-point checks are used instead of POSIX `dir_fd`/`O_NOFOLLOW`, preserve Linux `40` and macOS `62` `ELOOP` checks, close any unexpected file handle to avoid `ResourceWarning`, and added `SafePathTests.test_windows_junction_component_is_rejected` for real Windows junction path-guard coverage.
- Fixed `InstallerTests.test_windows_junction_is_rejected_by_install_and_path_guards` (WIN-002) to invoke `mklink /J` with proper `cmd.exe /c` list arguments and assert junction creation instead of silently skipping on quoting errors, with safe junction cleanup.
- Added `InstallerTests.test_update_refuses_junctioned_user_added_entry` (WIN-003) to verify `--update` refuses Windows junctioned user-added directories without following or deleting external user data.
- Narrowed `InstallerTests.test_manifest_validation_rejects_symlinked_parent_escape` (WIN-004) to use `_create_symlink_or_skip` so only `NotImplementedError` and `WinError 1314` skip while other `OSError` failures surface.

## 0.6.1 — 2026-11-28 (stabilization candidate; external CI and host smoke tests pending)

- Fixed release-mode evaluation gating: ineligible comparisons now return a non-zero CLI status, and legacy v1 comparisons can never be release-eligible.
- Hardened verification-result acceptance so release comparisons require a complete, non-truncated, clean L1/L2 P1 worktree-verification result with internally consistent evidence counts; this is integrity checking, not cryptographic authentication.
- Corrected POSIX `ELOOP` classification using `errno.ELOOP`, including macOS errno behavior, and added regression coverage.
- Fixed custom scenario-root fixture hashing in Evaluation validation/comparison and validate v1 inputs before migration; migration notes now accurately scope the fixture hash to migration-time files.
- Made Windows symlink fixture tests skip only when symlink privilege is unavailable, added a Windows junction/reparse regression test, and corrected installer progress wording.
- Expanded Evidence verifier regression coverage for binary ranges, hash/size mismatch, secret detection, revision mismatch, truncation, strict CLI exit codes and non-overwriting output.
- Improved evidence output to show truncation and recorded exit-code declarations, and clarify that P1 provenance does not prove a test or command succeeded.
- Corrected help formatting, all 15 route references, platform-support wording, test-guide expectations, README table structure and design-plan status descriptions.
- Expanded GitHub Actions validation to Linux/macOS/Windows and Python 3.9/3.11/3.13; CI now installs the optional JSON Schema test dependency.


## 0.6.0 — 2026-11-25 (preview candidate; host/OS smoke testing pending)

- Added Evaluation schema v2 with explicit full/subset run plans, complete/partial/aborted run status, score-free `not_run` records and typed evidence. Schema v1 remains readable for migration compatibility.
- Added non-destructive v1→v2 migration tools for evaluation and security reports; migrated legacy evidence remains unverified and is not release-grade.
- Added a shared evidence contract and read-only P1 provenance verifier with path/symlink protections, local file/hash checks, secret-shaped value detection, and no command execution or network fetch. Git-bound P2 verification and signed P3 attestation remain future work.
- Added a two-stage Capability Router: eligibility/trust/permission/dependency gates precede lexical relevance ranking; v1 catalogs remain review-only and rejected entries are excluded.
- Expanded capability discovery to explicit known shared roots for Cursor and GitHub Copilot, reports `compatible_hosts` and discovery coverage, and avoids arbitrary configuration crawling.
- Added technical references for project quality gates, stack profiles, web visual QA, native mobile verification, observability/performance and controlled AI behavior benchmarking.
- Added architecture fitness and script modularization design plans without enabling unpiloted repository-wide gates.
- Added v2 templates/examples and expanded the canonical `ses-help` task catalog.
- This preview does not include an automatic LLM benchmark runner, SAST/SCA scanning engine, visual regression execution engine, native device test harness, or GUI smoke verification for all hosts.

## 0.5.2 — 2026-11-24

- Prevented unexecuted (`not_run`) evaluation scenarios from claiming non-zero scores or violations while preserving schema v1's zero-placeholder representation.
- Excluded `not_run` scenarios from paired score averages, deltas and relative safety-regression denominators; candidate unexecuted scenarios are explicitly reported as safety-gate unverified.
- Added canonical paired coverage reporting and release-eligibility blockers; comparisons with zero scored pairs now fail clearly instead of returning a misleading zero average.
- Fixed Cursor user-scope installation so a custom `CODEX_HOME` cannot redirect Cursor's shared `~/.agents/skills/` destination.
- Added regression tests for evaluation outcome integrity, partial coverage, unverified scenarios and the Cursor environment-variable isolation.

## 0.5.1 — 2026-11-21

- Renamed the current product and canonical Skill ID to **SES — Software Engineering System** (`ses`), with migration guidance while preserving older release history.
- Tightened evaluation validation: strict ISO calendar dates, scenario-set version binding, non-empty evidence for passing outcomes, and safe in-package fixture path verification.
- Added a concrete synthetic fixture directory for each of the 12 evaluation scenarios; explicitly clarified that fixtures do not imply LLM runs have been executed.
- Split absolute candidate safety-gate failures from relative safety regressions in paired evaluation comparisons; added tests for inherited, resolved and newly introduced violations.
- Required non-empty evidence for security-report coverage marked `checked`.
- Added the canonical task-route catalogue, separate `ses-help` companion Skill, compact terminal help CLI, and AI-specific minimum-file map.
- Added or refreshed host adapters and installer destinations for Antigravity, Claude Code, Codex, Cursor, GitHub Copilot and DeepSeek-via-Codex; Windsurf shared discovery is documented but SES-specific runtime behavior is explicitly untested.
- Strengthened UI/mobile guidance with measurable contrast, target-size, reflow, keyboard, responsive and Core Web Vitals checks; clarified the distinction between WCAG AA 24px target-size requirements and the 44px ergonomic design target.
- Added a reusable `DESIGN.md` template and concrete Clean Code examples for validation boundaries, error handling and SQL parameterization.
- Excluded the large repository icon from the install/release package while retaining source-repository branding; added tests for the companion help install path and ensured the main integrity manifest authenticates the nested companion manifest.

## 0.5.0 — 2026-11-20

- Added proportionate Light/Full task modes so low-risk edits avoid heavyweight process while security-sensitive and high-impact work retains full engineering gates.
- Added dedicated frontend, UI/UX, responsive, accessibility, guided-onboarding, native mobile, and cross-platform UI standards.
- Added design-quality and visual QA guidance with real-browser/device evidence, an evidence-based 10-point rubric, a bounded three-round improvement loop, and practical UI review templates/examples.
- Added stack profiles for PHP/MySQL, React/TypeScript, Python backend, and native/cross-platform mobile projects.
- Added a 12-scenario agent behavior evaluation suite for paired Skill-enabled/disabled runs, with a dependency-free result validator and scoring protocol.
- Added an evidence-led security audit workflow with coverage tracking, candidate validation, distinct verified/pending-evidence/disproved verdicts, explicit independent-verification status, and a machine-checked report format.
- Expanded code quality guidance with complexity signals, type/contract/dependency review, code-smell diagnostics, and pragmatic SOLID guidance.
- Shortened the core SKILL.md and moved task-specific detail into progressive-disclosure references.
- Kept third-party projects as research inputs only; no third-party Skill code, assets, distinctive prose, or runtime dependencies were copied into this release.
- Added regression tests and CI validation for evaluation scenarios and security report records, including malformed-input handling and verdict/severity consistency.

## 0.4.0 — 2026-11-17

- Added the Project Engine with read-only project inspection, explicit preview/apply bootstrap, safe creation of missing project-memory scaffolding, and generated project-scoped Skill entry points.
- Added host-specific project entry points for Antigravity, Claude Code, and Codex while preserving a shared, platform-neutral workflow and correctly documenting each host's invocation syntax; optional focused companions can be generated for security, architecture, testing, frontend, backend, or release tasks.
- Added a task-aware Capability Router that ranks a bounded number of local file-based Skills/Agents without loading, executing, installing, or invoking them.
- Added a capability catalog schema and documented the limits of runtime plugin, MCP, hook, workflow, and tool discovery; no complete runtime inventory is claimed.
- Separated curated `.project-memory/` from optional machine-generated code/architecture graphs and added explicit provenance, persistence, network, and consent gates for optional capabilities.
- Synthesized simplicity-first, surgical-change, risk-proportionate threat-modeling, and evidence-based review practices into the original standards without importing third-party Skill source or distinctive project identity.
- Added clean-room open-source synthesis guidance, public contribution/security/support docs, MIT license, third-party notices, issue/PR templates, and repository metadata.
- Added a repo-specific icon, manifest regeneration helper, release ZIP/checksum builder, and tag-driven GitHub release workflow.
- Expanded package validation, installer exclusions, CI compilation, and regression tests for the Project Engine and Capability Router.


## 0.3.1 — 2026-11-15

- Added heuristic project-memory content checks for prompt-injection indicators, secret-shaped values, hidden Unicode, ANSI controls, symlinks, and oversized files; documented that these checks are not a guarantee or a secret-scanning substitute.
- Hardened project-memory initialization against symlink/junction writes, unsafe roots, permissive POSIX defaults, and unsafe Git exclude paths; removed subprocess-based Git path resolution.
- Hardened capability discovery with bounded no-follow reads, exact frontmatter delimiters, safe metadata rendering, redaction, duplicate-name warnings, and explicit untrusted-data labeling.
- Hardened package validation with a release file/hash manifest, exact file inventory, symlink and executable-bit checks, multiline frontmatter handling, hidden-character checks, and controlled invalid-UTF-8 diagnostics.
- Hardened installation against source symlinks, secret/local-state leakage, project destination symlink escapes, project-scope mutable symlink installs, and unverified release trees.
- Fixed Windows path-separator assertions in installer regression tests and added cross-platform security-hardening tests.
- Added explicit Windows junction handling to installer path classification, managed-file inspection, backup snapshots, and safe removal; cross-volume backup refuses junction trees rather than dereferencing them.
- Refused to preserve symlink/junction user-added entries during managed updates and warned that user-scope symlink installs track mutable source content.
- Preserved permissions on pre-existing project-memory directories, restricted permissions only on newly created POSIX directories/files, and made the memory checker reject unexpected non-Markdown entries.
- Corrected the remaining example helper commands to use the absolute Skill path and Python isolated mode.
- Integrated Claude's expanded security and controlled GitHub-adoption standards while retaining relevant v0.3.0 guidance.
- Pinned GitHub Actions to full commit SHAs and disabled persisted checkout credentials.

## 0.3.0 — 2026-11-15

- Expanded the engineering workflow into a seven-stage, phase-gated delivery lifecycle with domain-specific acceptance criteria and diagnostics.
- Strengthened architecture guidance for contract evolution, concurrency, resilience, and domain-specific design.
- Added a severity-based review taxonomy and a multi-dimensional code review checklist.
- Expanded safe refactoring, technical-debt, compatibility, and deprecation guidance.
- Added deterministic, multi-layer, failure-injection, and honest verification practices.
- Reworked examples to distinguish illustrative data from executed evidence and to avoid presenting HTTPS-only checks as SSRF protection.
- Replaced the installer with a standard-library implementation that preserves the v0.2.0 platform/scope CLI while supporting explicit paths, managed updates, guarded replacement, manifest validation, backup containment, EXDEV-only fallback, verification, and rollback on interruption.
- Added installer regression tests and expanded CI validation across supported operating systems.
- Updated installation, backup, recovery, and compatibility documentation.

## 0.2.0

- Added local project-memory architecture, templates, and scaffolding/status CLI.
- Added read-only local Skill/Agent capability discovery.
- Added GitHub repository research, provenance, licensing, and user-approval workflow.
- Added token/context efficiency guidance and controlled evolution policy.
- Added security and threat-modeling reference.
- Added ADR, code-review, and engineering-report examples.
- Added copy/symlink installer with no-overwrite behavior.
- Enhanced package validator for required files, relative links, metadata, and heading hierarchy.
- Added GitHub Actions validation workflow.
- Corrected platform installation paths and documented platform-specific limitations.

## 0.1.0

- Initial engineering workflow, architecture, code quality, testing, maintainability, and reporting standards.
