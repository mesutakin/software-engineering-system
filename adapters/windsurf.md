# Windsurf / Cascade adapter

**Status: documented Skill capability; installation path derived from cross-agent compatibility guidance; no SES-specific runtime smoke test performed.**

Windsurf's official documentation index exposes a dedicated Cascade Skills guide. A published integration issue reproduces the guide's cross-agent discovery note: Cascade can also discover skills in `.agents/skills/` and `~/.agents/skills/`. SES uses that shared path rather than creating a second copy under `.windsurf/skills/`, so other compatible hosts can reuse the same physical installation. The actual Skill discovery and loading behavior must still be smoke-tested in the target Windsurf build before claiming SES is validated there.

- Project path used by SES installer: `.agents/skills/ses/` and `.agents/skills/ses-help/`.
- User path used by SES installer: `~/.agents/skills/ses/` and `~/.agents/skills/ses-help/`.
- Do not assume `/ses` or `/ses-help` is a Cascade slash command. Follow the active build's Skills discovery/selection experience.
- If `.agents/skills/` is not discovered, use the native Skills UI or the path documented by that Windsurf release; do not silently create duplicate copies.

Before promoting this adapter to fully tested support, verify discovery, automatic selection, referenced-file loading and script execution in an actual Cascade session.

Official docs index: https://docs.windsurf.com/llms.txt (Skills guide entry).
Skills guide: https://docs.windsurf.com/windsurf/cascade/skills
Cross-agent path note: https://github.com/microsoft/apm/issues/1520
