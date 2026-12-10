# Architecture and Design Standards

These principles apply across web, mobile, desktop, backend, APIs, databases, cloud infrastructure, embedded software, and AI-enabled systems. Good architecture makes boundaries, invariants, dependencies, and failure behavior explicit while avoiding abstractions that do not solve a demonstrated problem.

Related references:
- [Engineering Workflow](./engineering-workflow.md)
- [Code Quality and Review](./code-quality-and-review.md)
- [Maintainability and Evolution](./maintainability-and-evolution.md)
- [Testing and Verification](./testing-and-verification.md)
- [Security and Threat Modeling](./security-and-threat-modeling.md)

---

## 1. Core Architectural Principles

### 1.1 High cohesion and low coupling

- Group code that changes together for the same business or operational reason.
- Connect modules through narrow, explicit contracts rather than shared mutable globals, undocumented database coupling, or implicit execution order.
- Keep domain policy independent of transport, UI frameworks, and persistence drivers where the project boundaries justify it.
- Make dependency direction visible. Adapters should translate external protocols into domain contracts rather than making domain rules depend on infrastructure details.

### 1.2 Pragmatic SOLID, DRY, and KISS

Apply principles with judgment, not as dogma:

- **Single Responsibility:** a component should have a coherent reason to change; do not scatter one workflow across many tiny files without a benefit.
- **Open/Closed:** add extension points at proven variation seams; do not invent factories for a single implementation.
- **Liskov Substitution:** implementations must preserve the contract's preconditions, postconditions, error behavior, and concurrency guarantees.
- **Interface Segregation:** keep interfaces focused on actual consumer needs.
- **Dependency Inversion:** isolate volatile dependencies such as clocks, network I/O, random generators, storage engines, model providers, and hardware interfaces behind testable boundaries where useful.
- **DRY versus coupling:** centralize authoritative business rules and schemas. Prefer small local duplication over premature shared abstractions when similar code serves different purposes.
- **KISS and YAGNI:** select the simplest design that satisfies current requirements and credible near-term constraints.

## 2. Choosing Design Patterns

Use patterns to resolve identifiable structural or behavioral forces, not as goals in themselves.

| Pattern | Useful when | Avoid when |
|---|---|---|
| **Strategy / Policy** | Multiple algorithms or providers must be selected by configuration or context. | One stable function is sufficient. |
| **Adapter / Anti-corruption layer** | A legacy schema, third-party SDK, or hardware interface must be isolated from domain logic. | The wrapper only renames an internal method without adding boundary value. |
| **Explicit state machine** | A lifecycle has legal transitions, terminal states, or ordering constraints. | Independent flags have no transition relationship. |
| **Transactional outbox / inbox** | Database state and event publication must remain consistent without distributed two-phase commit. | The workflow is ephemeral and does not require crash durability. |
| **Circuit breaker / bulkhead** | A remote or resource-intensive dependency can exhaust shared capacity or cascade failures. | A local operation cannot block or exhaust shared resources. |

## 3. API and Data Contract Design

Every REST, GraphQL, gRPC, CLI, IPC, database, event-stream, and native ABI boundary is a contract with consumers.

1. **Parse at the boundary:** validate untrusted input and convert it to a typed, invariant-preserving internal representation.
2. **Evolve schemas deliberately:** prefer additive optional fields with safe defaults. Renames, removals, and semantic type changes require explicit migration and compatibility planning.
3. **Design idempotency:** state-mutating endpoints, queue consumers, and webhooks should use idempotency keys or deterministic deduplication where retries could repeat side effects.
4. **Bound resource use:** apply pagination, payload limits, query timeouts, concurrency caps, and streaming backpressure.
5. **Standardize errors:** expose stable machine-readable codes, safe messages, applicable field details, retryability, and a correlation identifier. Do not return secrets or internal stack traces.
6. **Version compatibility:** document supported client/server combinations and the conditions under which old formats can be retired.

## 4. Scalability, Concurrency, and Reliability

### 4.1 State and concurrency

- Prefer stateless compute tiers when they fit the workload; store durable state in systems with understood consistency and recovery guarantees.
- Choose and document the concurrency mechanism: optimistic version checks, scoped database locks, actor/channel serialization, or atomic operations.
- Define lock ordering and finite lock timeouts. Do not hold locks across unbounded callbacks or remote I/O.
- Design for retries, duplicate delivery, and concurrent requests explicitly; do not assume requests arrive exactly once or in order.

### 4.2 Fault tolerance and recovery

Assume networks partition, disks fill, processes stop mid-operation, clocks drift, and dependencies throttle.

- **Finite timeouts:** network, IPC, lock, and external command calls require bounded timeouts and cancellation behavior.
- **Bounded retries:** retry only plausibly transient failures and only when the operation is safe to repeat. Use exponential backoff, jitter, attempt limits, and an overall retry budget.
- **Graceful degradation:** define what remains available when a non-critical dependency fails.
- **Transactional filesystem changes:** stage changes, validate staged content, retain a recoverable backup, switch atomically where supported, and verify the activated state. Roll back on failure and disclose cases where filesystem or platform guarantees differ.
- **Disaster recovery:** define backup frequency, retention, integrity verification, restore testing, and recovery objectives appropriate to data criticality.

## 5. Domain-Specific Considerations

- **Web, mobile, and desktop:** separate presentation state from domain/network state; make state transitions explicit; handle offline queues, optimistic rollback, accessibility, and UI-thread responsiveness.
- **Databases and storage:** align indexes and schemas with observed query patterns; isolate analytical workloads from latency-sensitive writes; test migrations against realistic data and rollback paths.
- **Embedded and constrained systems:** use bounded memory and queues in critical paths; account for endianness, alignment, volatile registers, watchdog recovery, and power-loss-safe writes.
- **AI and LLM-integrated software:** treat model output as untrusted external input. Validate schemas, control context and token budgets, version prompts/models, and define deterministic or safe fallbacks when possible.

## 6. Architecture Decision Records

Record decisions that materially affect module boundaries, public contracts, storage schemas, security models, or operational dependencies. Use the [ADR template](../templates/architecture-decision-record.md) and study the [ADR sample](../examples/adr-sample.md). Document the context, considered alternatives, decision, consequences, failure modes, and rollback triggers.
