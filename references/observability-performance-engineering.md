# 11 — Observability and Performance Engineering Standard

**Status:** Proposed implementation standard  
**Target SES release:** 0.7.0  
**Applies to:** Web, native mobile, backend services, APIs, workers, and distributed application components  
**Core rule:** Observability targets and alert thresholds must come from measured baselines, product goals, and an accountable owner—not invented defaults.

## 1. Purpose and design principles

This standard consolidates the current logging, metrics, tracing, reliability, and performance guidance into a project-aware implementation and review contract.

1. Instrument user-visible and operationally important behavior at clear boundaries.
2. Keep telemetry portable through narrow instrumentation/exporter adapters where the project benefits from them.
3. Do not make core request or user-interaction paths depend synchronously on telemetry backend availability.
4. Minimize collection. Logs, metrics, traces, profiles, and crash reports are not general-purpose user-data stores.
5. Distinguish service health, web field experience, web lab measurements, native client experience, and controlled performance tests.
6. Establish SLI/SLO targets and regression gates only after the workload, baseline, product goal, and ownership are known.

No universal latency, availability, crash-rate, cardinality, retention, or alert threshold is prescribed by this document.

## 2. Existing state and baseline

### 2.1 Existing standards

SES 0.5.1 already mentions:

- p50/p95/p99 latency, throughput, resource exhaustion, and correlation identifiers in the engineering workflow;
- finite timeouts, bounded retries, graceful degradation, and recovery in architecture guidance;
- structured logging and secret redaction in code review guidance;
- performance baselines and test honesty in testing guidance;
- web Core Web Vitals and lab-versus-field distinctions in frontend/visual QA guidance.

The gap described in `INPUT_REPORTS/11-observability-and-performance.md` is the lack of a single implementation standard for telemetry schemas, cardinality, propagation across asynchronous work, alert ownership, performance test profiles, and operational readiness.

### 2.2 Verified baseline limits

`BASELINE_VERIFICATION.md` reports that SES package-level validation and 118 unit tests passed. It does not report production telemetry, an instrumented target service, a measured service baseline, a field dataset, or executed load/stress/soak tests. These must be discovered and measured in the target project; do not infer that observability is implemented because reference documents describe it.

## 3. Exact source paths

**Core references**
- `SOURCE/references/engineering-workflow.md`
- `SOURCE/references/architecture-and-design.md`
- `SOURCE/references/code-quality-and-review.md`
- `SOURCE/references/testing-and-verification.md`
- `SOURCE/references/frontend-ui-ux-and-mobile-standards.md`
- `SOURCE/references/design-quality-and-visual-qa.md`

**Stack profiles**
- `SOURCE/profiles/README.md`
- `SOURCE/profiles/stacks/react-typescript.md` when React/TypeScript is confirmed
- `SOURCE/profiles/stacks/native-mobile.md` when native/cross-platform mobile is confirmed
- The provided workpackage contains `react-typescript.md` and `native-mobile.md`. `SOURCE/profiles/README.md` also lists `php-mysql.md` and `python-backend.md`, but those two profile files are not included in this workpackage; do not claim to have inspected or applied them unless they are available in the full target repository.

**Templates and adjacent inputs**
- `SOURCE/templates/engineering-report.md`
- `SOURCE/templates/DESIGN.md` for user-facing performance or loading-state implications
- `INPUT_REPORTS/11-observability-and-performance.md`
- `BASELINE_VERIFICATION.md`

The profile list is not a claim that every stack exists in the target application. Apply only confirmed profiles.

## 4. Reference architecture and data flow

### 4.1 Logical telemetry path

```text
Application / service instrumentation
        |
        +--> Structured log events
        |
        +--> Metrics (counters, gauges, histograms)
        |
        +--> Distributed traces and spans
        |
        +--> Profiles / crash / client performance signals (where supported)
        |
        v
Local SDK/agent/collector boundary
        |
        v
Bounded queue, batching, filtering, redaction and sampling
        |
        v
Approved exporter / telemetry backend
        |
        v
Queries, dashboards, SLI calculations and alerts
        |
        v
Named owner + actionable runbook + incident/release action
```

The project may combine or omit components based on its existing architecture. Do not require a separate collector or backend for a small application without an operational reason.

### 4.2 Instrumentation boundaries

- Instrument ingress/egress boundaries, important user journeys, database and cache access, message publication/consumption, external dependencies, and background job lifecycle.
- Prefer standard instrumentation libraries and an adapter seam over vendor-specific calls scattered through domain logic.
- Keep domain events separate from diagnostic telemetry. Do not use high-volume logs as a substitute for durable business/audit records.
- Telemetry emission should be bounded by time, memory, queue size, and retry budget. It should not hold business locks or block critical UI/request completion on a remote telemetry service.
- Document what happens when the SDK, collector, exporter, or backend is unavailable: drop, sample, buffer, or degrade according to a bounded policy. Avoid unbounded local queues and recursive telemetry failures.

## 5. Optional tool adapters

No observability or load-testing tool is a mandatory SES dependency. Reuse the project’s current instrumentation, metrics backend, tracing system, profiler, and CI setup before adding another product.

| Capability | Optional examples | Selection rule |
|---|---|---|
| Instrumentation and propagation | OpenTelemetry APIs/SDKs and existing framework instrumentation | Prefer vendor-neutral APIs where they fit; confirm language/runtime support and sampling behavior |
| Metrics and dashboards | Prometheus-compatible metrics, Grafana, or an existing managed metrics/APM platform | Use the current operational destination where possible; review label cardinality, data region, access, and cost |
| Tracing | OpenTelemetry exporters, Jaeger, Tempo, or an existing APM/tracing provider | Verify HTTP and messaging propagation, sampling, and sensitive-attribute filtering |
| Logs | Existing structured logger and approved log pipeline | Keep schema and redaction at the application boundary; do not add a second log destination without an operational need |
| Load and stress testing | k6, Locust, JMeter, or an existing workload generator | Choose based on protocol, workload realism, maintainability, safe test isolation, and operator familiarity |
| Profiling | Runtime-native profilers, continuous profiling products, or platform diagnostics | Profile representative workloads; protect profiles because they may contain code paths, query text, or user-derived data |
| Mobile/client monitoring | Existing crash reporting, performance monitoring, or platform diagnostics | Review SDK permissions, data captured, region, retention, user consent, and release behavior before enabling |

A tool's presence in this table is not a recommendation to install it. Document the selected adapter, version, configuration, owner, and opt-out/failure behavior. Third-party telemetry SDKs and hosted services require dependency, privacy, security, and cost review.

## 6. Structured logging standard

### 5.1 Event schema

Use structured fields rather than parsing free-form messages. The schema should be stable and documented. A common baseline may include:

| Field | Purpose | Policy |
|---|---|---|
| `timestamp` | Event time | Use a consistent timezone-aware representation |
| `severity` | Operational importance | Use a documented severity mapping |
| `service` / `component` | Producer identity | Stable, bounded values |
| `environment` | Development/test/staging/production | Never infer from hostnames alone |
| `version` / `build_revision` | Deployed artifact identity | Match release metadata |
| `event_name` | Stable event type | Prefer bounded names over dynamic message text |
| `request_id` | Request correlation | Do not use as a metric label |
| `trace_id` / `span_id` | Trace correlation | Follow the selected tracing format |
| `operation` | Domain/technical operation | Bounded and non-sensitive |
| `duration_ms` | Measured operation duration | Include only when meaningful |
| `outcome` / `error_code` | Stable result classification | Avoid stack or payload leakage |

Add fields only when they answer an operational question. Define types, allowed values, ownership, and schema evolution.

### 5.2 Sensitive data handling

- Apply redaction or exclusion at the source, before log serialization and export.
- Use allowlisted fields for sensitive boundaries; do not rely only on a short denylist of known secrets.
- Never log passwords, bearer tokens, session cookies, API keys, private keys, database credentials, payment credentials, or full authorization headers.
- Avoid request/response bodies by default. Log safe identifiers, validation outcome, and bounded diagnostic context instead.
- Remove or pseudonymize personal data unless a documented lawful/product purpose, access policy, and retention policy require it.
- Add automated redaction tests using known fake secret patterns and representative nested payloads.
- Keep exception messages and stack traces sanitized; external errors may contain user input, file paths, query values, or credentials.

A log redaction test passing is evidence for its tested schema and patterns, not proof that no sensitive field can ever leak.

### 5.3 Retention and access

For each telemetry destination, define data owner, access roles, retention period, deletion/expiry behavior, export region, and incident access process. Choose retention from operational and legal requirements. Do not invent a universal number of days.

## 7. Metrics and cardinality

### 6.1 Metric families

Select only metrics that answer an operational or product question.

**RED (request-oriented services):**
- Rate: request/job/message volume;
- Errors: failed requests, rejected work, retries, and terminal failures;
- Duration: latency distribution and queue/job processing duration.

**USE (resource-oriented components):**
- Utilization: CPU, memory, disk, connection pools, worker capacity;
- Saturation: queue depth/age, pool wait, thread/worker exhaustion;
- Errors: resource faults, throttling, evictions, and failed operations.

Depending on the service, also consider database pool usage, slow-query summaries, cache hit/miss, dead-letter volume, worker lag, external dependency health, and client-side crash/startup/network signals.

### 6.2 Cardinality policy

- Use bounded labels such as service, environment, operation class, status class, region, or a controlled endpoint template.
- Do not use user IDs, account IDs, raw URLs, email addresses, request IDs, trace IDs, device IDs, exception text, or arbitrary input values as metric labels.
- Normalize routes and operations to bounded templates (for example, `/orders/{order_id}` rather than a unique path per order).
- Review new labels for potential value growth before release.
- Prefer logs/traces for per-request diagnosis; use metrics for aggregated trends.
- Monitor cardinality and ingestion cost using the chosen backend’s own instrumentation, but set limits only after measuring volume and understanding backend constraints.

Avoid a metric schema that creates a new time series for every user, request, or payload value.

## 8. Distributed tracing and async work

- Use W3C Trace Context (`traceparent`/`tracestate`) or the tracing propagation format already adopted by the project.
- Propagate context across inbound/outbound HTTP calls, RPC, database spans where appropriate, message queues, scheduled work, and background jobs.
- When work is enqueued, persist only the required trace context and safe job metadata in the message envelope. Validate it at consumption.
- Start a new trace or link spans according to the messaging model; do not assume an async job shares the producer process lifetime.
- Correlate logs with trace/span IDs, but do not add those high-cardinality values as metric labels.
- Define sampling at the service/system level. Document how sampling affects trace completeness and alert/debug interpretation.
- Redact credentials, personal data, and sensitive query/body attributes before export. Avoid capturing full payloads by default.
- Bound span counts and attribute lengths; do not create one span per trivial loop iteration without a diagnostic reason.

Test propagation through at least one representative multi-service request and one asynchronous boundary when those components exist.

## 9. SLI, SLO, error budgets, and alerting

### 8.1 No invented targets

A numeric target is valid only when tied to a product goal, observed workload, defined measurement window, data source, and accountable owner. When any of these is missing, record the target as `UNSET` rather than substituting a convenient industry number.

Choose a small number of user-relevant SLIs per critical service or journey (often one to three is sufficient). Possible SLI categories include availability/success, latency, correctness, freshness, queue completion, and mobile session/crash outcomes. Select definitions appropriate to the actual product contract.

### 8.2 Required SLI/SLO record

For every approved SLO, record:

| Field | Required content |
|---|---|
| Service/journey | What user-visible or operational function is measured |
| SLI definition | Numerator, denominator, exclusions, units, and source |
| Measurement window | Actual reporting window and aggregation method |
| Baseline | Measured distribution, sample count, environment, and observation period |
| Product goal | User/product requirement and approving owner |
| SLO target | Explicit approved target; otherwise `UNSET` |
| Error budget | Calculation derived from the approved SLO, if one exists |
| Alert policy | Symptom, threshold rationale, duration, severity, and action |
| Owner | Team/person role responsible for response and review |
| Runbook | Diagnostic steps, recovery options, escalation, and rollback |
| Review cadence | When baseline, target, and alert quality are reconsidered |

### 8.3 Alert policy

- Prefer user-impacting symptoms over noisy low-level resource warnings alone.
- Every actionable alert has a named owner, severity, runbook, and expected response.
- Thresholds must cite measured baseline and/or explicit product goal; do not create p95, error-rate, crash-rate, or saturation numbers without evidence.
- Define duration/window, aggregation, missing-data behavior, deduplication, and escalation.
- Review alert fatigue, false positives, duplicate notifications, and alerts that have no action.
- Connect deploy regression and rollback decisions to an approved release policy; do not invent an automatic rollback threshold.

If an SLI exists but the product goal is not approved, report the measurement as available and the SLO as `UNSET`. Do not label this condition a measured SLO pass.

## 10. Performance engineering

### 9.1 Baseline before optimization

Record the workload and environment before comparing results:

- build revision, app/service version, compiler/runtime and relevant configuration;
- device/host class, CPU/memory/storage, OS/kernel, browser or mobile OS where relevant;
- dataset shape, volume, warm/cold cache state, database version, and dependency topology;
- request mix, concurrency, arrival rate, duration, user journey, payload distribution, and network profile;
- test runner/tool version, instrumentation overhead, run count, and environmental noise;
- p50/p95/p99 latency where meaningful, throughput, error rate, CPU, memory, IO, queue depth/age, and resource saturation.

Use representative synthetic or approved data. Never use uncontrolled production traffic or customer data for load testing without explicit authorization and safety planning.

### 9.2 Load, stress, spike, and soak

| Test type | Question | Required controls |
|---|---|---|
| Load | Does the system meet its intended workload under an expected traffic profile? | Defined workload, ramp, concurrency/arrival rate, duration, environment and success criteria |
| Stress | How does the system behave beyond expected capacity and where does it fail? | Isolated environment, stop conditions, dependency protection, recovery checks |
| Spike | What happens during a sudden increase/decrease in demand? | Explicit traffic step profile, queue/backpressure observation, recovery measurement |
| Soak | Does behavior degrade over a sustained period? | Long-enough observation for the suspected leak/accumulation, resource trend and cleanup review |

Run destructive or capacity-exhausting tests only in approved isolated environments. Include backpressure, bounded retries, timeouts, cancellation, graceful degradation, and recovery behavior. A successful short load test does not prove long-duration stability.

### 9.3 Web, backend, and native metrics are separate

**Web field versus lab**
- When available, report LCP, INP, and CLS from field data at the 75th percentile, segmented where sample size permits.
- The referenced “good” field thresholds are LCP ≤ 2.5 s, INP ≤ 200 ms, and CLS ≤ 0.1.
- Record lab tool/version, browser, device, network/CPU throttling, route, and build separately.
- A Lighthouse lab run does not directly measure real-user INP; TBT may be reported only as a clearly labeled lab proxy.

**Backend/service**
- Report latency distributions, throughput, errors, saturation, dependency behavior, and queue/job completion.
- Include the request/operation mix and environment; a single aggregate average can conceal tail latency and unequal workloads.

**Native mobile field/lab**
- Separate app startup, screen transition/render latency, crash/ANR indicators, memory/battery/network usage, and device-specific observations.
- Record OS, device model/class, app build, network profile, and whether measurement came from a lab device or field telemetry.
- Do not infer mobile performance from browser viewport tests or web Core Web Vitals.

### 9.4 Performance budgets and regression gates

A budget or regression threshold must be derived from:
1. repeatable measured baseline and variance;
2. representative workload and environment;
3. explicit product goal or service contract;
4. metric owner and approved decision rule.

Document confidence/noise handling, run count, retry policy, and what action a regression triggers. Separate a measurement warning from a release-blocking failure. Do not invent numeric SLOs or thresholds to make a report look complete.

## 11. Telemetry failure and operational resilience

Test the failure modes of the telemetry pipeline itself:

- exporter/backend unavailable;
- DNS/network timeout and rate limiting;
- local queue full or process restart;
- invalid/malformed telemetry payload;
- high-volume burst and backpressure;
- partial trace propagation or sampling;
- redaction processor failure;
- clock skew and out-of-order events.

The required application behavior is a documented bounded degradation policy. Telemetry failure must not unexpectedly block critical user requests, UI interactions, or business transactions. Do not silently discard all evidence without reporting telemetry loss where that loss affects diagnosis.

## 12. Privacy, safety, and governance

- Collect the minimum operational data needed for a stated purpose.
- Redact secrets and sensitive attributes before telemetry leaves the application trust boundary.
- Do not store raw credentials, authorization headers, session cookies, payment details, message bodies, or full user-generated content in telemetry.
- Avoid direct identifiers in metrics. Apply pseudonymization only where a documented purpose requires it; pseudonymized data can still be personal data.
- Define access controls, environment separation, retention, deletion, export region, and audit access.
- Protect telemetry endpoints with authentication and network controls; do not expose internal dashboards or traces publicly.
- Review telemetry SDKs and agents for network behavior, permissions, dependency updates, and supply-chain risk.
- Use synthetic fixtures for redaction/cardinality tests. Do not put secrets in test output or report attachments.

## 13. Verification matrix

Select rows according to the target architecture and risk. Record the exact command/method, tool/version, environment, build revision, result, and evidence for each run.

| Verification area | Representative test | Expected evidence |
|---|---|---|
| Log schema | Validate required fields, types, timestamps, severity mapping, and schema evolution | Sanitized sample events and schema/test output |
| Secret/PII redaction | Inject fake bearer tokens, cookies, credentials, personal identifiers, and nested values | Redaction assertions plus proof that raw test values are absent from exported output |
| Metric cardinality | Exercise route templates and varied user/request inputs | Metric label inventory and bounded-series/cardinality observation |
| Trace propagation | Trace one request across service boundaries | Trace showing expected parent/child or linked spans and correlated logs |
| Async job propagation | Enqueue and consume representative background work | Queue envelope validation, trace linkage, job outcome and retry evidence |
| Telemetry outage | Disable or throttle exporter/backend in an isolated environment | Application remains within documented degradation policy; telemetry loss is reported |
| Backpressure/queue bounds | Generate a controlled telemetry burst | Queue remains bounded; drops/sampling are observable; business operation is not blocked |
| Load test | Run approved expected workload | Request mix, arrival/concurrency profile, throughput, latency distribution, errors and resource use |
| Stress/spike | Exceed or abruptly change the approved load profile in an isolated environment | Saturation/failure point, bounded retry behavior, recovery and stop-condition evidence |
| Soak | Sustain a representative workload for the duration required by the suspected failure mode | Resource/queue trends, leak/accumulation observations, and end-of-run recovery |
| Web field/lab split | Compare field RUM data with a documented lab profile where both are available | Separate datasets and p75/context metadata; no lab-to-field substitution |
| Native client | Measure startup/crash/network behavior on declared OS/device classes | Build, OS, device, network and lab-versus-field metadata |

If a row does not apply, mark it `NOT_APPLICABLE` with the architecture reason. If it could not be run, mark `BLOCKED` or `NOT_RUN`; do not convert missing evidence into a pass.

## 14. Result semantics: configured, pass, fail, blocked, and not run

Report instrumentation and verification status separately from measured product outcome.

| Status | Meaning |
|---|---|
| `CONFIGURED` | Instrumentation, destination, or dashboard is declared and configured; this is not a performance pass |
| `PASS` | The stated verification ran and met its explicit, approved acceptance condition |
| `FAIL` | A test ran and violated an explicit condition or reproduced a defect |
| `BLOCKED` | A required environment, permission, backend, data source, owner decision, or approval was unavailable |
| `NOT_RUN` | The check was in scope but not attempted |
| `NOT_APPLICABLE` | The telemetry/test is not relevant to the declared architecture or product scope |
| `UNSET` | A baseline, SLI/SLO target, threshold, owner, or runbook has not yet been established |

For each result, record command/method, tool/version, build revision, environment/workload, observed values, sample size, evidence, limitations, owner, and next action. A dashboard existing is not proof that alerts work. A CI configuration is not proof that tests ran. A missing SLO is `UNSET`, not a zero or an assumed pass.

## 15. Acceptance criteria

- [ ] Logs use a documented structured schema and redact secrets/PII at the source.
- [ ] Metric labels are bounded; user/request/trace identifiers and raw inputs are excluded from labels.
- [ ] Trace context propagates across applicable service and asynchronous job boundaries.
- [ ] Sampling, retention, access, and telemetry loss behavior are documented.
- [ ] Telemetry backend outages and queue/backpressure behavior are tested without blocking critical application paths.
- [ ] SLI definitions identify source, numerator/denominator, window, and exclusions.
- [ ] SLO targets and alert thresholds are approved and tied to measured baselines/product goals; otherwise marked `UNSET`.
- [ ] Critical alerts have owner, severity, runbook, and an expected action.
- [ ] Load, stress, spike, and soak tests are selected by risk and executed only in an approved environment.
- [ ] Performance evidence includes workload, dataset, build, runtime/device, environment, and run profile.
- [ ] Web field, web lab, backend, and native mobile metrics are reported separately.
- [ ] Lab-only LCP/INP/CLS claims are not represented as real-user field results; TBT is labeled as a proxy where used.
- [ ] `BLOCKED`, `NOT_RUN`, `UNSET`, and `NOT_APPLICABLE` are not silently converted to `PASS`.

## 16. Rollout plan

**Phase 0 — Observability inventory:** identify services, critical journeys, existing logs/metrics/traces, data sinks, owners, privacy constraints, and current operational gaps. Do not set numeric goals yet.

**Phase 1 — Safe instrumentation baseline:** standardize structured log fields, secret/PII redaction tests, stable service/build identifiers, and request correlation. Verify the telemetry failure policy.

**Phase 2 — Metrics and tracing:** add service-appropriate RED/USE metrics, bounded labels, and trace propagation through synchronous and asynchronous boundaries.

**Phase 3 — Measured performance baseline:** define representative workloads and datasets; run approved load/stress/soak profiles as relevant; capture environment, variance, and tail metrics.

**Phase 4 — SLI/SLO and alert approval:** propose user-relevant SLIs from measured behavior, obtain product/owner approval for targets, define error budgets and actionable runbooks, then introduce gates incrementally.

**Phase 5 — Continuous review:** review telemetry volume/cardinality, privacy, alert quality, field-versus-lab interpretation, and performance regression evidence after material releases.

Do not block a release on an invented target. Where the necessary baseline, owner, or product decision is missing, report `UNSET` or `BLOCKED` and identify the decision needed.
