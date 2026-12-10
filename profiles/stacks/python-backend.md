# Python Backend Profile

## Application structure
- Follow the project's supported Python version and packaging/virtual-environment conventions.
- Add type annotations to public interfaces and complex boundaries; do not treat annotations as input validation.
- Keep I/O, domain logic, and adapters separated where the project needs those boundaries.
- Use context managers for resources and explicit timeouts for network/process operations.
- Avoid broad exception swallowing, mutable defaults, shell execution with untrusted input, and unsafe deserialization.

## Security and reliability
- Validate request schemas and authorization server-side.
- Protect secrets, redact logs, and avoid logging request bodies containing credentials or personal data.
- Set timeouts, retry only safe/idempotent operations, and use bounded retries with backoff.
- Review concurrency, task cancellation, connection/session lifecycle, and resource cleanup.
- Pin dependencies according to project policy and review known vulnerabilities and license constraints.

## Verification
- Run formatter/linter, type checker, unit and integration tests, and dependency checks when configured.
- Test boundary values, invalid input, dependency failure, timeouts, cancellation, and duplicate requests where relevant.
- Use coverage as a diagnostic; prioritize critical branch and failure-path coverage over a vanity percentage.
