import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const origin = "http://127.0.0.1:8080";
const passwords = JSON.parse(await readFile(process.env.CAMPUS_DEMO_CREDENTIAL_FILE, "utf8"));
const browser = await chromium.launch({
  executablePath: process.env.CAMPUS_CHROME || "/usr/bin/google-chrome",
});

async function login(page, user, heading = "My tickets") {
  await page.goto(`${origin}/tickets`);
  await page.waitForURL("**/accounts/login/**");
  await page.locator('[name="username"]').fill(`${user}@example.com`);
  await page.locator('[name="password"]').fill(passwords[user]);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: heading }).waitFor();
}

try {
  const first = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
  const appRequests = [];
  first.on("request", (request) => appRequests.push(new URL(request.url())));
  await login(first, "student01");
  assert.ok(await first.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches));
  await first.keyboard.press("Tab");
  const skipLink = first.getByRole("link", {name:"Skip to content"});
  // Focus may be retained from the browser's preceding navigation.
  await skipLink.focus();
  await first.keyboard.press("Enter");
  assert.equal(await first.evaluate(() => document.activeElement.id), "content");
  await first.getByRole("link", { name: "Report an issue" }).first().click();
  const title = `Browser exam report ${Date.now()}`;
  await first.getByLabel("Title").fill(title);
  await first.getByLabel("Description").fill("The fictional examination portal is unavailable.");
  await first.getByLabel("Category").selectOption("Academic Systems");
  assert.ok(await first.getByLabel("Subtype").locator("option").count() >= 7);
  await first.getByLabel("Subtype").selectOption("Examination portal");
  await first.locator('input[type="file"]').setInputFiles({
    name: "sample.png",
    mimeType: "image/png",
    buffer: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j2t8AAAAASUVORK5CYII=", "base64"),
  });
  await first.getByText("sample.png").waitFor();
  assert.equal(await first.getByLabel("Requester email").inputValue(), "student01@example.com");
  assert.equal(await first.getByLabel("Requester email").isEditable(), false);
  let failFirstUpload = true;
  let ticketCreates = 0;
  first.on("request", req => {
    if (req.method() === "POST" && new URL(req.url()).pathname === "/api/tickets/") ticketCreates++;
  });
  await first.route("**/api/tickets/*/files/", async route => {
    if (!failFirstUpload || route.request().method() !== "POST") return route.continue();
    failFirstUpload = false;
    await route.fulfill({status:503, json:{error:{message:"Temporary upload failure."}}});
  });
  const posted = first.waitForResponse((res) => res.url() === `${origin}/api/tickets/` && res.request().method() === "POST");
  await first.getByRole("button", { name: "Submit ticket" }).click();
  const response = await posted;
  assert.equal(response.status(), 201);
  assert.ok((await response.request().allHeaders())["x-csrftoken"]);
  const { id } = await response.json();
  await first.getByText(`Ticket ${id} is saved.`,{exact:false}).waitFor();
  await first.getByRole("button",{name:"Retry images"}).click();
  assert.equal(ticketCreates,1);
  await first.getByRole("heading", { name: title }).waitFor();
  await first.getByText("Ticket submitted.").waitFor();
  const image = first.getByRole("img", { name: "Image 1", exact: true });
  await image.waitFor();
  await first.waitForFunction(() => document.querySelector('img[alt="Image 1"]')?.naturalWidth > 0);
  const imagePath = await image.getAttribute("src");
  assert.ok(await first.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await first.getByRole("link", { name: "My tickets" }).click();
  await first.getByLabel("Status").selectOption("Open");
  await first.getByLabel("Category").selectOption("Academic Systems");
  await first.getByRole("link", { name: new RegExp(title) }).click();
  await first.getByRole("link", { name: "Back to tickets" }).click();
  await first.waitForURL("**/tickets?**");
  assert.equal(await first.getByLabel("Status").inputValue(), "Open");
  assert.equal(await first.getByLabel("Category").inputValue(), "Academic Systems");
  assert.ok(appRequests.some((url) => url.pathname === `/api/tickets/${id}/`));
  assert.ok(appRequests.every((url) => url.origin === origin));

  const second = await browser.newPage();
  await login(second, "student02");
  await second.goto(`${origin}/tickets/${id}`);
  await second.getByRole("alert").getByText("Ticket not found.").waitFor();
  assert.equal((await second.request.get(new URL(imagePath, origin).href)).status(), 404);
  assert.equal((await second.request.get(`${origin}/api/tickets/${id}/history/`)).status(), 404);

  await first.goto(`${origin}/tickets/${id}`);
  await first.getByText("Created · Open").waitFor();
  assert.equal(await first.getByRole("button", { name: "Start work" }).count(), 0);
  const support = await browser.newPage();
  support.on("request", (request) => appRequests.push(new URL(request.url())));
  await login(support, "support01");
  await support.goto(`${origin}/tickets/${id}`);
  await support.getByRole("button", { name: "Start work" }).click();
  await support.getByText("Open → In Progress").waitFor();
  await support.getByLabel("Resolution note").fill("   ");
  await support.getByRole("button", { name: "Resolve ticket" }).click();
  await support.getByRole("alert").getByText("Enter a resolution note.").waitFor();
  await support.getByLabel("Resolution note").fill("Restored the fictional exam portal.");
  await support.getByRole("button", { name: "Resolve ticket" }).click();
  await support.getByText("In Progress → Resolved").waitFor();
  await first.reload();
  const history = first.getByRole("list", { name: "Ticket history" });
  await history.getByText("Restored the fictional exam portal.").waitFor();
  assert.equal(await history.getByRole("listitem").count(), 3);
  assert.ok(appRequests.some((url) => url.pathname === `/api/tickets/${id}/status/`));
  assert.ok(appRequests.every((url) => url.origin === origin));

  await first.getByRole("link", { name: "Report an issue" }).first().click();
  const category = first.locator('select[name="category"]');
  await category.selectOption("Other");
  assert.ok(await category.locator("option").count() >= 10);
  await first.getByLabel("Other category name").fill("Research equipment booking");
  await first.getByLabel("Title").fill(`Other report ${Date.now()}`);
  await first.getByLabel("Description").fill("The fictional equipment booking page shows an error.");
  await first.getByLabel("Subtype").selectOption("Error message");
  await first.getByRole("button", { name: "Submit ticket" }).click();
  await first.getByText("Research equipment booking", { exact: true }).waitFor();
  const reportId = new URL(first.url()).pathname.split("/").at(-1);
  await support.goto(`${origin}/support/review/${reportId}`);
  await support.getByRole("heading", { name: "Possible duplicates" }).waitFor();
  await support.getByLabel("Incident title").fill("Fictional browser incident");
  await support.getByLabel("Assign to").selectOption({ label: "Campus Support" });
  await support.getByLabel("Confirm these tickets belong to this incident").check();
  await support.getByRole("button", { name: "Create incident" }).click();
  await support.getByRole("heading", { name: "Fictional browser incident" }).waitFor();
  await support.getByRole("heading", { name: "Priority breakdown" }).waitFor();
  await support.getByText("1 distinct reporters", { exact: false }).waitFor();
  await support.getByLabel("Severity", { exact: false }).selectOption("blocked");
  await support.getByLabel("Service", { exact: false }).selectOption("live_exam");
  await support.getByRole("button", { name: "Save assignment and impact" }).click();
  await support.getByText("Live exam floor: Urgent").waitFor();
  assert.ok(appRequests.some((url) => url.pathname === "/api/incidents/"));
  assert.ok(appRequests.every((url) => url.origin === origin));
  await support.goto(`${origin}/support`);
  await support.getByRole("heading", {name:"Priority work queue"}).waitFor();
  await support.getByRole("link",{name:"Publications",exact:true}).click();
  await support.getByRole("link",{name:"Create draft"}).click();
  const headline = `Browser maintenance ${Date.now()}`;
  await support.getByLabel("Headline").fill(headline);
  await support.getByLabel("Public summary").fill("Fictional library service window.");
  await support.getByRole("button",{name:"Preview publication"}).click();
  await support.getByRole("button",{name:"Save draft"}).click();
  await support.getByRole("heading",{name:"Draft notice"}).waitFor();
  await support.getByRole("button",{name:"Preview publication"}).click();
  await support.getByLabel("I reviewed this public content and audience").check();
  await support.getByRole("button",{name:"Publish",exact:true}).click();
  await support.getByRole("heading",{name:"Published notice"}).waitFor();
  await first.getByRole("link",{name:"Notices",exact:true}).click();
  await first.getByRole("link",{name:headline}).click();
  await first.getByRole("heading",{name:headline}).waitFor();
  await first.goto(`${origin}/tickets/${id}`);
  await first.getByRole("link",{name:"Create follow-up"}).click();
  await first.getByText(`Follow-up to resolved ticket ${id}`).waitFor();
  await first.getByRole("button", { name: "Sign out" }).click();
  await first.waitForURL("**/accounts/login/**");
  const loggedOut = await first.request.get(`${origin}/api/tickets/`);
  assert.equal(loggedOut.status(), 403);
  await second.context().clearCookies({name:"sessionid"});
  await second.evaluate(() => window.dispatchEvent(new Event("focus")));
  await second.waitForURL("**/accounts/login/**");
  console.log("Chrome verified private reporting, status and history, incident confirmation, priority changes, and one-origin access");
} finally {
  await browser.close();
}
