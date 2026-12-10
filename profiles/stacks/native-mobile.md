# Native and Cross-Platform Mobile Profile

## Platform behavior
- Confirm supported iOS/Android versions, frameworks, architecture, and device classes.
- Follow platform navigation, lifecycle, permission, notification, and background-execution conventions.
- Handle background/foreground transitions, process recreation, orientation/resizing, deep links, and permission revocation.
- Keep sensitive data in platform-appropriate secure storage; define backup, logging, and screenshot/clipboard exposure policies.

## Interface quality
- Test Dynamic Type/font scaling, safe areas/edge-to-edge layouts, keyboard avoidance, touch targets, and screen-reader navigation.
- Provide loading, empty, error, offline, reconnecting, permission-denied, and stale-data states.
- Respect reduced motion and platform accessibility settings.
- Test both platforms for cross-platform apps; shared code does not guarantee identical native behavior.

## Security and resilience
- Review exported components, deep links, WebViews, local IPC, intent handling, and native bridge trust boundaries.
- Do not embed long-lived privileged secrets in the application binary.
- Validate data received from notifications, intents, URLs, local storage, and native modules.
- Define safe offline behavior, conflict resolution, retry policy, and local-data lifecycle.

## Verification
- Use simulators/emulators and real devices where feasible. Record OS version, form factor, and test setup.
- Exercise cold start, resume, process recreation, network loss/recovery, permission changes, and upgrade paths.
- Capture actual device/simulator evidence for layout changes; do not infer native behavior from a web preview.
