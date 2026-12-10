# GitHub Copilot Adapter

## Discovery locations

- Project: `.github/skills/ses/SKILL.md` (documented Copilot location).
- User/global: `~/.copilot/skills/ses/SKILL.md`.

The VS Code Agent Skills documentation lists these Copilot locations. Some GitHub Copilot product surfaces may support additional common Agent Skills directories; do not assume identical discovery across IDE, CLI, code review and cloud agent without checking that surface's documentation.

## Invocation

Use the Copilot Agent Skills discovery/selection experience or allow task matching. This release does not claim that `/ses` or `/ses-help` is a custom slash command in every Copilot surface.

## Boundaries

Installing the files does not activate an agent, configure extensions, grant repository access, or enable cloud-agent permissions.

Official docs: https://code.visualstudio.com/docs/agent-customization/agent-skills and https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills
