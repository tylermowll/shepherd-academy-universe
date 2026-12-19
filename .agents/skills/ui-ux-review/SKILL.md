---
name: ui-ux-review
description: Audit Shepherd Academy user journeys, accessibility or interface copy when a review or design critique is requested.
---

# Review the requested experience

Can the intended person complete the task and recover from interruption? Check
the relevant contract and current interface. Report findings for a review.
Implement requested fixes and verify the affected transitions when fixes are in scope.

## Select evidence

For focused work, follow the relevant role, state and transitions. Choose only
the needed references for [design](references/design-critique.md),
[accessibility](references/accessibility.md) or [wording](references/ux-writing.md).
A copy review can be source-only.

For whole-app reviews, check the [workflow inventory](references/workflows.md)
against current source, including administrator and learner journeys separately.
Use all three lenses for a full UI/UX review. Record role, goal, route or state,
evidence method and status for each journey. Use **exercised**, **source-only**,
**not reviewed**, **blocked** or **outside scope**. Explain gaps and distinguish
[prior acceptance issues](../../../docs/ACCEPTANCE.md) from fresh observations.

## Exercise interactions safely

Use the [Playwright harness](../../../playwright.config.ts) and relevant
`tests/smoke` cases. `make smoke` builds first. `make smoke-built` and focused
Playwright runs need a matching build. Run one suite at a time with no concurrent
builds. They share ports and generated assets.

The harness runs `serve-demo.py --mode private` with mock inference and temporary
SQLite. Public `make demo` blocks tutoring and uploads. Use disposable accounts
for changes, export, revocation and deletion. For ad hoc launches, disable env
files and exclude operator and provider settings, including `SHEPHERD_OWNER_SOCKET`
and `SHEPARD_SETUP_TOKEN`. A temporary database alone cannot isolate setup authority.

## Report consequences

Prioritize by user impact. Give the role and state, reproduction or source
location, expected and observed behavior, evidence and a concrete correction.
Cite the relevant contract or criterion. Separate demonstrated defects, source
concerns and design suggestions.

Include checked scope, actual commands and limitations. For whole-app work
include the coverage matrix and identify unexercised journeys. Screenshots and
automation cannot establish WCAG conformance. Chromium emulation leaves physical
phones, Safari, cameras and assistive technology unverified. Mock feedback leaves
teaching quality unverified.

[Review sources](references/sources.md) document the checklist's provenance.
