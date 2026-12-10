# Example: UI Review Record

> Illustrative record structure only. The values below are deliberately marked as unverified; this example is not evidence that a real browser, device, or accessibility test was run.

## Scope

- Project/revision: `sample-store@abc1234`
- Routes: `/`, `/products`, `/checkout`
- Platform: responsive web application
- Browser/device: not run
- Target widths: 375 px, 768 px, 1440 px (planned)
- Exclusions: native mobile behavior

## Findings to investigate

| ID | Observation | Priority | Required evidence |
|---|---|---|---|
| UI-001 | Product cards may overflow at narrow widths | medium | Actual 375 px browser capture |
| UI-002 | Checkout error state may discard entered values | high | Reproduce invalid submission and network failure |
| UI-003 | Focus visibility for the mobile navigation is unknown | medium | Keyboard walkthrough and focus screenshots |

## Review status

- Browser/device checks: `not_run`
- Automated accessibility checks: `not_run`
- Performance measurements: `not_run`
- Visual score: not assigned
- Independent review: not available
- Disposition: `not_tested`

## Next verification steps

1. Open the exact revision in the project's existing browser environment.
2. Capture the planned widths and the relevant interaction/error states.
3. Run keyboard and accessibility checks; record tool versions and limitations.
4. Reproduce each candidate issue before marking it verified.
5. Apply focused corrections and repeat only affected checks.

This example shows how to avoid turning a suspicion or planned test into a completed finding.
