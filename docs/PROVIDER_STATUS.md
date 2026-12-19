# Provider implementation and verification

This guide describes adapter support, connection setup and test limits. Check
current selections in the installation's **Settings**; [TASKS](TASKS.md) records
the last observed deployment.

Repository checks do not refresh live connection tests or provider agreements.
[T84](TASKS.md#t84--publish-and-privately-deploy-the-learning-workbench-2026-10-29)
records the last private deployment. Later source checks, including
[T91](TASKS.md#t91--learner-authorization-and-frontend-performance-2026-12-19),
used synthetic data. Historical selections and test results do not establish
current eligibility, test freshness or teaching quality for a chosen installation.

Every live adapter is implemented and tested against its request and response
contracts. Live verification is still pending for the exact model, runtime and
account the operator chooses. A passing connection test shows that the server
responds in the required format. Teaching, handwriting quality and permission to
use the provider with the intended audience need separate review.

| Adapter    | Implemented protocol                                                                              | Automated evidence                                                             | Live status                                                              |
| ---------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| Mock       | Labeled synthetic activities/feedback and one recognized public test image; other images rejected | Worker, schema, automatic clear reading, rejection and fixture tests           | No model; does not measure image-reading or teaching quality             |
| Meta Spark | Bounded Chat Completions messages/image data URI, structured JSON                                 | Request/response structure, errors, cloud permission and audience restrictions | Pending exact approved model/account and current provider contract check |
| Ollama     | Native `/api/chat`, separate system message, base64 image, `format` schema                        | Text/image mapping and typed error contracts                                   | Pending exact installed model/runtime                                    |
| vLLM       | `/chat/completions`, content image blocks and JSON schema response format                         | Capability and compatible transport contracts                                  | Pending exact served model/runtime/template                              |
| Compatible | Bounded Chat Completions endpoint, explicit native or JSON-prompt mode                            | Strict payload, malformed/refusal/429/timeout handling                         | Pending verification of the selected endpoint's behavior                 |
| Bedrock    | boto3 Converse content blocks, system, image bytes, output schema                                 | SDK Stubber with locked boto3 schema; no static keys                           | Pending approved region/model/profile and IAM access                     |

The implementation uses documented
[Ollama chat](https://docs.ollama.com/api/chat),
[vLLM structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/),
[Bedrock Converse](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html),
and [Bedrock JSON schema](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_JsonSchemaDefinition.html).
Meta's official developer structured-output documentation required authenticated
access during review. Check the deployed API's exact request and response format
against the operator's current documentation before enabling it. The disabled
example does not verify an endpoint or model.

## Test and select the tutor and photo reader

The [model selection diagram](FLOWS.md#model-selection-and-routing) follows
one role from saving a connection to checking permission on a practice call.

1. In the administrator app, open **Settings → Models** and select
   Ollama, vLLM, a compatible API, or Meta. Enter the exact installed/approved
   model ID and endpoint, and an API key if required. Review model/provider terms,
   intended audience and data handling. Set image support and context limits to
   match the model. A text-only connection cannot receive images. Saving sends
   no model request and leaves the selected connection IDs in place. Editing
   a selected connection can interrupt learner access until reactivation.
2. Open **Data & privacy** in Settings. These installation-wide limits apply
   in addition to each connection's limits. Enable cloud processing only
   deliberately. Adult-only connections require an adults-only app audience and an
   adult learner. For mixed-age connections, the operator must separately confirm
   that the provider's terms permit the intended use.
   Meta-hosted connections display a provider-specific age/data disclaimer but
   do not impose a provider-specific audience value. Explicit deployment
   `ALLOW_CLOUD_INFERENCE` and `APP_AUDIENCE` values lock their UI controls; absent
   values allow saved Settings policy, defaulting to cloud off and mixed ages.
   The app never falls back from a local connection to a cloud provider.
3. In **Models**, choose **Test tutor** or **Test photo reader** on the saved
   connection and authorize a synthetic test for each required role. The API
   and worker see saved changes without restarting.
   The tutor test makes up to two calls, checking activity generation and
   feedback. The live photo test makes one call. It requires the synthetic
   fraction `1/2` after trimming whitespace, `quality=clear`, confidence of at
   least 0.85 and no rejection reason. The reader may note incidental uncertainty.
   Each request has up to 90 seconds, with a 180-second overall test deadline
   and no automatic retry. Incomplete responses may still be billed.
   A passing test lasts seven days unless the connection, capabilities,
   browser-managed key or test version changes. A policy change can block
   use even with a passing test. The tests use tutor v4 and photo reader v2,
   separate from the practice prompt versions.
4. Review where the tested connection will process data. Check the authorization
   box, then choose **Use as tutor** or **Use as photo reader**. Verify both
   connections and models in the summary. Each action updates one role's
   selection and rejects a stale selection for that role. When editing a
   shared connection, [check its approval scope](#editing-a-selected-connection).
   This app-wide selection changes future learner work. Record exact runtime,
   model, configuration and prompt versions, date, sample counts, failures,
   latency, token usage and human review.
   A failed local connection never invokes an alternate provider.

Start Ollama/vLLM separately; the app neither installs nor starts models. Use the
exact model ID reported by that server. Typical local endpoint addresses are:

| Model server on the app host | Native app                 | Docker app                            |
| ---------------------------- | -------------------------- | ------------------------------------- |
| Ollama                       | `http://127.0.0.1:11434`   | `http://host.docker.internal:11434`   |
| vLLM example                 | `http://127.0.0.1:8081/v1` | `http://host.docker.internal:8081/v1` |

Use a separate port from the app's 8000. Compose maps `host.docker.internal` to
the Linux host gateway for both API and worker; the model must listen on a private
host interface reachable from the Docker bridge. A loopback-only listener is not
reachable through that alias. Restrict the model port with the host firewall.
Phones connect only to the app's HTTPS gateway.

### Editing a selected connection

Keys saved in Settings are encrypted in the private SQLite database and never
returned in responses, errors or learner exports. Edit a connection to keep, replace or
remove its key. Changing the endpoint cannot silently reuse the old credential.
Configuration or key changes in Settings invalidate prior tests. Retest each
intended role, approve the connection and check both selections in **Models**
before learner use. Saving an unchanged form preserves tests and approval.
If the deployment secret changes, replace unreadable keys in Settings and retest.
Keep the secret separate from the database backup (D010).

**Shared connection limitation.** Tests and route selections are per role,
but the [activation handler](../apps/api/src/math_tutor/api/providers.py)
stores approval on the connection. If both roles already use the same edited
connection, reactivating either one can resume **both** once their respective
tests pass. This falls short of the
[per-role approval requirement](SPECIFICATION.md#primary-screens).
If the changed model should receive only one kind of work, move the other
role to a different approved connection before reactivation.

### Limits and diagnostics

**Advanced connection options** separates the model's context limit from **Model
response limit**, which defaults to 16,384 output tokens. The response limit
applies to connection tests and practice, including photo reading; match both
limits to the actual model and server. Meta connections also support **Thinking
effort**: Provider default, Minimal, Low, Medium, High and Xhigh. Provider default
omits the parameter. Thinking can consume output tokens and increase time and cost;
the choice applies to both tests and practice. After changing these settings,
save, retest and check both selections again. Other adapters omit this parameter.

Connection tests retain safe diagnostics across reloads: stage, failure phase,
code, completion reason, HTTP status, duration, requests started, thinking effort
and output limit. SQLite retains up to 20 records per connection for seven days;
the UI displays the latest 10. They contain no prompts, responses, images or keys.
Practice call records may also retain reported token and reasoning-token counts,
without raw reasoning. Activity difficulty is a separate learner control.

### File-managed connections

Advanced operators can set `PROVIDER_CONFIG` to a reviewed private file based on
[providers.example.yaml](../config/providers.example.yaml). These connections
appear read-only in Settings. The API and worker reload the file when resolving
configuration. Replace the file atomically so neither process reads a partially
saved file, then retest affected roles. Restart the processes or recreate
containers when changing environment variables, mounted
paths or environment-supplied credentials. Retest after rotating a key in the
environment, even if Settings still shows a passing test. The
[test fingerprint](../apps/api/src/math_tutor/providers.py) includes the
environment variable name and credential revision but cannot detect a change
to the variable's value alone. Bedrock uses this file-managed path
with workload IAM credentials. File-managed and browser-managed identifiers must
not collide. Saved role selections override the file's `routes`.
See [RUNBOOK](RUNBOOK.md#container-package) for container mounts.

### Practice calls

Select a **tutor** and a **photo reader** (`vision`) for photo-based practice.
They may use the same model or separate models. Connection tests check communication,
the current activity/feedback/reading formats and the known test photo's reading.
Teaching and general handwriting quality need review in the app using
[TUTOR_EVALUATION](TUTOR_EVALUATION.md) before claiming those tasks work well on
your model. Increase the configured context limit to match your
actual server when needed; the app rejects over-budget work rather than silently
clipping a paragraph or switching providers.

A cloud tutor receives transcribed photo text even when the photo reader is
local. Selecting a local photo reader alone does not keep the whole conversation
local.

The request budget is at most six calls per operation, with no hidden SDK retries
and no automatic schema repair. Live calls have a 90-second total deadline in a
short-lived child process, plus up to 2.1 seconds to stop it and collect its exit
status (D008). This cannot
cancel inference already accepted by a remote provider. Visible errors are
sanitized. Model-call records contain safe status and usage information, without raw prompts,
photos, endpoint credentials or model response bodies. Prices are not hardcoded;
cost is unknown unless externally assessed from current provider billing.

## Synthetic evaluation

Use [TUTOR_EVALUATION](TUTOR_EVALUATION.md) for the fixture suites, opt-in live
commands, call budgets and human-review procedure. Live rehearsals require
separate maintainer authorization and may be billed. Historical Muse CLI
rehearsals used additional system context and bypassed the app's HTTP adapters
and browser/worker loop; see [implementation history](history/TASKS.md).

The lower-level math/vision evaluator remains an
[adapter diagnostic](TUTOR_EVALUATION.md#adapter-diagnostic). It uses the current
reading/feedback schemas with `adapter-diagnostic-v2` prompts, independent of the
application's teaching context. `make eval-live PROVIDER=YOUR_CONFIGURED_ID`
permits at most three synthetic text calls. The vision CLI permits 1–30 rendered
image calls and has a [PNG/JPEG mismatch](TUTOR_EVALUATION.md#adapter-diagnostic)
for Chat Completions and Bedrock. Its reports require human review and do not
establish teaching or handwriting quality.

The browser-model prototype is not exposed in the current app. Its modules and
runtime/model hashes remain under `apps/web/src`, including
`research-manifest.json`; no device measurements or model downloads are recorded.
Any future experiment must preserve explicit download consent and the evaluation,
unload and cache-delete controls. See the
[optional acceptance checks](ACCEPTANCE.md#optional-research-and-hosting).
