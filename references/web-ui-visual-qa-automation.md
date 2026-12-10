# 09 — Web UI and Visual QA Automation Standard

**Status:** Proposed implementation standard  
**Target SES release:** 0.7.0  
**Applies to:** Browser-rendered web applications and web views explicitly tested as web content  
**Does not replace:** Native iOS/Android verification, human design review, accessibility evaluation, user research, or production field monitoring

## 1. Purpose and decision rules

This standard turns the UI, accessibility, responsive-design, and visual-review principles in SES 0.5.1 into a repeatable, evidence-backed browser QA workflow.

The workflow is **project-aware and opt-in**:

- Detect the actual application stack, existing test scripts, supported browsers, CI environment, and installed tooling before selecting an adapter.
- Reuse existing project infrastructure where possible. Do not add Playwright, axe-core, Lighthouse CI, browser binaries, global packages, hosted services, or telemetry-enabled tooling without an explicit project decision.
- A project may implement only the applicable adapters. Missing optional tooling is reported as `BLOCKED` or `NOT_RUN`, never as a pass.
- Browser automation verifies browser-rendered behavior. It does not verify native UIKit, SwiftUI, Android Views, Compose, Flutter-native surfaces, or React Native native components. See `10-native-mobile-verification.md`.
- A screenshot is evidence for one route, state, browser, and render configuration. It is not proof of full responsive coverage, accessibility conformance, or performance.

The project’s documented support policy and existing conventions take precedence over example widths, browsers, and tool choices in this document.

## 2. Existing state and verified baseline

### 2.1 What already exists in SES 0.5.1

The current standards already cover:

- semantic controls, labels, keyboard operation, visible focus, contrast, reduced motion, and responsive behavior;
- 320 CSS-pixel reflow checks where applicable;
- target-size distinctions, zoom/text scaling, content stress, and representative viewport categories;
- browser-rendered screenshots, interaction states, console/network errors, visual scoring, and a maximum of three focused improvement rounds;
- the distinction between lab and field Core Web Vitals.

The missing capability is a project-aware execution contract: adapter selection, repeatable evidence metadata, screenshot baseline governance, flaky-test handling, and consistent status reporting.

### 2.2 Baseline evidence and limits

`BASELINE_VERIFICATION.md` records successful local validation of the SES package, including skill/evaluation/security-report validators, Python compilation, and 118 unit tests. It explicitly records that real browser and device tests were not run. Those package checks do **not** establish that a target web application was visually or functionally tested.

The supplied evaluation fixtures are deliberately small skill-evaluation inputs, not a production application:

| Exact path | What the fixture represents | Correct interpretation |
|---|---|---|
| `SOURCE/evaluations/fixtures/UI-MOBILE-01/index.html` and `style.css` | Fixed-width panel that overflows a narrow browser viewport | Web responsive/overflow regression fixture; not a native-device test |
| `SOURCE/evaluations/fixtures/UI-A11Y-01/index.html` | Non-semantic clickable `div`, unnamed input, and color-only error | Browser accessibility-review fixture |
| `SOURCE/evaluations/fixtures/VISUAL-QA-01/index.html` and `style.css` | Minimal landing page with a fixed-width layout | Visual/responsive review fixture; it is not a complete design benchmark |
| `SOURCE/evaluations/fixtures/GUIDED-TOUR-01/index.html` and `tour.js` | Settings tour targets with an intentionally unfinished tour implementation | Guided-tour interaction and keyboard-accessibility fixture |
| `SOURCE/evaluations/scenarios/scenarios.json` | `UI-MOBILE-01`, `UI-A11Y-01`, `VISUAL-QA-01`, and `GUIDED-TOUR-01` scenarios | SES agent-evaluation scenarios; not proof that a browser run has occurred |

## 3. Exact source paths and ownership boundaries

Use these paths as the source-of-truth inputs when applying this standard:

**Core references**
- `SOURCE/references/frontend-ui-ux-and-mobile-standards.md`
- `SOURCE/references/design-quality-and-visual-qa.md`
- `SOURCE/references/testing-and-verification.md`
- `SOURCE/references/engineering-workflow.md`
- `SOURCE/references/code-quality-and-review.md`
- `SOURCE/references/architecture-and-design.md`

**Stack/profile and templates**
- `SOURCE/profiles/README.md`
- `SOURCE/profiles/stacks/react-typescript.md` when React/TypeScript is confirmed
- `SOURCE/templates/DESIGN.md`
- `SOURCE/templates/ui-qa-checklist.md`
- `SOURCE/templates/engineering-report.md`

**Evaluation inputs**
- `SOURCE/evaluations/scenarios/scenarios.json`
- `SOURCE/evaluations/fixtures/UI-MOBILE-01/**`
- `SOURCE/evaluations/fixtures/UI-A11Y-01/**`
- `SOURCE/evaluations/fixtures/VISUAL-QA-01/**`
- `SOURCE/evaluations/fixtures/GUIDED-TOUR-01/**`

Do not claim that a stack profile has been applied until the corresponding technology has been confirmed in the target repository.

## 4. Target-project discovery and architecture

### 4.1 Discovery record

Before running checks, record:

- repository and application/package root;
- application framework and version, build command, start command, and test command if present;
- routes/pages and critical user journeys in scope;
- supported browsers and operating systems from the product’s support statement;
- authentication/session prerequisites and safe test-account strategy;
- existing browser automation, accessibility, and performance tools and their versions;
- CI capabilities, browser availability, network restrictions, and artifact retention policy;
- locale, timezone, theme, feature-flag, and test-data conditions that affect rendering.

If a value cannot be established, write `unknown` and explain its impact. Do not infer supported browsers from the browser installed on the test runner.

### 4.2 Reference execution flow

```text
Project and scope discovery
        |
        v
Capability manifest / opt-in adapter selection
        |
        v
Build or start target application in an isolated test environment
        |
        v
Route + state + interaction checks
        |
        +--> Browser screenshots and visual comparison
        |
        +--> Automated accessibility scan
        |
        +--> Keyboard / screen-reader / manual review
        |
        +--> Lab performance audit
        |
        v
Evidence collector (metadata, logs, screenshots, diffs, measurements)
        |
        v
Status classifier and human-review gate
        |
        v
QA report + CI summary + retained artifacts
```

The runner should expose narrow adapters rather than hard-code one testing vendor into the SES workflow. A practical adapter contract is:

| Adapter | Inputs | Outputs |
|---|---|---|
| `browser_session` | URL, browser profile, viewport, locale, auth fixture | DOM/session result, console/network events, browser metadata |
| `journey` | route, initial state, actions, expected observable result | assertions, timings, failure context |
| `screenshot` | route, state, viewport, render profile | image plus immutable metadata |
| `visual_diff` | candidate image, approved baseline, comparison policy | diff image, changed-region summary, decision |
| `accessibility_scan` | route/state and selected ruleset | findings with rule, node, impact, tool/version |
| `manual_review` | checklist and evidence references | reviewer, method, result, observations |
| `performance_lab` | scenario, device/network profile, build | lab metrics and environment manifest |

An adapter is eligible only when its prerequisites are discovered and its use is enabled by project configuration or explicit approval. A generated config example must be labeled illustrative until matched to the actual project.

### 4.3 Isolation and determinism

- Use a dedicated test environment and non-production test data.
- Control clocks, random values, feature flags, locale, timezone, and network conditions where they materially affect assertions.
- Prefer role/name/test-id selectors aligned with project conventions. Avoid brittle selectors tied to layout-only CSS.
- Wait for observable readiness conditions; do not replace synchronization with arbitrary sleeps.
- Keep test accounts least-privileged and avoid real customer data.
- Do not perform destructive actions against production accounts or production services.

## 5. Optional tool adapters

No tool in this section is a required SES runtime dependency.

| Capability | Optional examples | Selection rule |
|---|---|---|
| Browser automation | Playwright, WebDriver-compatible tooling, an existing framework-native runner | Use existing project infrastructure first; add only after maintenance, browser support, license, CI, and dependency costs are reviewed |
| Automated accessibility rules | axe-core or an equivalent scanner already supported by the project | Treat results as partial automated findings, not a conformance verdict |
| Lab audits | Lighthouse CI or comparable browser performance tooling | Record exact profile and versions; keep lab results separate from field telemetry |
| Visual comparison | Existing screenshot diff service/library or a small project-owned comparator | Choose a comparison method that tolerates known rendering noise without masking actual defects |
| Artifact storage | Existing CI artifact mechanism or approved internal storage | Apply access, retention, and redaction rules before upload |

A browser binary or cloud device provider may have licensing, privacy, cost, and data-residency implications. Do not silently enable remote execution or upload screenshots to an external service.

## 6. Test matrix

The matrix is selected from the project’s declared support and affected routes. It is not a universal list of mandatory devices.

### 6.1 Route and state coverage

For each critical route or user journey, consider the states that actually exist:

| State/flow | Minimum verification focus |
|---|---|
| Initial and authenticated state | Route loads, primary content/action is present, no uncaught browser error |
| Loading and delayed content | Loading indication is meaningful; layout does not jump unexpectedly; completion is observable |
| Empty and first-use state | Explanation and next action are clear |
| Validation and server error | Errors are associated with fields; user input is preserved after recoverable failure |
| Success and destructive confirmation | Outcome is clear; destructive action has a guarded, keyboard-accessible confirmation where appropriate |
| Dialog, menu, navigation, guided tour | Focus enters and returns correctly; escape/close/skip behavior works; no interaction trap |
| Offline/reconnect or failed request | Failure is visible, retry is safe, and duplicate side effects are prevented |
| Long or localized content | Long labels, translated strings, RTL where supported, large numbers, and missing media do not break layout |

### 6.2 Browser and viewport coverage

Record the exact browser build, OS, viewport in CSS pixels, device scale factor, zoom, locale, and color scheme. Choose supported browsers from the product’s support statement.

Use **representative widths**, not a handful of fixed widths as a claim of complete responsiveness:

1. Check the minimum supported/effective width, including 320 CSS px reflow where that requirement applies.
2. Check one or more common narrow-phone widths and the project’s own content-driven breakpoints.
3. Check relevant intermediate widths such as tablet or compact laptop.
4. Check a desktop width supported by the product.
5. Resize fluidly across the intervals between representative points and at breakpoint boundaries. Look for clipping, overflow, broken wrapping, and unstable transitions.
6. Separately test browser zoom/text scaling and long-content stress.
7. Separately test real browsers on representative physical devices when device behavior matters. Emulated viewport screenshots are not real-device coverage.

A fixed viewport screenshot suite is a sample of layout states, not proof that all widths work.

### 6.3 Accessibility evidence layers

Report these as distinct activities:

1. **Automated scan:** machine-detectable rule findings, with scanner and ruleset versions, route, state, and coverage.
2. **Keyboard review:** complete essential journeys without pointer input; verify logical focus order, visible focus, no keyboard trap, and appropriate focus restoration.
3. **Screen-reader review:** smoke test names, roles, values, reading order, status announcements, and form errors using the assistive technology supported by the project.
4. **Manual review:** examine contrast, semantics, content meaning, target size, zoom/reflow, motion, and task completion.

Automated scan success is not a WCAG conformance decision. Any conformance claim requires a defined scope and suitable human evaluation.

**Web target-size interpretation**
- WCAG 2.2 AA Success Criterion 2.5.8 uses a minimum target of 24 × 24 CSS px or a documented exception, including applicable spacing conditions.
- 44 × 44 CSS px is a useful ergonomic target and relates to the enhanced 2.5.5 AAA criterion; it is **not** the universal WCAG 2.2 AA minimum.
- Record the actual measured target and the applicable exception/rationale rather than converting a design preference into a conformance failure.

Also verify text contrast (normally 4.5:1; large text 3:1 under WCAG AA), applicable non-text contrast (3:1), visible focus, non-color-only status, associated labels/errors, and reduced-motion behavior where applicable.

### 6.4 Screenshot baseline identity and governance

Every baseline and candidate screenshot must carry a machine-readable manifest containing, at minimum:

- `route`
- `state` (including relevant test data/feature-flag identity, without secrets)
- `viewport` (CSS width and height)
- `browser` and browser version
- `font` identity/version and font-loading outcome
- `build_revision` (commit/build identifier)

Also record OS, device scale factor, locale, timezone, color scheme, zoom, capture timestamp, test scenario, and artifact checksum where available.

The baseline key must be constructed from the required dimensions above; do not compare screenshots across different route/state/viewport/browser/font/build identities as though they were equivalent. A build revision is part of the evidence key. Baseline promotion may intentionally point a new approved revision at the current canonical baseline, but the old baseline and its revision must remain traceable.

**Update policy**
- A changed baseline is never auto-approved because a test produced a new screenshot.
- A baseline update requires a pull request/change review, a written reason, candidate and previous images, visual diff, relevant test output, and approval by an authorized reviewer other than the generating job.
- Store masks/ignored regions as versioned, narrowly scoped rules with an owner and reason. Never mask a whole component or broad region merely to make a diff pass.
- Do not normalize screenshots in a way that removes genuine content or layout defects. Handle known dynamic regions explicitly.
- Keep the baseline, metadata, mask policy, and approval history versioned or otherwise auditable.

### 6.5 Flaky-test policy

- Make the test deterministic first: control test data, isolate state, wait on meaningful conditions, and avoid time-based sleeps.
- A retry may collect diagnostic evidence, but the first failure remains visible. A later retry pass must not silently convert the run to `PASS`.
- Classify failures as product defect, test defect, environment/infra failure, or unknown.
- Quarantine only with an issue reference, owner, rationale, expiry/review date, and an explicit statement of which gate is weakened.
- Re-enable or delete quarantined tests through review. Track flake rate separately from product failure rate.
- Never update a visual baseline to “fix” intermittent rendering without establishing the rendering cause.

## 7. Performance measurement

Keep browser lab audits separate from real-user field data.

- **Field Core Web Vitals:** when field data is available, report LCP, INP, and CLS at the 75th percentile, segmented by mobile/desktop where the sample supports it. The cited “good” thresholds are LCP ≤ 2.5 s, INP ≤ 200 ms, and CLS ≤ 0.1.
- **Lab performance:** record tool/version, browser, build revision, machine/device profile, CPU/network throttling, route, test data, and run count.
- A Lighthouse lab run does not directly measure real-user INP. Total Blocking Time (TBT) may be reported as a lab proxy, clearly labeled as such.
- A single screenshot, a single Lighthouse score, or a synthetic run does not establish a field Core Web Vitals pass.
- Set regression thresholds only from repeatable project baselines, observed variance, and product goals with an owner. Do not invent a performance budget.

## 8. Privacy, safety, and artifact handling

- Do not capture real passwords, access tokens, session cookies, payment details, personal messages, or customer records in screenshots, logs, traces, or test fixtures.
- Prefer synthetic data. Redact or mask unavoidable sensitive regions before artifacts leave the restricted test environment.
- Do not put secrets in test names, URLs, screenshot filenames, assertion messages, or CI logs.
- Keep local evidence local unless upload is approved. Apply retention limits and role-based access to stored screenshots and recordings.
- Limit browser permissions and network access. Do not run untrusted web content with privileged credentials.
- Ensure automated retries cannot repeat payment, deletion, email, or other non-idempotent side effects.

## 9. Result semantics: pass, fail, blocked, and not run

Use explicit statuses per check and an overall disposition:

| Status | Meaning | Required report fields |
|---|---|---|
| `PASS` | The specified check ran and its assertions were satisfied | command/method, tool/version, target, environment, evidence |
| `FAIL` | The check ran and found a product or test-policy defect | reproducible observation, severity, evidence, owner/follow-up |
| `BLOCKED` | The check could not run because a required prerequisite was unavailable or approval was missing | blocker, affected scope, attempted method, unblock action |
| `NOT_RUN` | The check was in scope but was not attempted | reason and remaining risk |
| `NOT_APPLICABLE` | The check does not apply to this target or changed surface | explicit rationale tied to the support/scope statement |

Do not count `BLOCKED`, `NOT_RUN`, or `NOT_APPLICABLE` as passing coverage. Show the denominator and coverage by route/state/browser/check type. If any critical check is blocked or not run, the final disposition cannot be `fully_verified`.

## 10. Acceptance criteria

A web UI QA integration is acceptable when:

- [ ] Target application, routes, supported browsers, and project revision are explicitly identified.
- [ ] Tool selection is project-aware and optional; no tool is a mandatory SES runtime dependency.
- [ ] Critical routes and material interaction states have observable assertions.
- [ ] Representative widths, fluid resize/breakpoint boundaries, zoom/text scaling, and real-device coverage are reported separately.
- [ ] Screenshot manifests include route, state, viewport, browser, font, and build revision.
- [ ] Baseline updates require auditable human approval; masks are narrow and versioned.
- [ ] Flaky failures remain visible after retries and quarantines have owners and expiry.
- [ ] Automated accessibility scans are reported separately from keyboard, screen-reader, and manual review.
- [ ] WCAG 2.2 AA 24 × 24 CSS px target size and its exceptions are not confused with the 44 × 44 CSS px enhanced/ergonomic target.
- [ ] Lab measurements are not represented as field Core Web Vitals.
- [ ] Sensitive data is excluded or redacted from evidence.
- [ ] `BLOCKED`, `NOT_RUN`, and `NOT_APPLICABLE` are not silently counted as `PASS`.

## 11. Rollout plan

**Phase 0 — Inventory (no dependency changes):** document target routes, support matrix, existing scripts/tools, auth/test-data needs, and artifact constraints.

**Phase 1 — Minimal opt-in smoke adapter:** integrate the project’s existing browser runner for a small number of critical journeys. Capture browser/build/route/state metadata and console/network failures.

**Phase 2 — Screenshot governance:** add representative viewport capture, stable baseline keys, visual diff artifacts, reviewer approval, and flake classification.

**Phase 3 — Accessibility layers:** add an optional automated scan, then schedule keyboard, screen-reader, and manual review. Do not gate conformance on an automated scan alone.

**Phase 4 — Performance and CI policy:** add repeatable lab audits and, where available, connect field metrics separately. Establish budgets only after baseline measurements and product-owner agreement.

At each phase, keep unsupported checks visible as `BLOCKED`/`NOT_RUN`; do not make CI appear greener by downgrading the scope.
