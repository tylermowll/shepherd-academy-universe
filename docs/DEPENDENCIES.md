# Dependency policy and baseline

Use `>=` for supported Python, Node, pnpm and uv versions and direct application
and development dependencies. Accept newer stable releases when the combined
project passes its checks. Install from reviewed locks. Tool selectors, CI action
commits, image digests and research artifact hashes identify specific inputs.
The pre-1.0 Python build backend has a narrow compatibility exception documented
in [D001](DECISIONS.md#d001-build-backend-compatibility-2026-12-19).

## Version ownership

| Scope                               | Requirements                                                    | Resolutions                         |
| ----------------------------------- | --------------------------------------------------------------- | ----------------------------------- |
| API, development and CloudFormation | [pyproject.toml](../pyproject.toml)                             | [uv.lock](../uv.lock)               |
| Workspace and browser tests         | [package.json](../package.json)                                 | [pnpm-lock.yaml](../pnpm-lock.yaml) |
| Web app                             | [apps/web/package.json](../apps/web/package.json)               | [pnpm-lock.yaml](../pnpm-lock.yaml) |
| Generated API client                | [tools/contracts/package.json](../tools/contracts/package.json) | [pnpm-lock.yaml](../pnpm-lock.yaml) |

[The December 19 review](TASKS.md#t90--reconcile-main-refresh-toolchains-and-update-agent-workflows-2026-12-19)
includes the [December 5 fixes](TASKS.md#t89--refresh-python-dependencies-and-patch-javascript-lint-tools-2026-12-05)
and the maintainer's subsequent Python lock refresh. [TASKS](TASKS.md) owns
dated checks and earlier baselines. The last recorded private deployment remains
[T84](TASKS.md#t84--publish-and-privately-deploy-the-learning-workbench-2026-10-29).
Publishing a lock does not install it on the private host.

## Runtime and installer pins

| Tool    | Supported minimum | Tested selection | Where to update                                                        |
| ------- | ----------------- | ---------------- | ---------------------------------------------------------------------- |
| CPython | `>=3.15.3`        | 3.15.3           | [Python selector](../.python-version), Python manifest, lock and image |
| uv      | `>=0.14.0`        | 0.14.0           | Python manifest, CI version and archive checksum, image                |
| Node.js | `>=26.13.0`       | 26.15.1          | [Node selector](../.node-version), root engines and image              |
| pnpm    | `>=12.16.1`       | 12.30.1          | Root engines, `packageManager`, installer lock and image               |

Prefer the tested Node patch, which includes the
[December security updates](https://nodejs.org/en/blog/release/v26.15.0).
The older engine floors describe build compatibility. The
[toolchain checker](../scripts/check-toolchain.mjs) accepts newer stable versions.
The [workspace policy](../pnpm-workspace.yaml) lets a compatible local pnpm run
without silently replacing it. The [README](../README.md#start-the-app) and
[Dockerfile](../infra/docker/Dockerfile) use npm 12.2.3 to install pnpm.

Use the root `.venv` for the API, worker and development tools
([D016](DECISIONS.md#d016--one-python-project-and-runtime-2026-10-17)).
`requires-python` states the minimum. The exact selector makes local bootstrap,
[CI](../.github/workflows/ci.yml) and container installation agree on a tested
interpreter. The final non-root Distroless image receives the managed interpreter
and application environment without the installers.

## Compatibility constraints

- **SQLite** must meet the floor in [settings](../apps/api/src/math_tutor/settings.py).
  Check Python's `sqlite3.sqlite_version` on every runtime update. Managed
  CPython 3.15.3 on Linux x86-64 and the packaged application both reported
  SQLite 3.55.0, above the 3.53.1 minimum. The standalone CLI can differ.
- **Python packaging** uses [Astral's build-backend guidance](https://docs.astral.sh/uv/concepts/build-backend/).
  `uv_build>=0.14.0,<0.15` applies to isolated package builds. Review the next
  minor release when updating uv. The current cfn-lint 1.64.0 declares
  `>=3.11,<3.16`. Recheck its metadata and valid/invalid templates on upgrade.
  Verify HEIF conversion and cryptography in the actual runtime image.
- **TypeScript** resolves to 6.0.3 for the application because typescript-eslint
  8.76.0 requires `>=4.8.4 <6.1.0`. The isolated generator uses 5.9.3 because
  openapi-typescript 7.13.0 requires `^5.x`. Recheck both peers before advancing.
  Vitest 5.1.2 and jest-dom 8.0.0 now pass strict type checking together.
- **Optional browser research** keeps WebLLM 0.2.86 alongside the existing
  [artifact manifest](../apps/web/src/research-manifest.json). Reassess library
  and compiled model compatibility together. Weights stay outside the bundle.
  Downloads require permission and [device acceptance](ACCEPTANCE.md#optional-research-and-hosting)
  remains separate.

## Verification and supply chain

For a refresh, compare the proposed lock with the previous one, including
transitive removals, sources, integrity records and the pnpm installer document.
Keep strict peer checks, release-age policy and the install-script allowlist.
Review compatibility failures before changing a requirement.

- `make bootstrap` installs with `uv sync --locked` and `pnpm install --frozen-lockfile`.
  `make lock-check` catches manifest drift. `make check` covers the source gates.
  `make audit` checks both dependency trees against current advisory data.
- [Project checks](../.github/workflows/ci.yml) uses full commit SHAs for
  actions. Verify upstream tags, action inputs and runtime support before changing
  them. Keep the uv checksum specific to the runner architecture.
- Automatic pushes and pull requests run file checks, source gates, a temporary
  SQLite probe and audits. Manual full validation also runs integration, browsers,
  mock evaluations and packaging. The image job scans HIGH and CRITICAL findings
  including unfixed ones and keeps the CycloneDX SBOM for 14 days.
- For a release, run `make verify-local` and follow the
  [exact-image procedure](RUNBOOK.md#local-release-validation). Record the tested
  revision and image identity separately from any subsequent deployment.
