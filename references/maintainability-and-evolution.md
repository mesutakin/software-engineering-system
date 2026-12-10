# Maintainability and Evolution Standards

Software systems evolve under changing requirements, dependencies, and operating conditions. This reference covers safe refactoring, technical-debt prioritization, compatibility, and long-term operability.

Related references:
- [Engineering Workflow](./engineering-workflow.md)
- [Architecture and Design](./architecture-and-design.md)
- [Code Quality and Review](./code-quality-and-review.md)
- [Testing and Verification](./testing-and-verification.md)
- [Project Memory System](./project-memory-system.md)

---

## 1. Disciplined Refactoring

Refactoring changes internal structure without intentionally changing observable behavior.

### 1.1 Rules for safe refactoring

1. **Separate behavior and structure:** keep refactoring separate from feature/fix behavior changes when that makes regressions easier to isolate.
2. **Characterize existing behavior:** add tests around important legacy behavior before restructuring poorly tested modules. Capture externally observable quirks when callers rely on them.
3. **Make small semantics-preserving changes:** keep the system buildable and tests meaningful between steps.
4. **Preserve user changes:** inspect repository status and diffs before editing; do not overwrite unrelated work.

### 1.2 Larger evolution patterns

- **Branch by Abstraction:** introduce a stable seam, move callers through it, build the new implementation behind the seam, switch usage with evidence, then remove the old path.
- **Strangler pattern:** move cohesive capabilities behind a routing/facade boundary and retire the legacy implementation only when its traffic and data responsibilities are accounted for.
- **Expand → Migrate → Contract:** add compatible schema/contract support, migrate data and readers/writers, verify adoption, then remove the old representation in a separately planned step.

Use these patterns only when the migration scale and risk justify them; they are not required for ordinary local refactors.

## 2. Technical Debt Management

Prioritize debt by impact, likelihood, recurrence, and cost—not by aesthetic preference alone.

| Category | Description | Typical priority |
|---|---|---|
| **Structural debt** | Broken boundaries, circular dependencies, or abstractions that spread defects across the codebase. | High when active development repeatedly touches the affected area. |
| **Operational/reliability debt** | Missing timeouts, unsafe writes, absent backups, poor recovery, or silent error handling. | High when it can cause data loss, outage, or security impact. |
| **High-churn friction debt** | Brittle modules that repeatedly slow delivery or cause regressions. | Medium to high depending on change frequency and defect rate. |
| **Dormant debt** | Unattractive but isolated code that rarely changes and remains stable. | Usually defer until requirements touch it. |

Record deferred material debt in `project-memory/known-issues.md` or an engineering report with impact, rationale, and a trigger for reconsideration. TODO/FIXME comments should explain context and the condition under which the work becomes necessary.

## 3. Compatibility, Deprecation, and Versioning

### 3.1 Semantic versioning

Use the repository's documented versioning policy and make compatibility claims explicit:

- **Major:** intentionally breaking public interfaces, CLI contracts, configuration, or persisted formats.
- **Minor:** backward-compatible capabilities or options.
- **Patch:** backward-compatible fixes and internal improvements.

For pre-1.0 packages, document that public compatibility guarantees may be narrower; do not imply stronger guarantees than the project has adopted.

### 3.2 Deprecation lifecycle

1. Keep the old contract working through a documented transition when feasible.
2. Emit a clear warning that identifies the old form, replacement, and expected removal window.
3. Update README, installation instructions, examples, tests, and migration notes together.
4. Remove the old contract only with an intentional compatibility decision and release note.

## 4. Long-Term Operability

- Use structured diagnostics with stable severity levels and useful context such as operation, target, duration, and correlation ID.
- Keep secrets and sensitive payloads out of logs.
- Provide deterministic integrity checks and dry-run modes for risky operations where practical.
- Document backup/restore procedures and test restores rather than assuming a successful backup command proves recovery.
- Review dependency lifecycle, security advisories, support windows, and platform compatibility when making material upgrades.


## Simplicity and surgical change

- Understand the actual request before proposing a design. Challenge assumptions that are not supported by requirements or evidence.
- Choose the smallest design that meets the acceptance criteria without creating avoidable future constraints.
- Keep each change traceable to a requirement, a required test/documentation update, or a directly discovered defect introduced by that change.
- Preserve unrelated user work. Do not reformat, rename, migrate, or reorganize neighboring code merely because it could be improved.
- Remove dead code only when it is made obsolete by the current change or its removal is explicitly requested. Never use a focused ticket as permission for broad cleanup.
- Avoid speculative abstractions, generic frameworks, extra dependencies, and multiple overlapping capability layers without evidence.
- Add a concise rationale to the review when choosing a simpler option over a more elaborate alternative.
