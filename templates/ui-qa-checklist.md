# UI and Visual QA Checklist

Use this checklist for material interface changes. Tailor it to the target platform and mark every item `verified`, `failed`, `not_applicable`, or `not_run`. Do not infer a pass from source inspection alone.

## Scope

- Project/revision:
- Routes, screens, or components:
- Platform/framework:
- Browser/device/OS and version:
- Viewports, orientation, and scale:
- Required states and user journeys:
- Known exclusions and constraints:

## Design and interaction

- [ ] Primary task and action are clear.
- [ ] Visual hierarchy, typography, spacing, and alignment are coherent.
- [ ] Colors and component states have sufficient contrast and clear meaning.
- [ ] Loading, empty, success, error, disabled, and offline states are covered where relevant.
- [ ] Forms preserve user input after recoverable errors.
- [ ] Destructive or consequential actions are clear and appropriately guarded.

## Responsive and accessibility checks

- [ ] Narrow mobile, common mobile, intermediate/tablet, and desktop layouts reviewed where applicable.
- [ ] No unintended horizontal overflow, clipping, or unstable layout shift.
- [ ] Touch targets and spacing are practical for the target device.
- [ ] Keyboard navigation and visible focus work.
- [ ] Programmatic names, reading order, and dynamic announcements are reviewed.
- [ ] Contrast, zoom/text scaling, and reduced motion are reviewed.
- [ ] Native safe areas, lifecycle, back/navigation, and permission states are covered where applicable.

## Evidence and results

| Check | Status | Evidence path / observation | Follow-up |
|---|---|---|---|
| Desktop viewport | not_run | | |
| Mobile viewport | not_run | | |
| Intermediate viewport | not_run | | |
| Keyboard and focus | not_run | | |
| Accessibility | not_run | | |
| Console/network | not_run | | |
| Performance/layout stability | not_run | | |
| Native device/simulator (if applicable) | not_run | | |

## Quality score

Score only dimensions that were actually reviewed. Use `references/design-quality-and-visual-qa.md` and attach evidence to each score.

| Dimension | Score (0–10) | Evidence / rationale |
|---|---:|---|
| Hierarchy and clarity | | |
| Typography | | |
| Layout and spacing | | |
| Color and contrast | | |
| Interaction states | | |
| Responsive behavior | | |
| Accessibility | | |
| Motion | | |
| Performance | | |
| Product fit and coherence | | |

- Average of applicable dimensions:
- Critical blockers remaining:
- Improvement rounds used (maximum three):
- Independent reviewer or self-review:
- Unverified areas and limitations:
- Final disposition: `ready_for_human_review` / `needs_work` / `not_tested`
