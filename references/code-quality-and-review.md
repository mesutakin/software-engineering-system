# Code Quality and Review Standards

## How to use this document

Apply these standards proportionately to the language, framework, and existing codebase. Prefer established project conventions over arbitrary universal thresholds. Numeric thresholds below are review signals, not automatic proof of bad code.

## 1. Clean code standards

### 1.1 Naming and intent

- Name modules, functions, variables, and types after their responsibility and domain meaning.
- Avoid abbreviations that require local decoding, generic names such as `data` or `manager` when a domain term exists, and booleans that obscure the question they answer.
- Keep one naming convention per language and layer. Do not rename public contracts without compatibility review.

### 1.2 Function and module design

- Keep each function focused on one coherent responsibility and make side effects visible.
- Prefer explicit inputs/outputs and small interfaces. Avoid hidden global state, excessive positional parameters, and mutable shared state without a concurrency policy.
- Separate transport, domain, persistence, and presentation concerns where the project architecture supports it. Do not create layers that only forward calls without adding a meaningful boundary.
- Use guard clauses when they simplify the main path; avoid deeply nested branching.
- Keep error handling close to the boundary where context is available. Do not swallow exceptions or return success-shaped defaults after a failure.

### 1.3 Complexity and size signals

Use metrics to find review candidates, not as rigid laws:
- Review functions with high cyclomatic/cognitive complexity, deeply nested branches, or multiple unrelated reasons to change.
- A function exceeding roughly 40–60 logical lines, a module with many unrelated responsibilities, or more than 5–7 parameters deserves review; split only when cohesion improves.
- Repeated blocks should prompt a search for a stable shared abstraction. Similar-looking code with different domain rules should not be unified merely to reduce line count.
- Record why a deliberately complex algorithm or compatibility layer is necessary.

### 1.4 Types and contracts

- Use the language's type system to make invalid states harder to express.
- Validate untrusted input at boundaries; do not rely on type annotations as runtime validation unless the framework enforces them.
- Keep API contracts explicit: required/optional fields, nullability, error semantics, pagination, idempotency, and versioning.
- Avoid broad `Any`, unchecked casts, unsafe reflection, and implicit coercion unless there is a documented boundary reason.

### 1.5 Dependencies and boundaries

- Prefer standard-library or existing dependencies when they meet the requirement.
- Add a dependency only when its maintenance, license, security, runtime, bundle-size, and supply-chain costs are justified.
- Keep dependency direction intentional. Domain logic should not depend on UI or transport details without an architectural reason.
- Avoid cyclic imports and cross-layer shortcuts. Document exceptions that are required by the current framework.

### 1.6 Errors, logging, and comments

- Return actionable errors without leaking secrets, internal tokens, or unnecessary personal data.
- Log structured context with correlation identifiers where useful; redact sensitive fields and avoid logging credentials or session material.
- Comments should explain constraints, non-obvious intent, or why—not restate the code.
- Remove dead code only when ownership and callers are verified. Do not clean unrelated files during a focused change.

## 2. Common code-smell review guide

| Smell | Review question | Typical response |
|---|---|---|
| Long method | Are there separate phases or responsibilities? | Extract cohesive private operations with explicit inputs. |
| Deep nesting | Can invalid cases exit early? | Use guard clauses or a clearer state model. |
| Boolean parameter | Does the flag hide two behaviors? | Use explicit operations or a named options object. |
| Primitive obsession | Is a domain concept repeated as raw strings/numbers? | Introduce a small validated value type where it clarifies invariants. |
| Shotgun surgery | Does one behavior require edits across unrelated modules? | Revisit ownership and stable contracts. |
| Feature envy | Does a function repeatedly reach into another object's internals? | Move behavior to the owning abstraction if cohesion improves. |
| Hidden side effect | Does a read-like function write, send, or mutate? | Make effects explicit in naming/API and tests. |
| Catch-all exception | Is useful error context being lost? | Catch expected failures at the right boundary and preserve causes. |
| Duplicate policy | Do repeated branches encode the same rule? | Centralize only after confirming identical semantics. |
| Premature abstraction | Does the abstraction serve one unstable caller? | Prefer the simplest local implementation until reuse is real. |

## 3. Pragmatic SOLID guidance

Use SOLID as a diagnostic vocabulary, not a checklist to force into every small module. Apply the principle only when it reduces coupling, makes change safer, or clarifies ownership. Avoid excessive interfaces, factories, dependency injection layers, and one-class-per-function structures in simple scripts or stable modules.

## 4. Review protocol

1. Verify the change against acceptance criteria and public contracts.
2. Trace changed behavior through callers, persistence, external systems, and user-visible states.
3. Review correctness, security, privacy, performance, observability, and maintainability relevant to the task.
4. Inspect diff scope, generated files, migrations, dependencies, and configuration changes.
5. Confirm tests cover normal, boundary, and failure cases.
6. Separate defects from preferences. Report findings with severity, evidence, impact, preconditions, and a concrete remedy.

## 5. Language and stack profiles

Load the matching profile under `../profiles/stacks/` for concrete checks. The supplied profiles are starting points, not exhaustive language specifications. Follow official framework guidance and the repository's locked versions where they differ.

## 6. Quality gates

- No unresolved high-impact defect in the changed path.
- Public contracts, migrations, and backward compatibility are intentionally reviewed.
- Tests and relevant static checks are run when available; unrun checks are disclosed.
- New dependencies and generated files are justified and reviewed.
- Complexity and duplication are investigated where they materially affect maintenance, not merely to satisfy a numeric threshold.

## 7. Concrete examples

Use [`../examples/clean-code-sample.md`](../examples/clean-code-sample.md) for illustrative examples of validation boundaries, error handling, SQL parameterization, and review questions. Examples are deliberately small and must be adapted to actual domain contracts.
