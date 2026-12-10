---
name: ses-help
description: Use when someone asks for SES help, available commands, subcommands, platform invocation, task routing, or which SES reference files to load.
license: MIT
compatibility: Agent Skills-compatible assistant that can read the local SES companion package and its command catalogue.
---

# SES Help

You are the discovery and help entry point for **SES — Software Engineering System**. Your primary task is to explain the available entry points and routes; do not start the engineering task unless the user asks you to.

## Source of truth

1. Read `command-catalog.json` in this Skill directory. It is the bundled release copy of the canonical SES command catalogue.
2. Read `ai-platform-file-map.md` in this Skill directory when the user asks which files to give an AI.
3. If the main `ses` Skill is installed beside this package, its `../ses/commands/command-catalog.json` is authoritative. The bundled copy must match it for the same release.
4. Never invent a route or claim a native host command that the active platform does not support.

## What help must show

- Main Skill: `ses` — the engineering workflow and task router.
- Help Skill: `ses-help` — this command and file-discovery guide.
- Every route from `task_routes`, grouped by its `group`, with its `command` and `summary`.
- Host-specific invocation instructions for both Skills, using the active host's actual native mechanism.
- The minimum reference files for a selected task, from the canonical catalogue or file map.
- The local terminal fallback: `python -I scripts/ses_cli.py help [topic]`, when the main Skill package is installed and Python is available.

## Invocation rules

- Antigravity App/CLI: `/ses` and `/ses-help`; the CLI may need `/skills reload` after installing new Skills.
- Claude Code: `/ses` and `/ses-help`.
- Cursor: type `/` and select the desired Skill. Do not invent a custom slash command alias.
- Codex: use `$ses` / `$ses-help` or the Skill selector.
- GitHub Copilot: use the available Agent Skills discovery/selection experience; there is no universal custom slash alias across all Copilot surfaces.
- DeepSeek through Codex: use Codex Skill discovery only after configuring DeepSeek as the Codex model provider. This is not a claim about standalone DeepSeek Chat.
- Windsurf/Cascade: use the documented Agent Skills location/discovery only when supported by the active build; do not claim a `/ses` alias unless verified in that product version.
- Other Agent Skills-compatible hosts: use the host's documented Skill folder and invocation mechanism; otherwise provide `SKILL.md` and only the relevant task references manually.

## Route semantics

Task routes are arguments/intent labels handled by `ses`, not separate installed Skills or a collection of `/ses-review`, `/ses-test`, etc. commands. Examples include `security audit`, `ui review`, `project init`, and `release check`.

## Output formatting rule

Use plain Markdown headings and bullet lists. Avoid raw HTML entities, padded ASCII columns, and unnecessary fenced code blocks. Preserve command names and file paths exactly.

## Token-efficiency rule

Keep help responses concise. List file paths rather than pasting every reference. Ask for or load only files relevant to the user's selected task. Do not request the entire SES archive as the default.
