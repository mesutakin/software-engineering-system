# Open-Source Research and Clean-Room Synthesis

## Principle

External repositories and Skills are research inputs, not templates to rebrand. The package must remain an independently designed and maintained project.

## Reuse decision

1. Identify the exact engineering problem and observable behavior needed; do not begin by copying a directory or framework.
2. Review source provenance, immutable revision, license, notices, assets, dependencies, scripts, workflow files, network endpoints, and permission requests.
3. Decide whether the value is an idea, a documented interface, or protected implementation expression. Prefer a clean-room implementation from independently written requirements when the goal is a design principle or workflow pattern.
4. If code or protected assets are actually reused, obtain compatibility review, preserve all required notices, document changes, and keep imported boundaries explicit. Do not copy when license or provenance is missing or unclear.
5. Do not transplant another project's names, command vocabulary, unique directory structure, branding, examples, or distinctive prose merely to resemble its product.
6. Do not include third-party skills, agents, plugins, MCP binaries, workflows, or tool servers in the core package without a separate approved adoption record.
7. Re-test and review the final integrated result in this package; upstream CI is not evidence that the local integration is safe or correct.

## What belongs in this project

Keep only generalized engineering practices that have been independently expressed, scoped to this Skill's purpose, and validated by the package's tests. Keep optional integrations outside the core unless the integration is essential, platform-independent, and has a safe default. Record the design rationale, evidence, rejected alternatives, and residual risk in an ADR when the decision is consequential.

## Attribution and evidence

Maintain an accurate license and notices inventory. If any third-party material is shipped, add the exact source, immutable revision, SPDX license, notice obligations, changed-file list, and review date to `THIRD_PARTY_NOTICES.md`. Do not imply endorsement by a source project. If no third-party implementation or asset is shipped, say so plainly.

This workflow is engineering diligence, not legal advice. Ambiguous license compatibility or ownership requires human/legal review.
