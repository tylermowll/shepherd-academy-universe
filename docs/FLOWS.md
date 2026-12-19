# App flows

These diagrams describe the current source in private mode. The
[last recorded deployment](HANDOFF.md) predates some of these changes.

| What do you want to do? | Follow the flow                                                                                                                                              |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Use the tutor           | [Practice and History](#practice-and-history) · [Read a text](#reading-and-discussion) · [Send a photo](#photo-processing) · [Use a phone](#phone-companion) |
| Set up the household    | [First run](#first-time-setup) · [Sign in or switch accounts](#sign-in-and-account-switching) · [Choose models](#model-selection-and-routing)                |
| Understand the server   | [Architecture](#system-architecture) · [Background jobs](#background-jobs) · [Missing receipt](#interrupted-requests)                                        |
| Manage saved work       | [Retention and deletion](#data-lifecycle) · [Backup and restore](#backup-and-restore)                                                                        |

## Practice and History

Choose a goal in **Practice**, enter a topic and add any requested material,
then select **Start learning**. A source photo adds a [photo step](#photo-processing)
before the first activity. Once the activity is ready, you decide how to proceed.

```mermaid
flowchart TD
    accTitle: Working through a learning session
    accDescr: A new session or an open session from History leads to the activity. Send work or ask for help, choose the next activity, or finish. Finished sessions reopen for review.
    Start["Start learning"] -->|Activity ready| Current["Current activity"]
    History["History"] -->|Continue session| Current
    Current -->|Send| Reply["Tutor guidance"]
    Reply -->|Revise| Current
    Current -->|Next activity| Generate["Generate a new activity"]
    Generate --> Current
    Current -->|Finish session| Review["Session recap"]
    History -->|Review session| Review
```

- **Send** submits text. **Attach photo** adds work on paper. **Help** offers
  a hint, an explanation or a different example.
- **Next activity options** lets you ask for an easier or harder activity.
  You can move on or finish without a passing grade. Wait for pending work
  and send or clear the draft first.
- **History** lists the 100 most recently started sessions still on file.
  **Continue session** returns to the saved state, which can include pending
  work or a missing source photo. **Review session** opens the recap of a
  finished session. Finishing makes no new model call.

See the [learner walkthrough](../README.md#practice-and-reading).

## Reading and discussion

Choose **Read and discuss a text**. Paste a passage, photograph it, ask the
tutor to write one or choose a published text. For the local library or
**Live NASA news**, select **Use this text** and check the preview first.
Before starting, open **Adjust questions and guidance** to change **Reading
mode**. The default is **Read in sections**.

```mermaid
flowchart TD
    accTitle: Choosing what the next reading question covers
    accDescr: In section mode, Next activity stays on the same section. Moving to the previous or next section changes the saved position. In whole-text mode questions cover the passage.
    Pace{"Reading mode?"}
    Pace -->|Read in sections| Section["Question on this section"]
    Pace -->|Use the whole text| Whole["Question on the passage"]
    Section -->|Next activity| Same["New question, same section"]
    Section -->|Previous or next section| Move["Save position and ask about the new section"]
    Whole -->|Next activity| All["New question, same passage"]
```

**Text reading level (estimate)** filters published texts. **Tutor starting level** guides
explanations. Neither changes the source. If the whole text exceeds the model's
limit, open **Reading pace**, choose **Read in sections** and select
**Apply reading pace**. **Ask about selected text** prepares an editable
question. Choose **Send** when ready.

## Photo processing

Use **Attach photo** to respond to an activity or **Add your photo** to
provide source material. The server converts the original for preview.
Crop or rotate if needed. Select **Submit this photograph** on the computer
or **Send to computer** on the [phone](#phone-companion). Only then does the
photo reader receive the prepared JPEG.

```mermaid
flowchart TD
    accTitle: How a photo becomes guidance or a new activity
    accDescr: The worker saves the reading. If essential content is unclear, the learner gets specific advice. Otherwise work goes to the tutor for feedback, a text becomes reading material and homework guides different practice.
    Read["Save the photo reading"] --> Clear{"Clear enough?"}
    Clear -->|No| Advice["Explain what is unclear"]
    Advice --> Fix["Retake or clarify"]
    Clear -->|Yes, automatically| Purpose{"Photo purpose?"}
    Purpose -->|Your work| Feedback["Give feedback"]
    Purpose -->|Text or notes| Passage["Ask about the text"]
    Purpose -->|Homework| Practice["Create a different task"]
```

The conversation shows the reading before feedback. The worker continues
without approval when the reader reports clear work, confidence of at least
0.85, a nonblank transcription and no rejection reason. Uncertainty about
an incidental detail alone need not stop the process.

You can discuss a rejected reading. It stays uncertain. For a rejected source,
retake the photo or choose **Type corrected material**. If the reader returned
text, **Edit uncertain reading as text** lets you check and correct it before
**Create practice activity**. Homework should guide practice on the same
concept without revealing the original answer.

See [photo and submission rules](SPECIFICATION.md#submission-state-machine)
and [service failures](#background-jobs).

## Phone companion

Open the app on the computer using the [private HTTPS address](PHONE_SETUP.md).
In the owning learner's session, select **Take photo with phone** under
**Attach photo** for work or **Add your photo** for source material.

```mermaid
sequenceDiagram
    accTitle: One phone photo for the current activity
    accDescr: The computer displays a QR link. The phone uses the link to preview and send one photo to the app. The phone gets a receipt. The computer retrieves the reading and the outcome.
    participant C as Computer
    participant A as App server
    participant P as Phone
    C->>A: Request a one-photo link
    A-->>C: Return private link
    C-->>P: Display QR code for scanning
    P->>A: Open link
    A-->>P: Task and processing details
    P->>A: Choose photo for preview
    A-->>P: Prepared preview
    P->>A: Send to computer
    A-->>P: Receipt
    C->>A: Check for updates
    A-->>C: Reading and next steps
```

Anyone with the unused link can see the task and send one photo for up to
two hours without signing in. A replacement QR code cancels the previous link.
The phone gets no access to History. If the receipt goes missing, keep the
page open and use **Retry saved photograph** to resend the same submission.
After a reload, [check the computer or rescan the original code](PHONE_SETUP.md#6-use-your-iphone)
before creating a replacement.

## First-time setup

For a native installation, [install the tools and run `make bootstrap`](../README.md#start-the-app)
once. The first administrator claims the app using the private terminal link.

```mermaid
flowchart TD
    accTitle: From first launch to the first learner
    accDescr: Open the first-run link, create the administrator, set up models for real tutoring or keep mock samples, then create the learner account.
    Start["make start"] -->|Open private link within 30 minutes| Create["Create administrator within 8 hours"]
    Create --> Settings["Settings"]
    Settings -->|Real tutoring| Models["Test and select models"]
    Settings -->|Mock samples| Users["Create learner in Users"]
    Models --> Users
    Users --> Login["Learner sign-in"]
```

The eight hours start when you open the one-use link. Keep the same browser cookie,
app address and session secret. If setup access expires before the first
account exists, [request a fresh link](../README.md#start-the-app).
An existing administrator signs in to **Users** and can open **Settings**
as needed. The default mock provides labeled samples.

## Sign-in and account switching

The home page defaults to **Learner sign-in**. Links to **Users** or
**Settings** prompt signed-out visitors for **Administrator sign-in**.
Choose an **Account** or enter a **Username** if the list fails to load.
Enter the password and select **Sign in**.

To switch roles, open the other role's sign-in link. To switch directly
between learners, sign out first.

```mermaid
flowchart TD
    accTitle: What happens when you switch accounts
    accDescr: Canceling returns to the current workspace. A failed switch keeps the current account and drafts. Successful sign-in replaces the account, clears old drafts and opens the requested workspace.
    Switch["Open the other sign-in"] -->|Cancel account switch| Stay["Return to current workspace"]
    Switch -->|Sign in| Check{"Sign-in valid?"}
    Check -->|No| Retry["Keep account and drafts"]
    Check -->|Yes| Replace["Switch account and clear old drafts"]
    Replace -->|Learner| Learning["Open Practice"]
    Replace -->|Administrator| Admin["Open Users"]
```

Only the signed-in learner can open or change their own practice. An
administrator can manage accounts and [export saved work](#data-lifecycle).
**Manage account** does not sign the administrator in as that learner.
See [account permissions](SPECIFICATION.md#authentication-and-authorization).

## Model selection and routing

For real tutoring, choose a tutor for text and a photo reader for images if
needed. This flow starts with a connection managed in **Settings**.
[File-managed connections](PROVIDER_STATUS.md#file-managed-connections)
are read-only in the app. Saving a connection makes no model call.
Authorizing a test sends samples and may incur charges.

```mermaid
flowchart TD
    accTitle: Selecting a real model for one role
    accDescr: Review settings and authorize a sample test. Correct a failing configuration before trying again. After a pass, authorize and select the role. At use time, the server checks the route again and blocks calls that fail policy.
    Save["Save connection in Models"] -->|Review Data & privacy| Test["Authorize test for this role"]
    Test -->|Failed| Fix["Check settings and retest"]
    Test -->|Passed| Use["Approve location and select model"]
    Use --> Verify["Check Current models"]
    Verify -->|At each practice call| Allowed{"Route allowed?"}
    Allowed -->|Yes| Call["Use selected model"]
    Allowed -->|No| Stop["Block call and explain"]
```

Use **Test tutor** then **Use as tutor**, or **Test photo reader** then
**Use as photo reader**. A real model's passing test lasts up to seven days.
The server checks the selection, capabilities, current test, audience and
processing permissions. There is no automatic fallback. A local reader paired
with a cloud tutor can still send the transcribed text to the cloud.

**After editing a shared connection**, retesting both roles and activating
one can [re-enable both](ACCEPTANCE.md#known-implementation-gaps). Use separate
connections when the roles need independent approval. See the
[model setup instructions](PROVIDER_STATUS.md#test-and-select-the-tutor-and-photo-reader).

## System architecture

One host runs FastAPI and one worker. FastAPI serves the built React app
and its API. Both processes use the same local disk. SQLite holds the job
queue as well as accounts, sessions and results.

```mermaid
flowchart TD
    accTitle: Where requests and data go
    accDescr: The browser uses FastAPI. FastAPI and the worker share SQLite and private photo files on one host. The worker calls models for practice. FastAPI can run authorized model tests and fetch NASA news.
    Browser["Computer or phone"] <-->|App and API| API
    subgraph Host["App host"]
        API["FastAPI"] <--> DB[("SQLite")]
        API <--> Files["Private photo files"]
        DB <--> Worker["Worker"]
        Files <--> Worker
    end
    Worker <-->|Practice| Models["Model connections"]
    API <-.->|Authorized tests| Models
    API <-.->|Optional news| NASA["NASA"]
```

Solid lines trace practice requests. Dotted lines show two optional actions
through the API. Searching the packaged library stays on the host. Requesting
**Live NASA news** uses the Internet and sends no learner work to NASA.
Models may be local or cloud-based. The API never returns saved provider keys
to browsers.
See [architecture and storage](SPECIFICATION.md#5-application-architecture).

## Background jobs

For typed work or a submitted photo, an acceptance receipt means the server
has saved the work. The reply can arrive later. Practice checks the session
for updates while the page is visible and online.

```mermaid
sequenceDiagram
    accTitle: From an accepted submission to a saved reply
    accDescr: The API commits the submission record and job together. The worker claims the stage, checks permission, calls the model and saves a validated result under its current claim. A usable photo reading queues the tutor stage.
    participant A as FastAPI
    participant D as SQLite
    participant W as Worker
    participant M as Model
    A->>D: Save submission and job
    D-->>A: Commit before receipt
    W->>D: Claim next stage
    D-->>W: Time-limited claim
    W->>W: Check policy and budget
    W->>M: Request reading or reply
    M-->>W: Response
    W->>W: Validate response
    W->>D: Save if claim is valid
    A->>D: Read session on refresh
    D-->>A: Saved state and result
```

- **Clear photo.** The worker saves the reading and queues the tutor stage
  of the same job. It claims that stage separately. A [rejected reading](#photo-processing)
  calls for clarification.
- **Service failure.** Use **Retry tutor response** when offered. A retry
  resumes the saved stage. It preserves a completed reading.
- **Interruption.** An expired claim can be reclaimed within the attempt
  limit. The server discards late results after cancellation or loss of the
  claim. A provider may bill another call even when only one result appears.

See [job limits and transaction rules](SPECIFICATION.md#durable-work-without-extra-infrastructure).

## Interrupted requests

If the browser lost the receipt for **text or a photo sent from Practice**,
reconnect and check before sending again. These controls look up the original
request without resubmitting it.

```mermaid
flowchart TD
    accTitle: Recovering a submission after a missing receipt
    accDescr: Check for the saved request. If unconfirmed, resolve it. Both actions can reopen accepted work. Only a confirmed absence blocks late acceptance and allows a replacement.
    Check["Check saved request"] -->|Found| Open["Reopen saved work"]
    Check -->|Unconfirmed| Resolve["Resolve interrupted request"]
    Resolve -->|Accepted in the meantime| Open
    Resolve -->|Never accepted| Block["Server blocks the late request"]
    Block --> New["Send a replacement if needed"]
```

Keep the tab open to retain your draft. After reload, the app can look up
the request using saved identifiers. Unsent text and photos can be lost.
If you closed the tab, check **History** for saved work. A
[phone QR upload](#phone-companion) has its own retry and receipt.

## Data lifecycle

A photo and its saved reading have different lifetimes. These are the default
limits. The administrator can export work or delete a learner sooner.

```mermaid
flowchart TD
    accTitle: How long work stays available
    accDescr: Successful processing or photo expiry blocks image access. The worker removes the file. Session history, including readings, is purged by default after 30 days since its last update.
    Work["Submitted photo"] --> Image["Private image file"]
    Work -->|Reader returns a report| History["Reading in session history"]
    Image -->|On completion| Block["Block image access"]
    Image -->|24 hours after submission| Block
    Block --> Remove["Worker deletes file"]
    History -->|30 days since last session update| Purge["Worker purges session"]
```

The image becomes inaccessible at completion or expiry, whichever comes
first. File removal can lag. In **Users**, choose **Manage account** for a learner.

- **Download saved practice** exports a separate JSON file.
- **Delete learner** requires confirmation. It revokes sessions, cancels work,
  records a deletion marker, purges the learner's database records and queues
  image deletion. Downloads, older backups and provider copies require
  separate handling.

See [retention, export and deletion](RUNBOOK.md#retention-export-and-deletion).

## Backup and restore

Stop API and worker writes before backup or restore. Keep the passphrase and
current deletion ledger available separately from the encrypted archive.

```mermaid
flowchart TD
    accTitle: Rehearsing a restore without bringing deleted learners back
    accDescr: Back up the database, referenced photos and any ledger. Restore to a new directory with the passphrase and current ledger. Verify the restored data and sign in again before switching over.
    Data["Database, referenced photos and ledger if present"] --> Archive["Encrypted backup"]
    Archive --> Restore["Start restore to a new path"]
    Key["Passphrase"] --> Restore
    Ledger["Current deletion ledger"] --> Restore
    Restore --> Check["Verify integrity and reapply deletions"]
    Check --> Reset["Revoke browser sessions and cancel unfinished jobs"]
    Reset --> Try["Write the new directory and test it in isolation"]
```

Use the **current** ledger even with an older backup. Restored accounts need
to sign in again. Recover private settings and the original session secret
separately to use saved provider keys. Follow the
[restore procedure and checks](RUNBOOK.md#encrypted-backup-and-restore-rehearsal)
before changing production paths.
