# Contributing

Thank you for considering a contribution.

## Ground rules

- Keep changes focused on a clear issue or accepted proposal.
- Preserve the language-agnostic and platform-aware design.
- Prefer an independently designed solution over copying another project's distinctive implementation, commands, names, layout, branding, or prose.
- Do not add third-party code, assets, Skills, Agents, plugins, MCP binaries, hooks, workflows, or dependencies without license/provenance review and a documented rationale.
- Do not add telemetry, network calls, auto-installation, automatic indexing, or permission changes to the default workflow.
- Never include private project memory, local inventories, credentials, personal data, or machine-specific absolute paths.

## Development checks

Python 3.9+ is required. No third-party development dependencies are needed for the current test suite.

```bash
python -I scripts/validate_skill.py
python -I -m py_compile scripts/*.py tests/*.py
python -I -m unittest discover -s tests -v
```

Update `CHANGELOG.md`, relevant reference docs, and tests with behavioral changes. Regenerate `PACKAGE_MANIFEST.json` after every package change. Do not update the version until the release scope is stable.

## Pull requests

Describe the user problem, design, alternatives, security/privacy effects, platform impact, tests run, and any unverified behavior. Include before/after evidence when a user-visible workflow changes. Clearly label tests that were not run.

A maintainer may request a smaller diff, additional negative tests, clearer evidence, or a separate ADR for a consequential decision.
