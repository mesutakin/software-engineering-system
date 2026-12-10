# Code Review Sample: Webhook Delivery Worker

> **Illustrative example only.** The code and findings below are teaching material, not a production-ready webhook implementation.

- **Review ID:** CR-EXAMPLE-01
- **Component:** `notifications/webhook_dispatcher.py`
- **Verdict:** Request changes
- **Related standards:** [Code Quality and Review](../references/code-quality-and-review.md), [Architecture and Design](../references/architecture-and-design.md), [Testing and Verification](../references/testing-and-verification.md), [Security and Threat Modeling](../references/security-and-threat-modeling.md)

---

## 1. Submitted Code (Simplified)

```python
import json
import os
import shutil
import time
import urllib.request

SPOOL_DIR = "/var/spool/app/webhooks"
ARCHIVE_DIR = "/var/spool/app/archive"


def dispatch_pending_webhooks(secret_token: str) -> int:
    delivered = 0
    for filename in os.listdir(SPOOL_DIR):
        filepath = os.path.join(SPOOL_DIR, filename)
        data = json.load(open(filepath))
        req = urllib.request.Request(
            url=data["target_url"],
            data=json.dumps(data["payload"]).encode("utf-8"),
            headers={"X-Signing-Secret": secret_token},
            method="POST",
        )
        try:
            response = urllib.request.urlopen(req)
            if response.status == 200:
                shutil.rmtree(ARCHIVE_DIR, ignore_errors=True)
                os.makedirs(ARCHIVE_DIR, exist_ok=True)
                shutil.move(filepath, os.path.join(ARCHIVE_DIR, filename))
                delivered += 1
        except Exception as exc:
            print(f"Failed sending {filepath} with token {secret_token}: {exc}")
            time.sleep(5)
    return delivered
```

## 2. Review Findings

### Finding 1 — `[BLOCKER]` Secret exposure

**Evidence:** the raw signing secret is sent to a remote endpoint and interpolated into logs. A recipient or log reader can obtain a reusable credential.

**Remediation:** sign the exact request body and timestamp with HMAC-SHA256; transmit the signature, not the secret. Redact credentials and sensitive payloads from all logs. Define a key-rotation and timestamp-tolerance policy, and use constant-time signature comparison on the receiving side.

### Finding 2 — `[BLOCKER]` Destructive archive handling and unsafe spool entries

**Evidence:** `rmtree(ARCHIVE_DIR)` deletes previously archived records for every successful delivery. Spool entries are opened without rejecting symlinks or non-regular files.

**Remediation:** create the archive directory once; never recursively delete it as part of normal delivery. Process only regular files from a trusted spool directory, reject symlinks, and archive with a collision-resistant name or a no-overwrite operation. Ensure the spool directory's ownership and permissions prevent untrusted modification.

### Finding 3 — `[MAJOR]` Unbounded network and file resource use

**Evidence:** `urlopen()` has no explicit timeout, and files/responses are not managed with context managers. Only status `200` is accepted even though other `2xx` statuses may be valid for the endpoint contract.

**Remediation:** configure finite connect/read/overall timeouts in the chosen HTTP client, use scoped resource cleanup, and accept only statuses allowed by the webhook contract (often `200 <= status < 300`). Avoid indefinite blocking of the entire queue.

### Finding 4 — `[BLOCKER or MAJOR, impact-dependent]` SSRF through configurable destinations

**Evidence:** `target_url` is treated as trusted input. URL parsing alone does not prevent access to loopback, private, link-local, metadata, or other sensitive network destinations. Redirects and DNS rebinding can bypass naïve preflight checks.

**Remediation:** prefer an explicit destination allow-list. Enforce outbound network policy at connection time using a vetted HTTP transport or egress proxy that resolves and validates the destination IP, prevents DNS rebinding/TOCTOU gaps, blocks private/reserved ranges, and revalidates or disables redirects. HTTPS-only validation is necessary for transport security but is **not** an SSRF defense by itself.

### Finding 5 — `[MAJOR]` Head-of-line blocking and retry duplication

**Evidence:** `sleep(5)` pauses the sequential worker after one failed endpoint. Retrying without durable attempt metadata can repeat deliveries indefinitely.

**Remediation:** persist bounded retry metadata (`attempt_count`, `next_attempt_at`, last safe error category), continue processing other ready items, and define dead-letter and replay policies. Delivery remains at-least-once unless the receiving contract provides deduplication.

### Finding 6 — `[MINOR]` Hard-coded paths prevent isolated tests

**Evidence:** global directories make test isolation and deployment configuration harder.

**Remediation:** inject spool/archive paths and transport dependencies; test with a temporary directory and deterministic HTTP fake.

## 3. Safer Design Sketch (Not a Complete SSRF-Safe Transport)

The following sketch demonstrates safer file handling, HMAC signing, finite timeouts, and durable retry boundaries. `send_to_approved_endpoint` is intentionally an injected transport contract: its implementation must enforce destination allow-listing and connection-time egress/IP policy. Replacing it with plain `urllib.request.urlopen` after a hostname pre-check would reintroduce SSRF/DNS-rebinding risk.

```python
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Callable, Mapping

logger = logging.getLogger(__name__)


def signature(secret: bytes, timestamp: int, body: bytes) -> str:
    signed = str(timestamp).encode("ascii") + b"." + body
    digest = hmac.new(secret, signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def dispatch_pending(
    spool_dir: Path,
    archive_dir: Path,
    secret: bytes,
    send_to_approved_endpoint: Callable[..., int],
    *,
    timeout_seconds: float = 10.0,
) -> int:
    archive_dir.mkdir(parents=True, exist_ok=True)
    delivered = 0

    for entry in sorted(spool_dir.iterdir()):
        if entry.is_symlink() or not entry.is_file() or entry.suffix != ".json":
            logger.warning("Skipping non-regular spool entry: %s", entry.name)
            continue

        try:
            with entry.open("r", encoding="utf-8") as handle:
                envelope = json.load(handle)
            target_url = str(envelope["target_url"])
            body = json.dumps(
                envelope["payload"], separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        except (OSError, ValueError, KeyError, TypeError):
            logger.exception("Invalid spool record: %s", entry.name)
            continue

        timestamp = int(time.time())
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Signature": signature(secret, timestamp, body),
        }
        try:
            status = send_to_approved_endpoint(
                target_url,
                body,
                headers,
                timeout=timeout_seconds,
                allow_redirects=False,
            )
            if 200 <= status < 300:
                destination = archive_dir / f"{entry.stem}-{uuid.uuid4().hex}.json"
                # os.replace is atomic on one filesystem but may overwrite an existing
                # path; UUID names plus an exclusive reservation/no-overwrite strategy
                # should be used where collision resistance alone is insufficient.
                os.replace(entry, destination)
                delivered += 1
            else:
                logger.warning("Webhook returned status %s for %s", status, entry.name)
                # Persist a bounded retry schedule in the durable spool record/store.
        except (OSError, TimeoutError) as exc:
            logger.warning("Delivery failed for %s (%s)", entry.name, type(exc).__name__)
            # Persist retry metadata; do not sleep and block unrelated queue items.

    return delivered
```

**Required production checks:** the injected transport must enforce endpoint authorization and connection-time SSRF controls; the archive operation must be no-overwrite; retry metadata must be durable and bounded; tests must cover secret redaction, symlink rejection, redirects, DNS changes, internal IP ranges, duplicate delivery, archive collision, timeouts, and `2xx` contract behavior.

## 4. Regression Test Checklist

- The secret never appears in captured logs or outbound headers.
- Symlinked and non-regular spool entries are rejected.
- The archive directory and previously archived files remain intact across repeated runs.
- Disallowed schemes, disallowed hosts, private/reserved destinations, and redirects are rejected by the actual transport layer.
- A simulated DNS answer change cannot cause a request to reach a blocked address.
- Valid configured `2xx` responses archive exactly once; failed deliveries retain a durable retry record.
- Timeouts release resources and do not block unrelated ready items.
