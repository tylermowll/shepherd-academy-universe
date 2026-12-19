import {
  openAttachments,
  openSessionTools,
  openPracticeMaterial,
  chooseMaterialInput,
  materialInput,
  openLearningPreferences,
} from "./support";
import { expect, test, type Route } from "@playwright/test";
import {
  createActivity,
  createLearner,
  login,
  navigate,
  startTutor,
} from "./support";

// T25 supersedes template/exact-answer/manual-confirmation UI expectations.
// Preserve their auth, persistence, offline and request-recovery guarantees in
// the requested AI workflow, using the real disposable API, worker and database.
test("same-origin entry renders without external requests, templates, or overflow", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  const external: string[] = [];
  const assets: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.startsWith("/assets/")) assets.push(url.pathname);
    if (url.origin !== "http://127.0.0.1:4173") {
      external.push(url.origin);
      await route.abort();
    } else await route.continue();
  });
  expect((await request.get("/health/ready")).status()).toBe(200);
  const entry = await page.goto("/");
  expect(entry?.headers()["cache-control"]).toBe("no-cache");
  await expect(page).toHaveTitle("Learner sign-in · Shepherd Academy Universe");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Learner sign-in",
  );
  await expect(
    page.getByRole("button", { name: "Sign in", exact: true }),
  ).toBeEnabled();
  await expect(
    page.getByText("Public offline practice pack", { exact: true }),
  ).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
  expect(assets.join("\n")).not.toMatch(
    /AdultPanel|Tutor|PhotoCode|InlineMath|KaTeX/,
  );
  const script = await page.locator("script[type=module]").getAttribute("src");
  const response = await request.get(script!);
  expect(response.headers()["cache-control"]).toBe(
    "public, max-age=31536000, immutable",
  );
  expect(await response.text()).not.toContain("/admin/");
  expect((await request.get("/sw.js")).headers()["cache-control"]).toBe(
    "no-cache",
  );
});

test("a workspace request can see revocation before the sign-out receipt", async ({
  page,
}) => {
  let holdList!: (route: Route) => void;
  const list = new Promise<Route>((resolve) => {
    holdList = resolve;
  });
  await page.route("**/api/v1/admin/learners", holdList);
  await login(page);
  const roster = await list;
  const signOut = page.getByRole("button", { name: "Sign out", exact: true });
  const path = "**/api/v1/auth/logout";
  await page.route(
    path,
    (route) =>
      route.fulfill({ status: 403, json: { detail: "Sign-out denied." } }),
    { times: 1 },
  );
  await signOut.click();
  await expect(page.getByRole("alert")).toContainText("Sign-out denied.");
  await expect(signOut).toBeEnabled();

  let holdLogout!: (route: Route) => void;
  const logout = new Promise<Route>((resolve) => {
    holdLogout = resolve;
  });
  await page.route(path, holdLogout);
  await signOut.click();
  const pending = await logout;
  // Commit the real revocation but withhold its response from the page.
  expect((await pending.fetch()).status()).toBe(200);
  const rejected = page.waitForResponse("**/api/v1/admin/learners");
  await roster.continue();
  expect((await rejected).status()).toBe(401);
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Learner sign-in",
  );
  await expect(page.getByText(/Your session ended/)).toHaveCount(0);
  await expect(signOut).toHaveCount(0);
});

test("persisted tutoring survives disconnect and reload, then logout clears private content", async ({
  page,
  context,
}) => {
  await startTutor(page, "History: comparing evidence from two accounts");
  await createActivity(page);
  await page
    .getByRole("textbox", { name: "Your work or question", exact: true })
    .fill(
      "I would compare which claims both accounts support and which depend on one witness.",
    );
  const submitted = page.waitForResponse(
    (response) =>
      response.url().includes("/submissions") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Send", exact: true }).click();
  expect((await submitted).status()).toBe(202);
  await context.setOffline(true);
  await page.reload();
  await expect(
    page.getByRole("alert").filter({
      hasText:
        "Could not reach the app. Check your connection, then select Try again.",
    }),
  ).toBeVisible();
  await context.setOffline(false);
  await page.reload();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  const hash = await page.evaluate(() => location.hash);
  await page.reload();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  expect(await page.evaluate(() => location.hash)).toBe(hash);
  await openSessionTools(page);
  await page
    .getByRole("button", { name: "Finish session", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Learner sign-in",
  );
  await expect(page.locator(".tutor-feedback")).toHaveCount(0);
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual([]);
});

test("offline shell does not cache private work or replace tutoring with templates", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await page.evaluate(async () => {
    if ("serviceWorker" in navigator) await navigator.serviceWorker.ready;
  });
  await context.setOffline(true);
  await page.reload();
  await expect(
    page.getByRole("alert").filter({
      hasText:
        "Could not reach the app. Check your connection, then select Try again.",
    }),
  ).toBeVisible();
  await expect(
    page.getByText("Public offline practice pack", { exact: true }),
  ).toHaveCount(0);
  const cached = await page.evaluate(async () => {
    const urls: string[] = [];
    for (const key of await caches.keys())
      for (const request of await (await caches.open(key)).keys())
        urls.push(new URL(request.url).pathname);
    return urls;
  });
  expect(cached.length).toBeGreaterThan(0);
  expect(cached.every((path) => path.startsWith("/assets/"))).toBe(true);
  const shell = cached.filter((path) => path.startsWith("/assets/app-shell-"));
  expect(shell).toHaveLength(1);
  const initial = await page.evaluate(() =>
    Array.from(document.querySelectorAll("script[src], link[href]"))
      .map((node) => node.getAttribute("src") ?? node.getAttribute("href"))
      .filter((path) => path?.startsWith("/assets/")),
  );
  expect(cached.sort()).toEqual([...shell, ...initial].sort());
  await context.setOffline(false);
});

test("a missing workspace chunk preserves sign-out and permits a manual reload", async ({
  page,
}) => {
  const chunk = "**/assets/Tutor-*.js";
  await page.route(chunk, (route) => route.abort());
  await login(page, "Orbit");
  await expect(page.getByRole("alert")).toContainText(
    "Could not load this workspace",
  );
  await expect(
    page.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeVisible();
  await page.unroute(chunk);
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Start learning", exact: true }),
  ).toBeVisible();
});

test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("has an honest fallback", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("noscript p")).toBeVisible();
    await expect(page.locator("noscript p")).toContainText("JavaScript");
  });
});

test("an installed update waits for the user before refreshing", async ({
  page,
}) => {
  await page.goto("/");
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.reload();
  await page
    .getByRole("combobox", { name: "Account", exact: true })
    .selectOption("Orbit");
  await page
    .getByLabel("Password", { exact: true })
    .fill("synthetic-unsent-password");
  await page.evaluate(async () => {
    await navigator.serviceWorker.register("/sw.js?synthetic-update=2");
  });
  await expect(
    page.getByRole("button", { name: "Refresh when ready" }),
  ).toBeVisible();
  await expect(
    page.getByRole("combobox", { name: "Account", exact: true }),
  ).toHaveValue("Orbit");
  await expect(page.getByLabel("Password", { exact: true })).toHaveValue(
    "synthetic-unsent-password",
  );
  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Refresh when ready" }).click();
  await expect(
    page.getByRole("combobox", { name: "Account", exact: true }),
  ).toHaveValue("");
  await expect(page.getByLabel("Password", { exact: true })).toHaveValue("");
});

test("learner password sign-in on a second browser is isolated and revocable", async ({
  page,
  browser,
}) => {
  const management: string[] = [];
  page.on("request", (request) => management.push(request.url()));
  await login(page);
  const alias = await createLearner(page, false);
  expect(management.some((url) => url.includes("/assets/AdultPanel-"))).toBe(
    true,
  );
  expect(management.join("\n")).not.toMatch(
    /\/assets\/(Tutor|PhotoCode|InlineMath|KaTeX)/,
  );
  const history = await page.request.get("/api/v1/tutor/sessions");
  expect(history.status()).toBe(403);
  expect(history.headers()["cache-control"]).toBe("no-store");
  const device = await browser.newContext();
  try {
    const learner = await device.newPage();
    const learning: string[] = [];
    learner.on("request", (request) => learning.push(request.url()));
    await login(learner, alias);
    await navigate(page, "Users");
    await expect(
      learner.getByRole("button", { name: "Start learning", exact: true }),
    ).toBeVisible();
    const navigation = learner.getByRole("navigation", {
      name: "Main navigation",
    });
    await expect(navigation.getByRole("link")).toHaveText([
      "Practice",
      "History",
      "Help",
    ]);
    await expect(
      learner.getByRole("button", { name: "Approve device" }),
    ).toHaveCount(0);
    await learner.goto("http://127.0.0.1:4173/?page=settings");
    await expect(learner.getByRole("heading", { level: 1 })).toHaveText(
      "Administrator sign-in",
    );
    await expect(navigation).toHaveCount(0);
    await expect(learner.getByLabel("Signed in account")).toHaveCount(0);
    await expect(
      learner.getByRole("button", { name: "Test tutor" }),
    ).toHaveCount(0);
    await expect(
      learner.getByRole("button", { name: "Add new AI connection" }),
    ).toHaveCount(0);
    const privateSettings = await learner.request.get(
      "/api/v1/admin/providers",
    );
    expect(privateSettings.status()).toBe(403);
    expect(learning.some((url) => url.includes("/assets/Tutor-"))).toBe(true);
    expect(learning.join("\n")).not.toMatch(
      /\/assets\/(AdultPanel|PhotoCode|InlineMath|KaTeX)|\/api\/v1\/admin\//,
    );
    await expect(
      learner.getByRole("button", { name: "Approve device" }),
    ).toHaveCount(0);
    await learner
      .getByRole("button", { name: "Cancel account switch", exact: true })
      .click();
    await expect(navigation.getByRole("link")).toHaveText([
      "Practice",
      "History",
      "Help",
    ]);
    await learner
      .getByRole("textbox", { name: "What are you working on?", exact: true })
      .fill("Science: testing a prediction");
    await learner
      .getByRole("button", { name: "Start learning", exact: true })
      .click();
    await createActivity(learner);
    await page
      .getByRole("button", { name: "Sign out all learner browsers" })
      .click();
    await expect(
      page.getByText(`${alias}'s browsers are signed out.`, { exact: true }),
    ).toBeVisible();
    await expect(
      learner.getByRole("button", { name: "Sign in", exact: true }),
    ).toBeEnabled();
    await expect(learner.locator(".tutor-activity")).toHaveCount(0);
    await expect(learner.getByRole("button", { name: "Sign out" })).toHaveCount(
      0,
    );
    expect(await learner.evaluate(() => location.hash)).toBe("");
  } finally {
    await device.close();
  }
});

test("signing in as another learner clears the previous learner's tutoring and unsent work", async ({
  page,
}) => {
  await startTutor(page, "Writing: choosing evidence");
  await createActivity(page);
  await page
    .getByRole("textbox", { name: "Your work or question", exact: true })
    .fill("My evidence should support my paragraph's claim.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  await page
    .getByRole("textbox", { name: "Your work or question", exact: true })
    .fill("Unsent work must not appear for Delta.");
  const previousSession = await page.evaluate(() => location.hash);
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await login(page, "Delta");
  await expect(page.locator(".tutor-feedback")).toHaveCount(0);
  await expect(page.locator(".tutor-activity")).toHaveCount(0);
  await navigate(page, "History");
  await expect(
    page.getByRole("heading", {
      name: "Writing: choosing evidence",
      exact: true,
    }),
  ).toHaveCount(0);
  expect(await page.evaluate(() => location.hash)).toBe("");
  await navigate(page, "Practice");
  await page
    .getByRole("textbox", { name: "What are you working on?", exact: true })
    .fill("Reading: compare two characters");
  await page
    .getByRole("button", { name: "Start learning", exact: true })
    .click();
  expect(await page.evaluate(() => location.hash)).not.toBe(previousSession);
});

test("a lost work receipt retries the original submission through throttling without duplicate guidance", async ({
  page,
}) => {
  await startTutor(page, "Social studies: evaluating a source");
  await createActivity(page);
  const submissions: { key: string | undefined; body: string | null }[] = [];
  await page.route("**/api/v1/problems/*/submissions", async (route) => {
    const request = route.request();
    submissions.push({
      key: request.headers()["idempotency-key"],
      body: request.postData(),
    });
    if (submissions.length === 1) {
      expect((await route.fetch()).status()).toBe(202);
      await route.abort("connectionreset");
    } else if (submissions.length === 2)
      await route.fulfill({
        status: 429,
        json: { detail: "Synthetic retry throttle." },
      });
    else await route.continue();
  });
  await page
    .getByRole("textbox", { name: "Your work or question", exact: true })
    .fill("Synthetic original work remains bound to this entry.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).not.toBeEditable();
  await expect(
    page.getByRole("button", { name: "Send", exact: true }),
  ).toBeDisabled();
  const throttled = page.waitForResponse(
    (response) =>
      response.url().endsWith("/submissions") &&
      response.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Retry saved request", exact: true })
    .click();
  expect((await throttled).status()).toBe(429);
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeEnabled();
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).not.toBeEditable();
  const recovered = page.waitForResponse(
    (response) =>
      response.url().endsWith("/submissions") &&
      response.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Retry saved request", exact: true })
    .click();
  expect((await recovered).status()).toBe(202);
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).toBeEditable();
  expect(submissions).toHaveLength(3);
  expect(submissions[1]).toEqual(submissions[0]);
  expect(submissions[2]).toEqual(submissions[0]);
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  await page
    .getByRole("textbox", { name: "Your work or question", exact: true })
    .fill("A new revision gets its own operation.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator(".tutor-feedback")).toHaveCount(2);
  expect(submissions[3]?.key).not.toBe(submissions[0]?.key);
});

test("a lost photograph receipt retries the same bytes and purpose without duplicate reading or guidance", async ({
  page,
}) => {
  await startTutor(page, "Science: interpreting experiment results");
  await createActivity(page);
  const submissions: {
    key: string | undefined;
    url: string;
    body: Buffer | null;
  }[] = [];
  await page.route("**/api/v1/problems/*/photos?*", async (route) => {
    const request = route.request();
    submissions.push({
      key: request.headers()["idempotency-key"],
      url: request.url(),
      body: request.postDataBuffer(),
    });
    if (submissions.length === 1) {
      expect((await route.fetch()).status()).toBe(202);
      await route.abort("connectionreset");
    } else if (submissions.length === 2)
      await route.fulfill({
        status: 429,
        json: { detail: "Synthetic retry throttle." },
      });
    else await route.continue();
  });
  await openAttachments(page);
  await page
    .getByLabel("Take or choose a photo")
    .setInputFiles("evals/fixtures/work.png");
  await page
    .getByRole("button", { name: "Submit this photograph", exact: true })
    .click();
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  await expect(
    page.getByRole("button", { name: "Rotate 90°", exact: true }),
  ).toBeDisabled();
  await navigate(page, "History");
  await expect(
    page.getByRole("button", { name: "Continue session", exact: true }),
  ).toBeDisabled();
  await navigate(page, "Help");
  await navigate(page, "Practice");
  await expect(
    page.getByRole("button", { name: "Rotate 90°", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).not.toBeEditable();
  const throttled = page.waitForResponse(
    (response) =>
      response.url().includes("/photos?") &&
      response.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Retry saved photograph", exact: true })
    .click();
  expect((await throttled).status()).toBe(429);
  await expect(
    page.getByRole("button", { name: "Retry saved photograph", exact: true }),
  ).toBeEnabled();
  const recovered = page.waitForResponse(
    (response) =>
      response.url().includes("/photos?") &&
      response.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Retry saved photograph", exact: true })
    .click();
  expect((await recovered).status()).toBe(202);
  expect(submissions).toHaveLength(3);
  expect(submissions[1]).toEqual(submissions[0]);
  expect(submissions[2]).toEqual(submissions[0]);
  await expect(page.locator(".tutor-feedback")).toHaveCount(1);
  await expect(
    page.getByRole("heading", { name: "Reading from your photo", exact: true }),
  ).toHaveCount(1);
  await expect(
    page.getByRole("button", { name: "Retry saved photograph", exact: true }),
  ).toHaveCount(0);
});

test("lost tutoring session and activity receipts retain their original topic, settings, source, and request identity", async ({
  page,
}) => {
  await login(page);
  await createLearner(page);
  const requests: {
    url: string;
    key: string | undefined;
    body: string | null;
  }[] = [];
  const acceptedPaths = new Set<string>();
  await page.route(
    /\/api\/v1\/tutor\/sessions(?:\/[^/]+\/activities)?$/,
    async (route) => {
      const request = route.request();
      if (request.method() !== "POST") {
        await route.continue();
        return;
      }
      requests.push({
        url: request.url(),
        key: request.headers()["idempotency-key"],
        body: request.postData(),
      });
      if (!acceptedPaths.has(request.url())) {
        acceptedPaths.add(request.url());
        expect((await route.fetch()).status()).toBe(201);
        await route.abort("connectionreset");
      } else await route.continue();
    },
  );
  await page
    .getByRole("textbox", { name: "What are you working on?", exact: true })
    .fill("Reading: support an interpretation with evidence");
  await openLearningPreferences(page);
  await page
    .getByRole("combobox", {
      name: "How much guidance would you like?",
      exact: true,
    })
    .selectOption("learner_led");
  await page
    .getByRole("button", { name: "Start learning", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", {
      name: "What are you working on?",
      exact: true,
    }),
  ).not.toBeEditable();
  await expect(
    page.getByRole("button", { name: "Start learning", exact: true }),
  ).toBeDisabled();
  await page
    .getByRole("button", { name: "Retry saved request", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).toBeEditable();
  await openPracticeMaterial(page);
  await expect(
    page.getByRole("button", { name: "Create practice activity", exact: true }),
  ).toBeEnabled();
  expect(requests).toHaveLength(2);
  expect(requests[1]).toEqual(requests[0]);

  await chooseMaterialInput(page, "reference_text");
  await page
    .getByRole("textbox", { name: "Reference material", exact: true })
    .fill(
      "Synthetic original homework prompt to use only for analogous practice.",
    );
  await page
    .getByRole("button", { name: "Create practice activity", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry saved request", exact: true }),
  ).toBeVisible();
  await expect(materialInput(page, "reference_text")).toBeDisabled();
  await page
    .getByRole("button", { name: "Retry saved request", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Your work or question", exact: true }),
  ).toBeEditable();
  expect(requests).toHaveLength(4);
  expect(requests[3]).toEqual(requests[2]);
});
