# Cross-Platform Compatibility Notes

## Shared core

Keep the canonical Skill platform-neutral: Markdown, Python standard library, relative file references, and explicit task scopes. Keep host-specific paths, native invocation syntax, permissions and feature limits in `references/platform-adapters.md` and `adapters/`.

## Compatibility principles

1. A valid `SKILL.md` does not prove that every host discovers it.
2. File installation is not model-provider configuration, plugin installation, or permission granting.
3. Only documented native invocation syntax may be advertised.
4. Use shared `.agents/skills/` only for hosts that document it; preserve separate paths for Claude Code and Copilot where required.
5. When native support is unknown, say `UNVERIFIED` and use a manual file/prompt fallback instead of inventing a slash command.
6. Test the installed Skill in each host/version before making broad compatibility claims.

## Installer targets

See `scripts/install.py --help` and `INSTALLATION.md`. The installer supports Antigravity, Claude Code, Codex, Cursor, GitHub Copilot, DeepSeek-via-Codex, and a best-effort Windsurf path. `all` deduplicates shared destination directories.

## Progressive disclosure

The host first reads Skill metadata and loads the body when selected or relevant. SES keeps its main `SKILL.md` concise and routes task-specific instructions to references. For task-to-file mapping, see `ai-platform-file-map.md`.
