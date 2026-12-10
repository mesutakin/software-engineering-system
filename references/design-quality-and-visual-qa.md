# Design Quality and Visual QA

## Purpose

Use this reference for new web experiences, visual redesigns, major frontend changes, and design-quality reviews. It complements implementation standards; it does not replace user research, product requirements, accessibility review, or real device testing.

## 1. Establish an intentional direction

1. Extract the audience, product purpose, content, primary task, brand constraints, and reference material.
2. Write down assumptions where the brief is incomplete. Do not invent product facts or customer proof.
3. Explore meaningfully different visual directions before committing. Directions should differ in concept, hierarchy, composition, or interaction—not only in accent color.
4. Record the selected direction in a concise `DESIGN.md` or the project's existing design documentation: visual idea, type roles, color roles, grid, spacing rhythm, component behavior, and motion principles.
5. Define design tokens or equivalent shared variables before duplicating visual values.

Avoid defaulting to the same generic hero, gradient, oversized heading, floating cards, and stock dashboard composition when they do not fit the product. Avoid novelty for its own sake. A distinctive design must still be readable, accessible, responsive, and consistent with the product.

## 2. Visual review dimensions

Review the actual rendered interface, not only source code or design intent:
- Information hierarchy and clarity of the primary action.
- Typography, line length, wrapping, and language coverage.
- Alignment, spacing rhythm, grid behavior, and density.
- Color roles, contrast, focus, and state differentiation.
- Component consistency and interaction feedback.
- Content credibility and fit to the product's audience.
- Responsive behavior and absence of clipping/overflow.
- Motion quality, interruption, and reduced-motion behavior.
- Perceived performance, image/font loading, and layout stability.
- Overall coherence and distinctiveness without sacrificing usability.

## 3. Browser-based visual verification

For web projects, use the project's existing browser automation setup when available. Playwright or an equivalent browser driver may be used if already installed or explicitly approved for the task. Do not silently add browser binaries, dependencies, telemetry-enabled tooling, or global packages.

Capture and inspect, at minimum where supported:
- Desktop and narrow mobile viewport screenshots.
- Relevant intermediate/tablet widths for responsive layouts.
- Important interaction states, including menus, dialogs, forms, validation, and navigation.
- Reduced-motion mode when motion is present.
- A screenshot after transitions settle and, when transition defects are suspected, during the transition.

Also consider:
- A crawl or route inventory to detect broken routes and missing metadata.
- Automated accessibility checks (for example, axe-compatible tooling) followed by manual keyboard and screen-reader review.
- Performance measurements such as LCP and CLS under a documented test profile; record throttling/device assumptions.
- Console errors, failed requests, overflow, missing fonts/media, and layout shifts.

Screenshots must come from an actual browser session. Do not describe a mockup, source preview, or generated image as a browser-tested result. Keep evidence local unless the user approves sharing it.

For native mobile apps, use platform simulators/emulators or real devices and the platform's screenshot/accessibility tooling. A browser screenshot is not evidence of native app quality.

## 4. Bounded quality scoring

Score each relevant dimension from 0 to 10 and attach observable evidence. Suggested dimensions are hierarchy, typography, layout, color/contrast, interaction states, responsive behavior, accessibility, motion, performance, and product-specific coherence.

Interpretation:
- 0–3: broken, confusing, or materially inaccessible.
- 4–5: major quality gaps remain.
- 6–7: usable but visibly inconsistent or incomplete.
- 8: strong, coherent, and ready for a human review.
- 9: highly polished with few minor issues.
- 10: exceptional against the stated requirements; use sparingly and justify with evidence.

A suggested internal acceptance target is an average of at least 8/10, with no critical dimension below 7/10 and no unresolved blocker involving task completion, accessibility, security, or responsive usability. Adapt dimensions that do not apply and explain exclusions. This score is an internal heuristic, not an official award, conformance certificate, or substitute for user research.

Use a reviewer that did not author the design when an independent reviewer is available. If the same agent both builds and scores, label the score as self-review rather than independent validation.

## 5. Bounded fix-and-review loop

1. Capture a baseline and record the rubric scores and concrete defects.
2. Fix the highest-impact issues first; preserve successful parts of the design.
3. Re-run only the relevant build, routes, interactions, screenshots, and audits.
4. Re-score with evidence and compare against the baseline.
5. Stop when the acceptance target is reached, after at most three focused improvement rounds, or when the time/token/tool budget is exhausted.

Never loop indefinitely to force a numeric score. If the threshold is not reached, report the remaining defects, missing tools, test limitations, and the best achievable result. Do not manipulate screenshots, suppress errors, or inflate a score to claim completion.

## 6. Reporting

A visual QA report should include the app/build revision, routes tested, browser/device/viewport, test state, screenshots/evidence paths, audit commands and outcomes, scores by dimension, defects found, fixes made, and untested areas. Distinguish automated findings from human/agent judgment.

## 7. Measurement and evidence discipline

- Treat the design token sheet in [`../templates/DESIGN.md`](../templates/DESIGN.md) as a project-owned starting point, not a prescribed visual theme.
- Record color-contrast ratios and the exact foreground/background pairs. For web WCAG AA, normal text is generally 4.5:1, large text 3:1, and applicable non-text controls/graphics 3:1. Include hover, focus, selected, disabled and error states.
- Distinguish WCAG 2.2 AA target size 24 × 24 CSS px (with defined exceptions) from the often preferable 44 × 44 CSS px usability target.
- Record LCP, INP and CLS with the measurement context. The “good” field thresholds are LCP ≤2.5s, INP ≤200ms and CLS ≤0.1 at p75. A lab-only Lighthouse run does not produce real-user INP; report TBT as a proxy only when applicable.
- Never derive a Core Web Vitals pass from one synthetic screenshot or one Lighthouse score. Field and lab data answer different questions.
- A screenshot is evidence of rendering at one route/state/viewport; it does not prove accessibility, complete responsive behavior or performance.

**Verify:** attach the exact route, app revision, browser/device, viewport, state, contrast measurements, automated tool/version and test limitations to the report.


## Optional open-source browser QA integrations

For web projects, Playwright can provide repeatable viewport flows and screenshot artifacts; axe-core can detect a subset of machine-testable accessibility issues; Lighthouse CI can monitor lab performance and audits. Treat outputs as evidence inputs, not automatic proof of usability or WCAG conformance. Verify current project maintenance, license, supported browsers and dependency impact before adoption.

- Playwright: https://github.com/microsoft/playwright
- axe-core: https://github.com/dequelabs/axe-core
- Lighthouse CI: https://github.com/GoogleChrome/lighthouse-ci
