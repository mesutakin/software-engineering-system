# PHP and MySQL Profile

## PHP application checks
- Confirm supported PHP version, extensions, error-reporting mode, and production configuration.
- Use strict comparisons and explicit types where compatible with the codebase; validate external input at request boundaries.
- Use parameterized database queries. Never interpolate untrusted values into SQL identifiers or query fragments; allowlist dynamic identifiers because placeholders do not bind identifiers.
- Enforce authentication and authorization on the server for every protected action. Hiding a button is not authorization.
- Review CSRF protection for cookie-authenticated state changes, output encoding by context, secure session-cookie flags, session rotation, and password hashing with the platform's password API.
- Keep secrets outside the web root and source control. Disable detailed errors and stack traces in production.
- Validate uploads by size, type/content, storage location, generated name, and access policy. Do not trust client MIME types or original filenames.

## MySQL and persistence checks
- Use least-privilege database accounts and encrypted transport where deployment requires it.
- Define constraints, indexes, transaction boundaries, isolation assumptions, and uniqueness rules in the schema.
- Check query plans for expensive or unbounded queries; avoid N+1 access patterns.
- Review migrations for locks, data backfill, rollback/forward-fix, and compatibility with old/new application versions.
- Never assume an application-level pre-check prevents races; use database constraints or transactional guarantees.

## Verification
- Test anonymous, authenticated, unauthorized, and cross-tenant access paths where applicable.
- Test invalid, missing, oversized, and malicious input.
- Exercise transaction failure and duplicate/concurrent requests where relevant.
- Run the project's PHP lint, static analysis, dependency audit, and integration tests when configured; report unavailable checks.
