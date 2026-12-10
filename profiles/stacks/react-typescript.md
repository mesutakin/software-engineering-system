# React and TypeScript Profile

## Components and state
- Keep components focused on rendering and interaction; move domain rules into testable functions or hooks when that improves reuse and clarity.
- Define explicit prop and API response types. Validate untrusted network/storage data at runtime.
- Avoid unnecessary effects, derived state duplication, unstable keys, and stale closures.
- Keep server/client boundaries explicit for frameworks that distinguish them.
- Use semantic HTML controls before custom interactive elements.

## Security and data
- Treat all rendered external data as untrusted. Avoid unsafe HTML injection and validate URLs before navigation or embedding.
- Keep secrets and privileged credentials on trusted server-side components; never expose them in public bundles or source maps.
- Review authentication, authorization, CSRF, CORS, redirects, and cache behavior at API boundaries.
- Do not store session credentials in browser storage without a documented threat assessment.

## Performance and UX
- Measure before optimizing. Check hydration, bundle size, route-level code splitting, image/font loading, caching, and layout shift.
- Preserve loading/error/empty states and user input across recoverable failures.
- Check keyboard navigation, focus restoration, responsive layouts, reduced motion, and screen-reader labels.

## Verification
- Run type-check, lint, unit/integration tests, and production build when available.
- Test important routes and interactions at desktop and mobile viewports with a real browser where available.
- Check console/network errors and capture screenshots for material visual changes.
