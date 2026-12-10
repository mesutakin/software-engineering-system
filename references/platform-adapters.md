# Platform Adapters

## Shared design

SES uses the open Agent Skills package shape: one directory per Skill with a root `SKILL.md` containing `name` and `description` frontmatter. Scripts, references and templates are optional companion files. The same Skill body can be reused, but discovery paths, invocation syntax and tool permissions are host-specific.

## Native support matrix (documentation checked 2026-11-21; GUI smoke tests remain pending)

| Host | Project Skill path | User Skill path | Native invocation | Status / limitation |
|---|---|---|---|---|
| Antigravity App / CLI | `.agents/skills/` | `~/.gemini/config/skills/` | `/ses`, `/ses-help` | Documented; CLI can `/skills reload`. |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | `/ses`, `/ses-help` | Documented Skills and slash invocation. |
| OpenAI Codex | `.agents/skills/` | `~/.agents/skills/` or `$CODEX_HOME/skills/` | `$ses`, `$ses-help`, or picker | Documented Skill selection. |
| Cursor | `.agents/skills/` | `~/.agents/skills/` | `/` picker; invoke selected Skill | Documented shared Agent Skills discovery and slash Skill picker. |
| GitHub Copilot (VS Code) | `.github/skills/` | `~/.copilot/skills/` | Agent Skills discovery/selection | Documented discovery; no universal custom slash alias claimed. Product surfaces may differ. |
| DeepSeek via Codex provider | `.agents/skills/` (Codex host) | Codex user Skill path | `$ses`, `$ses-help` (Codex) | DeepSeek officially documents Codex model-provider integration; Skill support comes from Codex host, not standalone DeepSeek Chat. |
| Windsurf / Cascade | `.agents/skills/` cross-agent path | `~/.agents/skills/` cross-agent path | Use the Skills experience exposed by the installed build; no `/ses` alias claim | Official docs index lists a Skills guide; shared path is reproduced in an integration issue. SES has not been smoke-tested in Cascade. |

The `all` installer target deduplicates shared physical destinations. A single `.agents/skills/ses/` folder can be discovered by multiple hosts that support that location.

## Command and help model

- `ses` is the main Skill. Invoke it with the host's native Skill mechanism, then provide a task route (e.g. `review`, `security audit`, `ui review`).
- `ses-help` is a separate companion Skill, installed beside `ses` where the host supports Skills. It lists every task route, the available native invocation, and reference-file guidance.
- Task routes are arguments to `ses`, not individual `/ses-review`, `/ses-test`, etc. slash commands.
- For terminal-only use, `python -I scripts/ses_cli.py help [topic]` prints the same catalogue. This is a Python CLI invocation, not a globally installed `ses` executable.
- Where a host does not have native Skill selection, provide `SKILL.md` and the relevant files from `references/ai-platform-file-map.md` manually.

## Installer behaviour

The installer copies files only. It does not configure model providers, API keys, plugins, extensions, MCP servers, hooks, account settings, cloud sync, or tool permissions. Windsurf's shared discovery path is documented but SES-specific runtime behavior has not been smoke-tested. DeepSeek uses the Codex provider path and is not a standalone DeepSeek Chat integration.

## Official documentation

- Agent Skills specification: https://agentskills.io/specification
- Antigravity Skills: https://antigravity.google/docs/skills?app=antigravity
- Claude Code Skills: https://code.claude.com/docs/en/skills
- Codex Skills: https://learn.chatgpt.com/docs/build-skills
- Cursor Skills: https://cursor.com/docs/skills
- VS Code Agent Skills / Copilot locations: https://code.visualstudio.com/docs/agent-customization/agent-skills
- GitHub Copilot cloud-agent Skills: https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills
- DeepSeek through Codex: https://api-docs.deepseek.com/quick_start/agent_integrations/codex/
- Windsurf documentation index (Skills guide entry): https://docs.windsurf.com/llms.txt
- Windsurf cross-agent path note: https://github.com/microsoft/apm/issues/1520

Compatibility evidence uses separate levels: `DOCUMENTED`, `INSTALL_TESTED`, `DISCOVERY_TESTED`, `INVOCATION_TESTED`, and `WORKFLOW_TESTED`; `UNVERIFIED` is used when even the discovery/invocation contract is not established. The current repository's installer tests support the path-copy claim; they do not prove that a running host discovers or invokes the Skill.

The Windsurf official documentation index lists a Skills guide, but the complete host-specific discovery/invocation behavior has not been verified in the installed Cascade build used for this release. Keep SES marked `UNVERIFIED` for Windsurf runtime use; do not claim `/ses` or `/ses-help` aliases. DeepSeek is a model provider configured through Codex, not a standalone Skill host.

For any host, promote status only with recorded product version, OS, install result, post-reload discovery, native invocation, relative-reference loading, and at least two representative workflows. See the Antigravity test guide shipped with the release candidate.
