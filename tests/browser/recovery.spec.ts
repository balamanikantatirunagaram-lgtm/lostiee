import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function audit(page: Page) {
  const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(scan.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
}

async function signIn(page: Page, email: string, password: string, destination: string) {
  await page.goto("/login");
  await expect(page.getByText("Demo Campus Accounts")).toBeVisible();
  await page.getByLabel("Campus Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign In", exact: true }).click();
  await expect(page).toHaveURL(destination);
}

async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("link", { name: "Sign in", exact: true }).first()).toBeVisible();
}

test("mobile reporting and independent dual handover", async ({ page }) => {
  page.setDefaultTimeout(12_000);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("https://tile.openstreetmap.org/**", (route) => route.abort());
  await page.goto("/login");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await audit(page);

  await page.goto("/lost-items");
  const upload = page.getByLabel("Search by photo");
  await upload.focus();
  await expect(upload).toBeFocused();
  await audit(page);

  await signIn(page, "alex.chen@northbridge.edu", "Detective123!", "/dashboard");
  expect((await page.context().cookies()).some((cookie) => cookie.name === "detective_session" && cookie.httpOnly)).toBe(true);
  await page.goto("/report-lost");
  await expect(page.getByRole("button", { name: "Use map center as location" })).toBeEnabled();
  await page.getByLabel("Item Name").fill("Browser test book");
  await page.getByLabel("Item Description").fill("Blue paperback from the science library");
  await page.getByLabel("Last Known Location").fill("Science Library");
  await page.getByLabel("Date & Approximate Time").fill("2026-12-10T10:00");
  await audit(page);
  await page.getByRole("button", { name: /Submit Lost Report/ }).click();
  await expect(page.getByText(/Investigation Launched/)).toBeVisible();

  await page.goto("/matches/match-wallet-1");
  await page.getByRole("button", { name: "Continue Verification" }).click();
  await page.getByLabel(/interior lining/).fill("Navy blue");
  await page.getByLabel(/coin pocket/).fill("Brass guitar pick");
  await page.getByLabel(/commuter card/).fill("Transit metro card");
  await audit(page);
  await page.getByRole("button", { name: "Submit Verification Answers" }).click();
  await expect(page.getByText(/Submitted for Administrator Review/)).toBeVisible();
  await page.goto("/recovery");
  await expect(page.getByText(/administrator must approve/)).toBeVisible();
  await signOut(page);

  await signIn(page, "security.admin@northbridge.edu", "Admin123!", "/admin");
  await expect(page.getByRole("heading", { name: "Administrator Command Center" })).toBeVisible();
  await audit(page);
  await page.goto("/notifications");
  await expect(page.getByRole("heading", { name: "Ownership review needed" })).toBeVisible();
  await audit(page);
  await page.getByRole("link", { name: "Review case evidence" }).click();
  await expect(page.getByRole("list", { name: "Case progress" })).toBeVisible();
  await page.getByRole("button", { name: /Approve Ownership/ }).click();
  await expect(page.getByText(/Staff decision · approve/)).toBeVisible();
  await page.goto("/recovery");
  const nextDay = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const localAppointment = new Date(nextDay.getTime() - nextDay.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  await page.getByLabel("Custody desk").fill("Library front desk");
  await page.getByLabel("Handover date and time").fill(localAppointment);
  await page.getByRole("button", { name: "Schedule handover", exact: true }).click();
  await expect(page.getByText("The handover appointment is saved and the owner has been notified.")).toBeVisible();
  await signOut(page);

  await signIn(page, "alex.chen@northbridge.edu", "Detective123!", "/dashboard");
  await page.goto("/notifications");
  const appointmentNotice = page.getByRole("listitem").filter({ hasText: "Handover appointment updated" });
  await expect(appointmentNotice).toBeVisible();
  await appointmentNotice.getByRole("button", { name: /Mark as read/ }).click();
  await expect(appointmentNotice.getByRole("button", { name: /Mark as read/ })).toHaveCount(0);
  await appointmentNotice.getByRole("link", { name: "Open handover" }).click();
  await expect(page.getByText("Library front desk", { exact: true })).toBeVisible();
  const code = await page.getByText(/^NBU-[A-F0-9]{16}$/).innerText();
  await page.getByLabel(/Handover verification code/).fill(code);
  await audit(page);
  await page.getByRole("button", { name: "Confirm Item Received" }).click();
  await expect(page.getByText(/Owner: Confirmed/)).toBeVisible();
  await signOut(page);

  await signIn(page, "security.admin@northbridge.edu", "Admin123!", "/admin");
  await page.goto("/recovery");
  await page.getByLabel(/Handover verification code/).fill(code);
  await page.getByRole("button", { name: "Confirm Authority Release" }).click();
  await expect(page.getByText("Recovered", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/dashboard");
  await expect(page.getByRole("navigation", { name: "Primary navigation" })).toBeVisible();
  await audit(page);
});
