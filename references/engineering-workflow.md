# Engineering Workflow Standards

This reference defines a disciplined lifecycle for software work across web, mobile, desktop, backend, APIs, databases, cloud infrastructure, embedded systems, and AI-enabled products. Use the same evidence-first loop for features, fixes, migrations, performance work, and security changes: **Triage → Specify → Diagnose → Design → Implement → Verify → Deliver**.

Related references:
- [Architecture and Design](./architecture-and-design.md)
- [Code Quality and Review](./code-quality-and-review.md)
- [Testing and Verification](./testing-and-verification.md)
- [Maintainability and Evolution](./maintainability-and-evolution.md)
- [Security and Threat Modeling](./security-and-threat-modeling.md)
- [Project Memory System](./project-memory-system.md)
- [Token Efficiency](./token-efficiency.md)

---

## 1. Phase-Gated Lifecycle

Do not begin consequential implementation until the problem boundary, constraints, invariants, and verification criteria are sufficiently clear. Scale the depth of each phase to the task; a one-line fix does not need a heavyweight design document.

| Phase | Core objective | Exit condition |
|---|---|---|
| **1. Triage and context** | Load relevant project instructions, architecture, conventions, memory, recent changes, and runtime constraints. | The affected execution path, relevant files, constraints, and authorization boundary are identified. |
| **2. Requirements and acceptance** | Convert the request into testable functional and non-functional requirements. | Acceptance criteria, boundary cases, and failure behavior are explicit enough to verify. |
| **3. Root-cause diagnosis** | Reproduce defects and distinguish symptoms from causes. | A minimal reproduction or a clearly stated evidence-based diagnosis exists. |
| **4. Design and trade-offs** | Compare viable approaches against correctness, security, compatibility, cost, latency, and operational complexity. | The chosen approach and material trade-offs are recorded; use an [ADR](../templates/architecture-decision-record.md) for significant decisions. |
| **5. Incremental implementation** | Make the smallest coherent change while preserving established contracts and invariants. | The change is reviewable, scoped, and does not contain unrelated churn. |
| **6. Multi-layer verification** | Test normal, boundary, negative, concurrency, and recovery behavior in proportion to risk. | Actual test and analysis evidence is available; unrun checks are disclosed. |
| **7. Delivery and memory update** | Explain the result, risks, limitations, and follow-up actions. | A useful [engineering report](../templates/engineering-report.md) and selective project-memory updates exist when warranted. |

## 2. Requirements Analysis and Acceptance Criteria

Ambiguous requirements create rework and defects. Before implementation, identify:

1. **Inputs and preconditions:** types, ranges, encodings, payload limits, ordering assumptions, permissions, and authentication state.
2. **State transitions and invariants:** what must remain true before, during, and after the operation (for example, inventory reservations must not exceed available stock).
3. **Outputs and postconditions:** return schemas, persistent changes, emitted events, external side effects, and audit records.
4. **Boundaries and edge cases:** empty inputs, zero and negative values, maximum limits, Unicode normalization, timezone boundaries, clock skew, and resource exhaustion.
5. **Compatibility:** existing callers, persisted data, CLI invocations, and supported runtime versions.

### 2.1 Non-functional requirements by domain

- **Backend, cloud, and APIs:** latency percentiles (`p50`, `p95`, `p99`), throughput, idempotency windows, tenant isolation, rate limits, and partial-outage behavior.
- **Web, mobile, and desktop:** responsiveness, accessibility, offline/degraded behavior, state restoration, battery use, memory, and platform lifecycle behavior.
- **Databases and storage:** read/write amplification, lock scope, query plans, index selectivity, migration duration, backup, and restore compatibility.
- **Embedded and real-time systems:** worst-case execution time, bounded memory, interrupt latency, watchdog behavior, and power-loss recovery.
- **AI and ML systems:** model and prompt versioning, nondeterminism, context and token limits, schema validation, evaluation quality, timeout behavior, and safe fallback paths.

Set measurable targets only when the product context provides a meaningful basis. Do not invent performance SLOs merely to make a requirement look precise.

### 2.2 Testable acceptance criteria

Prefer observable predicates over vague terms such as “fast,” “robust,” or “user-friendly.”

- **Scenario-based:** Given an authenticated client submits an order with a previously successful idempotency key and identical payload, when the request is repeated, then the API returns the original result without creating a second charge or fulfillment event.
- **Invariant-based:** For every concurrent worker set, total reserved inventory remains less than or equal to available stock.
- **Failure-based:** Given a database or network dependency is unavailable, when the operation runs, then it fails or degrades according to the documented contract without leaving partial or corrupt state.

## 3. Root-Cause Problem Solving

Do not hide symptoms with arbitrary sleeps, broad exception suppression, blind null checks, or retries that repeat non-idempotent side effects.

### 3.1 Diagnostic protocol

1. **Observe and isolate:** capture exact errors, traces, logs, metrics, state snapshots, and recent changes.
2. **Reproduce:** create a deterministic failing test or minimal reproduction. For intermittent issues, use controlled scheduling, fault injection, or stress tests rather than timing guesses.
3. **Form falsifiable hypotheses:** rank plausible causes by evidence and impact, then choose a check that can disprove each one.
4. **Trace the cause:** follow data and control flow across trust boundaries, state transitions, and dependencies. Use techniques such as 5 Whys or fault trees where useful.
5. **Audit adjacent paths:** search for the same root-cause pattern in sibling modules and document any intentionally deferred remediation.

Example: a missing webhook field should be addressed at the ingestion boundary with schema parsing, version handling, and explicit defaults—not by scattering `.get()` calls deep inside business logic.

## 4. Safe Execution and Change Discipline

### 4.1 Scope and blast-radius control

- Separate behavior changes from mechanical refactoring unless combining them is necessary for safety.
- Prefer small, reversible steps and preserve a working state between steps.
- Use feature flags, staged rollouts, or canary releases for changes whose failure could have a broad impact, where the platform supports them.
- Make database, API, configuration, and serialized-state migrations backward-compatible during rollout and rollback. Use Expand → Migrate → Contract where appropriate.
- Obtain explicit approval before destructive actions, production changes, external publication, paid services, or third-party installation.

### 4.2 Actionable errors and user-centered interfaces

Every interface—GUI, CLI, API, SDK, or operational tool—should explain:

1. **What failed**, using domain terminology.
2. **Why it failed**, when the cause is known.
3. **How to recover**, with a specific command, parameter correction, permission change, or safe retry instruction.

Do not expose secrets, credentials, SQL internals, private filesystem paths, or personal data in client-facing errors. Keep diagnostic logs access-controlled and correlate related events with a request or trace identifier. Accessibility, keyboard operation, screen-reader semantics, color contrast, `NO_COLOR`, and non-interactive CLI behavior are core requirements where applicable.

## 5. Completion Gate

Before declaring the task complete, confirm that the implementation matches the accepted scope, relevant tests and checks were run, the diff was reviewed, documentation and memory were updated where useful, and all unverified assumptions are disclosed. A successful local test is not proof of production deployment or cross-platform correctness.
