import { expect, test } from "@playwright/test";
import {
  createLearner,
  login,
  navigate,
  openAttachments,
  startTutor,
} from "./support";
import type { Schema } from "../../apps/web/src/client";
import type { PendingRequestIdentity } from "../../apps/web/src/request-recovery";

test("accepted session and submission receipts recover across reload without duplicate work or private browser storage", async ({
  page,
}) => {
  await login(page);
  await createLearner(page);
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  // Install interception before navigating so it covers the new document
  // from the first request, including when the worker already controls it.
  let starts = 0;
  let key = "";
  let owner = "";
  await page.route("**/api/v1/tutor/sessions", async (route) => {
    if (route.request().method() !== "POST") {
      await route.continue();
      return;
    }
    starts += 1;
    key = route.request().headers()["idempotency-key"]!;
    owner = (route.request().postDataJSON() as Schema<"TutoringSessionInput">)
      .learner_id;
    expect((await route.fetch()).status()).toBe(201);
    await route.abort("connectionreset");
  });
  await page.reload();
  await page
    .getByRole("textbox", { name: "What are you working on?", exact: true })
    .fill("Synthetic reading: support an inference");
  await page
    .getByRole("button", { name: "Start learning", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeVisible();
  const identities = await page.evaluate(() =>
    (Object.entries(sessionStorage) as [string, string][])
      .filter(([name]) => name.startsWith("shepherd:tutor-request:"))
      .map(([, value]) => JSON.parse(value) as PendingRequestIdentity),
  );
  expect(identities).toEqual([{ key, kind: "session", owner }]);
  await page.evaluate(async () => {
    await navigator.serviceWorker.register(
      "/sw.js?synthetic-update=request-recovery",
    );
  });
  await expect(
    page.getByText(
      "An update is ready. Finish or recover your pending request before refreshing.",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Refresh when ready", exact: true }),
  ).toHaveCount(0);
  let releaseWorkspace!: () => void;
  const workspace = new Promise<void>((resolve) => {
    releaseWorkspace = resolve;
  });
  await page.route(
    "**/assets/Tutor-*.js",
    async (route) => {
      await workspace;
      await route.continue();
    },
    { times: 1 },
  );
  page.once("dialog", (dialog) => void dialog.accept());
  await page.reload({ waitUntil: "domcontentloaded" });
  try {
    await expect(page.getByText("Loading workspace…")).toBeVisible();
    await page.evaluate(async () => {
      await navigator.serviceWorker.register(
        "/sw.js?synthetic-update=workspace",
      );
    });
    await expect(
      page.getByText(/Finish or recover your pending request/),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Refresh when ready" }),
    ).toHaveCount(0);
  } finally {
    releaseWorkspace();
  }
  await expect(
    page.getByText(/Your interrupted request was saved/),
  ).toBeVisible();
  const composer = page.getByRole("textbox", {
    name: "Your work or question",
    exact: true,
  });
  await expect(composer).toBeEditable();
  expect(starts).toBe(1);
  expect(
    await page.evaluate(() =>
      Object.keys(sessionStorage).filter((name) =>
        name.startsWith("shepherd:tutor-request:"),
      ),
    ),
  ).toEqual([]);
  await navigate(page, "History");
  await expect(page.locator(".session-card")).toHaveCount(1);
  await page
    .getByRole("button", { name: "Continue session", exact: true })
    .click();
  let submissions = 0;
  await page.route("**/api/v1/problems/*/submissions", async (route) => {
    submissions += 1;
    expect((await route.fetch()).status()).toBe(202);
    await route.abort("connectionreset");
  });
  const work = "Synthetic independent response with one source detail.";
  await composer.fill(work);
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await page.reload();
  await expect(
    page.getByText(/Your interrupted request was saved/),
  ).toBeVisible();
  await expect(
    page.locator(".learner-message .user-text").filter({ hasText: work }),
  ).toHaveCount(1);
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  expect(submissions).toBe(1);
  let photos = 0;
  await page.route("**/api/v1/problems/*/photos?*", async (route) => {
    photos += 1;
    expect((await route.fetch()).status()).toBe(202);
    await route.abort("connectionreset");
  });
  await expect(composer).toBeEditable();
  await openAttachments(page);
  await page
    .getByLabel("Take or choose a photo")
    .setInputFiles("evals/fixtures/work.png");
  await page
    .getByRole("button", { name: "Submit this photograph", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry saved photograph", exact: true }),
  ).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await page.reload();
  await expect(
    page.getByText(/Your interrupted request was saved/),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Reading from your photo" }),
  ).toHaveCount(1);
  await expect(page.locator(".tutor-feedback")).toHaveCount(2);
  expect(photos).toBe(1);
});

test("a permanently stale in-tab request resolves without losing its draft or accepting a late original", async ({
  page,
}) => {
  await startTutor(
    page,
    "Synthetic in-tab recovery of an evidence explanation",
  );
  let submissions = 0;
  let originalPath = "";
  let originalKey = "";
  let originalBody: Schema<"SubmissionInput">;
  await page.route("**/api/v1/problems/*/submissions", async (route) => {
    submissions++;
    if (submissions === 1) {
      originalPath = new URL(route.request().url()).pathname;
      originalKey = route.request().headers()["idempotency-key"]!;
      originalBody = route
        .request()
        .postDataJSON() as Schema<"SubmissionInput">;
      await route.abort("connectionreset");
    } else await route.continue();
  });
  const draft =
    "I would compare the observations and explain the evidence for each claim.";
  const composer = page.getByRole("textbox", {
    name: "Your work or question",
    exact: true,
  });
  await composer.fill(draft);
  await page.getByRole("button", { name: "Send", exact: true }).click();
  const retry = page.getByRole("button", {
    name: "Retry saved request",
    exact: true,
  });
  await expect(retry).toBeVisible();
  const identity = (await (
    await page.request.get("/api/v1/auth/session")
  ).json()) as Schema<"SessionStatus">;
  const sessionId = new URLSearchParams(new URL(page.url()).hash.slice(1)).get(
    "tutor",
  );
  // A second browser can advance the same learner's activity while this tab is disconnected.
  const advanced = await page.request.post(
    `/api/v1/tutor/sessions/${sessionId}/activities`,
    {
      headers: {
        "X-CSRF-Token": identity.csrf_token,
        "Idempotency-Key": `synthetic-advance-${Date.now()}`,
      },
      data: { source: "topic" },
    },
  );
  expect(advanced.status()).toBe(201);
  await retry.click();
  await expect(page.getByRole("alert")).toContainText(
    "Problem changed. Refresh before continuing.",
  );
  await expect(composer).toHaveValue(draft, { timeout: 15_000 });
  await expect(composer).toHaveAttribute("readonly");
  await page
    .getByRole("button", { name: "Check saved request", exact: true })
    .click();
  await expect(
    page.getByText(
      /The server has not confirmed whether your request was saved/,
    ),
  ).toBeVisible();
  await expect(composer).toHaveAttribute("readonly");
  expect(submissions).toBe(2);
  await page
    .getByRole("button", { name: "Resolve interrupted request", exact: true })
    .click();
  await expect(
    page.getByText(/The server will reject it if it arrives later/),
  ).toBeVisible();
  await expect(composer).toBeEditable();
  await expect(composer).toHaveValue(draft);
  const late = await page.request.post(originalPath, {
    headers: {
      "X-CSRF-Token": identity.csrf_token,
      "Idempotency-Key": originalKey,
    },
    data: originalBody!,
  });
  expect(late.status()).toBe(409);
  expect(submissions).toBe(2);
  expect(
    await page.evaluate(() =>
      Object.keys(sessionStorage).filter((name) =>
        name.startsWith("shepherd:tutor-request:"),
      ),
    ),
  ).toEqual([]);
  await page.screenshot({
    path: test.info().outputPath("in-tab-request-resolved.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  expect(submissions).toBe(3);
});

test("an unaccepted interrupted request stays blocked until resolution also rejects a late original request", async ({
  page,
}) => {
  await login(page);
  await createLearner(page);
  let body: Schema<"TutoringSessionInput"> | undefined;
  let key = "";
  await page.route("**/api/v1/tutor/sessions", async (route) => {
    if (route.request().method() !== "POST") {
      await route.continue();
      return;
    }
    body = route.request().postDataJSON() as Schema<"TutoringSessionInput">;
    key = route.request().headers()["idempotency-key"]!;
    await route.abort("connectionreset");
  });
  await page
    .getByRole("textbox", { name: "What are you working on?", exact: true })
    .fill("Synthetic reading request delayed before acceptance");
  await page
    .getByRole("button", { name: "Start learning", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await page.reload();
  await expect(
    page.getByText(
      /The server has not confirmed whether your request was saved/,
    ),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", {
      name: "What are you working on?",
      exact: true,
    }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Start learning", exact: true }),
  ).toBeDisabled();
  await page
    .getByRole("button", { name: "Resolve interrupted request", exact: true })
    .click();
  await expect(
    page.getByText(/The server will reject it if it arrives later/),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", {
      name: "What are you working on?",
      exact: true,
    }),
  ).toBeEditable();
  const identity = (await (
    await page.request.get("/api/v1/auth/session")
  ).json()) as Schema<"SessionStatus">;
  const late = await page.request.post("/api/v1/tutor/sessions", {
    data: body,
    headers: { "X-CSRF-Token": identity.csrf_token, "Idempotency-Key": key },
  });
  expect(late.status()).toBe(409);
  expect(
    await (await page.request.get("/api/v1/tutor/sessions")).json(),
  ).toEqual([]);
  await page
    .getByRole("textbox", { name: "What are you working on?", exact: true })
    .fill("Unsent synthetic draft discarded by explicit sign out");
  let signOutDialogs = 0;
  page.on("dialog", (dialog) => {
    signOutDialogs += 1;
    void dialog.dismiss();
  });
  await Promise.all([
    page.waitForEvent("domcontentloaded"),
    page.getByRole("button", { name: "Sign out", exact: true }).click(),
  ]);
  await expect(
    page.getByRole("button", { name: "Sign in", exact: true }),
  ).toBeVisible();
  expect(signOutDialogs).toBe(0);
  expect(
    await page.evaluate(() =>
      Object.keys(sessionStorage).filter((name) =>
        name.startsWith("shepherd:tutor-request:"),
      ),
    ),
  ).toEqual([]);
});
