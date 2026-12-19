# Shepherd Academy Universe

This is a multi-subject AI tutor. Exact checking is optional domain evidence.
Keep React/TypeScript/Vite, a FastAPI modular monolith and local SQLite with one
API process and one worker on one host (D004/D009). Document the need and an
architecture decision before introducing a framework, service or database engine.
The app has no autonomous external tools.

## Find the relevant context

Apply the [API](apps/api/AGENTS.md) or [web](apps/web/AGENTS.md) instructions
when working in those trees, including from the repository root.

- [README](README.md) and [Makefile](Makefile) describe supported commands.
  [DEPENDENCIES](docs/DEPENDENCIES.md) covers toolchains and compatibility.
- [SPECIFICATION](docs/SPECIFICATION.md) owns product contracts and release
  criteria. [DECISIONS](docs/DECISIONS.md) records architecture and exceptions.
  Report material conflicts with current requirements or code.
- Use [implement-task](.agents/skills/implement-task/SKILL.md) to deliver or
  resume tracked work in [TASKS](docs/TASKS.md). Read the relevant entry and
  contract sections. Historical evidence can be stale.
- Use [ui-ux-review](.agents/skills/ui-ux-review/SKILL.md) for requested
  interface audits or design critiques. Routine frontend edits follow web guidance.
- For operations use [RUNBOOK](docs/RUNBOOK.md). [ACCEPTANCE](docs/ACCEPTANCE.md)
  tracks remaining real-world verification.

## Protect private work

Never open live `.env` files, private provider settings, credentials, uploads,
learner records or private logs. Use examples and synthetic fixtures. Keep those
private files and employer material out of Git. Do not send private or local
work to cloud providers without explicit permission.

Local edits and checks with disposable synthetic fixtures may proceed. Exclude
inherited operator and provider settings from test processes. Paid inference,
model downloads, provisioning, public deployment, destructive migration and Git
push require maintainer authorization. Honor authorization already given for
the task. A push does not authorize deployment.

## Product and review rules

- Enforce capability, audience, ownership and retention in the backend. Keep
  provider keys, hidden answers and administrator data out of learner responses
  and bundles. Generate API clients from their schemas.
- Treat learner and model text as untrusted data. Never execute it or use unsafe
  evaluators. Model output cannot change permissions or workflow state. Verified
  verdicts and keys remain authoritative. Distinguish AI feedback from grades.
- Show photo interpretation before feedback. Clear task-relevant readings
  continue automatically in the worker. Ask for specific clarification only if
  uncertainty blocks useful feedback. Preserve rejected reports as explicitly
  uncertain conversational context.
- Use assignments to guide concepts and distinct analogous practice. Explain
  without answering the active assignment. No fixed catalogs or authored-hint
  fallbacks.
- Prefer one current implementation (D005). Omit legacy shims and development
  schema bridges unless requested. Keep real migrations, integrity and rollback
  checks. Only disposable development databases may be recreated.

## Delivery

Inspect Git status and preserve unrelated work. Identify affected contracts
and useful checks before editing. Give concurrent work distinct files and
coordinate shared locks, generated output and publication. Serialize web builds
with integration and browser runs that use `apps/web/dist`.

Use implemented Make targets and [section 16](docs/SPECIFICATION.md#16-development-and-release-commands).
Only add modules or targets with real behavior. Keep assertions and requirements
intact. For documentation or skills, run `make docs-check` and verify changed claims.
Live evaluation is opt-in. For tracked work, record changed files, actual
results, failures and omissions in TASKS. Keep source inspection, observed behavior, screenshots and
model judgments distinct. For guidance changes, recheck primary sources and date
the research there. Keep transient model advice out of persistent instructions.
