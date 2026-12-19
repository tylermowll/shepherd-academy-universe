# Computer tutor with an iPhone camera

Run the tutor on one computer and send photos from an iPhone through an expiring
QR link. The computer shows the model's reading before feedback. If the reading
is usable, feedback follows automatically. You can also sign in for full practice
on the phone. Both workflows use the same private HTTPS address; no native iPhone app
or public deployment is required.

## 1. Prepare the computer once

Follow [README setup](../README.md#start-the-app) for the toolchain and first
administrator account. In a new checkout:

```bash
make bootstrap
make start
```

`make start` uses the standard Docker app when it is already running on port
8000; otherwise it starts the native app. Keep any printed first-account setup
link private. Existing accounts sign in at the printed app address.

For an existing installation, stop the API and worker and back up saved
data before upgrading. If startup reports an old database schema, run
`make migrate`, then `make library-import`, then `make start` for a native app.
Keep these commands ordered, including when Make is configured for parallel
execution. The current migration head is `0021_published_library`. For Docker, follow the
[container upgrade instructions](RUNBOOK.md#container-package).

Enter the settings and keys below in your trusted local app. Coding agents must
not read them. Never paste private files or keys into chat.

## 2. Give the phone a reachable HTTPS address

The computer must stay awake. `localhost` on an iPhone means the iPhone itself.
Both desktop and phone must open the **same configured HTTPS address**.

Administrator and learner passwords use the same 3–256-character policy on
HTTP and HTTPS. Existing passwords of at least three characters work on the phone
without a reset, and updates preserve stored credentials. For a forgotten
administrator password, follow [password recovery](RUNBOOK.md#native-local-host);
learner password resets remain under **Users** and sign out that learner's
browsers.

### Tailscale private access

Install Tailscale on the computer and iPhone and join your private network
(tailnet). Review its plan, terms and access rules. Choose a computer name
without personal information before enabling MagicDNS and HTTPS. The certificate
publishes the computer's full DNS name, including the tailnet name, in public
certificate transparency logs. Access to the app stays within the tailnet.
On the computer, forward private HTTPS requests to the app with this command.

```bash
tailscale serve --bg --https=443 http://127.0.0.1:8000
```

Use the exact HTTPS URL reported by Tailscale (without a trailing slash) as
`APP_PUBLIC_ORIGIN` in your local `.env`, for example
`https://your-computer.your-tailnet.ts.net`. This setting's name does not make the
application publicly accessible. Use **Serve**, which is private to your network.
Funnel provides public access and is not needed. Keep Tailscale connected
on the iPhone. The API still binds only to computer loopback, and both devices
need access to the configured Tailscale host. Do not expose vLLM to the internet.

Tailscale provides networking. Your computer still hosts the app and connects
to the models. See the [Serve command reference](https://tailscale.com/docs/reference/tailscale-cli/serve)
and [HTTPS setup](https://tailscale.com/docs/how-to/set-up-https-certificates),
checked December 19, 2026.

### Entirely local Wi-Fi

Use the existing [Caddy LAN setup](RUNBOOK.md#private-https-and-phones): a stable
local network address or name, `tls internal`, and your local certificate
authority (CA) installed and trusted on the computer and iPhone. Allow the
gateway port on your private network. No domain
purchase, AWS, Cloudflare, or router port forwarding is required. Guests on an
isolated Wi-Fi network may not be able to reach the computer. Open the HTTPS app
successfully in Safari before trying its QR links; do not bypass certificate errors.

## 3. Launch with phone access

After configuring the private HTTPS gateway and setting `APP_PUBLIC_ORIGIN`
as in section 2, continue with the matching launch method below.

### Docker app

Recreate the containers so they load the changed `.env`, then use `make start`
to print or renew the private setup/sign-in address:

```bash
docker compose -f infra/docker/compose.yaml up -d --force-recreate --no-build --pull never
make start
```

`make start` detects and connects to the standard running Docker app; it does
not start a second API or worker. Leave the containers running behind the HTTPS
gateway. Do not run `make serve` while Docker owns port 8000.

### Native app

If the native terminal run from section 1 is still active, stop it with Ctrl+C.
Then run:

```bash
make serve
```

This loads your existing private settings, builds the app and runs one API
on `127.0.0.1:8000` and one worker behind the gateway. Ctrl+C stops the app and
worker and preserves data. The gateway keeps running. `make start` also uses
the configured HTTPS origin. To return to computer-only HTTP, stop the app,
disable the gateway's forwarding for this app, set
`APP_PUBLIC_ORIGIN=http://127.0.0.1:8000` and run `make start`.

### Both launch methods

Open the configured HTTPS address on the computer and sign in as the
administrator. If you still need to create the account, use the setup link
printed for this HTTPS address. A setup cookie from the old address cannot
authorize setup here.

## 4. Configure actual tutoring and handwriting models

Follow [provider setup](PROVIDER_STATUS.md#test-and-select-the-tutor-and-photo-reader)
in administrator **Settings**. Save the connection details and data policy.
In **Models**, run **Test tutor** and **Test photo reader** on the intended
connections. Tests use synthetic data, may incur charges and require explicit
authorization. For each role, approve the processing location before choosing
**Use as tutor** or **Use as photo reader**. Check both selections after
[editing a shared connection](PROVIDER_STATUS.md#editing-a-selected-connection).

A model that supports images can serve both roles. The default `demo` mock cannot
teach or recognize arbitrary handwriting. A cloud tutor receives photo
transcriptions even if the reader is local; review where each role sends data.
The app computer must reach the model server. The iPhone never calls it directly.

## 5. Create a learner account and start practice

Create a learner account under **Users**, record its username and password
securely, then sign out. Sign in with that learner account and open **Practice**.
Choose what you would like help with, enter a topic and add any relevant material.
**Adjust questions and guidance** for reading or **Adjust activities and
guidance** for other goals holds optional preferences. **Tutor starting level
(optional)** targets the explanations without assigning or assessing a learner's
grade. Choose
**Start learning** to create both the session and its first activity. Photo
references open upload/phone controls inline on this same page. No
grade level or predefined skill list is required.

For homework, select **Learn from my homework**. Paste the assignment or
choose **Use a photo of my homework**. The tutor is instructed to create
different practice on the same concepts and withhold the original answer.

## 6. Use your iPhone

The [phone upload diagram](FLOWS.md#phone-companion) shows what happens
on each device. The phone gets a receipt and the computer shows the reading.

On the computer, use the learner account that owns the activity. To send
your work, choose **Attach photo → Take photo with phone**. To supply a
passage or homework photo at the start, choose **Take photo with phone**
directly under **Add your photo**. Scan the QR with the iPhone's
Camera app, tap the link, and choose **Take or choose a photo**. Preview, crop or
rotate as needed, then tap **Send to computer**. The phone needs no tutor login.
You can stay signed in on the phone. The QR link opens the photo page
independently of that login, including when the browser reuses an open tab.

For the entire tutor on the phone, open the same HTTPS address and sign in with
the learner username and password created by the administrator. The administrator
can reset that password and manage signed-in browsers in **Users**. This
account sign-in is separate from sending a photo through the QR link.

The in-app **Help → Phone setup** page also explains these workflows.

Return to the computer. The photo's processing status appears in the active conversation
when the app next checks for updates. The app displays the full reading and any
necessary readability advice. A usable reading automatically leads to feedback
on your work or a new activity based on the supplied material. If the model reports
essential unreadable content, automatic photo tutoring stops and asks for a
specific clarification. Uncertainty about a detail that does not affect feedback
does not block it.
You can ask why the reader rejected the photo in the same conversation; its
report remains available as explicitly uncertain context. Clarify the relevant
line or send a clearer section when needed. For a rejected passage or homework
photo, choose **Type corrected material** or, if the reader returned text,
**Edit uncertain reading as text**. Check the text before using it for practice.
Review the reading even when the model sounds confident. If you notice a
mistake, point it out in the discussion or submit a corrected response.

Read the guidance, revise on paper and send another photo, or discuss the concepts
in text. Request a next activity when ready; the tutor uses recent work and your
setting for how much the tutor leads.

Keep the QR private. Anyone with the unused link can see the current activity
text and processing instructions. Links last two hours and accept one photo.
After submission the phone shows a receipt without the activity text.
Keep the phone page open while an upload is pending. If the connection breaks,
**Retry saved photograph** resends the same photo without creating a second
operation. After a reload or closing the tab, check the computer's conversation
for the submission. If the original QR is still available, rescan it to check
for a receipt. Choose **New QR code** if it expired and the photo is missing.
A new link cancels the previous link for that activity. Signing out of the
browser that created the link, revoking its access, deleting data, changing
processing settings, or finishing or changing the activity invalidates unused
links. Links issued under an administrator session on an older version no
longer work. Create a fresh link from the learner's activity. Links give no
access to history, grading or administrator actions.

Selecting a photo sends the original to your computer for conversion before
preview. The reader receives a metadata-free JPEG only after submission, with
your edits applied. The original must fit within 8 MiB and 25 million decoded
pixels (allowing 24 MP-class photos). The app limits the JPEG to 2,048 pixels
on the longer side and 5 MiB.
If the original is too large, use a lower-resolution camera image; 48 MP and RAW
originals are not supported. See Apple's [camera resolution settings](https://support.apple.com/guide/iphone/change-advanced-camera-settings-iphb362b394e/ios).
The worker deletes images after successful processing. Unreadable, failed
or unprocessed photos expire within 24 hours. The saved reading follows
[session history retention](RUNBOOK.md#retention-export-and-deletion).

## If something is unavailable

- **Missing or disabled photo controls.** Check the status above the photo
  controls. Use private mode with a selected photo reader, a current connection
  test and permission for this learner. Wait for any active operation to finish
  or cancel it first.
- **Photo sent but processing stalls.** Check that the worker is running.
  Open `/health/ready` at the configured HTTPS address to check the database
  and worker heartbeat.
- **QR code fails to load.** The private link may still be active. Use
  **Cancel phone link** to revoke it. You can also upload the photo directly
  on the computer.
- **QR opens localhost or cannot connect.** Check the configured HTTPS
  address, the phone's network or Tailscale connection and certificate trust.
- **Mock reader message.** Select a real photo reader with a passing test.
  Mock tests do not measure handwriting quality.
- **Reading fails after upload.** Check the error and provider settings.
  Use the retry option on the computer if available. Cloud fallback is never
  automatic.
- **Reading rejected.** Follow the advice about unclear work and retake the photo.
- **Generic or poor guidance.** Confirm a real tutor is selected. Subject,
  handwriting and teaching quality vary by model. Evaluate the exact model.

Automated tests use synthetic images. Follow
[ACCEPTANCE](ACCEPTANCE.md#items-requiring-the-maintainer) for physical Safari/
Chrome, QR, HEIC and accessibility checks, and [TUTOR_EVALUATION](TUTOR_EVALUATION.md)
for handwriting and teaching trials. Record new outcomes in [TASKS](TASKS.md).
