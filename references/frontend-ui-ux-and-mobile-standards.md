# Frontend, UI/UX, and Mobile Engineering Standards

## How to use this reference

Load this document for interface design, frontend implementation, responsive fixes, accessibility work, or mobile application changes. First identify whether the target is a web application, native mobile application, desktop application, or a cross-platform application. Do not apply web-specific techniques to native UI by default.

## 1. Product and interaction foundations

- Identify the primary user, task, environment, device constraints, and success state before choosing a visual direction.
- Preserve the product's established design system unless the request includes a redesign.
- Design complete states: initial, loading, empty, success, validation error, network error, disabled, offline, and permission-denied where relevant.
- Make the primary action clear. Keep destructive actions distinct and confirm consequential actions.
- Prefer progressive disclosure over showing every option at once. Do not hide essential information behind decorative motion or unexplained icons.
- Use semantic controls and meaningful labels. Do not use clickable generic containers when a native button, link, input, or platform control is available.

## 2. Responsive web interfaces

- Start with narrow layouts and expand based on content needs. Breakpoints are project decisions, not universal device categories.
- Avoid fixed widths that cause horizontal scrolling. Prefer fluid constraints, responsive grids, flexible media, and content-aware wrapping.
- Check at minimum one narrow phone width, one common phone width, one tablet/compact laptop width, and one desktop width. Add widths that reflect the target audience and supported browsers.
- Check long labels, translated strings, zoomed text, large user content, and empty/error states; do not test only ideal sample data.
- Respect device safe areas where edge-to-edge layouts are used. On the web, account for browser chrome and dynamic viewport behavior; use modern viewport units only with a compatible fallback strategy where required.
- Avoid layout shifts caused by late-loading fonts, images, embeds, or asynchronous content. Reserve media dimensions and stabilize important layout regions.

## 3. Touch, forms, and input

- Make primary touch controls comfortably operable. A practical design target is approximately 44 by 44 CSS pixels for common interactive targets where layout permits; this is a design baseline, not a claim that every smaller target automatically violates a conformance standard.
- Keep adequate spacing between adjacent controls, especially destructive or frequently tapped actions.
- Choose input types, autocomplete tokens, input modes, and validation timing that fit the data being collected.
- Keep labels visible. Do not rely on placeholders as the only label.
- Ensure the focused field remains visible when the on-screen keyboard opens. Test submit/next behavior, autofill, validation, and keyboard dismissal on target devices.
- Preserve user-entered values after recoverable validation or network errors.

## 4. Accessibility

- Use semantic structure, programmatic names, visible focus, logical focus order, and keyboard-operable interactions.
- Maintain sufficient text and non-text contrast, including hover, focus, disabled, selected, and error states.
- Do not encode status or meaning with color alone. Pair color with text, icons, patterns, or other cues.
- Provide text alternatives for informative images; mark purely decorative imagery appropriately.
- Announce meaningful asynchronous status changes without moving focus unnecessarily.
- Support zoom/reflow and dynamic text without clipping or loss of functionality.
- Respect reduced-motion preferences. Avoid flashing, forced motion, and animations that block essential tasks.
- Use WCAG 2.2 AA as a target when web accessibility conformance is in scope. State the exact scope and tools used; an automated scan alone cannot establish conformance.

## 5. Visual system and content

- Define roles for color, type, spacing, borders, elevation, and motion before repeating values across components.
- Use a coherent type scale and intentional hierarchy. Select fonts based on product identity, language coverage, readability, licensing, and loading performance—not novelty alone.
- Keep spacing and alignment consistent. Avoid arbitrary one-off radii, shadows, gradients, and accent colors.
- Use real product language and representative content. Mark invented content, metrics, testimonials, awards, or customer claims as placeholders; never present fabricated claims as facts.
- Make icons understandable and consistent. Use text labels when meaning is ambiguous.

## 6. Guided onboarding and product tours

Use guided tours only when they help users complete a real task or discover a non-obvious workflow. They are optional product features, not a default requirement for every interface.

- Prefer contextual hints and progressive disclosure before a long blocking tour.
- Let users skip, close, pause, restart, and revisit guidance. Persist completion only with an appropriate, transparent product-state policy.
- Keep steps short and tied to visible interface elements. Re-check that targets exist after navigation, responsive layout changes, or asynchronous loading.
- Do not advance users through consequential actions automatically. For action-driven steps, wait for the user's real action and explain how to recover from a wrong action.
- Keep focus management, keyboard navigation, screen-reader announcements, contrast, and reduced-motion behavior accessible.
- Never trap the user, obscure critical controls, or prevent normal app use when the tour is dismissed.
- For web apps, use a framework-compatible guided-tour approach only when its maintenance, accessibility, and bundle cost are justified. For native iOS/Android and desktop apps, use platform-appropriate onboarding patterns or APIs; a web-only JavaScript library is not a native mobile solution. A WebView can host web guidance, but must account for native navigation, focus, and accessibility boundaries.

## 7. Native and cross-platform mobile

### iOS
- Follow the app's existing navigation, typography, control, safe-area, and accessibility conventions.
- Test Dynamic Type, VoiceOver, orientation changes, permission flows, background/foreground transitions, and relevant multitasking states.

### Android
- Follow the app's established Material/platform conventions and navigation model.
- Test font scaling, TalkBack, back navigation, edge-to-edge/safe areas, runtime permissions, process recreation, and activity lifecycle behavior.

### Flutter and React Native
- Respect the framework's rendering, navigation, state, accessibility, and platform-integration conventions.
- Test on both iOS and Android when both are supported; one emulator or simulator does not prove parity.
- Validate keyboard avoidance, native module boundaries, deep links, app lifecycle, offline/reconnect behavior, and platform-specific visual differences.

### Desktop applications
- Check window resizing, keyboard-first navigation, native menu/shortcut conventions, high-DPI scaling, focus restoration, and multi-window behavior where applicable.

## 8. Verification checklist

Before completing UI work, choose checks appropriate to the changed surface:
- [ ] Target viewport/device sizes and orientation.
- [ ] Keyboard-only and visible focus behavior.
- [ ] Screen-reader labels and dynamic announcements where relevant.
- [ ] Contrast and non-color-only status cues.
- [ ] Forms with invalid, long, empty, and network-failure inputs.
- [ ] Loading, empty, success, error, disabled, and offline states.
- [ ] Reduced-motion and text scaling/zoom.
- [ ] Layout overflow, clipping, and cumulative layout shifts.
- [ ] Touch/gesture behavior and safe areas on real or representative devices.
- [ ] Evidence captured for any claimed visual or accessibility verification.

A checklist item that was not tested must be reported as unverified, not passed. Use `templates/ui-qa-checklist.md` for a structured review record and `examples/ui-review-sample.md` as an explicitly unverified example.

## 7. Measurable accessibility and responsive checks

Use the following as evidence-oriented checks when the product and platform make them applicable. A numeric check does not replace manual evaluation with keyboard, assistive technology, representative content, and real devices.

### 7.1 Web accessibility measurements

- **[C] Text contrast:** normal text must reach at least 4.5:1; large text may use 3:1 under WCAG AA. Verify all meaningful text states, not only the default state.
- **[C] Non-text contrast:** meaningful control boundaries, icons, and visual state indicators need at least 3:1 against adjacent colors where WCAG 1.4.11 applies. Do not count decorative graphics.
- **[C] Target size:** WCAG 2.2 AA criterion 2.5.8 uses a 24 by 24 CSS pixel target or one of its documented exceptions (including sufficient spacing). A 44 by 44 CSS pixel target remains a useful ergonomic design target, not the minimum AA requirement.
- **[C] Reflow:** test at an effective width of 320 CSS pixels for ordinary vertical content; verify no two-dimensional scrolling except for content that inherently requires it. Test text zoom/reflow and long localized strings.
- **[C] Keyboard:** complete all essential flows without pointer input; verify visible focus, logical order, no keyboard trap, and that dialogs/menus return focus appropriately.
- **[C] Names and errors:** controls have programmatic names; instructions and validation errors are associated with fields; errors are not conveyed by color alone; asynchronous announcements are not excessively verbose.
- **[M] Motion:** verify reduced-motion behavior and that non-essential animation does not obstruct input, focus, or reading.

### 7.2 Responsive and device checks

- **[C] Layout:** check narrow mobile (including 320 CSS px where supported), common mobile, tablet/compact laptop, and desktop. Record exact viewport sizes, browser, OS, and device scale factor.
- **[C] Interaction:** test touch, keyboard, pointer, on-screen keyboard, orientation change, safe areas, scroll containers, sticky elements, dialogs, and browser zoom where relevant.
- **[C] Content stress:** test long names, translated labels, large numbers, missing images, empty states, server errors, loading and offline conditions.
- **[M] Performance:** for web pages, use Core Web Vitals as field-quality signals at the 75th percentile, segmented by mobile/desktop where data permits: LCP <= 2.5 s, INP <= 200 ms, CLS <= 0.1 are the current “good” thresholds. In lab runs, report the tool and profile; Lighthouse cannot directly measure real-user INP, so use TBT only as a lab proxy.

### 7.3 Evidence requirement

For each critical check, record one of: `PASS`, `FAIL`, `NOT_APPLICABLE` with rationale, or `NOT_TESTED` with the missing tool/device. Do not convert `NOT_TESTED` into a pass.

**Verify:** include viewport/browser or device, assistive technology/keyboard method where tested, measured contrast/target dimensions when relevant, screenshot or recording path, and exact automated tool output. An automated scan alone does not establish WCAG conformance.

## 8. Source standards

- [WCAG 2.2 Understanding SC 2.5.8 — Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum)
- [WCAG 2.2 Recommendation](https://www.w3.org/TR/WCAG22/)
- [Core Web Vitals thresholds and field measurement](https://web.dev/articles/defining-core-web-vitals-thresholds)
- [Web Vitals field and lab measurement](https://web.dev/articles/vitals)


## Optional external verification tools (not runtime dependencies)

Select tools based on the target stack and CI budget; do not install every tool by default. Examples include Playwright for deterministic browser journeys and screenshot artifacts, axe-core for automated accessibility rule checks, and Lighthouse CI for repeatable performance/accessibility audits. These tools complement—but do not replace—manual keyboard, screen-reader, real-device and human visual review.

- Playwright: https://github.com/microsoft/playwright
- axe-core: https://github.com/dequelabs/axe-core
- Lighthouse CI: https://github.com/GoogleChrome/lighthouse-ci
