# ADR-0014: Transactional Outbox for Order and Inventory Events

> **Illustrative example only.** The service names, incident details, measurements, and numerical values below are fictional teaching data. They are not production evidence or recommendations for a specific system.

- **Status:** Accepted (example)
- **Date:** 2026-03-15
- **Deciders:** Order Management Lead, Backend Lead, Database/SRE Lead
- **Component:** Order Management Service and Inventory Reservation Worker
- **Related standards:** [Architecture and Design](../references/architecture-and-design.md), [Testing and Verification](../references/testing-and-verification.md), [Security and Threat Modeling](../references/security-and-threat-modeling.md), [ADR Template](../templates/architecture-decision-record.md)

---

## 1. Context and Problem

When a customer submits an order, the order service must persist the order and publish an event that allows inventory processing to continue. A naïve implementation commits the database transaction and then sends a broker message as a separate operation. Those two writes are not atomic: a process crash or broker outage can leave an order committed without its event, while client retries can create duplicates if the request is not idempotent.

For this example, assume a simulated incident in which broker unavailability caused committed orders to remain unprocessed and clients retried requests without idempotency keys. The example does not assert that these figures occurred in a real system.

### Constraints to evaluate

- The order write should not depend on the broker being available at the exact time of the HTTP request.
- A committed order must have a durable event record in the same database transaction.
- Consumers must tolerate redelivery without applying the business mutation twice.
- The solution should reuse the existing database and broker where possible.

## 2. Considered Options

| Option | Summary | Advantages | Trade-offs |
|---|---|---|---|
| **A. Synchronous dual write with retries** | Commit the database write, then retry broker publication in the request. | Simple initial implementation. | Still has a crash window; request latency and availability depend on the broker. |
| **B. Distributed transaction** | Coordinate a transaction across database and broker participants. | Can offer stronger cross-resource atomicity when all participants support it. | Operational complexity, lock/availability costs, and limited ecosystem support. |
| **C. Change-data capture** | Publish committed database changes by reading the transaction log. | Low coupling to request path and efficient event relay. | Adds CDC infrastructure, operational ownership, and schema/connector concerns. |
| **D. Polling transactional outbox with idempotent consumer** | Persist order and outbox row in one local transaction; relay asynchronously; deduplicate at consumer. | Reuses the database, survives broker outages, and makes duplicate delivery explicit. | Adds outbox storage, polling/cleanup, and at-least-once delivery semantics. |

## 3. Decision

Choose **Option D** for the example system.

1. Require an idempotency key for order-creation requests. Store the key, request digest, and original response under a uniqueness constraint within the order transaction.
2. Insert the order and an outbox event in the same database transaction.
3. Have independent relay workers claim unpublished rows in bounded batches. Use database-supported row claiming (for example, `FOR UPDATE SKIP LOCKED` where supported), publish the event, and record successful publication.
4. Make consumers idempotent. Apply the business mutation and record the processed event ID in the same local transaction.
5. Treat broker delivery as **at least once**. The consumer's deduplication makes repeated delivery safe for the protected state mutation; it does not make the transport itself exactly once.

## 4. Consequences and Trade-offs

### Positive

- The order and its outbox event are persisted atomically in one database transaction.
- A broker outage delays publication without losing the durable outbox record.
- A relay crash after publication can cause a duplicate message, which an idempotent consumer can safely recognize.

### Negative and mitigations

- Outbox rows create write and storage overhead. Define retention only after confirming publication and replay requirements.
- Polling introduces propagation delay. Tune the poll interval and batch size using measurements, not assumptions.
- A poison event can block progress if not handled. Use bounded retries, observability, a dead-letter process, and a documented replay procedure.
- Idempotency records require a retention policy longer than the maximum expected client retry window.

## 5. Failure Modes and Rollback

| Failure | Expected behavior | Recovery/alert |
|---|---|---|
| Same idempotency key with different payload | Reject the request without creating a second order. | Emit a safe metric/log event; do not reveal stored payloads. |
| Broker unavailable | Keep unpublished outbox rows durable and continue accepting orders only if capacity and business rules permit. | Alert on backlog age/size; resume relay when broker recovers. |
| Relay publishes then crashes before marking the row | The event may be published again. | Consumer deduplicates by stable event ID. |
| Consumer repeatedly rejects an event | Do not silently drop it. | Use bounded retry and a monitored dead-letter/replay workflow. |

Rollback is not simply “turn off the outbox.” Before disabling a relay or reverting code, identify unprocessed rows, compatibility of old/new consumers, and whether any messages are in flight. Keep schema changes additive until the rollback window closes.

## 6. Verification Plan

- Inject a database failure before commit and verify neither the order nor the outbox row persists.
- Simulate broker unavailability and verify the outbox backlog remains durable and bounded by operational controls.
- Crash the relay after publish but before marking the row and verify duplicate delivery does not repeat the consumer-side mutation.
- Run concurrent requests with the same idempotency key and verify a single logical order is created.
- Test retention, dead-letter handling, replay, and rollback with production-like data volumes.

Record actual SLOs and measurements only after executing the tests in the target environment.
