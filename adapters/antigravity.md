# Antigravity Adapter

## Discovery locations

- Workspace/project: `.agents/skills/ses/SKILL.md`.
- App/IDE/CLI user-level: `~/.gemini/config/skills/ses/SKILL.md` (CLI also documents additional CLI-specific directories; the installer uses the shared App/CLI path by default).

## Invocation and refresh

- Antigravity App and CLI support direct `/<skill-name>` invocation, so use `/ses` or `/ses-help`.
- The CLI can refresh discovered Skills with `/skills reload`; otherwise start a new conversation.
- For the standalone IDE surface, use the Customizations/Skills UI; do not promise a slash shortcut unless the active version documents it.

## Boundaries

The SES installer places local files only. It does not configure Gemini models, API keys, plugins, MCP servers, hooks, tools, or account permissions.

Official docs: https://antigravity.google/docs/skills?app=antigravity
