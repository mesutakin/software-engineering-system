# Project Design System (DESIGN.md)

> Starter template. Replace tokens with values observed in the existing product or agreed by the product owner. Do not apply this palette or scale blindly.

## Product and experience

- Product / audience:
- Primary user task:
- Target platforms: Web / iOS / Android / Desktop / Cross-platform
- Brand tone and visual references:
- Existing design system or source of truth:
- Locales, RTL and content-length considerations:

## Design principles

1. Make the primary task visually and behaviorally clear.
2. Preserve consistency across routes and states.
3. Prefer accessible semantic components over custom interaction primitives.
4. Prioritize content hierarchy, readability and responsive behavior over decoration.
5. Respect user preferences such as reduced motion, increased contrast and system theme.

## Tokens

Define semantic roles rather than naming colors only by hue. Record the source and contrast verification for each foreground/background pair.

```css
:root {
  /* Surface and text roles */
  --color-canvas: #ffffff;
  --color-surface: #f7f8fa;
  --color-surface-raised: #ffffff;
  --color-text-primary: #17191d;
  --color-text-secondary: #4b5563;
  --color-border: #d1d5db;
  --color-action: #1d4ed8;
  --color-on-action: #ffffff;
  --color-danger: #b42318;
  --color-success: #067647;
  --color-focus: #2563eb;

  /* Typography */
  --font-body: system-ui, sans-serif;
  --font-heading: system-ui, sans-serif;
  --font-size-body: 1rem;
  --line-height-body: 1.5;

  /* Spacing and shape */
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --radius-control: 0.5rem;
  --radius-card: 0.75rem;

  /* Motion */
  --motion-fast: 120ms;
  --motion-standard: 200ms;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
```

These are illustrative defaults only. Measure contrast and verify the final tokens before adoption.

## Components and states

| Component | Default | Hover / pressed | Focus | Disabled | Loading / error |
|---|---|---|---|---|---|
| Button | | | | | |
| Text field | | | | | |
| Select / combobox | | | | | |
| Dialog / sheet | | | | | |
| Navigation | | | | | |
| Card / list row | | | | | |

## Responsive behavior

Record content-driven breakpoints and layout rules. Test minimum supported width, common phone, tablet, desktop, zoom/reflow and landscape.

| Layout region | Narrow | Medium | Wide | Overflow strategy |
|---|---|---|---|---|
| Main navigation | | | | |
| Content grid | | | | |
| Side panel | | | | |
| Data table | | | | |

## Accessibility and verification

- Text contrast measurements (foreground/background, ratio, WCAG target):
- Non-text contrast measurements:
- Target-size / spacing verification:
- Keyboard and focus verification:
- Screen-reader / accessible-name verification:
- Reduced-motion verification:
- Zoom/reflow and localization verification:
- Browser/device/viewport matrix:
- Automated checks and versions:
- Known exceptions and rationale:

## Ownership and evolution

- Design system owner:
- Source files / tokens / Figma library:
- Last verified date:
- Change history / ADR links:
