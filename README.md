# Shepherd Academy Universe

A self-hosted, multi-subject AI tutor. Choose a topic, receive an activity, work
on paper or type a response, and get guidance on your work. Revise, ask questions,
and choose the next activity. Math, writing, reading, history, social studies,
science and custom topics are supported without a required grade level or fixed
activity catalog.

The app shows what it read from a photo before giving feedback. If enough of the
work is readable, feedback follows automatically. Otherwise, the app explains
what needs a clearer photo or clarification. The tutor is instructed to use
assignments as references for different practice and to withhold the original
answers. [Automated checks](docs/ACCEPTANCE.md#functionalsecurity-mapping)
catch some violations, but a model can still reveal an answer.

See the [app flow diagrams](docs/FLOWS.md) for first-time setup, learning,
phone uploads, model selection and recovery.

## Current status

The current application includes the learning workbench, published-text library,
account and model management, and private-host operation. The last recorded
private deployment is [T84](docs/TASKS.md#t84--publish-and-privately-deploy-the-learning-workbench-2026-10-29),
on October 29, 2026. The learner-only practice API and smaller initial download
described here arrived later in [T91](docs/TASKS.md#t91--learner-authorization-and-frontend-performance-2026-12-19).
The October deployment record covers the earlier version.

Live teaching quality, real phones, assistive technology and complete operational
recovery remain separate [acceptance checks](docs/ACCEPTANCE.md). Passing
automated tests or a connection test does not establish teaching quality or
production readiness. See [TASKS](docs/TASKS.md) for current work and dated results,
and [HANDOFF](docs/HANDOFF.md) for the source/deployment distinction and document map.

## Start the app

Use Git, GNU Make, uv **>=0.14.0** and Python **>=3.15.3**. Running
`make bootstrap` lets uv select Python **3.15.3** for the root `.venv`,
including the development and CloudFormation tools. No system Python upgrade
is needed. For JavaScript, use Node **26.15.1** and pnpm **12.30.1** as in CI.
The build accepts Node **>=26.13.0** and pnpm **>=12.16.1**. Prefer the
current security patches. See [DEPENDENCIES](docs/DEPENDENCIES.md) for version
selection, lockfiles and compatibility.

For an existing nvm installation, select the repository's Node version and set
the default for new terminals before installing pnpm:

```bash
nvm install "$(cat .node-version)"
nvm alias default "$(cat .node-version)"
npm install --global npm@12.2.3
npm install --global pnpm@12.30.1 --allow-scripts=pnpm
```

Use `nvm use default` in terminals that were already open.

Python and JavaScript tools are installed separately: `uv sync` does not install
Node or pnpm. The Git commit hook uses the terminal's `PATH`. If it reports that
Node is missing, install the version in `.node-version` or activate your existing
Node installation in that terminal, then run `make toolchain-check` before
retrying the commit.

```bash
make bootstrap
make start
```

`make start` connects to the standard Docker app if it is already running on
port 8000. Otherwise, it creates missing private settings, initializes a fresh
database and starts the UI, API and worker at <http://127.0.0.1:8000> by default.
Existing settings, accounts and data are preserved. Use
[the container runbook](docs/RUNBOOK.md#container-package) for Docker installation.

On first run, open the private, single-use link printed in the terminal within
30 minutes. That browser then has eight hours to create the administrator
account. Keep the setup cookie, app address and `SESSION_SECRET` unchanged to
finish across refreshes or restarts. Unsent passwords clear on reload. If the
link expires before use, restart the native app with `make start` or run
`make start` again for the running Docker app. Setup closes once the
administrator account exists.

Administrator and learner passwords require **3–256 characters** on both HTTP
and HTTPS. Uppercase letters and symbols are optional. Existing passwords work
over HTTPS without a reset; updates preserve stored credentials. Use the
[runbook](docs/RUNBOOK.md) for password recovery. Resetting a password signs out
that account's browsers. Sign-in screens list usernames for this household;
choose your account and enter its password.

Use `make start` after stopping a native app with Ctrl+C. `make dev` restricts the
same workflow to loopback HTTP. For desktop practice with an iPhone camera, follow
[PHONE_SETUP](docs/PHONE_SETUP.md) for private HTTPS and the expiring QR upload link.
Before upgrading a retained database, stop the API and worker, back up the data
and follow the [migration instructions](docs/RUNBOOK.md).
Never share live `.env`, private provider settings or learner data with coding agents.

## Configure AI and learner accounts

Sign in as administrator and open **Settings**:

1. **Models:** save the exact model, endpoint, capabilities and key if needed.
2. **Data & privacy:** choose whether cloud processing is allowed and whether
   children use the app. A local connection never switches to cloud automatically.
3. In **Models**, authorize a test for each role the connection will serve.
   The tutor test checks activity creation and feedback in up to two requests.
   The photo-reader test checks one image-reading response and requires image
   support. Tests for real models expire after seven days and may incur charges.
4. Review the processing location and check the authorization box. Choose
   **Use as tutor** or **Use as photo reader** on the tested connection.
   Check both selections in **Current models**. If someone changed the
   selection for that role, refresh the status before trying again.

**Shared connections need extra care.** If you edit a connection already
selected for both roles and retest both, activating one role can re-enable
the other. Use separate connections when the roles need independent approval.
See [editing a selected connection](docs/PROVIDER_STATUS.md#editing-a-selected-connection).

The default mock supplies labeled sample responses and cannot provide real
teaching or general handwriting recognition. An unavailable model produces a
visible error. See [PROVIDER_STATUS](docs/PROVIDER_STATUS.md) for model limits,
Meta thinking effort, connection requirements, troubleshooting and advanced setup.

Keys entered in Settings are encrypted in the private database and never shown
again in the app.
Normal setup needs no provider YAML. See [provider setup](docs/PROVIDER_STATUS.md)
for advanced file configuration and [backup recovery](docs/RUNBOOK.md) for key
storage and recovery.

Open **Users** to create learner usernames, passwords and age groups. Each
learner opens **Learner sign-in** with their own credentials and sees only their
own work. Choose **Manage account** beside a learner to update their sign-in
details, browsers and saved work. The administrator is also listed here; choose
the administrator account to change its password using the current password
and a confirmed new password. Changing it signs out other administrator browsers
and keeps this browser signed in.
Administrators can correct an existing learner's age group without losing saved
work. A change cancels pending jobs and blocks late results. It cannot recall
work a provider has already received.
Administrators who also study create a separate learner account. Administrator
pages manage accounts, connections, exports, revocation and deletion; learner
pages show **Practice**, **History** and **Help**.
The API requires the learner's sign-in to open or change their practice.
Administrators can review saved work through an export. Saved work identifies
an account and cannot prove who typed an answer or sent a photo.

**Management** and **Learning** are separate views in this app. Management has
**Users**, **Settings** and **Help**, with a **Learner sign-in** link to study.
Learning has **Practice**, **History** and **Help**, with an **Administrator
sign-in** link to manage the app. Each sign-in screen has its own heading,
**Help** and a link to the other sign-in screen. The app opens at **Learner
sign-in** when you are signed out; these addresses support reloads and bookmarks
on the same app host.

Opening the other sign-in keeps your current account and unsent work available.
**Cancel account switch**, or the sign-in link for your current role, returns to
your workspace. Invalid credentials or credentials for the other role preserve
that account and work. Successful sign-in with the requested role switches the
browser's account and clears unsent drafts from the previous account.

## Practice and reading

```mermaid
flowchart LR
    accTitle: Learning at your own pace
    accDescr: Start a session, work on the current activity and return to it after guidance. You can choose another activity or finish whenever ready.
    Start["Choose a goal and topic"] --> Task["Current activity"]
    Task -->|Work or question| Help["Tutor guidance"]
    Help -->|Revise| Task
    Task --> Next["Next activity"]
    Task -->|Finish session| Recap["Recap"]
```

You decide when to move on. See [the practice loop](docs/FLOWS.md#practice-and-history),
[reading choices](docs/FLOWS.md#reading-and-discussion) and
[what happens to a photo](docs/FLOWS.md#photo-processing).

As a learner, choose what you would like help with: understand a topic, practice
a skill, read and discuss a text, work on writing, review for a test, learn from
homework, or describe something else. Enter what you are working on; the same
form shows relevant material choices. Start with the defaults, or open
**Adjust questions and guidance** for reading and **Adjust activities and
guidance** for other goals. For published texts, these optional settings appear
after you select a text and review its preview. Your choices are preserved if
you remove or change the selection. **Question challenge** applies to reading;
**Activity challenge** applies to other goals. Challenge defaults to **Apply
and explain**, with **Start with the basics** and **Stretch my thinking** as
alternatives. Guidance defaults to **Decide together**. **Tutor starting level
(optional)** can target a reading grade band, a math grade or course, or
another course you describe. It guides
explanations, examples and later activities; it is not an assessment of your
ability. It remains unset until you choose it. Change or clear it in Session
settings. Text length, challenge and tutor starting level are separate
preferences. Supplied texts stay unchanged.
**Start learning** saves the session and creates its first activity automatically.
For photo material, the upload and phone controls open inline on the same page.
The active workspace keeps the current activity and its source material beside
your conversation on desktop, and above it on narrow screens. The **Session &
material** toolbar holds material choices and session preferences. Read the task,
type your thinking or a question, then use **Send**. **Attach photo** opens upload
or a phone QR link; **Help** offers a hint, a concept explanation or a different
example. Revise in the same response area and send again. **Clear draft** lets
you discard an unsent response before moving on.

At the bottom of the workspace, **Next activity** continues directly;
**Next activity options** offers an easier or harder activity. **Finish session**
opens a recap of saved work and the latest tutor guidance. Students choose when
to move on or finish without a passing grade.

**History** lists the 100 most recently started sessions
still on file. Choose **Review session** for a finished session. You can open
older retained sessions with their saved links or ask the administrator for
an export. The recap records saved work without assigning a grade or mastery
score.

Activities show their learning goal and what a complete response should include.
Feedback separates what went well, the tutor's guidance and what to try next,
when those parts are present. Replies, revisions and photo readings stay together
in the conversation, including earlier activities.
When suggesting practice, the tutor considers whether the learner worked
independently or received help. These AI observations can be wrong; they are
guidance, not verified grades or mastery scores.

To start with a passage in any subject, select **Read and discuss a text**.
Paste material, photograph a passage, ask the tutor to write one, or select
**Choose a published text**. The published library stores reviewed Project
Gutenberg stories, poems, essays and book
chapters/excerpts on this app's server. Search titles, authors and text, then
filter by category, word count or **Text reading level (estimate)**. This filter
describes text complexity and does not set the tutor's starting level. Select **Use this
text** to open its preview and attribution. Changing a search preserves the
selected preview. Reading bands are automatic text estimates with a stated
basis; unrated texts remain available. They do not establish a learner's grade
or whether a text is suitable for every reader.

Local library searches and selections make no Internet or model request. They
work while the app server is reachable, even without Internet access. Tutoring
still needs the selected AI connection. **Live NASA news** is a separate
Internet source offering up to five recent passages. It sends no learner work
to NASA. The app does not fetch arbitrary learner-supplied URLs or retrieve a
book from its title. Local and NASA previews expire after one hour. If your
preview expires, select the library text again or reload the news feed.

The [packaged manifest](apps/api/src/math_tutor/data/published/manifest.json)
records the collection and its checksums;
[collection provenance](apps/api/src/math_tutor/data/published/README.md) describes
edition, attribution and permission information, with the full
[Gutenberg terms](apps/api/src/math_tutor/data/published/GUTENBERG-LICENSE.txt).
Source permissions are
specific to the included editions and jurisdiction. Learner sessions keep
their own unchanged passage snapshots: importing more public texts does not
rewrite saved work, and deleting a learner does not delete the shared library.

Fresh native initialization loads the packaged collection locally. For an
existing installation, follow the backup and stopped-writer upgrade procedure
in [RUNBOOK](docs/RUNBOOK.md), run **`make migrate`**, then
**`make library-import`**. The import verifies manifest-listed file checksums
and text hashes, is
atomic and safe to repeat, and refuses to overwrite an existing text ID with
changed content or metadata. It downloads nothing. A reviewed custom local
manifest can be imported from the repository root with the reviewed application
settings already exported in a trusted operator terminal. This direct command
does not load the private `.env` file:

```sh
uv run --locked --no-env-file python -m math_tutor.published_library import --manifest /path/to/manifest.json
```

Pasted and imported study texts allow **50,000 characters** (counted as Unicode
code points). Text read from photos, AI-written passages and assignment references
allow **8,000**.
Oversized drafts stay visible with an error. Choose **Read in sections** with
short, standard or long sections, or **Use the whole text**. Section mode keeps
later sections out of the text sent to the tutor; the model may already know the
story and reveal spoilers. Reading pace is independent of activity difficulty.
Previous/next section controls save the position, and History preserves it. Next/Easier/Harder
ask another question about the current section.

Whole-text discussion must fit the model's configured context limit. If generation
fails because the text is too large, open **Reading pace**, choose sections and
select **Apply reading pace**; the saved source remains available. Select up to
1,500 characters in a passage to stage an editable help request. Send or clear
an existing conversation draft first.

Upload or drop one still JPG, PNG, WebP, HEIC or HEIF image up to **8 MiB**
and **25 million pixels**. The server resizes it to fit within 2,048 × 2,048
pixels, removes metadata and converts it to JPEG for preview. The model
receives the image only after submission. If the preview fails, try
a lower camera resolution or crop the original before uploading.
Keep the phone QR link private. For up to two hours, anyone with a valid unused
link can see the current activity text and send one photo without signing in.
Signing out of the browser that created the link ends access. The page explains
where the photo and extracted text will be processed. After upload the phone
shows a receipt. The computer shows the reading followed by feedback on your
work or a new activity based on the reference material. If a photo reading
is rejected, the tutor can still discuss that report, clearly marked as uncertain.
For a reference photo, ask what needs clarification, retake the photo, or edit
the uncertain reading as text and use the corrected material to create practice.
Discussing a rejected report does not automatically accept its reading.

## Recovery, privacy and operation

Switching app tabs preserves drafts in memory. Reloading, closing the browser tab
or switching learners can lose unsent drafts. Use **Check saved request** for an
interrupted text or photo submission, in the current tab or after reload. If it
was not saved, **Resolve interrupted request** safely releases it before you
continue. These actions do not resend work; current-tab resolution preserves
your draft or prepared photo. Closing the tab loses
the request reference; use **History** for already saved work. The phone upload
page has its own recovery flow.

App updates wait while requests are pending and warn about unsent drafts.
The installed app saves a small public shell. Learning and Management load
after sign-in. Formulas and QR codes load their renderers on demand. If a
workspace fails to load, check the connection and reload when it is safe to
discard unsaved forms. Tutoring and saved work require the server.

By default, the worker removes sessions 30 days after their last update.
It deletes photos after successful processing. Failed or unprocessed photos
expire after 24 hours by default, even if file cleanup is delayed. The photo
reading stays in the session history.
Model-call records store status, timing and available token counts without
raw prompts, images, responses or keys. See the [specification](docs/SPECIFICATION.md) for
architecture and data boundaries.

Run one API process and one worker on the same computer, with a database on its
local disk. During practice, the browser checks for updates through the API.

```mermaid
flowchart LR
    accTitle: How a practice request reaches a model
    accDescr: The browser talks to FastAPI. The API and worker share SQLite jobs and results. Only the worker calls models for learner practice.
    Browser["Browser"] <--> API["FastAPI"]
    API <--> DB[("SQLite")]
    DB <--> Worker["Worker"]
    Worker <--> Model["Selected model"]
```

The [system diagram](docs/FLOWS.md#system-architecture) also shows private
photo storage, administrator tests and the optional news feed.
Provider keys and exact-check answer keys stay on the backend. Models have no autonomous
external tools or authority to change permissions, verified verdicts or workflow
state. Jobs survive restarts, and repeated requests produce one visible result.
A crash after a provider response can require another billed call, subject to
the configured request limit. See [RUNBOOK](docs/RUNBOOK.md) for database upgrades,
HTTPS, encrypted backups and restoration.

## Commands and verification

The [Makefile](Makefile) is authoritative.

| Command                                                                  | Purpose                                                                                                                              |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| `make bootstrap`, `make hooks-install`                                   | Locked installation and local commit checks                                                                                          |
| `make check`                                                             | Locks, lint, format, types, unit/component tests, builds, API and documentation checks, secret scan and infrastructure checks        |
| `make docs-check`                                                        | Tracked Markdown links and headings, skill names and descriptions, and Make targets in agent instructions                            |
| `make verify-local`                                                      | All application release checks locally: file hygiene, source gates, integration, desktop/mobile browsers, mock evaluation and audits |
| `make test-integration`                                                  | On-disk migration, ownership, recovery, policy and retention checks                                                                  |
| `make smoke` / `make test-e2e`                                           | Build and run isolated desktop/mobile Chromium workflows                                                                             |
| `make smoke-built`                                                       | Run browser workflows against an already-built app                                                                                   |
| `make eval-mock`                                                         | Synthetic math, photo, reading, teaching and adversarial test cases                                                                  |
| `make audit`, `make hooks-check`                                         | Locked dependency audit and repository checks                                                                                        |
| `make hooks-files-check`                                                 | Repository file checks; pair with `make check` for all project checks                                                                |
| `make contracts` / `make contracts-check`                                | Regenerate API definitions and TypeScript types, or check that they match the source                                                 |
| `make format`, `make lint`, `make typecheck`                             | Focused developer checks                                                                                                             |
| `make start`, `make dev`, `make serve`, `make worker`                    | Start with saved settings, start on this computer only, use a configured HTTPS gateway, or run the worker alone                      |
| `make setup`, `make db`, `make admin`                                    | Create a missing native settings file, check SQLite settings, or create or reset the administrator from a trusted terminal           |
| `make migrate`                                                           | Upgrade an existing database after stopping the API and worker                                                                       |
| `make library-import`                                                    | Verify and import the packaged public-text collection into local SQLite; no network or inference                                     |
| `make down`                                                              | Stop Compose while retaining data; native processes use Ctrl+C                                                                       |
| `make backup OUTPUT=...`, `make restore INPUT=... OUTPUT=... LEDGER=...` | Native encrypted backup/restore with writes stopped                                                                                  |
| `make demo`, `make seed-demo`                                            | Disposable restricted preview, or explicit empty demo database seed                                                                  |

On the `make demo` learner sign-in screen, choose **Orbit** or **Delta**.
For **Administrator sign-in**, choose **demo**. All three use the public
synthetic password `synthetic-demo-password-only`. The demo blocks tutoring
and personal uploads. For most previews, use `make demo` on its own.
`make seed-demo` writes these accounts to an empty, migrated database and
requires an explicitly exported `DATABASE_URL` and `APP_MODE=demo`. It does
not load the private `.env` file.

Install the test browser with `pnpm exec playwright install --with-deps chromium`,
or set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to installed Chrome. Mobile emulation
does not verify Safari or Chrome on a real phone.

Validation is local-first. After `make bootstrap` and installing the test browser,
run `make verify-local` before a release and record its results against the exact
source revision. It runs the existing checks in order, including the complete
desktop/mobile suite with no retries. The gate writes synthetic reports to
`test-results/evals/`. Running `make eval-mock` directly refreshes the tracked
snapshots in `evals/reports/`. Container release checks are separate;
follow the [local image checks](docs/RUNBOOK.md#local-release-validation) before
deploying a candidate. Keep builds sequential with integration/browser runs that
use the generated web assets. For documentation-only changes, use relevant
document/skill validation; existing commit hooks and release gates still apply.

Automatic GitHub push/pull-request checks run file hygiene, `make check`, the
SQLite runtime probe and dependency audits. They do not run integration/browser
suites or container packaging. Those remain available under **Actions → Project
checks → Run workflow** by enabling `full_validation`, an explicit hosted-run opt-in.
The default is off. A successful automatic run covers only its listed checks;
it does not replace the full local release evidence. No self-hosted runner is
required.

Live evaluations are opt-in and may be billed; follow
[TUTOR_EVALUATION](docs/TUTOR_EVALUATION.md) for commands, call limits and human
review. [TASKS](docs/TASKS.md) links recorded outcomes; a configured workflow is
not evidence that a revision passed.

## Contributing and license

Apply [AGENTS](AGENTS.md) and relevant nested instructions, then load the task and
contract sections needed for the change. [HANDOFF](docs/HANDOFF.md) maps the
documents; [SPECIFICATION](docs/SPECIFICATION.md) owns product requirements.
Use original synthetic fixtures and record actual outcomes. [THREAT_MODEL](docs/THREAT_MODEL.md) describes boundaries and
[evals/MANIFEST](evals/MANIFEST.md) records fixture provenance. Review public staged
files individually; never blanket-add local configuration or data.

If Git rejects a push with `fetch first`, fetch and compare both histories
before retrying. For example, on a clean `main` working tree, use
`git fetch origin main` and `git log --oneline --left-right HEAD...origin/main`.
If both sides have commits, merge `origin/main`, reconcile any competing
dependency updates and rerun the affected checks. Push normally after review.
Never force-push shared history to resolve this rejection.

[MIT licensed](LICENSE), as approved by the maintainer. Dependencies, model
weights and third-party runtime artifacts retain their own licenses.
