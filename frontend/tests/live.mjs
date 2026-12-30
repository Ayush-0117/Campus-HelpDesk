import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import AxeBuilder from "@axe-core/playwright";
import { chromium, devices, firefox, webkit } from "playwright-core";

const origin = process.env.CAMPUS_TEST_ORIGIN || "http://127.0.0.1:8080";
const passwords = JSON.parse(await readFile(process.env.CAMPUS_DEMO_CREDENTIAL_FILE, "utf8"));
const browserName = process.env.CAMPUS_TEST_BROWSER || "chromium";
const engine = { chromium, firefox, webkit }[browserName];
assert.ok(engine, "Choose chromium, firefox, or webkit for CAMPUS_TEST_BROWSER");
const deviceName = process.env.CAMPUS_TEST_DEVICE;
const device = deviceName ? devices[deviceName] : {};
assert.ok(device, `Unknown Playwright device ${deviceName}`);
const { defaultBrowserType, ...deviceOptions } = device;
assert.ok(!defaultBrowserType || defaultBrowserType === browserName, `${deviceName} requires ${defaultBrowserType}`);
const systemChrome = "/usr/bin/google-chrome";
const chromePath = process.env.CAMPUS_CHROME || (existsSync(systemChrome) ? systemChrome : undefined);
const browser = await engine.launch(browserName === "chromium" && chromePath ? { executablePath: chromePath } : {});

async function login(page, user, heading = "My tickets") {
  await page.goto(`${origin}/tickets`);
  await page.waitForURL("**/accounts/login/**");
  await page.locator('[name="username"]').fill(`${user}@example.com`);
  await page.locator('[name="password"]').fill(passwords[user]);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: heading }).waitFor();
}

async function checkAxe(page, label) {
  const results = await new AxeBuilder({ page }).analyze();
  const severe = results.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
  assert.equal(
    severe.length,
    0,
    `axe-core severe violations on ${label}: ${JSON.stringify(severe.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length })))}`,
  );
  return results.violations.length;
}

try {
  const first = await browser.newPage({ viewport: { width: 390, height: 844 }, ...deviceOptions, reducedMotion: "reduce" });
  const appRequests = [];
  first.on("request", (request) => appRequests.push(new URL(request.url())));
  await login(first, "student01");
  if (process.env.CAMPUS_TEST_INSECURE === "1") {
    assert.equal(await first.evaluate(() => window.isSecureContext), false);
  }
  assert.ok(await first.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches));
  await first.keyboard.press("Tab");
  const skipLink = first.getByRole("link", {name:"Skip to content"});
  // Focus may be retained from the browser's preceding navigation.
  await skipLink.focus();
  await first.keyboard.press("Enter");
  assert.equal(await first.evaluate(() => document.activeElement.id), "content");
  await first.route("**/api/categories/", route => route.fulfill({
    status: 503, json: { error: { message: "Temporarily unavailable." } },
  }), { times: 1 });
  await first.getByRole("link", { name: "Report an issue" }).first().click();
  await first.getByRole("heading", { name: "Report an issue", exact: true }).waitFor();
  assert.equal(await first.title(), "Report an issue | Campus Helpdesk");
  assert.equal(await first.evaluate(() => document.activeElement.id), "content");
  const title = `Browser exam report ${Date.now()}`;
  await first.getByLabel("Title", { exact: true }).fill(title);
  await first.getByLabel("Description").fill("The fictional examination portal is unavailable.");
  await first.getByRole("alert").getByText("Temporarily unavailable.").waitFor();
  await first.getByRole("button", { name: "Try again" }).click();
  assert.equal(await first.getByLabel("Title", { exact: true }).inputValue(), title);
  await first.getByLabel("Category").selectOption("Academic Systems");
  assert.ok(await first.getByLabel("Subtype").locator("option").count() >= 7);
  await first.getByLabel("Subtype").selectOption("Examination portal");
  // Reject unsupported file type client-side before adding valid PNG
  await first.locator('input[type="file"]').setInputFiles({
    name: "notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("not an image"),
  });
  await first.getByText(/notes\.txt — only JPEG, PNG, or WebP allowed/i).waitFor();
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

  const second = await browser.newPage(deviceOptions);
  await login(second, "student02");
  const secondFocusReadyAt = Date.now() + 15_200;
  await second.goto(`${origin}/tickets/${id}`);
  await second.getByRole("alert").getByText("Ticket not found.").waitFor();
  assert.equal((await second.request.get(new URL(imagePath, origin).href)).status(), 404);
  assert.equal((await second.request.get(`${origin}/api/tickets/${id}/history/`)).status(), 404);

  await first.goto(`${origin}/tickets/${id}`);
  await first.getByText("Created · Open").waitFor();
  assert.equal(await first.getByRole("button", { name: "Start work" }).count(), 0);
  const support = await browser.newPage(deviceOptions);
  support.on("request", (request) => appRequests.push(new URL(request.url())));
  await login(support, "support01");
  await support.goto(`${origin}/tickets/${id}`);
  await support.getByRole("button", { name: "Start work" }).click();
  await support.getByText("Open → In Progress").waitFor();
  await support.locator('.status[data-tone="info"]').filter({ hasText: /^In Progress$/ }).waitFor();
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
  await first.getByRole("heading", { name: "Report an issue", exact: true }).waitFor();
  const category = first.locator('select[name="category"]');
  await category.selectOption("Other");
  assert.ok(await category.locator("option").count() >= 10);
  await first.getByLabel("Other category name").fill("Research equipment booking");
  await first.getByLabel("Title", { exact: true }).fill(`Other report ${Date.now()}`);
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
  assert.ok(await support.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  const supportMenu = support.getByRole("navigation", {name:"Main navigation"});
  assert.equal(await supportMenu.getByRole("link").count(), 4);
  for (const label of ["My tickets", "Notices", "Reports", "Report an issue"]) {
    const link = supportMenu.getByRole("link", {name:label, exact:true});
    assert.equal(await link.locator(".menu-icon[aria-hidden=true]").count(), 1);
  }
  await support.goto(`${origin}/support/publications`);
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
  const recoveredTitle = `Recoverable follow-up ${Date.now()}`;
  await first.getByLabel("Title", { exact: true }).fill(recoveredTitle);
  await first.getByLabel("Description").fill("Fictional follow-up with a lost response.");
  await first.getByLabel("Category").selectOption("Academic Systems");
  await first.route("**/api/tickets/", async (route) => {
    const committed = await route.fetch();
    assert.equal(committed.status(), 201);
    await route.fulfill({status: 504, json: {error: {message: "Response interrupted."}}});
  }, { times: 1 });
  await first.getByRole("button", {name:"Submit ticket"}).click();
  await first.getByRole("alert").getByText("Response interrupted.").waitFor();
  await first.reload();
  await first.getByRole("button", {name:"Check previous submission"}).click();
  await first.getByRole("link", {name:"Open ticket"}).click();
  await first.getByRole("heading", {name:recoveredTitle}).waitFor();
  await first.getByRole("button", { name: "Sign out" }).click();
  await first.waitForURL("**/accounts/login/**");
  const loggedOut = await first.request.get(`${origin}/api/tickets/`);
  assert.equal(loggedOut.status(), 403);
  await second.context().clearCookies({name:"sessionid"});
  const focusWait = secondFocusReadyAt - Date.now();
  if (focusWait > 0) await second.waitForTimeout(focusWait);
  await second.evaluate(() => window.dispatchEvent(new Event("focus")));
  await second.waitForURL("**/accounts/login/**");

  const staff = await browser.newPage(deviceOptions);
  await login(staff, "staff01");
  await staff.goto(`${origin}/admin/`);
  await staff.waitForURL("**/admin/login/**");
  const admin = await browser.newPage(deviceOptions);
  const adminRequests = [];
  admin.on("request", request => adminRequests.push(new URL(request.url()).pathname));
  await admin.goto(`${origin}/admin/`);
  await admin.locator('[name="username"]').fill("admin01@example.com");
  await admin.locator('[name="password"]').fill(passwords.admin01);
  await admin.getByRole("button", {name:/^Log in/}).click();
  await admin.getByRole("heading", {name:"Overview", exact:true}).waitFor();
  await admin.locator("#overview-status").getByText(/Checked at/).waitFor();
  const overview = await (await admin.request.get(`${origin}/admin/api/support/dashboard/`)).json();
  assert.equal(await admin.locator("[data-count]").count(), 4);
  assert.ok(overview.recent_incidents.length > 0 && overview.recent_incidents.length <= 4);
  assert.equal(await admin.locator("#recent-incidents li").count(), overview.recent_incidents.length);
  assert.equal(await admin.locator('[data-count="urgent_incidents"]').innerText(), overview.urgent_incidents.toLocaleString());
  assert.equal(await admin.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--campus-purple").trim()), "#7c3aed");
  assert.equal(await support.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--campus-blue").trim()), "#2563eb");
  assert.ok(await admin.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  assert.equal(await admin.locator("#resolution-activity li").count(), 7);
  assert.equal(overview.activity.at(-1).resolved, overview.resolved_today);
  const adminOps = `${origin}/admin/support/tickets`;
  for (const member of [first, staff, support]) {
    assert.equal((await member.request.get(`${origin}/admin/api/support/tickets/`)).status(), 403);
  }
  const denied = await staff.request.get(adminOps, { maxRedirects: 0 });
  assert.equal(denied.status(), 302);
  assert.match(denied.headers().location, /admin\/login/);
  assert.equal((await admin.request.post(`${origin}/admin/api/support/refresh/`, {data:{}})).status(), 403);
  const operationsNav = admin.getByRole("navigation", {name:"Helpdesk operations"});
  const accountFooter = admin.getByRole("contentinfo", {name:"Admin account"});
  await operationsNav.locator('[aria-current="page"]').getByText("Overview").waitFor();
  assert.equal(await admin.locator("#nav-sidebar").count(), 0);
  await accountFooter.getByText("admin01@example.com", {exact:true}).waitFor();
  assert.equal((await admin.request.get(await accountFooter.getByRole("link", {name:"Change password"}).evaluate(link => link.href))).status(), 200);
  const layout = await admin.locator(".campus-overview").boundingBox();
  const headerTypography = () => admin.locator("#header-inner .campus-admin-welcome").evaluate(node => {
    const style = getComputedStyle(node);
    return [style.fontFamily, style.fontSize];
  });
  const overviewTypography = await headerTypography();
  await admin.locator("#header-inner").getByText("Welcome Campus Admin", {exact:true}).waitFor();
  await operationsNav.getByRole("link", {name:"Tickets",exact:true}).click();
  await admin.waitForURL("**/admin/support/tickets");
  await admin.getByRole("heading", {name:"Support tickets",exact:true}).waitFor();
  const workspaceDocument = await admin.locator("body").evaluateHandle(node => node);
  for (const [label, heading] of [
    ["Duplicates", "Review queue"], ["Incidents", "Incidents"], ["Notices", "Publications"],
    ["Reports", "Publications"], ["Tickets", "Support tickets"],
  ]) {
    await operationsNav.getByRole("link", {name:label,exact:true}).click();
    await admin.getByRole("heading", {name:heading,exact:true}).waitFor();
    await admin.locator("#header-inner").getByText("Welcome Campus Admin", {exact:true}).waitFor();
    assert.equal(await admin.locator("#nav-sidebar").count(), 0);
    const { menuBox, contentBox, footerBox } = await admin.evaluate(() => {
      const menu = document.querySelector(".overview-nav")?.getBoundingClientRect();
      const content = document.getElementById("workspace-content")?.getBoundingClientRect();
      const footer = document.querySelector('footer[aria-label="Admin account"]')?.getBoundingClientRect();
      return {
        menuBox: menu ? { y: menu.y, height: menu.height } : null,
        contentBox: content ? { y: content.y, height: content.height } : null,
        footerBox: footer ? { y: footer.y } : null,
      };
    });
    assert.ok(menuBox && contentBox && footerBox);
    assert.ok(contentBox.y >= menuBox.y + menuBox.height - 0.5);
    assert.ok(footerBox.y >= contentBox.y + contentBox.height - 0.5);
    assert.ok(await workspaceDocument.evaluate(node => node === document.body));
    assert.deepEqual(await headerTypography(), overviewTypography);
    await operationsNav.locator('[aria-current="page"]').getByText(label, {exact:false}).waitFor();
    const currentLayout = await admin.locator(".campus-overview").boundingBox();
    assert.ok(Math.abs(currentLayout.x - layout.x) <= 16 && Math.abs(currentLayout.width - layout.width) <= 16);
    assert.ok(await admin.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  }
  await workspaceDocument.dispose();
  await admin.reload();
  await admin.getByRole("heading", {name:"Support tickets",exact:true}).waitFor();
  await operationsNav.locator('[aria-current="page"]').getByText("Tickets").waitFor();
  const refreshed = admin.waitForResponse(response =>
    response.request().method() === "POST" && new URL(response.url()).pathname === "/admin/api/support/refresh/");
  await admin.getByRole("button", {name:"Refresh priority"}).click();
  const refreshResponse = await refreshed;
  assert.equal(refreshResponse.status(), 200);
  assert.ok((await refreshResponse.request().allHeaders())["x-csrftoken"]);
  await admin.getByRole("link", {name:title,exact:true}).click();
  await admin.waitForURL(`**/admin/tickets/${id}`);
  await admin.getByRole("heading", {name:title,exact:true}).waitFor();
  await admin.getByRole("list", {name:"Ticket history"}).getByText("Restored the fictional exam portal.").waitFor();
  const adminImage = admin.getByRole("img", {name:"Image 1",exact:true});
  await adminImage.waitFor();
  assert.match(await adminImage.getAttribute("src"), /^\/admin\/api\//);
  assert.ok(adminRequests.some(path => path.startsWith("/admin/api/support/tickets/")));
  assert.ok(adminRequests.every(path => !path.startsWith("/api/")));
  await admin.goto(`${origin}/admin/`);
  await admin.getByRole("link", {name:/Campus roster/}).click();
  await admin.waitForURL("**/admin/accounts/campusenrollment/**");
  await admin.getByRole("columnheader", {name:/Campus ID/i}).waitFor();
  await admin.goto(`${origin}/admin/`);
  await admin.getByRole("link", {name:/Manage accounts/}).click();
  await admin.waitForURL("**/admin/accounts/user/**");
  await admin.goto(`${origin}/admin/accounts/user/?q=student01`);
  await admin.getByText("student01@example.com", {exact:true}).waitFor();
  assert.equal(await admin.locator("#nav-sidebar").count(), 0);
  await accountFooter.getByRole("link", {name:"Admin overview"}).waitFor();
  for (const path of ["me/", "support/tickets/", `tickets/${id}/files/`]) {
    const denied = await admin.request.get(`${origin}/api/${path}`);
    assert.equal(denied.status(), 403);
    assert.equal((await denied.json()).error.code, "admin_workspace_required");
  }
  await admin.goto(`${origin}/support`);
  await admin.waitForURL("**/admin/");
  await admin.getByRole("heading", {name:"Overview", exact:true}).waitFor();
  const logout = admin.waitForResponse(response =>
    new URL(response.url()).pathname === "/admin/logout/" && response.request().method() === "POST");
  await accountFooter.getByRole("button", {name:"Sign out", exact:true}).click();
  const loggedOutAdmin = await logout;
  assert.equal(loggedOutAdmin.status(), 302);
  await admin.waitForURL("**/admin/login/");
  assert.equal((await admin.request.get(`${origin}/admin/api/me/`)).status(), 403);

  // Desktop 1440 px + 320 px overflow + axe-core + extra query/filter/archive checks
  const a11yCounts = {};
  if (!deviceName) {
    const deskCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const desk = await deskCtx.newPage();
    await login(desk, "student01");
    a11yCounts.studentTickets = await checkAxe(desk, "student /tickets");
    await desk.goto(`${origin}/tickets?page=abc`);
    await desk.getByRole("heading", { name: "My tickets", exact: true }).waitFor();
    await desk.setViewportSize({ width: 320, height: 844 });
    await desk.waitForTimeout(150);
    assert.ok(await desk.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "overflow at 320px on /tickets");

    const supCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const supDesk = await supCtx.newPage();
    await login(supDesk, "support01");
    await supDesk.goto(`${origin}/support`);
    await supDesk.getByRole("heading", { name: "Priority work queue" }).waitFor();
    a11yCounts.supportDashboard = await checkAxe(supDesk, "support /support");
    await supDesk.goto(`${origin}/support/tickets?page=abc`);
    await supDesk.getByRole("heading", { name: "Support tickets", exact: true }).waitFor();
    await supDesk.getByText(/Page 1/i).first().waitFor();
    await supDesk.goto(`${origin}/support/incidents?state=Active`);
    await supDesk.getByRole("heading", { name: "Incidents", exact: true }).waitFor();
    await supDesk.setViewportSize({ width: 320, height: 844 });
    await supDesk.waitForTimeout(150);
    assert.ok(await supDesk.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "overflow at 320px on /support/incidents");

    const admCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const admDesk = await admCtx.newPage();
    await admDesk.goto(`${origin}/admin/`);
    await admDesk.locator('[name="username"]').fill("admin01@example.com");
    await admDesk.locator('[name="password"]').fill(passwords.admin01);
    await admDesk.getByRole("button", { name: /^Log in/ }).click();
    await admDesk.getByRole("heading", { name: "Overview", exact: true }).waitFor();
    await admDesk.locator("#overview-status").getByText(/Checked at/).waitFor();
    a11yCounts.adminOverview = await checkAxe(admDesk, "admin /admin/");
    await admDesk.setViewportSize({ width: 320, height: 844 });
    await admDesk.waitForTimeout(150);
    assert.ok(await admDesk.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "overflow at 320px on /admin/");
    await admCtx.close();
    await supCtx.close();
    await deskCtx.close();
  }

  const profile = deviceName || "390 px requester viewport + 1440/320 px + axe-core";
  console.log(`${browserName} ${browser.version()} (${profile}) verified reporting, history, incidents, priority, role navigation, and one-origin access; axe=${JSON.stringify(a11yCounts)}`);
} finally {
  await browser.close();
}
