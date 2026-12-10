# Claude Code Adapter

## Discovery locations

- Project: `.claude/skills/ses/SKILL.md`.
- User: `~/.claude/skills/ses/SKILL.md`.

## Invocation

Use `/ses` for the main Skill and `/ses-help` for the companion help Skill after they are installed and discovered. Claude Code Skills can also be selected automatically from their descriptions when the task matches.

## Boundaries

The core Skill does not assume `$ARGUMENTS` interpolation, custom subagent APIs, hooks, MCP servers, or permission configuration. Those are separate Claude Code features and must be configured/approved independently.

Official docs: https://code.claude.com/docs/en/skills
