# 10 — Native Mobile UI and Device Verification Standard

**Status:** Proposed implementation standard  
**Target SES release:** 0.7.0  
**Applies to:** Native iOS/Android applications and cross-platform apps that render or invoke native platform behavior  
**Does not replace:** Browser-based web UI QA, product-specific security review, store review, or field crash/performance monitoring

## 1. Purpose and platform boundary

This standard defines how to verify mobile application behavior on supported operating systems, frameworks, simulators/emulators, and physical devices.

Native verification is intentionally separate from browser visual QA:

- A browser viewport, responsive web page, or WebView screenshot does not prove that native navigation, controls, lifecycle, permissions, notifications, app signing, or platform accessibility work.
- A simulator/emulator run is useful evidence for its stated configuration, but does not automatically prove behavior on physical devices or every supported OS version.
- Cross-platform shared code does not prove iOS/Android parity. Report each supported platform independently.
- Use this standard only for platforms and frameworks the target project declares as supported.

Test scope is derived from the product's support statement, architecture, release targets, and risk. Do not invent a universal device list or silently broaden the support promise.

## 2. Existing state and verified baseline

### 2.1 What already exists in SES 0.5.1

The mobile reference and profile already call for:

- supported OS/framework/device discovery;
- iOS Dynamic Type and VoiceOver; Android font scaling and TalkBack;
- safe areas/edge-to-edge layouts, keyboard avoidance, touch targets, and orientation;
- cold/warm start, background/foreground, process recreation, and state restoration;
- offline/reconnect, permission grant/denial/revocation, deep links, notification input, and upgrade paths;
- secure local storage, exported components, WebView/native bridges, and release configuration review;
- simulator/emulator and physical-device evidence, with explicit disclosure when a real device is unavailable.

The missing capability is an operational matrix that maps the declared support contract to concrete runs, platform-specific adapters, release-signing evidence, and consistent result semantics.

### 2.2 Baseline and fixture limitations

`BASELINE_VERIFICATION.md` says actual GUI/browser/device testing was not run in the baseline review. The successful package validators and unit tests do not establish native-device behavior.

The exact fixture `SOURCE/evaluations/fixtures/UI-MOBILE-01/index.html` with `style.css` is a **web HTML/CSS overflow fixture** containing a fixed-width panel. It can support a browser responsive-layout evaluation, but it is not a native iOS or Android test fixture and must not be reported as one.

The relevant SES evaluation scenario is `UI-MOBILE-01` in `SOURCE/evaluations/scenarios/scenarios.json`; its category is `frontend_mobile` and its title concerns repairing horizontal overflow. That scenario is not evidence of an iOS/Android device run.

## 3. Exact source paths

**Core references**
- `SOURCE/references/frontend-ui-ux-and-mobile-standards.md`
- `SOURCE/references/testing-and-verification.md`
- `SOURCE/references/architecture-and-design.md`
- `SOURCE/references/engineering-workflow.md`
- `SOURCE/references/code-quality-and-review.md`
- `SOURCE/references/design-quality-and-visual-qa.md`

**Profiles and templates**
- `SOURCE/profiles/README.md`
- `SOURCE/profiles/stacks/native-mobile.md`
- `SOURCE/templates/ui-qa-checklist.md`
- `SOURCE/templates/DESIGN.md`
- `SOURCE/templates/engineering-report.md`

**Evaluation inputs**
- `SOURCE/evaluations/scenarios/scenarios.json`
- `SOURCE/evaluations/fixtures/UI-MOBILE-01/index.html`
- `SOURCE/evaluations/fixtures/UI-MOBILE-01/style.css`

Load a framework-specific profile only after confirming that framework in the actual project. The existing `native-mobile.md` profile is a shared starting point, not proof that all listed mobile frameworks are supported.

## 4. Supported-platform declaration and matrix generation

### 4.1 Required project declaration

Before designing the matrix, capture:

| Dimension | Required declaration |
|---|---|
| Platforms | iOS, Android, or both; explicitly state unsupported platforms |
| OS support | Minimum supported and currently targeted OS versions; release-supported version range |
| Framework | SwiftUI/UIKit, Jetpack Compose/Views, Flutter, React Native, or another verified stack and its pinned version |
| Device classes | Supported phone/tablet/foldable or other form factors; relevant screen sizes, density, and hardware constraints |
| Architecture | Native modules, plugins, WebViews, notification/deep-link handlers, background services, and important SDKs |
| Release variants | Debug, internal/test, staging, and production/release build identities |
| App state/data | Login state, persisted state versions, migration source versions, offline cache/queue behavior |
| Accessibility/locales | Supported languages, RTL, font scaling, screen readers, switch/keyboard access, and reduced-motion policy |

Do not derive minimum OS support from the simulator images installed on a CI runner. Use the application’s documented deployment target and release configuration.

### 4.2 Matrix selection policy

Choose a risk-based subset from the declared support range:

- minimum supported OS version on at least one representative device class;
- current target OS version;
- additional OS versions where platform changes, SDK compatibility, or user population justify coverage;
- small and large supported screens; tablet/foldable only if supported;
- representative low-resource and mainstream devices where memory, startup, camera, media, or background work is material;
- physical device runs for behaviors that simulators cannot faithfully represent;
- manufacturer-specific Android variants only where the product support or telemetry shows that they matter.

A cross-platform product that supports both iOS and Android must have independent evidence rows for both. A simulator-only result must be labeled simulator-only.

### 4.3 Example matrix template

Populate the placeholders from the project declaration; these are dimensions, not prescriptive device models.

| Platform | OS level | Framework/build | Device class | Execution target | Coverage |
|---|---|---|---|---|---|
| iOS | minimum supported | pinned native/cross-platform version | supported small phone | simulator or physical device | install, critical journey, lifecycle |
| iOS | current target | same release candidate | mainstream phone/tablet as supported | physical device where practical | accessibility, permissions, upgrade |
| Android | minimum supported | pinned native/cross-platform version | supported mainstream phone | emulator or physical device | install, critical journey, lifecycle |
| Android | current target | same release candidate | relevant form factor/OEM | physical device where practical | accessibility, intents, release smoke |

For every row, record exact device model, OS build/API level, framework version, app build/revision, orientation, display density, font scale, locale, and whether execution was on a simulator/emulator or physical device.

## 5. Architecture and execution flow

```text
Read product support statement and release configuration
        |
        v
Confirm platforms, OS range, framework and device classes
        |
        v
Select project-native / framework adapter (opt-in)
        |
        v
Build signed or test-signed application variant
        |
        v
Install, seed approved test state, and run native journeys
        |
        +--> Native UI assertions and screenshots
        |
        +--> Accessibility and input checks
        |
        +--> Lifecycle, network, permissions, and deep-link tests
        |
        +--> Upgrade/migration and release configuration checks
        |
        v
Collect device/build metadata, logs, recordings and test outputs
        |
        v
Classify PASS / FAIL / BLOCKED / NOT_RUN / NOT_APPLICABLE
        |
        v
Platform-specific report and release review
```

Keep platform-specific logic behind adapters with explicit prerequisites. A native test adapter should expose at least: target platform, OS/device identity, build variant/revision, install/launch method, test suite, screenshot/recording support, log capture, and teardown/reset behavior.

## 6. Optional native test tooling

No framework or test tool below is a mandatory SES dependency. Prefer the project's existing tooling and pinned versions.

| Target stack | Optional project-native tools | Selection guidance |
|---|---|---|
| iOS native | XCTest / XCUITest, simulator tooling, Xcode build/test commands | Use when the project already targets Apple's native toolchain; include a physical-device check where hardware behavior matters |
| Android native | Android instrumented tests, Espresso, UI Automator, Compose UI testing, Gradle tasks | Select according to Views/Compose and existing project setup; validate exported component and intent behavior with platform tooling |
| Flutter | `flutter test`, `integration_test`, Flutter driver/device tooling already used by the project | Separate widget-level checks from real platform integration and device behavior |
| React Native | Existing Jest/component tests plus a maintained native E2E adapter such as Detox or Maestro where justified | JS/component tests alone do not verify native navigation, permissions, lifecycle, or platform bridges |
| Device matrix execution | Existing CI device farm or approved internal hardware lab | Review data residency, access, cost, device availability, and artifact retention before enabling remote devices |

Do not add an additional test framework simply because it appears in this table. Evaluate maintenance, compatibility with pinned SDKs, licensing, CI cost, secrets, and physical-device availability.

## 7. Native verification matrix

### 7.1 UI, layout, and interaction

For each relevant screen and supported form factor, verify:

- safe-area/edge-to-edge insets, cutouts, system bars, and keyboard avoidance;
- portrait/landscape and supported resizing or multitasking behavior;
- content wrapping, truncation, scrolling, dialogs/sheets, navigation/back behavior, and focus;
- platform-appropriate touch targets and gesture conflicts;
- Dynamic Type on iOS and Android font scaling, including long localized strings and RTL where supported;
- loading, empty, error, success, offline, reconnecting, stale-data, and permission-denied states;
- reduced-motion and platform accessibility preferences.

Do not apply CSS-pixel rules to native controls. Native point/dp and platform guidance should be evaluated in the context of the platform and the app’s supported accessibility settings.

### 7.2 Accessibility and input

Report separate evidence for each applicable method:

1. **Automated/native accessibility inspection:** accessibility labels, traits/roles, hierarchy, focusability, and platform scanner output.
2. **Screen reader:** VoiceOver on supported iOS configurations and TalkBack on supported Android configurations.
3. **Keyboard/switch access:** hardware keyboard, focus traversal, switch access, and external input if the product supports them.
4. **Manual task review:** reading order, announcements, focus restoration, error comprehension, target operability, and scaled text.

A platform scanner or automated test does not independently establish WCAG conformance. Do not claim conformance from a browser axe scan or from a simulator-only screenshot.

### 7.3 Lifecycle and resilience

Exercise the following when relevant to the application’s architecture:

| Scenario | Assertions and evidence |
|---|---|
| Cold install / first launch | Installation succeeds, first-run state is correct, no stale state leaks across users |
| Warm start / resume | User returns to a coherent screen; pending work and navigation state are correct |
| Background → foreground | Timers, media, uploads, location, and background tasks follow documented behavior |
| Process death / recreation | Persisted state is restored safely; transient state is intentionally recreated or discarded |
| Memory pressure / low storage | App handles resource pressure without corrupting user data or becoming unrecoverable |
| Orientation / resize | Layout and state remain valid across supported geometry changes |
| Offline / reconnect | Cached state is clear, mutations are queued or rejected by policy, retry is bounded and safe |
| Slow/intermittent network | Loading and cancellation behavior is clear; duplicate side effects are prevented |
| Permission grant / denial / revocation | App handles one-time, denied, restricted, and later-revoked permissions without crashing or bypassing the user choice |
| Notification tap | Payload is validated, expired or malformed payload is handled, and navigation is safe |
| Deep/universal/app link | Scheme/host/path and parameters are validated; unauthorized routes/data are not exposed |
| Upgrade / migration | Previous supported app/data version upgrades without data loss or unsafe partial migration |

### 7.4 Security and release readiness

Select platform-specific controls from the actual app configuration:

**iOS examples**
- URL schemes, universal links/associated domains, entitlements, keychain access groups, privacy usage descriptions, signing identity, and provisioning profile.
- Confirm release builds do not include development endpoints, debug menus, verbose logs, or test credentials.

**Android examples**
- Manifest exported components, intent filters, runtime permissions, backup/data-extraction policy, network security configuration, signing certificate/keystore, and target SDK configuration.
- Confirm release builds do not expose unintended debug activities, test endpoints, debuggable flags, or embedded credentials.

**Cross-platform/native bridge**
- Validate WebView navigation allowlists, JavaScript bridge origin and message schemas, plugin/native-module permissions, IPC boundaries, deep-link inputs, and notification payloads.
- Do not embed long-lived privileged secrets in the application binary.
- Review local storage encryption, backups, clipboard exposure, screenshot exposure, and sensitive data retention according to the threat model.

Record checks that do not apply as `NOT_APPLICABLE` with a rationale tied to the actual platform/configuration. Do not mark an entire platform secure because a build signed successfully.

### 7.5 App upgrade and release signing

For each release candidate:

- build the intended release variant and record artifact checksum, version/build number, signing identity reference, and build revision;
- verify signing configuration without exposing private keys, keystores, provisioning material, or passwords;
- verify debug-only flags and test endpoints are absent from the release artifact;
- install over the previous supported release/data fixture and test schema/state migration;
- test rollback or recovery behavior where the app/data contract supports it;
- validate app links, notification registrations, secure-storage access, and persisted state after upgrade;
- retain signing evidence as metadata and verification result only, not as a copy of signing secrets.

## 8. Native screenshot and evidence identity

Native screenshot baselines must not be mixed with browser screenshot baselines. Record, at minimum:

- screen/route and state;
- app build revision/version/build variant;
- OS version/build;
- exact device model and form factor;
- resolution/density and orientation;
- font scale/Dynamic Type setting;
- locale, theme, and relevant accessibility settings;
- capture method and simulator/emulator versus physical-device designation.

Capture screenshots or recordings from the actual simulator/emulator or physical device. A rendered web mockup is not acceptable native evidence. Mask account identifiers, notifications, personal messages, and other sensitive content before artifacts are shared.

## 9. Privacy, safety, and operational controls

- Use dedicated test accounts and synthetic data. Do not use customer production records as fixture data.
- Redact tokens, passwords, personal identifiers, payment information, notification contents, and secure-storage values from device logs and recordings.
- Restrict USB debugging, developer settings, test certificates, and device-farm access to authorized environments.
- Do not disable platform security controls simply to make a test pass. Any temporary test-only configuration must be isolated and excluded from production release.
- Do not commit signing secrets, keystores, provisioning files, API keys, or exported device data.
- Review remote device-farm terms, region, retention, and access before uploading builds or user-like data.

## 10. Result semantics

Use per-check statuses and platform-specific coverage:

| Status | Meaning | Required report fields |
|---|---|---|
| `PASS` | The check ran on the declared configuration and assertions passed | platform, OS/device, build, tool/version, method, evidence |
| `FAIL` | The check ran and reproduced a defect or policy violation | steps, impact, exact configuration, evidence, severity |
| `BLOCKED` | A required device, SDK, signing prerequisite, account, permission, or approval was unavailable | blocker, attempted scope, unblock action |
| `NOT_RUN` | The check was in scope but was not attempted | reason and remaining risk |
| `NOT_APPLICABLE` | The feature/platform is outside the declared product scope | support statement and rationale |

Never interpret a WebView screenshot as a native pass for the host app. Never turn emulator evidence into a physical-device pass. If the product supports iOS and Android, a pass on one does not transfer to the other.

Show coverage by platform, OS version, device class, and test layer. `BLOCKED`, `NOT_RUN`, and `NOT_APPLICABLE` are excluded from passed coverage. A critical path without the required platform evidence prevents a `fully_verified` release disposition.

## 11. Acceptance criteria

- [ ] The supported OS/framework/device matrix is derived from the product support declaration.
- [ ] Each supported platform has separately reported evidence; cross-platform parity is not inferred.
- [ ] Simulator/emulator and physical-device coverage are clearly labeled.
- [ ] Cold/warm start, foreground/background, process recreation, network recovery, and relevant permission changes are covered.
- [ ] Deep links, notification payloads, exported components, and native/WebView bridge boundaries are tested where present.
- [ ] Dynamic Type/font scaling, VoiceOver, TalkBack, and relevant alternate input modes are reviewed.
- [ ] Upgrade/migration is tested from a realistic supported predecessor where applicable.
- [ ] Release signing and debug/test configuration are reviewed without exposing secrets.
- [ ] Native evidence comes from the actual target device/simulator and contains configuration metadata.
- [ ] Missing devices, credentials, SDKs, or physical hardware are `BLOCKED`/`NOT_RUN`, not `PASS`.

## 12. Rollout plan

**Phase 0 — Support inventory:** document supported platforms, OS range, framework versions, devices, release variants, and sensitive-data constraints. No new test dependencies.

**Phase 1 — One critical journey per supported platform:** reuse current framework-native test facilities. Add build/device metadata and real native screenshots.

**Phase 2 — Lifecycle and permission coverage:** add process restoration, offline/reconnect, permission changes, deep links, and notification paths selected from the product architecture.

**Phase 3 — Accessibility and upgrade gates:** add platform screen-reader reviews, text scaling, realistic upgrade fixtures, and release configuration/signing checks.

**Phase 4 — Risk-based device expansion:** add physical devices, additional OS/OEM/form-factor coverage, and CI device execution only where support, incidents, or user distribution justify the cost.

Keep unsupported or unavailable checks visible. Do not claim a universal “mobile tested” result from one simulator.
