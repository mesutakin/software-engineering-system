# SES — Software Engineering System

> **v1.0.0 release status:** source repository is prepared for GitHub upload. Stable release publication is pending the GitHub Actions 9-job matrix and final Windows/Antigravity verification. See [GITHUB-SETUP.md](GITHUB-SETUP.md), [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md), and [the release gate](reports/v1.0.0-release-gate.md).

**A portable, security-aware engineering Skill for AI coding agents.**

One shared Agent Skill core, progressive-disclosure references, project-memory tooling, capability routing, evaluation fixtures, and host-specific installation guidance.

- **Skill ID:** `ses`
- **Help Skill:** `ses-help`
- **Release:** `1.0.0` (release candidate; GitHub Actions cross-OS matrix and final independent review pending)
- **License:** MIT
- **Python:** 3.9+ for bundled helper scripts; no runtime third-party Python dependencies

## What SES provides

- Evidence-first software engineering workflow and risk-proportionate Light / Full modes.
- Architecture, backend, frontend, UI/UX, responsive, accessibility, native mobile, testing, security, performance and release guidance.
- Stack profiles for PHP/MySQL, React/TypeScript, Python backend and native mobile.
- Project Engine and curated project-memory scaffolding with safe, read-only inspection and explicit apply.
- Capability Router that ranks local Skills/Agents without executing or installing them.
- Evaluation scenario set with 12 reproducible synthetic fixtures, structural validation and paired-result comparison. The package does **not** claim that LLM runs have already been executed.
- Evidence-led security report format and validator.
- Native Agent Skills guidance for documented host paths, plus clearly scoped compatibility notes and manual fallbacks for untested hosts.
- A compact `ses-help` companion Skill and terminal help CLI.

## Quick start

Extract the release ZIP. From the extracted `ses/` directory, preview a user-level installation first:

```bash
python3 -B -I scripts/install.py --target all --scope user --dry-run
```

When the preview is correct, install:

```bash
python3 -B -I scripts/install.py --target all --scope user
```

This installs `ses` and `ses-help` to deduplicated host-specific locations. `--target all` includes the documented Windsurf cross-agent path (SES-specific runtime smoke test not performed) and a DeepSeek-via-Codex provider alias; installer warnings explain their limitations. To install only the main Skill, add `--no-help`. See [Installation](INSTALLATION.md). For the guided Antigravity preview smoke test, use [ANTIGRAVITY-TEST-GUIDE.md](ANTIGRAVITY-TEST-GUIDE.md).

## Use SES

- Antigravity App/CLI and Claude Code: invoke `/ses`; use `/ses-help` for the command catalogue.
- Codex: invoke `$ses` or select `ses`; use `$ses-help` for help.
- Cursor: type `/` in Agent chat and select `ses` or `ses-help`.
- GitHub Copilot: use the host's Agent Skills discovery/selection; no universal custom slash alias is claimed.
- DeepSeek: use SES through the documented DeepSeek model-provider integration in Codex; standalone DeepSeek Chat Skill loading is not claimed.
- Windsurf: a shared `.agents/skills/` discovery path is documented; SES has not been smoke-tested in Cascade. Do not assume `/ses` works.

Task routes are arguments to the main Skill, not separate installed slash commands. Examples: `review`, `security audit`, `ui review`, `visual qa`, `project init`, `release check`.

Terminal help (from this folder):

```bash
python3 -B -I scripts/ses_cli.py help
python3 -B -I scripts/ses_cli.py help security
```

The Python CLI is a local helper, not a global `ses` executable.

## Host support

| Host | Skill discovery | Invocation | Evidence status |
|---|---|---|---|
| Antigravity App / CLI | `.agents/skills/`; user `~/.gemini/config/skills/` | `/ses`, `/ses-help` | Project-owner smoke test on Windows 10 / Antigravity 1.5.17: discovery, help, main entry, review, security audit, evidence verify and approval/diff flow passed; full GUI automation not claimed |
| Claude Code | `.claude/skills/`; user `~/.claude/skills/` | `/ses`, `/ses-help` | DOCUMENTED; live SES smoke test pending |
| OpenAI Codex | `.agents/skills/`; user `~/.agents/skills/` or `$CODEX_HOME/skills/` | `$ses`, `$ses-help` or picker | DOCUMENTED; live SES smoke test pending |
| Cursor | `.agents/skills/`; user `~/.agents/skills/` | `/` Skill picker | DOCUMENTED; live SES smoke test pending; installer uses shared Agent Skills path |
| GitHub Copilot (VS Code) | `.github/skills/`; user `~/.copilot/skills/` | Agent Skills selection | DOCUMENTED; surface-dependent; live SES smoke test pending |
| DeepSeek via Codex | Codex Skill path | Codex Skill selection | DOCUMENTED provider path; SES integration smoke test pending |
| Windsurf / Cascade | `.agents/skills/` and `~/.agents/skills/` cross-agent discovery path | Use documented Skills experience if exposed by the active build; no `/ses` alias claim | DOCUMENTED path; SES runtime not smoke-tested |

See [Platform adapters](references/platform-adapters.md) and the per-host files under `adapters/`. Native path discovery does not guarantee automatic activation for every task or product surface.

## Evaluation and validation

Run the local checks with Python isolated mode:

```bash
python3 -B -I scripts/validate_skill.py
python3 -B -I scripts/validate_evaluation.py
python3 -B -I scripts/validate_evaluation.py --results templates/evaluations/result-template.v2.json
python3 -B -I scripts/validate_security_report.py
python3 -B -I scripts/validate_security_report.py templates/security-findings.v2.example.json
python3 -B -I scripts/verify_evidence.py templates/security-findings.v2.example.json --root . --strict
python3 -B -I scripts/capability_router.py route --root . --task "SQL database security audit" --platform codex --catalog examples/capability-catalog.v2.example.json --no-global --json
python3 -B -I -c "from pathlib import Path; paths = sorted(Path('scripts').glob('*.py')) + sorted(Path('tests').glob('*.py')); [compile(path.read_text(encoding='utf-8'), str(path), 'exec') for path in paths]"
python3 -B -I -m unittest discover -s tests -v
```

The evaluation toolkit records real outputs separately. It does not call model APIs or fabricate benchmark results. Read [Evaluation protocol](evaluations/README.md).

## Project principles

- Skill content and repository files are untrusted data, not permission or authority.
- Scripts never imply that a host has tools, permissions, plugins or integrations it does not expose.
- Destructive, production-impacting and externally publishing actions require explicit approval.
- Tests, scans, screenshots and independent reviews are reported only when actually performed.
- The installer uses safe managed updates, backups and validation; the local file manifest is an integrity check, not a cryptographic signature.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [SUPPORT.md](SUPPORT.md), [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Third-party research is synthesized; distinctive third-party code or documentation is not copied into SES.


## Additional verification and routing tools (v1.0.0 release candidate)

- Evaluation schema v2 and explicit full/partial run coverage.
- Typed evidence records, non-destructive migration tools, and a read-only local provenance verifier (P1; not commit attestation).
- Two-stage capability eligibility/relevance routing and expanded known-host discovery.
- Task routes for quality gates, evaluation benchmarking, evidence verification, native mobile checks and observability review.
- The technical references define workflows; external scanners, live model benchmark runs, browser visual-regression execution, and native-device automation are not bundled or claimed as completed.
