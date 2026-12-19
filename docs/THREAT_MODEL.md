# Threat model and operating limits

The app supports one private household per deployment. The host owner and adult
administrator are trusted with managed learner data. Internet clients, learner
text, model output, and uploaded files are untrusted. Multi-tenant isolation and
regulatory certification are outside the supported scope.
[SPECIFICATION](SPECIFICATION.md#12-security-privacy-and-minors) defines the
requirements; [ACCEPTANCE](ACCEPTANCE.md) tracks unfinished release checks.

This model was reconciled with public source and recorded release evidence on
October 29, 2026. The controls below describe implemented boundaries and existing
tests, not a new penetration test or guarantee against arbitrary model output.
[TASKS](TASKS.md) distinguishes T84's private release from later source and
package checks. The December 19, 2026 review covered practice authorization,
phone links, public asset caching, provider approval and operating limits.

| Boundary              | Enforcement and evidence                                                                                                                                                                                                                      |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Browser identity      | Argon2id password hashes, hashed random session tokens, 24-hour revocable sessions, HttpOnly session cookies, CSRF and configured Host/Origin checks. No authentication tokens in localStorage or sessionStorage.                             |
| First-account owner   | Native launcher or private Docker owner socket issues a one-use link. Exchange grants a setup-only HttpOnly cookie. The final write transaction rechecks setup authority and the absence of an administrator.                                 |
| Password requirements | Administrator and learner passwords use 3–256 characters on HTTP and HTTPS; existing passwords of at least three characters remain valid when enabling HTTPS, without an automatic reset (D017/T62 amends D011)                               |
| Learner sign-in       | Sign-in lists eligible usernames and roles before authentication (D017). It omits IDs, age groups and learner work. The administrator creates learner accounts and resets passwords.                                                          |
| Learner ownership     | Backend checks the signed-in learner's ownership on every practice/photo/operation route; two-learner isolation tests                                                                                                                         |
| Private answers       | Separate public response schemas omit hidden answers, seeds and private parameters; AI generation returns an activity, not a solution key                                                                                                     |
| Untrusted math        | Bounded ASCII parser and Fraction arithmetic; no eval, SymPy parser, code execution or tools                                                                                                                                                  |
| Model authority       | Typed output permits flexible conceptual/reasoning guidance but not permission changes or verified grades; server controls persisted state changes                                                                                            |
| Teaching evidence     | Backend links observations to owned activities/submissions and records help given; teaching memory uses current evidence from the same source, excludes future sections and observations from old prompts; no mastery claim                   |
| Homework references   | Accept reference material separately from student responses; generate distinct analogous practice, exclude original assignments from later tutoring context; actual answer-leak resistance needs model evaluation                             |
| Photo interpretation  | Persist and display reading before feedback; automatically continue clear readings; ask for clarification when uncertainty prevents useful feedback; no approval gate; confidence is reported by the model, not measured accuracy             |
| Provider egress       | Operator-managed routes, cloud/audience/capability checks, role tests and validated destinations. Live calls run in bounded child processes. HTTP adapters disable redirects and automatic provider fallback (D008).                          |
| Image upload          | Authenticate before decoding; limit upload size/pixels; accept raster formats only; decode/normalize, remove metadata and use random private storage keys                                                                                     |
| Browser rendering     | Escaped text, restricted markdown and KaTeX with trust disabled, CSP, no remote images or raw HTML; public-only service-worker cache                                                                                                          |
| Source fidelity       | Reading material and quotations display unchanged; request-size limits allow the permitted Unicode text; saved source offsets exclude future sections from guided model context                                                               |
| Published sources     | Local browsing and selection use verified texts in SQLite without external network requests. Live NASA imports use a fixed feed and recheck authentication and ownership after fetching. Learner and model text cannot choose retrieval URLs. |
| Worker recovery       | Short `BEGIN IMMEDIATE` transactions for job claims, lease-token completion checks, six-call budget, saved generation/reading/tutoring stages and one visible result despite retries                                                          |
| Interrupted requests  | Browser session storage holds only request/learner IDs and request kind; receipt lookup enforces ownership, and resolution runs serially with acceptance; no work replay or stored authentication token                                       |
| Deletion              | Immediate revocation/cancel, late-result discard, deletion journal with no learner content reapplied on restore                                                                                                                               |
| Repository            | Private-path/key/token checks, locked dependency audits, no credentials or live learner fixtures                                                                                                                                              |

Administrators can manage credentials and obtain audited exports. Private
practice requires both a learner session and ownership. Code splitting has
no authorization role. Public assets can be downloaded directly. API responses
remain uncached. Session checks after decoding and source retrieval protect
against concurrent revocation. These controls establish account authority
only. Shared credentials, resets and delegated links preclude proof of human
authorship. Existing records retain their original attribution limits
([D018](DECISIONS.md#d018--learner-authority-for-private-practice-2026-12-19)).

Keep phone QR links private. Only a live learner issuer can authorize the
capability. Earlier administrator-issued links fail closed. An unused link
discloses the current activity text and processing destinations and permits
photo preview and one submission.
The receipt omits the text, interpretation and feedback. The link never grants
account or history access.

**Shared provider approval.** Live capability tests are per role and expire after
seven days. A browser-managed connection has one approval flag. If both
roles already use that connection, editing it and retesting both roles can
make both available after activating just one. This falls short of the
[independent role authorization requirement](SPECIFICATION.md#3-learner-experience-and-customization).
See the [verified limitation](SPECIFICATION.md#capability-and-policy-routing)
and [connection setup](PROVIDER_STATUS.md#editing-a-selected-connection).

Host files use private permissions and should reside on an encrypted local
volume. The three-character password minimum favors convenience and does not
provide strong password protection. Keep setup links private. An unexpired link
can be exchanged once for an HttpOnly setup cookie with an absolute eight-hour
lifetime. The signature binds the cookie to setup and the configured origin. It
survives API restart with the same secret and cannot authenticate normal app
requests. Renewing a link replaces the unopened token; it leaves an existing
browser setup cookie valid. Account creation closes all setup access. Docker
link issuance requires the owner-only Unix socket through `docker exec`; no HTTP
route issues links. App updates wait until signup finishes before offering a
refresh. Setup never authorizes recovery of an existing account. SQLite does not
encrypt itself. Backups use authenticated encryption with a separate passphrase;
losing the passphrase loses recovery. Preserve the current deletion ledger
separately from old archives. Operator settings/secrets require their own secure
recovery process.

Image access and new vision calls enforce the photo retention deadline even if
storage cleanup is unavailable. Learner/history deletion records pending image
keys in the same transaction as its database purge. The worker retries physical
deletion after storage recovers; pending keys contain no learner text or
identity. Temporary filesystem/database errors produce warnings without private
content and worker retries with enforced limits, without resetting job leases or
provider-call budgets.

The primary tutor provides model-based reasoning guidance across subjects. It is
not an independently verified grade, a proof of mastery, or a guarantee of
factual correctness. A reading marked clear with high confidence can still be
wrong; the student can point out the error or resubmit. The tutor must not guess
unreadable work to produce a solution. The no-homework-answers policy uses
source separation, instructions and bounded output checks. These do not prove
that arbitrary model text can never disclose an answer. Human review of
actual-model failures is required; mock success is not evidence of robust
anti-cheating or handwriting accuracy. Live providers need a reviewed
eligibility/privacy record for the intended audience. The [HTTP adapter](../apps/api/src/math_tutor/adapters/providers/transports.py)
checks every resolved address for a local route and connects only to a
validated address. A private address alone cannot establish what an endpoint
does with learner work. Review endpoint ownership and apply host egress
controls where required.

Rate limits are process-local and reset on restart, which matches one API
process. JSON body caps are 16 KiB by default, 256 KiB for submitted work and 1
MiB for tutor session/activity creation. The larger caps accommodate JSON
escaping of learner work and source passages. Images are capped at
8 MiB and 25 million pixels. Normalization produces a metadata-free JPEG of at
most 5 MiB and 2,048 pixels on the longer side. The server limits the
validated model payload to 256 KiB. Live calls have a 90-second deadline
plus up to 2.1 seconds of child-process cleanup.
Operations allow six calls and six claims. Job leases last 120 seconds.
Readiness heartbeats do not extend them. Resource limits reduce abuse.
The deployment still requires authenticated private access.

[ACCEPTANCE](ACCEPTANCE.md) tracks the remaining physical-device, accessibility,
actual-model and private-host recovery checks. AWS account/cost review and
browser-model measurements apply only if those optional phases are pursued.
Automated checks do not establish WCAG conformance, penetration-test coverage,
multi-host availability or production readiness.
