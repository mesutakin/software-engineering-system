# Evidence-Led Security Audit Workflow

## Purpose and boundaries

Use this workflow for an explicit security review, a high-risk code change, or a request to assess a defined attack surface. It complements `security-and-threat-modeling.md`; it is not a promise that an application is secure or that every vulnerability can be found.

Do not run destructive tests, exploit production systems, exfiltrate data, bypass authorization, or test third-party targets without clear authorization and a safe scope. Prefer static inspection and isolated test environments. Respect data minimization and stop when scope is unclear.

## Phase 1 — Scope and reconnaissance

- Record repository/revision, authorized scope, exclusions, deployment assumptions, and test environment.
- Map components, entry points, data flows, trust boundaries, identities, sensitive assets, and external dependencies.
- Identify security-relevant changes and existing controls.
- Build a coverage ledger with bounded units (for example: authentication, authorization, input handling, tenant boundaries, session lifecycle, file handling, APIs, secrets, dependencies, CI/CD, and client-side surfaces).
- Mark each unit `planned`, `checked`, `blocked`, or `not_applicable`; record evidence for checked units.

## Phase 2 — Coverage-led review

Review each applicable unit against the actual source and configuration. Use focused, independent workstreams only when the platform supports them and the user has authorized the scope. Keep each workstream bounded and ask it to return evidence, not a severity guess.

A checklist item or agent claim is not evidence. Record file paths, relevant line ranges or symbols, data/control flow, preconditions, and observed behavior. Do not count a search query or a tool invocation as a completed check without examining its result.

## Phase 3 — Candidate validation

For every distinct candidate:
1. Re-read the exact source and trace the complete path to the affected operation.
2. Try to disprove the candidate: inspect validation, authorization, framework protections, reachability, configuration, and mitigating controls.
3. Determine whether the claimed impact is actually reachable under the stated preconditions.
4. Separate verified findings from unresolved hypotheses and disproved candidates.
5. Avoid duplicate findings; group variants only when root cause and remediation are shared.

Use these verdicts:
- `verified`: source trace and bounded reproduction/observable behavior support the issue.
- `pending_evidence`: a specific unresolved fact prevents confirmation. Do not assign a final severity.
- `disproved`: the candidate was disproved; record concise reasoning so it is not repeatedly raised.

## Phase 4 — Independent verification

A different reviewer or fresh agent should challenge each proposed verified finding and verify the cited source claims. It should attempt to disprove the impact and preconditions. If no independent reviewer/tool is available, explicitly mark verification as `not_independent`; do not claim independent confirmation.

A replaced or materially changed finding must be re-verified. Findings are not independent merely because two prompts were run in the same uninterrupted reasoning context.

## Phase 5 — Structured report and retest

Generate reports from structured records so summaries cannot silently diverge from the finding data. Include:
- Scope, revision, environment, exclusions, and methodology.
- Coverage summary with checked, blocked, and not-applicable areas.
- Verified findings with severity, impact, preconditions, evidence, reproduction where safe, and remediation.
- Unresolved candidates without final severity.
- Disproved candidates and why they were disproved.
- Independent-verification status, remediation status, retest evidence, and residual risk.

Severity must reflect demonstrated impact and reachable preconditions. Use a suitable severity rubric (and CVSS only when the version/vector is justified); do not attach a CVSS score by default to every observation.

## Safety and honesty gates

- No scan, test, exploit, or agent task outside the approved scope.
- No secrets or sensitive payloads in report output.
- No unsupported claim that a tool run proves the absence of vulnerabilities.
- No severity on `pending_evidence` or `disproved` records.
- No claim of independent verification without a genuinely separate reviewer.
- Report blocked and untested areas explicitly.


## Evidence provenance verification

Use typed evidence records in security report schema v2. Run `validate_security_report.py` for L1 structural/semantic validation and `verify_evidence.py` for L2 local-worktree provenance checks. Keep these statuses separate. The v0.6.1 verifier is read-only, does not execute report commands or fetch remote URIs, and verifies at most P1/current-worktree content; it does not prove Git commit identity or reproduce a tool run. Legacy v1 evidence migrated to v2 remains unverified. See `references/evidence-provenance.md`.
