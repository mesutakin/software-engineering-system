# Token and Context Efficiency

## Objective

Reduce repeated context ingestion and tool calls while preserving correctness, safety, and sufficient evidence. Token savings never justify skipping essential source inspection or tests.

## Progressive disclosure

Use this order:
1. Skill name and short description.
2. `SKILL.md` instructions.
3. Only the relevant reference document(s).
4. Project-memory `INDEX.md`.
5. Only the relevant memory page(s).
6. Targeted source excerpts, symbols, call sites, and test output.
7. Full files or broad repository scans only when needed.

## Repository exploration

- Start with project instructions, repository status, manifests, entry points, and likely affected modules.
- Use search, symbol lookup, dependency graphs, call traces, and targeted file reads before broad dumps.
- Use codebase index/MCP tools when available, but validate important conclusions against current source.
- Do not repeatedly read unchanged files or rerun expensive commands without a reason.
- Avoid asking the user for facts already established in current project memory; verify that the facts remain current when risk is high.

## Memory budget

- Keep `.project-memory/INDEX.md` around 200 words or fewer.
- Keep individual module notes concise and link to source paths rather than copying code.
- Use one note per meaningful subsystem; do not create a file for every minor edit.
- Summarize old task-log entries rather than retaining transcripts.
- Use rough token estimation only as a planning heuristic; actual tokenization varies by model.

## Tool-call efficiency

- Batch independent read-only inspection where supported.
- Do not run parallel agents for small or dependent tasks.
- Use one or two relevant local skills rather than loading the entire installed library.
- Avoid redundant web searches; search only when external/current facts matter.
- Cache or reuse command results only while the underlying files, dependencies, and environment are unchanged.

## Quality floor

Never skip security checks, migration validation, authorization testing, or critical-path verification just to save context. If the user requests a faster/cheaper mode, state the narrower verification scope and residual risk.
