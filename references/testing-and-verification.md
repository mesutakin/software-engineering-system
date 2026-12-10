# Testing and Verification Standards

Verification is evidence that software satisfies its contracts and preserves safety invariants under normal and failure conditions. Never claim a change is verified or production-ready without running the applicable checks and inspecting their results.

Related references:
- [Engineering Workflow](./engineering-workflow.md)
- [Architecture and Design](./architecture-and-design.md)
- [Code Quality and Review](./code-quality-and-review.md)
- [Maintainability and Evolution](./maintainability-and-evolution.md)
- [Cross-Platform Compatibility](./cross-platform-compatibility.md)

---

## 1. Core Verification Principles

1. **Test observable behavior:** assert outputs, state changes, persisted artifacts, return codes, and emitted events. Avoid coupling tests to private helper names unless the helper itself is a public contract.
2. **Control nondeterminism:** inject clocks, seed random generators when appropriate, use temporary directories, bind tests to ephemeral local ports, and use synchronization primitives instead of arbitrary sleeps.
3. **Prove a fix:** when practical, show that a regression test fails against the defective behavior and passes after the fix.
4. **Mock at boundaries:** prefer real in-memory objects and temporary resources; mock external networks, clocks, hardware, or slow/non-deterministic boundaries rather than deeply mocking internal call chains.
5. **Match effort to risk:** prioritize destructive, security-sensitive, concurrent, migration, and recovery paths over low-risk cosmetic details.

## 2. Multi-Layer Testing Strategy

| Layer | Scope | Useful characteristics |
|---|---|---|
| **Unit** | Pure logic, parsers, validators, state transitions, boundary math, error formatting. | Fast, deterministic, no external dependencies. |
| **Integration** | Filesystem operations, database transactions, CLI parsing, IPC, and module boundaries. | Uses isolated local resources and asserts consistency/recovery properties. |
| **Contract/schema** | API schemas, events, CLI flags/exit codes, and persisted formats. | Verifies producer/consumer and version compatibility. |
| **Property/fuzz** | Parsers, serializers, security boundaries, path validation, and state machines. | Exercises adversarial and randomized input spaces. |
| **End-to-end/smoke** | Critical assembled user journeys. | Validates wiring and configuration on actual target environments. |

### 2.1 Domain-specific focus

- **Web/mobile/desktop:** keyboard and accessibility checks, responsive layouts, lifecycle/state restoration, offline/retry transitions, and memory/resource leaks.
- **Backend/APIs/databases:** concurrent duplicate requests, idempotency, migration/rollback, query plans, rate limiting, and realistic data volumes.
- **CLI/system tooling:** exit codes, stdout/stderr separation, `NO_COLOR`, non-TTY use, symlink safety, path edge cases, permission errors, and rollback.
- **Embedded:** emulator or hardware-in-the-loop checks where available, memory bounds, watchdog recovery, and power-loss state integrity.
- **AI/LLM software:** deterministic tests for prompt construction and schema parsers, safe fallback tests, and evaluation datasets for behavior that cannot be fully unit-tested.

## 3. Test-Case Design Matrix

For every material change, consider:

1. **Happy path:** valid inputs produce expected results.
2. **Boundary conditions:** empty values, single items, maximum limits, Unicode, spaces in paths, deeply nested paths, and zero-byte files.
3. **Negative/adversarial input:** missing parameters, invalid combinations, traversal paths, broken symlinks, corrupted manifests, unauthorized users, and malformed external payloads.
4. **Safety/idempotency:** repeat operations, preserve unrelated user data, reject unsafe overwrites, and ensure retries do not duplicate side effects.
5. **Failure injection/recovery:** simulate mid-operation I/O errors, process interruption where feasible, partial network failure, and rollback failure. Assert what remains recoverable.

## 4. Honest Verification Reporting

- Record exact commands, runtime versions, exit codes, pass/fail counts, and relevant output.
- Do not paste expected sample output as if it were executed output.
- If a runtime, compiler, credential, hardware device, target OS, or external service is unavailable, list the corresponding checks as **unverified** and provide the exact command for the appropriate environment.
- A CI configuration is not evidence that a CI run passed. A test suite existing in the repository is not evidence that it was executed.
- Report test limitations such as mocks, local filesystem differences, skipped tests, and incomplete coverage.
