# Clean Code Examples (Illustrative)

These examples illustrate review reasoning. They are not universal style mandates; use the repository's established language and framework conventions.

## Example 1 — Input validation and a clear boundary (Python)

Avoid mixing unvalidated input, business logic, and persistence side effects in one dense expression.

```python
# Avoid: coercion and missing boundary checks obscure behavior.
def create_user(payload, repository):
    return repository.insert({"email": payload["email"].strip().lower()})

# Prefer: validate the contract before crossing the persistence boundary.
def normalize_email(raw_email: object) -> str:
    if not isinstance(raw_email, str):
        raise ValueError("email must be a string")
    email = raw_email.strip().lower()
    if not email or "@" not in email:
        raise ValueError("email is invalid")
    return email

def create_user(payload: dict, repository):
    if "email" not in payload:
        raise ValueError("email is required")
    email = normalize_email(payload["email"])
    return repository.insert({"email": email})
```

The preferred version makes the boundary and error contract visible. Production email validation should use the product's accepted normalization and verification policy rather than this small illustrative check.

## Example 2 — Avoid swallowing failures

```python
# Avoid: callers cannot distinguish a real empty result from a database failure.
def load_settings(repository):
    try:
        return repository.get_settings()
    except Exception:
        return {}

# Prefer: catch only expected errors and preserve context.
def load_settings(repository):
    try:
        return repository.get_settings()
    except SettingsNotFound:
        return default_settings()
    except DatabaseUnavailable as exc:
        raise SettingsServiceError("Settings are temporarily unavailable") from exc
```

## Example 3 — SQL parameterization (PHP / PDO)

```php
// Avoid: untrusted values are concatenated into SQL.
$sql = "SELECT id, email FROM users WHERE email = '$email'";

// Prefer: bind values through the database driver.
$stmt = $pdo->prepare('SELECT id, email FROM users WHERE email = :email');
$stmt->execute(['email' => $email]);
$user = $stmt->fetch(PDO::FETCH_ASSOC);
```

Parameter binding protects values, not table/column identifiers. If an identifier must vary, map user input to a fixed allowlist.

## Review prompts

- Is input validated at the boundary and normalized by domain policy?
- Can callers distinguish absent data from infrastructure failure?
- Are side effects explicit and idempotency considered?
- Are values parameterized and output encoded for the correct context?
- Does a test cover the failure case, not only the happy path?
