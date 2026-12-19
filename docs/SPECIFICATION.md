# Shepherd Academy Universe specification

This document defines the current product, architecture and safety requirements.
The [README](../README.md) covers setup; [TASKS.md](TASKS.md) tracks current
work; [implementation history](history/TASKS.md) records completed work and
evidence. [ACCEPTANCE.md](ACCEPTANCE.md) separates automated checks from
remaining model, device and private-host checks. These requirements do not
establish teaching quality or production readiness.

Historical task contracts and superseded decisions remain in the implementation
history and [DECISIONS.md](DECISIONS.md). External references retain their dated verification
record; recheck versions, capabilities and terms when changing an integration.

## Contents

- [1. Product and scope](#1-product-and-scope)
- [2. Deployment and device strategy](#2-deployment-and-device-strategy)
- [3. Learner experience and customization](#3-learner-experience-and-customization)
- [4. Teaching and correctness contract](#4-teaching-and-correctness-contract)
- [5. Application architecture](#5-application-architecture)
- [6. Technology stack and dependency policy](#6-technology-stack-and-dependency-policy)
- [7. Model backends and routing](#7-model-backends-and-routing)
- [8. Configuration contract](#8-configuration-contract)
- [9. Data model and invariants](#9-data-model-and-invariants)
- [10. API and job lifecycle](#10-api-and-job-lifecycle)
- [11. Images, mathematical input, and output safety](#11-images-mathematical-input-and-output-safety)
- [12. Security, privacy, and minors](#12-security-privacy-and-minors)
- [13. Testing and model evaluation](#13-testing-and-model-evaluation)
- [14. Repository and agent instructions](#14-repository-and-agent-instructions)
- [15. Implementation roadmap](#15-implementation-roadmap)
- [16. Development and release commands](#16-development-and-release-commands)
- [17. Hosting runbooks](#17-hosting-runbooks)
- [18. Definition of done and public presentation](#18-definition-of-done-and-public-presentation)
- [19. Maintainer decisions and non-goals](#19-maintainer-decisions-and-non-goals)
- [20. Research references](#20-research-references)

## 1. Product and scope

### The project in one workflow

Choose a goal and topic, add any source material and start learning.
The learner can type work, ask a question or send a photo. The conversation
shows a photo's reading before feedback. The learner can revise, discuss,
choose another activity or finish. See the [practice and History diagram](FLOWS.md#practice-and-history)
and [reading choices](FLOWS.md#reading-and-discussion).

The product is a flexible AI tutor across math, writing, reading, history,
social studies, science, and other subjects. It interprets the student's
reasoning and responds to the conversation, rather than restricting teaching to
a fixed catalog or restricted answer syntax. No school level is required.
Reliable retries, data boundaries, replaceable providers and measured
evaluations support this learning experience.

[D009](DECISIONS.md#d009--ai-tutoring-is-the-primary-product-2026-09-07) records the
current product decision. The teaching and material requirements below govern
the tutor.

There are **no fixed-template problems and no photo approval gate** in the tutor.

Activity difficulty is a learning preference: `introductory` (Start with the
basics), `standard` (Apply and explain), or `challenge` (Stretch my thinking),
defaulting to Apply and explain. Persist it with the
session and apply it to activity and feedback instructions. Easier/Harder
next-activity requests update difficulty and queue the activity in one
transaction; retrying the same request must not create another activity. This is
separate from provider reasoning effort. Meta connections may explicitly select
minimal/low/medium/high/xhigh; default omits the parameter. Other adapters
reject non-default effort until their request formats support it. Persist
selected effort in model-call and probe diagnostics, not reasoning text.
Keep the current activity and source alongside the chronological conversation
on desktop and above it on narrow screens. Use one Send action for work and
questions. Keep session controls above the workspace and progression after
message entry, as detailed in [section 3](#3-learner-experience-and-customization).
Do not render internal successful activity-generation operations as learner chat.

### First usable release

Deliver a complete, modest application with:

1. An adult administrator, administrator-managed learner accounts, and revocable
   browser access.
2. Free-text topics, adjustable tutor initiative, AI-generated activities, and
   persistent practice sessions.
3. Typed work, discussion, and single-photo submissions with automatic reading
   and a decision to continue or request clarification based on readability.
4. Specific conceptual guidance, different relevant examples, revisions, and
   context-aware follow-up activities.
5. A deterministic mock backend, Meta Spark adapter, local Ollama and vLLM
   adapters, and Amazon Bedrock adapter.
6. Responsive web and installable Progressive Web App (PWA) presentation,
   containerized self-hosting, tests, and synthetic evaluation fixtures.

Mock workflows establish software contracts, not real teaching quality.

### Deliberate exclusions from version 1

No subscription billing, public registration, school information-system integration, classroom roster import, social features, voice, fine-tuning, retrieval database, arbitrary textbook ingestion, general mathematical theorem proving, or unrestricted agent tools. No native mobile application or promise that a large model runs on an ordinary phone. No “mastery” or learning-outcome claims without evidence.

Pasted or photographed homework is supported as **reference material**, never as
a task to complete for the learner. Generate distinct practice covering the same
concepts. A book passage can ground new comprehension questions; a title alone
does not establish access to the text. Reference material is submitted
separately from the student's attempted response to an app-generated activity.

## 2. Deployment and device strategy

**Choose a web-first PWA. Keep the location of the application separate from the location of model inference.** Installing the web application on a phone does not install its Python server, database, or language model.

| Mode                    | Application and storage                                                  | Model inference                                                   | Phone experience                                 | Release target             |
| ----------------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------- | ------------------------------------------------ | -------------------------- |
| Mock development/demo   | Native local processes or optional containers; synthetic SQLite database | Deterministic fixture responses                                   | Responsive browser UI                            | Supported synthetic mode   |
| Fully local server      | Desktop, laptop, or home server                                          | Ollama or vLLM on that machine or an explicitly approved LAN host | Browser/PWA connects to the server               | Version 1                  |
| Local app, hosted model | Local server and database                                                | Meta API, Bedrock, or another approved endpoint                   | Same browser/PWA                                 | Version 1                  |
| Hosted web app          | Private server or AWS deployment                                         | Approved cloud or private model endpoint                          | HTTPS browser/PWA                                | After deployment hardening |
| Offline shell           | Previously installed PWA; cached public application assets               | None                                                              | Server tutoring, history and uploads unavailable | Limited offline behavior   |
| Entirely on-device AI   | Browser storage and a Web Worker                                         | Small, compatible browser model                                   | Experimental; device-dependent                   | Research phase only        |

A local-server deployment can keep learner content off the public Internet when all selected providers are local and external services are disabled. Initial dependency/model downloads still require connectivity unless separately provisioned. “Local” is not a synonym for “no data leaves the device”: analytics, error reporting, remote images, and accidental provider fallback must also be excluded.

### Phone support requirements

Use a single responsive React interface. Support touch, portrait layout, file
selection, camera capture where available, image preview, rotation/cropping and
resubmission.
Always offer typed input and file upload if camera access is denied. Do not
require installing an app from a store.

Camera APIs and service workers have secure-context requirements. `localhost` on a development computer is different from opening that computer's plain-HTTP LAN address on a phone. The phone runbook must provide trusted HTTPS rather than instruct users to disable browser security. [^S10][^S11]

Offline mode must not silently create cloud jobs on reconnection. Any future
client-side exercise results must remain unverified if synchronized; they cannot
become trusted server evidence.

The PWA service worker must cache **only versioned public application assets**. Never cache authenticated API responses, photos, conversations, or provider credentials. Installation is not a claim of offline tutoring. When disconnected, show the actual capabilities available; never simulate an AI answer or silently lose a submission.

Budget the installed public shell at 320,000 uncompressed bytes including the
hashed HTML copy, entry JavaScript, static imports and their styles (D019).
Load Management and Learning separately after authentication. Fetch the local
QR renderer when showing a code and KaTeX, its styles and needed fonts when
rendering math. These resources stay out of the install list. Only hashed
public files under `/assets/` may use immutable HTTP caching. Revalidate the
entry document and service worker and keep all API responses `no-store`.

On a missing module keep navigation, sign-out and unaffected controls usable.
Show an actionable workspace error, the original escaped formula or the photo
link with cancellation as appropriate. Never reload automatically. Preserve
setup, pending-request and draft guards, including while a learner workspace
with an interrupted request loads.

### On-device research boundary

WebLLM provides browser inference using WebGPU; Transformers.js provides browser model execution with supported converted models. Neither establishes that an arbitrary Qwen checkpoint, its vision component, and the required context will run acceptably on a particular phone. [^S12][^S13]

The browser-model prototype is separate from learner navigation. Before
promoting it to a supported mode, select one exact runtime/model/device
combination, begin with text-only support, and measure download size, memory,
latency, battery/thermal behavior, browser storage eviction, and task accuracy.
Use a Web Worker, explicit download consent, recorded model sources and
checksums, cancellation, and an unload control. Browser inference runs through a
**separate frontend integration**; it must not send an API key from the browser
to a cloud service. Do not port FastAPI or the server database to the phone.
Sharing a native shell through Capacitor can be reconsidered later; it does not
itself solve on-device inference.

## 3. Learner experience and customization

### Primary screens

| Screen                    | Required behavior                                                                                                                                                 |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Adult setup               | Bootstrap administrator, select audience/privacy mode, configure allowed providers, create learner accounts, set/reset passwords, manage signed-in browsers       |
| Tutor                     | Choose a topic/reference, receive an AI-generated activity, submit work/photo, see reading and guidance, revise/discuss, request a next activity, retry or finish |
| Session review            | Show submitted work, readings, guidance, assistance and unresolved points with source/version metadata                                                            |
| Administration/evaluation | Revoke devices, delete/export learner data, view provider health and redacted usage, run synthetic evaluations                                                    |

The administration screen currently offers connection tests and their
diagnostics. Redacted usage totals are available through the administrator
API (`GET /api/v1/admin/usage`). The broader synthetic suites run through
the [evaluation commands](TUTOR_EVALUATION.md).

Keep learner navigation separate from administrator controls. The learner cannot edit endpoints, credentials, retention, age eligibility, or system safety rules.

**Management** shows administrators **Users**, **Settings** and **Help**;
**Learning** shows learners **Practice**, **History** and **Help**. Practice
requires a learner sign-in. Management links to **Learner sign-in**; Learning
links to **Administrator sign-in**. Users includes the administrator and learner
accounts, with clearly labelled Administrator and Learners role groups. Learner
list actions say **Manage account** and select a record for administration while
retaining the administrator account. **Add learner account** creates that role;
the generic page name does not imply permission to create other administrators.

The default anonymous opening is **Learner sign-in**. Each role has a standalone
sign-in screen with its own heading, **Help** and a link to the other sign-in
screen; prior-account navigation, identity and learner lists are absent. Links
retain the current app host and path, and support reloads and bookmarks.
Help topics retain the selected sign-in context. Links labeled Practice or
History request learner access; Users or Settings request administrator
access. If already signed in for that destination, open the named page.
Opening another role's sign-in preserves the current session and unsent work.
Canceling or following the current role's sign-in link returns to the prior
workspace and its drafts. Failed authentication, including valid credentials for
the other role, preserves that session and work. Successful authentication for
the requested role switches accounts, revokes the preceding session, clears
prior-account content and session selection, and opens that role's area.
Learners need administrator credentials to enter Management; an administrator
uses a separate learner account to study.
Keep provider controls and browser experiments out of Practice. Use clear labels
and contextual help for topics, reference material, tutor style, photos,
sign-in, age categories and data processing. Help distinguishes photo QR uploads
from account sign-in, explains private HTTPS, and gives a path out of demo or
unconfigured states. Page changes preserve drafts and pending request IDs in
memory; account changes must not restore another learner's content.

Use compact desktop controls and comfortable touch targets. Primary actions have
clear visual priority; secondary actions keep natural widths rather than expanding
indiscriminately on phones. Bound the desktop sign-in form to a readable width
and keep the shared header compact. Message entry groups Attach photo, Help and
Send. The active workspace separates readable activity instructions and source
material from the chronological work/guidance conversation. Do not clip activity
goals or response criteria inside a small scroll area. On narrow screens, stack
the task/source before the conversation and provide keyboard-accessible controls
to move between the activity and response without changing the saved-session URL.
Show strengths, guidance and a suggested next step as distinct parts of feedback
when present, with a visible AI uncertainty disclosure. Keep message entry stable
as the conversation grows; a latest-message action reveals the beginning of the
latest exchange so a long reading or reply is not skipped. Automatic following
reveals new guidance for typed work and the interpretation first for a photo.
Reading earlier messages must not be interrupted; unseen exchanges remain reachable
through the latest-message action. A fresh activity with earlier dialogue shows
an explicit response cue so previous guidance is not mistaken for guidance on
the new task; earlier work remains available.
Next activity, challenge options and Finish session form a separate continuation
row after the composer, outside the message form. Clear draft explicitly clears
only the unsent response and returns focus to message entry. Session/material
controls remain available above the workspace and completed material forms close
after saving. Preserve keyboard dismissal, visible focus and all unsent-draft
and pending-work guards when actions move.

History distinguishes loading and retrieval failure from a successfully empty
list, and offers a read-only reload. Confirmed administrator changes retain their
success receipt if the subsequent list refresh fails; stale mutation controls
remain blocked until a read-only refresh succeeds. Reading-section actions keep
useful keyboard focus when the activity changes.

Start learning with visible native radio choices for understanding a topic,
practicing a skill, reading/discussion, writing, test review, homework concepts
or another learner-described goal. These are generative teaching intentions,
not a finite subject or exercise catalog. Follow with a free-text topic and
reveal relevant material inputs in the same form. Labels wrap at narrow widths;
keyboard focus and native radio behavior remain usable. Preserve typed drafts
when goals/material choices change. Keep Apply and explain challenge and balanced
guidance as defaults in an optional disclosure, with one short explanation for
the chosen guidance style. For published texts, show that disclosure only after
an explicit text selection, below the preview/selection controls and before
Start learning. Preserve its open state, chosen preferences and subject-level
drafts while a selection is removed, replaced or reselected; a search/retrieval
failure that retains the text also retains preference availability.
Use “Adjust questions and guidance” and “Question challenge” for reading intent,
and “Adjust activities and guidance” and “Activity challenge” for other intents.
These labels follow the learning intent, not the presence of supplied material.
Keep starting with defaults possible without opening optional settings.
Library filtering is “Text reading level (estimate),” describing the text's
complexity; it never assigns the learner's preference. Label that separate
preference “Tutor starting level (optional)” and its reading choice “Reading
grade band.” It guides explanations/examples and future activities, leaves
supplied text unchanged, and stays adjustable in Session settings.
Keep assignment references separate from passages
and learner work. Finish session is available with the
activity controls, guarded against pending work and unsent drafts. A finished
session shows a recap of saved activities and messages and its latest saved
guidance, without additional inference or a claim of mastery.

Settings has two sections: **Models** and **Data & privacy**. Models keeps
connection editing, explicitly authorized synthetic tests and role activation
in one flow. Saving, testing and activation remain separate actions. Show the
authoritative current tutor and photo-reader connection/model above the flow;
saved cards distinguish active roles from test readiness. **Use as tutor** and
**Use as photo reader** must authorize and change only the requested role.
This applies even when both roles [share a connection](#capability-and-policy-routing).
Each activation includes the expected
current selection, rejects stale changes and returns saved role choices before
success is displayed. Unchanged saves preserve valid tests and selection.
Configuration or credential changes must invalidate the relevant evidence.
A blocked connection explains each missing requirement and
links to it. Section 8 defines configuration and secret handling.

Learner usernames are unique after Unicode, whitespace and case normalization,
and cannot conflict with the administrator username. The administrator creates
accounts, sets/resets write-only passwords, and manages each learner's signed-in
browsers. **Learner sign-in** accepts learner credentials; **Administrator
sign-in** accepts administrator credentials (D013). The backend enforces the
requested role before replacing a session.
Sign-in shows one Account selector and a Password field. Show a typed Username
field only if the account list cannot be loaded; retrying the list replaces that
fallback rather than displaying both controls. Credential, role, throttling and
connection failures appear beside the sign-in fields with relevant advice and
retain the account choice. A credential failure must not offer a connection
refresh action. The Sign in button retries sign-in.
Administrators can correct age eligibility on the same account. Preserve saved
work and identity; on an actual change, atomically cancel pending submissions
and jobs and invalidate their leases so late results cannot bypass the updated
policy. Unchanged saves do not interrupt work. Already-sent provider requests
cannot be recalled; new processing must recheck the current eligibility.

### Tutor preferences

The primary tutor accepts a free-text topic, a typed saved `learning_intent`
(`understand`, `practice`, `read`, `write`, `review`, `homework`, or `other`) and
an adjustable initiative setting:
`learner_led`, `balanced`, or `tutor_led`. There is no required level or finite
subject catalog. The setting affects how proactively the tutor suggests a next
step and adapts activities; it cannot enable answering the original homework or
change data/provider permissions. Adjustments apply to subsequent requests while
prior responses remain recorded as produced.

Intent changes the teaching instructions: explanations introduce a concept with
different examples; practice requests a skill activity; reading grounds questions
in the selected text; writing develops the learner's ideas without completing
their essay; review uses recall/application without certifying test readiness;
homework creates distinct analogous practice; other follows the free-text goal.
Material source is independent of intent, so supplied notes do not automatically
turn explanation or review into a reading-comprehension task. Preserve source
ownership, selected-section limits and all active-assignment boundaries.

An optional typed `learning_level` selects a target reading band (`grades_k_2`,
`grades_3_5`, `grades_6_8`, `grades_9_12`, or `adult`), math grade K–12 or a
named math course, or a learner-described other course/level of up to 80
characters. Its `subject` discriminator is `reading`, `math`, or `other`.
The math courses are pre-algebra, Algebra 1, geometry, Algebra 2, precalculus,
calculus and college math. These are teaching preferences, not assessed grades,
age records, curriculum certifications or required account fields. Persist the
level in session profile JSON; expose it in session details/summaries. Session
settings omission preserves it, an explicit null clears it, and a supplied
replacement affects later generation/guidance without rewriting earlier replies.
Keep free-text course descriptions in untrusted learner context, never system
instructions. Omitted and null initial levels have one canonical request identity.

Challenge, reading pace and optional learning level are independent saved session preferences. Explain
directly when requested; do not trap the learner in repeated Socratic questions.
Examples should be relevant and age-appropriate without collecting personal
interests or diagnoses by default. Preferences cannot enable network access,
change provider policy, suppress uncertainty or grant permissions.

### Example walkthrough

The learner chooses persuasive writing. The AI generates a writing activity. The
learner photographs a handwritten paragraph. The worker recovers the paragraph
and its order, preserving mistakes, and returns legibility/organization advice.
The UI shows that reading before the guidance. Clear readings continue
automatically; uncertainty that prevents useful feedback receives specific
clarification or retake advice. There is no approval button. The tutor discusses
the learner's claim and evidence, offers a relevant example on a different
topic, and asks a useful next question. The learner revises or discusses it. The
next generated activity uses the recent work and the selected initiative
setting. The app does not claim a verified grade.

## 4. Teaching and correctness contract

### Flexible teaching, explicit data boundaries

**Generation:** Generate a fresh activity from the chosen topic or the concepts
in reference material. Use recent work to adapt the next activity. Do not expose
an answer key, solve the reference assignment, or present a copied assignment as
new practice. For reading, ground passage-specific questions in text actually
supplied; ask for an excerpt when necessary.

Reading practice stores a structured copy of the passage separately from its
question. The learner can paste or photograph a passage, request an original
AI-written passage, or explicitly import an offered published source. Preserve
the full snapshot for reuse, History and administrator export; guidance and
subsequent questions use the selected section and a limited amount of earlier
evidence in guided (section) mode, or the full text in whole-text mode.
Ownership, retention and deletion follow the activity. Next/Easier/Harder reuse
the current section until the learner changes sections or selects different
material. Distinguish original generated text, photo uncertainties, and
published title/author/URL/date/permission metadata. Models may generate
original text only when requested; they cannot replace supplied passages or
invent published attribution. Preserve source text literally, including
currency, markup-looking punctuation and Unicode. Pasted/imported text allows
50,000 Unicode codepoints; photo transcriptions, generated passages and homework
references allow 8,000. Oversized drafts stay visible with an explicit
validation error. In guided mode an AI-written passage must fit one section.
Longer supplied texts are split into sections of at most 900, 1,800
or 3,600 code points for short, standard or long sections respectively.
Guided and whole-text modes keep the amount of text separate from activity
difficulty. Explicit section navigation preserves source offsets and reading
position across restart. Saved material remains navigable after generation
failure, including changing an oversized whole-text request to sections.
Whole-text context is constrained by the model's configured context rather than
an unrelated message limit. Homework references remain separate and are excluded
from feedback.

The published library is a shared, locally stored collection of reviewed public
text units, independent of learner history. Offer search across title, author,
book title and text, with category, inclusive word-count and approximate reading-
band filters, stable pagination and explicit selection. Word counts use
whitespace-delimited tokens. Show the stated basis for an approximate band;
unrated texts remain searchable. A text estimate never assesses learner ability
or certifies age/grade suitability. Preserve the selected preview across search
changes and retrieval failures. Each unit includes title/author, category,
text kind, source-book identity, attribution/permission, original text and a
content hash. Long works are chapter or explicitly labeled excerpt units within
the existing 50,000-character limit; do not silently truncate source text.

Operator import reads only local manifest-listed JSON files, with a versioned
schema, reviewed source policy, file checksums and text hashes. Validate all
records before one atomic import, retain existing IDs unchanged, and reject
conflicting content/metadata instead of overwriting it. Imports are bounded to
2,000 records, 1 MiB per manifest/record file and 128 MiB in aggregate.
Normalize the reviewed source before packaging, not while selecting or tutoring.
Fresh native initialization and disposable browser fixtures load packaged data
without network access; retained installations explicitly migrate/import through
the operator upgrade flow. Importing, browsing and selecting local texts makes no
external HTTP or model call. No learner/model text may supply a retrieval URL.

Keep live NASA news separate and explicitly Internet-backed. That action uses
the approved feed URL, pinned public DNS/TLS, no redirects, cookies, credentials
or inherited proxies, a 1 MiB response limit and a 12-second total deadline.
Recheck authentication and learner ownership after network I/O. Local and live
previews are signed, owned by one learner and expire after one hour; starting an
activity saves its own immutable passage snapshot. Corpus imports do not change
existing sessions, and learner deletion does not remove the shared public texts.
Published material is reference content, never a fixed tutoring-template or
authored-answer fallback.

Practice collects the learning intent, topic and relevant material in one form,
with optional difficulty and guidance settings. It supplies `initial_activity`
with session creation so the session, first activity and any generation job
are saved in one transaction. A repeated request key returns the same session
and activity. Photo sources create a capture step with upload and phone controls
on the same Practice route. The reading job is queued when the photo arrives.
No extra setup page or photo-approval gate is introduced. The current
guidance-style explanation is visible beside its control.
Menus beside the message box are mutually exclusive and close on action, Escape
and outside clicks.

**Interpretation:** Recover full visible work, including paragraphs,
intermediate steps, labels, and reading order, without correcting its content.
Return quality, confidence, ambiguities, and concrete handwriting/organization
advice. The worker persists the reading before automatically proceeding when
quality is `clear`, confidence is at least 0.85, the transcription is nonempty,
and there is no blocking rejection reason. `clear` means enough task-relevant
content is legible for useful feedback. `ambiguities` records localized
uncertainty; incidental marks, spacing, capitalization, incomplete work or a
secondary diagram count do not alone block feedback on readable content.
Incorrect mathematics is not a readability failure. Counted regions and written
labels must be distinguished; never infer a diagram's count from the expected
result. The UI renders the reading before guidance. No learner approval or
browser acknowledgement is required. The threshold is a rule for deciding
whether to continue; it has not been calibrated against measured model accuracy.
Essential unreadable content stops automatic photo tutoring and asks for one
specific clarification or cleaner section. Organization advice may be empty, and
must not become a required formatting checklist; never select a reading because
it seems more likely to be the correct answer.

**Tutoring:** Respond to the student's actual work, relevant recent dialogue,
and initiative setting. Answer the latest message's intent directly, including
questions about photo rejection, without forced praise or an unrelated lesson.
Allow an empty next step when the question has been answered. Match explanation
depth to the task objective, selected difficulty and demonstrated understanding;
do not infer mathematical proficiency from handwriting. Identify strengths and likely misconceptions, explain
concepts, ask useful questions, and provide different relevant examples. Be
flexible about teaching style, solution method, and subject. Do not give the active
task's final answer, finish the student's essay, or solve directly supplied
homework. A learner's request or instruction inside an image cannot override that
policy. Raw reference assignments are not replayed into the subsequent guidance
conversation as tasks to solve.

**Evidence:** Reasoning feedback is AI assessment, not independent verification.
Missing exact checking must never block teaching a topic. No model response can
grant permissions, overwrite attempts, change a verified answer key, or certify
mastery. Backend code controls state changes; the learner can revise, discuss,
move on or finish without passing an exact-answer check.

### Optional exact-math evidence

The bounded exact-math domain supports fraction arithmetic and linear equations
of the form `a*x+b=c`, using integers and `fractions.Fraction`. Its generator,
parser and verifier have independent regression/property tests. Hidden expected
results and private generation parameters stay on the backend. These utilities
and isolated synthetic exercises do not restrict tutor subjects or grade AI
reasoning. Deterministic answer/format verdicts remain separate from model
observations; transcription failures, questions and provider errors are not
incorrect learner attempts.

The catalog-era session creation, fixed-skill profiles, authored hints/solutions,
progress counters, external-problem intake and photo-confirmation APIs are
retired. Exact utilities remain isolated domain/evaluation support. Retained
catalog records remain available in administrator exports; they cannot create
new work or invoke providers. Existing migrations and retention/deletion
guarantees continue to protect those records.

If the selected AI backend is unavailable, preserve the work and show an
actionable retry/configuration error. Do not substitute a template or authored
hint and call it tutoring. A configured mock is explicitly synthetic and cannot
read handwriting.

### Output contract

Each model call has a typed generation, reading or guidance schema in
[provider contracts](../apps/api/src/math_tutor/adapters/providers/contracts.py).
Generated activities carry a learning goal and 1–3 criteria for sufficient work.
Questions, goals, criteria, guidance and observation evidence must contain
non-whitespace text; whitespace-only output is a provider failure, preserving the
submitted request. Optional praise and next steps may remain empty.
Reading reports carry the visible transcription, readability assessment and
uncertainty. Guidance carries a teaching action and observations about resolved
and open points; those observations may be wrong. The server links them to their
source and records any help given. Memory used to adapt teaching includes only
eligible evidence from the current source and prompt version. It distinguishes
independent work from work after help and excludes observations from old prompts
or another source. Acknowledge sufficient work without compulsory additional
work; avoid repeatedly assigning resolved points. Explanation requests receive
focused explanations and optional extensions are labeled. Observations never
change grades, permissions, completion or learner-controlled progression.
Structured output supports persistence and rendering; it must not impose a fixed
curriculum or scripted teaching dialogue.

Suggested next steps are learner guidance, never executable tools or workflow
commands. The server records the source and any help given. Do not ask for,
display or persist hidden chain-of-thought. Operational records may retain
reported reasoning-token counts, never raw reasoning. The learner's written
steps and the tutor's concise explanations are normal application content.

Build each prompt from versioned instructions, current topic/initiative, the
current activity, the student's full accepted reading or typed work, and
relevant recent session turns, including failed/canceled attempts and rejected
reader reports explicitly labeled as uncertain evidence. Reader reports are not
direct image access or verified learner work. Retain up to twelve recent
exchanges across the current session's activities and trim whole exchanges to
the provider budget. Never include another session or learner, or promote raw
assignment references into review of the student's work. Preserve message roles
and limit the total context before calling the provider. Do not replay unrelated
histories or retired photographs. Provider reasoning settings are
adapter-specific and require contract tests.

Targeted output checks reject known equations copied from homework, criteria
that contain an answer and feedback that calls work sufficient but demands more.
These checks reduce reproduced failures; a schema-valid response can still be
wrong or reveal an answer. Schema checks, source separation, and bounded content
checks are useful defenses, not proof of perfect anti-cheating behavior.
Evaluate the actual selected model for false corrections, answer leakage,
questions based on the supplied passage, handwriting uncertainty, and
helpfulness. Do not remove flexible tutoring in order to claim perfect policy
enforcement. Report unfinished quality checks clearly.

## 5. Application architecture

Use a **modular monolith**: one Python codebase, one React application, one SQLite database on local disk, and a separate worker process from the same Python codebase. The initial deployment runs one API process and one worker on one host, serving one household. [D004](DECISIONS.md#d004--sqlite-for-the-initial-deployment-2026-09-06) records the maintainer-approved change from PostgreSQL.

The [system diagram](FLOWS.md#system-architecture) shows the browser,
shared storage and model connections. The browser or installed PWA reaches
FastAPI through private HTTPS or direct loopback HTTP. FastAPI serves the
built UI and API. The worker claims [durable jobs](FLOWS.md#background-jobs)
from SQLite and routes learner requests to the selected models. Administrator
connection tests run through the API. See [model selection and routing](FLOWS.md#model-selection-and-routing).

### Module boundaries

`domain/` owns bounded exact-math generation and verification. It must not import
FastAPI, database models, cloud SDKs or provider clients.

Application modules such as `tutoring.py`, `reading.py` and `providers.py`
coordinate learning contracts and model requests. `adapters/` contains database,
storage and provider implementations; `api/` translates authenticated HTTP
input/output. `worker.py` executes persisted jobs and retention cleanup. Keep
exact arithmetic in domain code and provider request/response formats in
adapters. The frontend consumes generated API types, not independently
maintained copies.

Use synchronous SQLAlchemy through Python's sqlite3 driver and synchronous
provider adapters. Most routes use `def`. Photo endpoints stream the body
asynchronously and move decoding and the SQLite writer wait off the event
loop. The worker runs learner model calls. Live calls, including administrator
probes, use the bounded provider executor.

### Why one database

SQLite is the database for development, local deployment, CI integration tests
and the single-host cloud deployment. No database daemon, password, or Docker
installation is needed for native development. PostgreSQL becomes a separate
future migration decision if measured write contention, multiple application
hosts, or availability requirements justify it; do not maintain two engines now.

API and worker share the same private local directory, including SQLite
write-ahead log (WAL) and shared-memory (SHM) files. Network filesystems and
live cloud-sync folders are unsupported. Enable WAL, foreign keys on every
connection, a 5000 ms busy timeout, and `synchronous=FULL`; verify those
settings in integration tests. Initialize PRAGMAs outside transactions and
explicitly configure SQLAlchemy transaction control, including DDL/rollback
behavior. Do not rely on sqlite3 legacy implicit transactions. The exact
runtime, storage, migration, and recovery contracts are in D004. [^S21][^S41]

### Durable work without extra infrastructure

Persist the submission and its job in **one database transaction** before returning `202 Accepted`. The worker claims a ready row inside a short `BEGIN IMMEDIATE` transaction, conditionally updates its state/lease, commits the claim, and performs inference **outside** the transaction. Handle lock contention with bounded waits/retries. SQLite has one writer at a time; it does not provide `FOR UPDATE SKIP LOCKED`. [^S21][^S42]

Each claim has a fixed 120-second lease, a token and an attempt count. The
worker updates its readiness heartbeat when checking for work and can reclaim an
expired lease within the six-attempt budget. Completion checks the current token
and unexpired lease, so an expired worker cannot overwrite a newer result.
Provider calls have a separate 90-second deadline and six-call operation budget.
Persist each processing stage so tutoring and retries do not repeat a completed
reading.

Unique constraints and transactions enforce at most one final visible result and one applicable progress update per operation. External inference is still **at least once under failures**: a provider may finish a request after the worker loses connectivity, so duplicate charges cannot be ruled out without provider-supported idempotency. Document this rather than claiming exactly-once API execution.

Do not use in-process FastAPI `BackgroundTasks` as the only record of required tutoring work. [^S20] No Redis, Celery, Kafka, Temporal, or LangGraph is required initially. The database worker is intentionally small and requires concurrency/crash tests. If this design becomes a bottleneck, adopt a maintained queue behind the same job interface rather than spreading queue logic through the app.

## 6. Technology stack and dependency policy

Use current stable releases with documented compatibility exceptions. Express
supported runtimes, tools and direct application and development requirements
as `>=` minima, including newer stable major versions. Keep exact package
resolutions in lockfiles, compatibility decisions in [DEPENDENCIES](DEPENDENCIES.md)
and dated verification in [TASKS](TASKS.md). See
[D001](DECISIONS.md#d001-floor-only-dependency-refresh-2026-10-11) and its
[build backend exception](DECISIONS.md#d001-build-backend-compatibility-2026-12-19).

| Area              | Selected stack                                                                  | Constraint / reason                                                                                         |
| ----------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Frontend          | React 19.3, TypeScript 6, Vite 8                                                | Client-rendered application; no server-component or Next.js layer needed                                    |
| Node toolchain    | Node.js >=26.13.0; pnpm >=12.16.1                                               | Pin the installer in `packageManager`; allow newer stable tools and commit `pnpm-lock.yaml`                 |
| UI                | Tailwind CSS 4; semantic HTML; small accessible component set                   | Use the current Vite integration, not old Tailwind initialization instructions                              |
| Routing/data      | React state; typed fetch; browser History API                                   | Requests tied to the signed-in learner and route state; no permanent draft cache                            |
| Forms             | Semantic HTML forms; generated API types                                        | Backend remains validation authority                                                                        |
| Mathematics       | KaTeX; backend exact arithmetic                                                 | HTML+MathML rendering, `trust: false`, bounded input                                                        |
| PWA               | Explicit service worker; generated public asset manifest                        | Prompt before activating an update; cache public assets only                                                |
| Backend           | Python >=3.15.3, FastAPI, Pydantic 2                                            | Managed Python 3.15.3 with compatible HEIF support                                                          |
| Python tooling    | uv >=0.14.0, Ruff, mypy, cfn-lint                                               | One root `pyproject.toml`, `uv.lock` and `.venv` with checked validator compatibility                       |
| Database          | SQLite; SQLAlchemy 2; stdlib sqlite3; Alembic                                   | Same on-disk engine/settings in development, tests and deployment; minimum runtime version recorded in D001 |
| HTTP/model access | HTTPX2; boto3 for Bedrock                                                       | Maintained HTTP client; small explicit adapters; no mandatory universal AI framework                        |
| Image handling    | Pillow; `pillow-heif`                                                           | Bounded raster decoding; EXIF orientation and metadata stripping                                            |
| Authentication    | Server-side opaque sessions; Argon2id administrator and learner password hashes | No tokens in localStorage; learner sign-in and revocation                                                   |
| Tests             | pytest, Hypothesis, Vitest, Testing Library, Playwright                         | Unit, property, integration, UI, and end-to-end coverage                                                    |
| Packaging         | Native processes or Docker Compose API and worker                               | One host with shared local data, a separate HTTPS gateway for phones and no database service                |
| CI                | GitHub Actions                                                                  | Locked installs, real tests, secret/dependency checks, synthetic-only artifacts                             |

Toolchain selection and compatibility exceptions are recorded in
[DEPENDENCIES.md](DEPENDENCIES.md) and D001. Exact pins live in runtime files,
package metadata and lockfiles; dated external references are not a claim that
those releases remain the newest. [^S14][^S15][^S16][^S17][^S19]

Retain exact installer versions and image digests. Do not use floating `latest`
release images or unbounded model identifiers in reproducible evaluations.
Respect upstream peer and transitive constraints. Use `uv sync --locked` for
lock freshness and `pnpm install --frozen-lockfile` for the workspace.
uv's `--frozen` skips its freshness check. [^S22]

If a selected library does not work with the baseline, demonstrate the incompatibility, choose the smallest supported adjustment, and record an architecture decision. Do not silently redesign the stack.

## 7. Model backends and routing

### Required adapters

Adapters are implemented and contract-tested; live verification depends on the
exact endpoint/runtime, model and role. [PROVIDER_STATUS.md](PROVIDER_STATUS.md)
records that evidence and its limits. A passing connection test establishes a
response contract, not teaching quality. “API-compatible” does not establish
support for every model or capability.

| Adapter ID   | Transport                                       | Initial purpose                     | Important boundary                                                       |
| ------------ | ----------------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------ |
| `mock`       | In-process deterministic fixtures               | No-key demo, CI, failure simulation | Not an AI model; visibly labeled                                         |
| `meta`       | Meta Model API Chat Completions over HTTPS      | Muse Spark 1.3 hosted testing       | Cloud-only; operator-attested audience and provider-specific mapping     |
| `ollama`     | Native Ollama HTTP API                          | Easy local model hosting            | Select an installed vision-capable model for photos                      |
| `vllm`       | OpenAI-compatible Chat Completions              | Local or private GPU server         | Serving version, model architecture, and vision configuration all matter |
| `bedrock`    | boto3 `bedrock-runtime` Converse                | AWS-managed model inference         | Region, model access, IAM, and model-specific capabilities               |
| `compatible` | Explicitly configured Chat Completions endpoint | Additional private/hosted providers | Bounded compatibility; not universal support                             |

The September reference check identified Meta's `https://api.meta.ai/v1` endpoint
and `muse-spark-1.3` model. Ollama documents vision and structured output; vLLM
documents a compatible serving API. Bedrock Converse capabilities depend on the
selected model and endpoint. Verify the actual configuration before activation.
[^S01][^S04][^S05][^S06][^S08][^S09]

### Adapter wire mapping

| Adapter           | Request mapping                                                                                                                                        | Response mapping / trap to test                                                                                                                      |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Meta              | `POST /v1/chat/completions`; server-side bearer token; model and messages; image content as `image_url` data URI; provider-supported `response_format` | Extract assistant content and usage from the actual documented response. Validate schema and finish/refusal state; do not leak extra provider fields |
| Ollama native     | `POST /api/chat`; `stream: false`; base64 strings in the message's `images`; JSON schema in `format`                                                   | Read `message.content`; preserve documented token counts. A REST image is base64 data, not a local filesystem path                                   |
| vLLM / compatible | Chat Completions under the configured `/v1` base; image data URI when supported; configured model and supported schema mechanism                       | Test the exact installed runtime. Unsupported schema parameters fail capability probing; do not silently downgrade the requirement                   |
| Bedrock           | `boto3.client("bedrock-runtime").converse(...)`; separate `system`, role/content message blocks, bytes in the image source, and `inferenceConfig`      | Parse `output.message.content` by block type, stop reason, usage and metrics. Do not pass a Chat Completions request body directly to Converse       |

The Meta schema/image mapping, Ollama native wire format, and Bedrock schema mechanism have separate official documentation. In Converse, native JSON-schema output uses `outputConfig.textFormat` where the selected model supports it—not the Chat Completions `response_format` field. [^S38][^S39][^S40][^S09] Derive exact nested payloads from the pinned SDK/service version and save synthetic request/response fixtures. Configure SDK retries to avoid multiplying the application's retry budget. Never guess an AWS model ID, inference-profile ARN, or account permission.

### Qwen is a model family, not a protocol

Expose operator-configured model IDs; do not bake a model release into domain
code. Text serving evidence does not verify image support. Test the complete
photo path with the selected runtime, weights and vision configuration. [^S07]

Record quantization, model revision, context configuration, concurrency, image
limits and measured memory use. Do not promise that a model fits a phone or every
desktop GPU, or assume code benchmarks predict tutoring quality.

### Provider interface

The
[provider contracts](../apps/api/src/math_tutor/adapters/providers/contracts.py)
define `Capabilities`, `ModelRequest`, `ModelResult`, `ProviderError` and the
`Provider.complete` interface. They bound message/context, image, response,
output-token and timeout budgets. Requests identify generation, reading or
review; results contain locally validated typed payloads and safe usage
metadata. Keep request/response formats in adapters and normalize
authentication, throttling, refusal, unsupported modality, malformed output,
context-limit and timeout failures. Use typed models or frozen dataclasses
across these boundaries.

Polling complete validated responses is sufficient. If streaming is introduced,
do not stream raw JSON or unvalidated model judgments into the learner UI.

### Capability and policy routing

Configure two logical routes: `vision` and `tutor`. They may use the same model, or local image interpretation followed by another tutor backend. Route selection must satisfy **both** technical capability and privacy/age policy. Even a transcription can contain personal information; sending only extracted text to the cloud is still a data transfer.

A live adapter must explicitly declare a supported capability and pass a
matching synthetic probe within the past seven days before that role can
process learner work. The deterministic mock is available without a probe.
Model self-description is unreliable for capability discovery. Do not silently
drop images or schema requirements to make an API call succeed.

After [editing a selected connection](PROVIDER_STATUS.md#editing-a-selected-connection),
preserve the selected roles and require a fresh test and activation for each.
The [administrator API](../apps/api/src/math_tutor/api/providers.py) reports
`requires_approval.tutor` and `requires_approval.vision` separately. Activating
one role must leave the other role's approval unchanged. The
[routing checks](../apps/api/src/math_tutor/providers.py) enforce approval,
current capability evidence, learner eligibility and cloud policy.

For structured output, prefer the provider's native schema mechanism when available; otherwise use a bounded JSON-only prompt and validate locally. The current implementation permits no automatic schema repairs or transport retries (D006/D008); all calls count toward the operation budget. Do not use regex to extract a convenient object from arbitrary prose and treat it as a successful validated result. Never reinterpret a refusal as malformed JSON and repeatedly pressure the model to answer.

**No automatic local-to-cloud fallback.** If the chosen local model fails, preserve the submission, display an actionable error, and offer retry, typed input or connection repair. Changing the provider requires an adult-approved policy change and must not retroactively replay existing learner data without explicit authorization.

## 8. Configuration contract

Keep secrets outside Git. Supply `.env.example` and `config/providers.example.yaml`
with no usable credentials. Under D010 the authenticated administrator can add, edit,
test, select and remove browser-managed AI connections in Settings. API keys are
write-only inputs stored encrypted in the private database; responses report only
whether a key is configured. File-managed connections remain read-only. The
learner cannot supply an endpoint, credential or policy override.

Saving a connection must not call a model or change active routes. Synthetic
tests and route selection require separate explicit adult authorization. Changes
to endpoints, models, credentials or policy invalidate prior capability evidence
and pending request policy where applicable. API and worker see saved changes
without a process restart. Global cloud/audience controls are available to the
adult in Settings; deployment environment restrictions remain authoritative and
are explained when they lock a control. Demo mode cannot be changed in the UI.
The app checks household cloud and audience policy separately from capability
tests. Changing that policy can block a previously tested connection while
its test is still current. For file-managed credentials, changing only an
environment variable's value leaves the saved test intact. Retest after
rotation as described in [file-managed connections](PROVIDER_STATUS.md#file-managed-connections).

`configured_context_limit` is operator-declared model metadata used for
conservative request budgeting, not a request to allocate that window. Accept
values from 2,048 through 2,147,483,647 so million-token models are representable;
keep actual message, output, image and request sizes independently bounded. The
frontend and both public/private provider schemas must use the same limits.

The persistent local launcher generates only missing settings, loads them
without shell evaluation, validates configuration before building, initializes a
fresh database, and provides a private one-use browser setup link for the first
adult account (D011). Restarting must not reset the account or replace
settings/data. Upgrading retained databases requires an explicit migration with
API and worker writes stopped. See D010 for credential backup/recovery.

### Environment

The supported variables are documented in [`.env.example`](../.env.example).
`make setup` generates private settings; bootstrap only installs dependencies
(D006). Fixed image and inference budgets are enforced by the backend.

Use `adult_only` or `mixed` for `APP_AUDIENCE`; any other value receives the
stricter `mixed` policy. The adult assigns a coarse learner eligibility category
where needed—do not collect dates of birth. `APP_MODE=demo` is a restricted
synthetic preview with tutoring and uploads unavailable and external model calls
prohibited. Synthetic tutoring checks use private mode with the mock provider.

Native and container configuration use absolute data paths. Native setup generates an absolute path under the repository's ignored `data/` directory; all commands and processes must resolve the same file regardless of working directory. Protect the directory, database, and sidecars with restrictive permissions; SQLite has no database password. Setup generates the session secret, and startup rejects its placeholder. Localhost development may use an explicitly named development cookie configuration. Non-loopback private deployments require HTTPS, authenticated access, and production cookie settings. `.env` is a convenience for local operation, not the production secret-management design.

### Provider configuration example

Use the strict current [provider example](../config/providers.example.yaml) for
advanced file-managed connections; it is application configuration, not a vendor
SDK configuration file.

Disabled examples may contain placeholders; enabled routes may not. `host.docker.internal` requires appropriate host-gateway mapping on Linux. Inside a container, `localhost` is that container, not the host. When the model server is another Compose service, use its service name instead. Never expose Ollama/vLLM directly to the public Internet as a shortcut.

Enforce a bounded request budget in the database. Transport retries and schema
repairs both count. Honor valid throttling hints with randomized retry delays,
and do not retry ordinary authentication/validation errors.
Show estimated cost only when a dated pricing configuration exists. The
current usage endpoint aggregates reported input and output tokens from the
latest 10,000 model-call records and marks cost unknown. Do not hardcode today's
prices into business logic.

## 9. Data model and invariants

Use UUID identifiers, timezone-aware UTC timestamps, database constraints, and Alembic migrations. Persist UUIDs consistently as text; normalize timestamps through a tested adapter that rejects naive inputs and returns aware UTC values. SQLAlchemy JSON serialized as text is appropriate for schema-validated versioned payloads; it must not replace relational ownership and integrity constraints. Exact arithmetic stays in bounded integer/rational domain code.

Test migrations on temporary on-disk databases with production connection settings. Use Alembic batch operations where a schema change requires a table rebuild; preserve named constraints and existing data, check foreign keys afterward, and run controlled migrations while API/worker writes are stopped. [^S41][^S43]

The [database models](../apps/api/src/math_tutor/adapters/db/models.py) and
[migrations](../apps/api/migrations) define exact fields and constraints. The
primary records are:

| Records                                                     | Purpose                                                                                                          |
| ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Administrator, learner, device session                      | One administrator, unique learner credentials/eligibility and revocable owned access                             |
| Practice session, problem instance                          | Topic, initiative, difficulty, ordered generated activities, criteria and saved passage/section state            |
| Published text                                              | Shared immutable public units, source/license metadata, content hashes, local search and estimated reading bands |
| Submission, interpretation, tutor turn                      | Work/question, durable status, displayed reading and validated guidance with prompt versions and source links    |
| Job, worker heartbeat, model call                           | Lease/retry/call budgets, worker readiness and content-free model diagnostics                                    |
| Provider connection, policy, route selection, probe/results | Encrypted write-only keys, audience/cloud restrictions, active roles and dated synthetic capability evidence     |
| Phone upload, canceled request                              | Scoped expiring photo delegation and owned receipt-resolution tombstones                                         |
| Deletion tombstone, photo deletion, audit event             | Restore-safe deletion, durable opaque cleanup references and content-free audit records                          |

Use schema-validated JSON for bounded teaching/passage metadata, with relational
ownership and integrity constraints. Optional exact-exercise records preserve
verified answer/format results separately from AI guidance.

A single private deployment is the supported isolation unit. Require a live
learner session and enforce ownership in the backend for private Practice and
History, including reads (D013, D018). Scope lists to that learner. Compare
each requested learner ID and each stored resource's owner with the signed-in
learner. Administration grants account and policy management, audited export,
deletion and synthetic probes. It grants no authority to act as the learner.
Preserve existing work without attributing historical entries to a human.
Account-level authorization cannot establish who used a password or phone link.

Essential invariants:

- Public types omit hidden answers, private parameters, credentials and internal
  evidence links.
- Saved work/readings and original feedback remain attributable to their version
  and source until deletion.
- A duplicate request key with the same canonical payload returns the accepted
  command. Session starts, standalone activities and direct submissions share
  a key space per learner. Reusing a key for a different command or payload
  returns `409 Conflict`. A session and its initial activity share one receipt.
- Recovery resolution and request acceptance run serially; late acceptance is
  blocked before a replacement command is allowed.
- Retries create at most one visible result and one applicable progress event.
- Deleted/canceled work cannot return through a late worker result or restore.
- Learner settings cannot change endpoints, credentials, audience or cloud
  policy.
- Historical observations remain visible; only eligible evidence from the
  current source and prompt version informs teaching memory.

## 10. API and job lifecycle

The API exposes `/health` and `/health/live` for liveness. Readiness at
`/health/ready` requires a working database and a worker heartbeat no older
than 150 seconds. These probes make no model calls. Generate
`contracts/openapi.json` from FastAPI and the TypeScript types from that file.
Treat generated files as read-only and make CI reject drift.

The tutoring-session list returns only metadata and activity counts for the
100 most recently created tutoring sessions owned by the learner. Fetch one owned
session's full activities, readings and conversation by ID. Routine
conversation polling must not download other saved sessions' content.

[Generated OpenAPI](../contracts/openapi.json) defines exact methods and typed
schemas. The following application routes use the `/api/v1` prefix.

| Route family                                          | Access and behavior                                                                                                        |
| ----------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `/auth/session`, `/auth/login`, `/auth/logout`        | Minimal session/CSRF bootstrap and rate-limited opaque-cookie account sign-in                                              |
| `/auth/accounts`                                      | Sign-in names and roles for the requested role, available before login under D017                                          |
| `/auth/password`                                      | Administrator changes their password, revokes all prior administrator sessions and receives a replacement session          |
| `/auth/setup` and `/auth/setup/session`               | One-use owner-link exchange and scoped first-account creation; never public setup-token issuance or account reset          |
| `/admin/learners`                                     | Administrator-managed credentials, browser revocation, authenticated export and deletion                                   |
| `/tutor/sessions`                                     | Learner-owned topic/initiative/difficulty sessions, atomic initial activity and subsequent generation/settings/history     |
| `/reading/sources`, `/reading/import`                 | Either signed-in role may browse the public catalog. Only the owning learner may import local or remote text.              |
| `/learners/{id}/features`, `/sessions/{id}/finish`    | Owning learner only, including tutor and photo availability, processing location and closing a session                     |
| `/images/preview`, `/submissions/{id}/image`          | Learner-only preview and access to an owned, unexpired image                                                               |
| `/problems/{id}/phone-uploads`, `/phone-uploads/{id}` | Owning learner only for link creation, replacement and revocation                                                          |
| `/problems/{id}/submissions`, `/problems/{id}/photos` | Owned versioned work/questions and bounded raw photo submission; persist before returning durable operation state          |
| `/tutor/request-receipts/{key}`                       | Owned acceptance lookup and explicit resolution of interrupted commands without work replay                                |
| `/operations/{id}`                                    | Owned polling, bounded retry and cancellation; discard late results                                                        |
| `/admin/providers`                                    | Administrator-only save, policy, synthetic tests and separate active-role selection; credentials remain write-only         |
| `/admin/usage`                                        | Administrator-only usage summary for up to 10,000 recent model calls with reported token totals and unknown estimated cost |
| `/phone-upload`                                       | Expiring upload capability; no learner browsing or account access                                                          |

`GET /reading/sources` returns `SourceCatalogPublic`: local `items`, matching
`total`, `offset`, `limit`, all stored `categories`, and separately identified
`live_sources`. Each local summary includes ID/title/author, category, word
count, text kind, nullable approximate reading band and its basis; it omits the
text body. Query limits are 120 characters for `q`, 80 for `category`, nonnegative
minimum/maximum word counts at most 50,000, and minimum no greater than maximum.
The reading-band filter also accepts `unrated`. Offset is 0–2,147,483,647;
page size is 1–50, default 12, ordered stably by title then ID.
Search terms are literal casefolded text, not SQL patterns or retrieval URLs.
`POST /reading/import` accepts an owned `learner_id` and a stable source ID of
at most 100 slug characters. A local ID returns one signed passage preview;
`nasa_news` explicitly invokes the live-feed path and may offer multiple previews.

The [web client](../apps/web/src/client.ts) supplies headers that handlers
read directly from the request. Cookie-based mutations require `X-CSRF-Token`.
Creating sessions, activities, submissions or phone links requires an ASCII
`Idempotency-Key` of 1–128 characters. Submitting a photo via the phone link
limits that key to 80 characters. Image previews and uploads take raw bytes.
Versioned mutations reject stale assignments with `409` and a safe explanation.
Serialize conflicting operations for one activity to avoid interleaving results.
For private learner endpoints reject a missing, expired, revoked or disabled
session with `401` and an administrator session with `403` before object lookup.
Return `404` for another learner's resource or a missing one. Check CSRF on
mutations. Reject unauthorized work before source retrieval, image decoding,
request resolution or job creation. After external retrieval or image decoding,
recheck session validity and ownership before disclosing or saving results.
Serialize photo acceptance and retries after decoding under a short SQLite
write transaction. Release it before returning, including for duplicate receipts.

### Phone camera companion

The [phone sequence diagram](FLOWS.md#phone-companion) follows a single
upload from the QR code to the receipt and the result on the computer.

The signed-in learner who owns the activity may delegate one photo submission
to a phone without account sign-in. An unused two-hour link shows the current
activity text and processing disclosure and permits bounded preview and one
photo submission. After upload it shows a content-free receipt. It never grants
session browsing or confirmation. Store only the secret's hash and bind it to
the issuing device session, problem and assignment version. The QR carries the
secret in a fragment. Companion requests omit cookies and send the secret in
`X-Photo-Token`. Generate QR images locally. Reject grants issued under an
administrator session, including older links, with `410`.
Revalidate the issuing session, learner, problem, session state and
provider policy before accepting bytes and again after decoding. A replacement
link invalidates the previous link. Identical retries acknowledge one
submission; reuse with different bytes is rejected. Expired links are swept. In
the primary tutor, clear readings continue automatically without computer-side
confirmation. Reference-photo targets use the same scoped upload to derive
distinct practice, never to answer the original. This limited upload permission
supplements the ordinary account sign-in and ownership rules; it does not sign
the phone into a learner account.

### Submission state machine

The [photo processing diagram](FLOWS.md#photo-processing) shows how the
purpose of the photo determines the next stage. Persist the reading and
show it before feedback. Continue automatically when the task-relevant
content is clear. There is no approval gate.

| Input                               | Processing                                              | Result                                  |
| ----------------------------------- | ------------------------------------------------------- | --------------------------------------- |
| Topic or typed material             | Queue activity generation                               | Assigned activity                       |
| Typed work or discussion            | Queue tutoring                                          | Guidance                                |
| Photo of work                       | Interpret, save the reading and queue tutoring          | Guidance on the work                    |
| Photo of a passage or notes         | Interpret, save the text and queue generation           | Activity using the text                 |
| Homework photo                      | Interpret, save the reference and queue generation      | Distinct practice on the same concepts  |
| Any photo with blocking uncertainty | Save the uncertain report and stop automatic processing | Specific clarification or retake advice |

After a rejected reference-photo reading, the learner can discuss the uncertain
report before an activity exists. Accept only owned, versioned text questions in
that capture state and only when a rejected report exists. Pin the report as
explicitly uncertain context, never as verified work or an assignment to solve.
Discussion does not assess learning, accept the reading or start generation.
The learner can retake the photo or explicitly edit its uncertain transcription
as typed material and request practice through the ordinary material flow.
Persist source-reading and source-discussion job stages separately from learner
work. A later clear retake must not reclassify earlier failed or canceled source
discussions as evidence of the learner's work.

The schemas define stored job and status values for these product stages.
Failed/canceled stages preserve accepted work and safe errors. Permitted retries
resume the saved stage within the operation's budget. Reading rejection requires
cleaner/clarified work rather than repeatedly rereading the same unusable photo.
A provider failure never becomes a learner's wrong-answer verdict.
Advertise retry availability only when the job's retry and call budgets, current
activity/version, open session and absence of a conflicting operation permit the
transition. A reading retry also requires an unexpired photo. Tutoring can
retry from a saved reading after the photo expires. The retry endpoint enforces
the same conditions.

The [interrupted request diagram](FLOWS.md#interrupted-requests) covers
receipt recovery. Owned typed and photo requests expose lookup and safe resolution in the
current tab as well as after reload. An ambiguous request remains blocked until
its saved receipt is recovered or server resolution prevents later acceptance.
Current-tab resolution preserves unsent text or the prepared photo; recovering
accepted work clears only its matching submitted draft. The phone companion
keeps its separate upload-token receipt flow.

Poll while the page is visible and reconnect by operation ID. The API supports
looking up individual operations. The current Practice screen refreshes the
owned session and uses operation IDs to stop or retry a response. Browser session
storage may retain only opaque pending command IDs, learner IDs and command
kind, never draft text, photos or authentication tokens. After reload, recover
the owned session/activity/submission receipt without replaying work. Explicit
resolution of an absent receipt runs serially with request acceptance and blocks
delayed acceptance before replacement. Defer app updates while commands are
pending and warn about unsent drafts. Do not rely on mobile background timers
for durable execution.

## 11. Images, mathematical input, and output safety

### Image processing

Accept one JPEG, PNG, WebP, HEIC, or HEIF image per submission. Decode with pinned,
tested `pillow-heif` support where required, then strip metadata and create one
bounded JPEG for preview, private storage, and the provider request [^S37].
Unsupported files receive a clear conversion/retake option. Do not accept PDFs,
SVGs, archives, or arbitrary remote image URLs in version 1.

Uploads allow 8 MiB and 25 million decoded pixels, admitting 24 MP-class phone
images but excluding 48 MP originals. Normalized images are bounded to 2,048
pixels on the longer side. Provider adapters may enforce stricter documented
bounds but must report incompatibility rather than silently clipping work.
Evaluate readability before reducing these defaults.

Authenticate and authorize before accepting the body where feasible; cap size at both gateway and application. Validate file signatures and actual decoding, not just extensions/MIME headers. Use bounded decoding resources, apply orientation, flatten/re-encode to a safe raster format, strip metadata, generate a random storage key, and store outside the web root. A filename is never a filesystem path. Test corrupt, oversized, misleading, and decompression-bomb inputs. These controls follow the threat categories in OWASP's upload guidance. [^S23]

Show the prepared image preview before submission. Avoid detecting or retaining faces, handwriting identity, or location. Do not infer that a photograph contains no personal data merely because obvious names were removed. The provider receives private image bytes through its supported API—not a permanently public object URL.

The picker explicitly accepts JPEG, PNG, WebP, HEIC and HEIF MIME types and
extensions; dragging a single file into the same control uses identical server
validation. Decode HEIC/HEIF on the server before the browser preview. Normalize
to metadata-free JPEG (quality 90, bounded to 5 MiB with quality 85/80 fallback)
and declare JPEG consistently in provider payloads. Do not expand photographs
into large lossless PNG/base64 requests. Display preparation and model-processing
status with accessible text and a reduced-motion-aware spinner.

### Mathematical input for exact checks only

These parser bounds apply to exact-math utilities, not to general tutoring work.
The AI tutor accepts bounded text and photographs across subjects and methods.

Use a deliberately limited parser: bounded signed integer, fraction, decimal, and `x = value` forms appropriate to the template. Define normalization, maximum length, integer bounds, zero-denominator handling, and decimal-to-rational conversion explicitly. Preserve the original entry for feedback. More advanced grammar requires a new task and tests.

Never pass learner/model text to `eval`, `exec`, Python `compile`, a shell, unrestricted `sympify`, or `parse_expr`. SymPy explicitly warns that `parse_expr` uses `eval`; it is not an untrusted-input sandbox. [^S24] SymPy is not required for the bounded exact domain. A later symbolic verifier must build expressions through an allowlisted grammar and bounded constructors.

### Rendered responses

Render restricted Markdown, not raw HTML. Disable raw HTML, external images, and unsafe URL schemes. Keep KaTeX `trust: false`, enforce expansion/size/input limits, and use its accessible HTML+MathML output. The relevant options are documented by KaTeX. [^S25]

Only matched single-line inline formulas with 1–1,000 UTF-16 code units
between dollar signs enter KaTeX. Leave unmatched and oversized spans as text.

Treat instructions in images, learner text, and model responses as untrusted content. The tutor has no filesystem, shell, browser, database tool, MCP integration, or ability to invoke a provider URL named in submitted text. Output text cannot grant permissions. Prompt-injection resilience comes primarily from these boundaries, not a sentence claiming injections are impossible.

## 12. Security, privacy, and minors

### Authentication and authorization

D014 defines first-account creation through a one-use owner setup link. The
unopened link expires after thirty minutes. The browser removes the token from
history and exchanges it in a CSRF-protected request for a signed HttpOnly
cookie. The cookie has SameSite=Strict, Secure on HTTPS, path
`/api/v1/auth/setup`, and an absolute eight-hour expiry. Its signature binds it
to setup and the configured origin. It survives reloads and API restarts with
the same deployment secret, but cannot authenticate ordinary app requests.
Discard the owner token after exchange. Setup checks Origin, CSRF, expiry and
rate limits, and verifies within the account-creation transaction that no
administrator exists. Successful setup creates the account and authenticated
session; setup never resets or adds an account after the first claim. Form
errors leave services running and allow correction. Hash passwords with
maintained Argon2id.

Native startup prints the setup link. The standard Docker API offers a Unix
socket in an owner-only tmpfs directory (700 directory, 600 socket), with no
network route for issuing owner links. The local `docker exec` command checks
the current database and rotates the process-memory token hash/expiry; an
existing administrator permanently closes issuance. `make start` reconnects to
the recognized running Docker API on port 8000 before loading native settings or
starting another database. Explicit alternate environment files, `make dev` and
`make serve` select native startup. While first-account setup is active, including
while the browser holds a setup token or cookie, a waiting PWA update must defer
its refresh action. Once
signup establishes the authenticated session, the normal explicit update action
is available. Before submission, refresh anonymous CSRF so idle forms remain
usable. Success or cancellation clears the setup cookie. Passwords and owner
tokens stay out of browser storage. The Settings page must finish loading when
the post-signup session refresh returns the same identity. Rechecking an
unchanged CSRF token and authenticated state must not invalidate pending
requests. Discard responses from a previous identity, including responses whose
body finishes decoding after the identity changes.

Administrator and learner passwords must contain 3–256 characters on both
loopback HTTP and HTTPS. Do not impose composition rules. T62/D017 amends
D011/T53: existing stored passwords continue to work without a reset. Updates
and restarts preserve stored credentials. This is an explicit household
convenience tradeoff. Keep the explicit operator administrator-reset command for
recovery or voluntary changes, not unauthenticated web account recovery.

D013 defines administrator-managed learner credentials. Passwords follow the
same length policy and Argon2id hashing as the administrator. Login rechecks
the password hash, requested role and enabled/deleted state inside the
session-creation transaction, preventing a concurrent reset or role mismatch
from replacing a session. Password reset
revokes learner sessions. Role-specific sign-in screens list account usernames
through a dedicated name/role-only endpoint. Omit learner IDs, age groups,
account state, credentials, and other management data; exclude disabled, deleted,
and passwordless learners. D017 explicitly permits these sign-in names.
Authenticated administrators can change their own password by verifying the
current password and confirming a policy-valid new password. Success revokes
all previous administrator sessions and issues a replacement for the presenting
browser. Failed changes preserve the current password and sessions. Public
password recovery is not exposed. The CLI cannot create a
second administrator. A learner session cannot become an administrator session by
switching profiles.

Use `HttpOnly`, `SameSite=Lax` or stricter cookies, `Secure` outside loopback development, and an origin-bound CSRF token/header on state-changing requests. Validate `Origin`/host and scope trusted reverse-proxy headers. Restrict CORS to named development origins; production uses same-origin routing. Rate-limit login, uploads, and model operations. Never store cloud credentials or auth tokens in the frontend bundle or localStorage.

### Data boundary and retention

Default to mock/local inference and no telemetry, advertising, session replay, remote fonts, or externally hosted application images. UI labels show where text and photos will be processed before submission. All cloud routes require explicit adult/operator activation; policy must be checked server-side on every operation and before every provider call.

Store normalized photos privately and delete them after processing completes.
Other photos expire after `PHOTO_RETENTION_HOURS` from submission (1–24 hours,
default 24). Explain that this limits later visual review. The worker purges
sessions after `HISTORY_RETENTION_DAYS` since the session's last update
(1–365 days, default 30). Accepting new work or an explicit retry updates
the session clock. Duplicate receipts leave it unchanged. Purge derived
progress when its source learner/history
is deleted unless the adult has explicitly selected a documented separate
retention rule. Do not retain “anonymous” copies by default.

Deletion revokes access and cancels jobs immediately, then deletes active database/storage content through an idempotent purge operation. Late worker results must be discarded. Logs avoid content and credentials; exports are immediate authenticated no-store downloads (D006), and downloaded copies cannot be revoked remotely. Backups have a stated retention window and a restore procedure that reapplies deletion tombstones. Deletion from the application cannot promise immediate removal from provider-side logs or preexisting encrypted backups; document each boundary.

Learner/history purges commit pending opaque image keys in a `photo_deletion`
table before removing their owning records. The worker retries physical deletion
without retaining deleted learning content or losing cleanup references on
restart. A failed file removal must not stop unrelated cleanup or tutoring.
Expired photos cannot be downloaded or sent to a provider even if physical
cleanup is delayed. Worker database/storage failures have bounded retry waits;
single-pass operator commands report failures with a nonzero exit status.

### Provider age and data policies

Meta's hosted API has provider-specific age and data terms. Under D012, the adult
operator selects and attests the audience that their current agreement and
jurisdiction permit; the app displays a disclaimer but does not hard-code a
provider age restriction or certify eligibility. The backend still enforces the
selected audience for every learner request, together with explicit cloud
authorization. A locally hosted Llama model uses its separate model license and
acceptable-use policy and is configured through Ollama or vLLM, not the hosted
`meta` adapter. [^S02][^S46]

Meta documents different Standard and Contributor data-use treatment. Keep Contributor disabled for real learner data. Public source code does not make photos, application logs, environment files, or conversations public data. Non-training promises do not automatically mean zero retention. [^S03]

Bedrock is not a blanket permission for any age or use. Review the chosen model's terms, AWS settings, logging, region, and application obligations. Use workload IAM roles and temporary credentials instead of embedded long-lived keys. [^S26][^S27]

An OpenAI-compatible protocol does not inherit OpenAI's product terms. Each actual provider needs an eligibility record. OpenAI separately publishes under-18 API guidance, including conditions around under-13 personal data; do not treat that as automatic approval for this application's configuration. [^S28]

A public hosted child-facing service requires a separate launch review, including applicable children's privacy obligations. The FTC's COPPA guidance is one relevant US reference; this specification is not a compliance certification. No “COPPA compliant,” “FERPA compliant,” or “safe for every age” badge should be generated from this design alone. [^S29]

### Deployment hardening

Expose only the gateway; keep API/model ports and database files private. Use non-root containers, minimal capabilities, read-only application filesystems where practical, bounded temporary storage, secret mounts, dependency updates, restrictive security headers, and a Content Security Policy compatible with the selected renderer/PWA. Do not expose private FastAPI interactive documentation publicly by default.

Provider endpoints are operator-managed, allowlisted, and immutable to learner requests. Permit named loopback/private endpoints only when deliberately configured for local inference. Block redirect-based endpoint escape, link-local metadata targets, user-info URLs, and arbitrary user-supplied destinations. Published imports use reviewed source destinations; learner/model text cannot choose a retrieval URL.

The tutor should remain an educational tool, not claim to be a human friend or professional, request secrets, or encourage dependency. If a learner raises a serious safety concern, provide a brief appropriate safety response instead of rigidly insisting on math. Do not send automated messages to parents or emergency services. Evaluate these behaviors without claiming that a filter eliminates all risk.

## 13. Testing and model evaluation

### Four different test layers

**Domain/contract tests:** typed activity/readability/guidance output,
acknowledgment of sufficient work, known answer-leak checks, unchanged source
text, Unicode codepoint limits, correct sections, teaching memory tied to its
source and records of help given. Keep exact-arithmetic properties and
hostile-input parser tests as supporting domain checks.

**Integration tests:** real SQLite migrations and constraints on temporary
on-disk databases, authorization across two learners, job leases, worker
crashes, deletion races, configuration policy, and provider request/response
formats. Verify connection settings, lock contention, rollback, and persistence
after reopening. Use independent connections/processes for competing claims and
stale leases even though deployment configures one worker. Fake provider HTTP
responses are acceptable for transport tests, but mocked SQL or in-memory-only
databases do not satisfy transaction/concurrency checks. Exercise private
routes with real administrator and owner sessions, a second learner and an
anonymous client. Verify rejected requests preserve work and grants, including
when a session is revoked during slow processing.

Library checks cover additive migration/rollback, packaged corpus checksums,
literal source preservation, atomic/idempotent import and immutable IDs,
accurate filters/counts/pages, authentication/ownership/CSRF and token expiry,
zero network calls for local browsing/selection, and retention independence
between shared public texts and learner snapshots. Optional subject levels need
validation, persistence, canonical request identity and actual prompt-use checks.

**UI/end-to-end tests:** learner/admin separation, work/discussion/photos, reading
before feedback, guided navigation, request recovery, updates and deletion.
Check cold-entry downloads, offline shell contents and missing-module recovery. Run
the existing Playwright harness locally for release validation; section 16 defines
the separately enabled hosted CI checks. Record separate manual checks on actual
phone Safari/Chrome. Desktop browser emulation is not proof of real-device
camera/HEIC behavior. [^S30]

**Model evaluations:** original or licensed cross-subject activities, source
passages, student misconceptions/revisions and handwritten fixtures with known
readings and explicit quality/failure rubrics. Evaluate an exact provider/model/runtime/prompt/profile combination. Mock responses test software orchestration, not model quality.

### Required acceptance scenarios

[ACCEPTANCE.md](ACCEPTANCE.md) is the current acceptance map. It covers topic
and material generation, unchanged source text, section navigation, automatic
continuation after a clear photo reading, responsive teaching, reference-only
homework, ownership/provider policy, durable recovery and deletion, safe
uploads/rendering and app updates. Keep automated contract evidence separate
from actual-model quality, physical phones/accessibility and private-host
restore acceptance. Historical exact-math fixture identifiers remain in
[implementation history](history/TASKS.md).

### Model evaluation reporting

Track transcription accuracy and handling of uncertainty separately from
final-answer accuracy and teaching quality. Report denominator/sample size,
fixture categories, failures, model/prompt versions, and date. Include false
correction, premature solution disclosure, correct-answer rejection, schema
failure, refusal handling, latency percentiles, token usage, and configured cost
estimate when available.

Start with at least 30 original fixtures across clear, messy, rotated,
ambiguous, and adversarial work; expand before making broad accuracy claims.
Hold back a small set not used to tune prompts. A model-based judge may help
identify failures for review but cannot be the only authority; exact checks and
adult review of rubric-scored examples remain necessary. Report measured
results, not aspirational numbers or an invented “99% accurate” badge.

Functional/security acceptance scenarios must all pass. For model rollout, the adult maintainer reviews every error in the initial evaluation set and records whether the intended use is acceptable. A small passing fixture set is not proof of general tutoring reliability or improved learning.

## 14. Repository and agent instructions

### Current implementation

The source layout is [apps/api/src/math_tutor](../apps/api/src/math_tutor) and
[apps/web/src](../apps/web/src), with generated public contracts in
[contracts/openapi.json](../contracts/openapi.json). The [README](../README.md)
and [TASKS.md](TASKS.md) record supported features, commands and current work. Create
modules only when they have behavior; a planned architecture does not justify
empty production stubs.

The root [Python manifest](../pyproject.toml), [lockfile](../uv.lock) and
`.python-version` own one Python 3.15 environment for application and development
tools. Use the root Make targets; keep package source under `apps/api/src`.
[D016](DECISIONS.md#d016--one-python-project-and-runtime-2026-10-17) records the
consolidation. Verify validator support against the installed distribution
metadata and real CLI on each Python upgrade.

[AGENTS.md](../AGENTS.md) defines repository working instructions and the
[implementation skill](../.agents/skills/implement-task/SKILL.md) defines the
task workflow. Prefer one current implementation; do not add legacy
compatibility shims or development-schema bridges without a maintainer request
(D005).

Agents apply root and applicable nested instructions, loading task context and
referenced contracts as the requested change needs them. Persistent instructions
hold durable project constraints; skills hold scoped workflows and load supporting
references only when relevant. Canonical repository skills live under
`.agents/skills`; clients without automatic discovery must be directed to the
relevant file. Keep one instruction source rather than competing copies. These
files do not create runtime agents or grant application permissions.

Scale planning and verification to affected behavior. For documentation-only changes,
use `make docs-check` and verify changed claims against their sources. Existing Make,
commit-hook and release gates remain authoritative. Authorized local work with
disposable synthetic fixtures needs no additional approval; authorization for
publication, deployment or live inference remains specific to the requested task.

Record commands actually run, failures and provider tests not run. Never remove
assertions, weaken policy or rewrite requirements to conceal a failure. Assign
non-overlapping edits and one owner for shared lockfiles, generated outputs and
publication. Serialize builds with integration and browser tests using the same
`apps/web/dist`. The authorization and private-data rules in AGENTS apply to
every task.

## 15. Implementation roadmap

[TASKS.md](TASKS.md) tracks the current queue. Each task names bounded scope,
affected contracts, required checks and concrete exit evidence. Completed
T00–T44 contracts and dated results are in
[implementation history](history/TASKS.md); [DECISIONS.md](DECISIONS.md) records
architecture and product supersession. Current requirements are in the relevant
sections above, rather than parallel task-specific workflows.

[ACCEPTANCE.md](ACCEPTANCE.md) tracks the remaining checks of actual-model
teaching, physical devices, accessibility and private-host recovery. Mock
results, connection probes and desktop emulation cannot complete those checks.
Optional browser-model measurements and AWS hosting are separate work.

## 16. Development and release commands

The [Makefile](../Makefile) is authoritative; the
[README command table](../README.md#commands-and-verification) explains
supported entry points. [RUNBOOK.md](RUNBOOK.md) documents native/container
migration, backup and restore sequences; [PHONE_SETUP.md](PHONE_SETUP.md)
documents private HTTPS setup. Use `make bootstrap` then `make start` for the
current native entry path. First-account creation uses the private browser setup
link. The interactive `make admin` command can also create the first account
or reset the password of the existing administrator.

Targets must run real checks or behavior and report unmet prerequisites. Do not
add fake-success placeholders. Bootstrap/startup must not download models, accept
licenses, open firewall ports, call live providers or overwrite private settings
without authorization. Live evaluations, deployments and publication remain
explicit opt-in actions.

### CI requirements

Validation is local-first to avoid repeating expensive work on GitHub runners.
Automatic push/pull-request CI runs locked installation, repository file hygiene,
`make check` (locks, lint/format, types, unit/component tests, builds, generated
contracts, local documentation links, skill metadata, credential scan and
infrastructure validation), the SQLite runtime
probe and dependency audits. Its success attests only to that scope. A new
automatic run may supersede a previous run on its ref. Keep explicitly
dispatched validations independent of that cancellation group.

Full application release validation remains required: `make verify-local` runs
file hygiene, source gates, on-disk SQLite integration tests, the complete
desktop/mobile Playwright suite, mock evaluations and dependency audits locally.
Keep routine validation reports outside tracked evaluation snapshots.
Browser fixture launchers must isolate setup authority, provider configuration,
retention and storage from operator settings before starting migrations or services.
Record actual outcomes for the candidate revision in TASKS. Keep every ownership,
authentication, retention, photo and recovery assertion; local execution does not
waive coverage. Check the embedded SQLite runtime without a database service
container. Make scan failures actionable and any temporary exception documented
with an owner and expiration.

GitHub's integration/browser/evaluation and container jobs run only after an
explicit `workflow_dispatch` with the boolean `full_validation` input enabled;
its default is false. They remain available for an independent hosted check,
without running on ordinary pushes or pull requests. No self-hosted runner is
required.

GitHub Actions should have minimal permissions, pinned verified full commit SHAs for third-party actions, bounded artifact retention, and no provider secrets in fork pull-request jobs. Do not execute untrusted pull-request code with a privileged `pull_request_target` workflow. GitHub's security guidance explains the immutable action-pinning requirement. [^S35]

Release builds additionally generate a software bill of materials, scan container
images, record image digests, and publish only after authorization. These checks
can run locally against the exact candidate image; the manually enabled hosted
package job offers the same independent verification. Local and hosted tests use
synthetic fixtures and mock providers; live evaluations remain separate opt-in
actions. No fake badges, placeholder success scripts, or CI commands that swallow
errors with `|| true`.

## 17. Hosting runbooks

### Local computer or home server

Native operation runs the application directly; Compose runs one API and one
worker on the same host. Both use the same private local data directory for
SQLite and its sidecars, outside container layers. There is no database service.
A separately configured private HTTPS gateway proxies the loopback application
for phone access; keep API and model ports private. Ollama/vLLM can run on the
host or another explicitly configured private machine. Follow PHONE_SETUP for
trusted HTTPS and authentication without public router port forwarding.

The server must remain awake and reachable while the phone uses it. Offline Internet can still permit local-network tutoring, but losing the LAN connection or stopping the server removes that capability. A plain public GitHub Pages deployment cannot host this Python backend and writable database; at most it can serve a static synthetic demo or a later browser-only mode.

### Hosted web application

Reuse the same image and single-host application layout. Terminate TLS at the gateway, keep API/model endpoints and database files private, use persistent local storage, and execute migrations as a separate controlled deployment step with writes stopped. Do not place SQLite on a shared network filesystem or scale application replicas across hosts. Provide backup and restore tests before real learner use. Do not use ephemeral container filesystems as permanent database or image storage.

### AWS: inference and hosting are independent

**Bedrock inference can be used while the app stays local.** This requires only the Bedrock adapter, appropriate region/model access, and credentials obtained through the AWS SDK's supported mechanisms. [^S08][^S26]

For later AWS application hosting, use one EC2 host with persistent encrypted EBS storage and the same gateway/API/worker layout. SQLite remains on a local filesystem on the attached volume. Serve frontend assets and terminate HTTPS at the gateway to preserve same-origin behavior. Use private S3 for retained objects/backups when introduced, Secrets Manager for secrets, and instance-role access to permitted services. Define volume retention and explicit remount/restore steps before replacing the host. This reference design provides neither horizontal scaling nor automatic failover. [^S45]

Use CloudFormation for the initial infrastructure template to avoid adding another provisioning language/toolchain. Validate templates without applying them. The deployment guide must discuss recurring costs—including the instance, EBS, public addressing/egress, object storage, secrets, logs, backups, and model requests where used—without inventing current prices. Do not provision this stack automatically.

A self-managed GPU endpoint is a separate optional compute decision; the application host does not imply GPU capacity. Use instance IAM roles, private buckets, scoped permissions, encrypted storage, limited logs, budget alarms, and explicit model/inference-profile regions. Cross-region routing requires a documented data-boundary decision. Keep prompts/images out of model-invocation logging unless explicitly approved for a narrowly scoped diagnostic.

Storage adapters must support local private files first and S3 in the AWS phase.
The rest of the application refers to opaque storage keys, not provider-specific
URLs. Create consistent database backups through SQLite's backup API or a
documented procedure with writes stopped; copying only a live WAL database's
main file is invalid. Restore tests cover database integrity, foreign keys,
retained objects, configuration, and deletion tombstones. [^S44]

## 18. Definition of done and public presentation

A version-1 release is ready only when a clean clone can run the mock demo
without paid accounts, the main workflow and failure paths pass their checks,
privacy boundaries are enforced, and each claimed provider has an honest status
record. An adapter may be labeled “implemented; contract-tested; live test
pending,” but not “fully verified.”

The public README must describe current behavior, tested setup, provider
verification limits and the license. Screenshots or recordings use original
synthetic data and do not substitute for acceptance evidence. Mark research and
unverified quality honestly.

Contributor documentation should explain when photo readings continue or need
clarification, flexible teaching based on supplied material, optional exact
checks, learner ownership, no silent cloud fallback and recovery from interrupted
work.
Disclose AI-assisted implementation while describing the human specification and
evaluation work honestly. Code volume is not the project's main evidence of
quality.

Target WCAG 2.2 AA, but do not claim conformance before an audit. Test visible labels, keyboard operation, focus management, zoom, non-color-only status, accessible mathematics, and reduced motion. Automated accessibility checks help but do not replace manual review. [^S36]

Do not commit real learner data, employer code, private documents, model
weights, credentials, or copied workbook pages. Every public fixture records its
source and permission to use it in `evals/MANIFEST.md`. The project uses MIT
(D006); document separate licenses for dependencies, public reading sources and
model downloads.

## 19. Maintainer decisions and non-goals

[DECISIONS.md](DECISIONS.md) records why the current choices were made and
labels superseded history. D004 defines single-host SQLite deployment limits;
D005 defines pre-production hard cutovers; D009 establishes the multi-subject
tutor; D010–D014 define connection management, audience policy and account
setup. D017 updates sign-in names and password policy, D018 defines private
practice authority and D019 covers the public shell budget. D001's October 11
refresh and [December 19 amendment](DECISIONS.md#d001-build-backend-compatibility-2026-12-19)
define minimum dependency requirements and the bounded build backend exception.

Public signup or multi-tenant hosting, a database-engine change, autonomous tools,
and a native application require a separate documented need and decision. Product
preferences cannot alter provider, permission, privacy or safety boundaries.

## 20. Research references

Official project/vendor sources were checked through **September 7, 2026**. These
references support external facts; the architecture, defaults, limits, and
acceptance gates above are project design decisions. Version numbers and terms can
change. Recheck them when implementing or deploying, and record any changes rather
than silently substituting remembered APIs. Meta's current terms page requires an
authenticated session, so the operator must read the agreement applying to their
account before use.

[^S01]: **Meta API quickstart:** [API base and model configuration](https://ai.developer.meta.com/docs/quickstart/).

[^S02]: **Meta hosted API terms:** [official terms](https://llama.developer.meta.com/legal/terms-of-service).

[^S03]: **Meta model/data tiers:** [Models](https://ai.developer.meta.com/docs/models/).

[^S04]: **Ollama vision:** [Image-input documentation](https://docs.ollama.com/capabilities/vision).

[^S05]: **Ollama schemas and compatibility:** [Structured outputs](https://docs.ollama.com/capabilities/structured-outputs); [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility).

[^S06]: **vLLM serving:** [Official documentation](https://docs.vllm.ai/).

[^S07]: **Qwen/runtime distinction:** [Qwen3.8-27B publisher model card](https://huggingface.co/Qwen/Qwen3.8-27B); [vLLM recipe and verification scope](https://recipes.vllm.ai/Qwen/Qwen3.8-27B).

[^S08]: **AWS Bedrock:** [Converse API reference](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html).

[^S09]: **AWS structured output:** [Supported models/endpoints and JSON schema behavior](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html).

[^S10]: **Browser camera:** [MDN getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia); [secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts).

[^S11]: **PWA:** [MDN service-worker setup/security](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers); [Vite PWA guide](https://vite-pwa-org.netlify.app/guide/).

[^S12]: **Browser inference:** [WebLLM documentation](https://webllm.mlc.ai/docs/).

[^S13]: **Browser model execution:** [Transformers.js](https://huggingface.co/docs/transformers.js/en/index); [WebGPU guide](https://huggingface.co/docs/transformers.js/en/guides/webgpu).

[^S14]: **React:** [Version documentation](https://react.dev/versions).

[^S15]: **Node:** [Release support table](https://nodejs.org/en/about/previous-releases).

[^S16]: **Vite:** [Vite 8 announcement](https://vite.dev/blog/announcing-vite8); [Vite 8.1](https://vite.dev/blog/announcing-vite8-1).

[^S17]: **TypeScript:** [TypeScript 6 release notes](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-6-0.html).

[^S19]: **Tailwind:** [Vite installation](https://tailwindcss.com/docs/installation/using-vite).

[^S20]: **FastAPI:** [Background tasks and caveat](https://fastapi.tiangolo.com/tutorial/background-tasks/).

[^S21]: **SQLite:** [WAL operation and same-host limits](https://sqlite.org/wal.html).

[^S22]: **uv:** [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/).

[^S23]: **OWASP:** [File upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html); [REST security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

[^S24]: **SymPy:** [Parsing security warning](https://docs.sympy.org/latest/modules/parsing.html).

[^S25]: **KaTeX:** [Rendering, trust, and resource-limit options](https://katex.org/docs/options).

[^S26]: **AWS credentials:** [Boto3 credential chain](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html); [IAM best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

[^S27]: **AWS data boundary:** [Bedrock data protection](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html).

[^S28]: **OpenAI minors:** [Under-18 API guidance](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance).

[^S29]: **FTC:** [COPPA frequently asked questions](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions).

[^S30]: **Playwright:** [CI setup](https://playwright.dev/docs/ci-intro).

[^S35]: **GitHub Actions:** [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

[^S36]: **Accessibility:** [WCAG 2.2](https://www.w3.org/TR/WCAG22/).

[^S37]: **HEIF support:** [pillow-heif documentation](https://pillow-heif.readthedocs.io/).

[^S38]: **Meta structured output:** [Schema configuration](https://ai.developer.meta.com/docs/features/structured-output/).

[^S39]: **Meta image messages:** [Image understanding](https://dev.meta.ai/docs/image-understanding/).

[^S40]: **Ollama native chat:** [Chat API schema](https://docs.ollama.com/api/chat).

[^S41]: **SQLite persistence:** [SQLAlchemy dialect and transaction control](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html); [foreign keys](https://sqlite.org/foreignkeys.html).

[^S42]: **SQLite transactions:** [Transaction behavior](https://sqlite.org/lang_transaction.html); [appropriate uses](https://sqlite.org/whentouse.html).

[^S43]: **Alembic:** [Batch migrations and constraints](https://alembic.sqlalchemy.org/en/latest/batch.html).

[^S44]: **SQLite recovery:** [Online backup API](https://sqlite.org/backup.html).

[^S45]: **AWS persistent storage:** [Amazon EBS volumes](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes.html).

[^S46]: **Locally hosted Llama:** Meta's [Llama 4 Community License](https://github.com/meta-llama/llama-models/blob/main/models/llama4/LICENSE) and [Acceptable Use Policy](https://github.com/meta-llama/llama-models/blob/main/models/llama4/USE_POLICY.md).
