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
  await page.goto("/");
  await page.getByRole("link", { name: "Explore 24 sample cases" }).click();
  await expect(page.getByRole("heading", { name: "Explore 24 sample cases" })).toBeVisible();
  await expect(page.locator("section a[href^='/demo/']")).toHaveCount(24);
  await audit(page);
  await page.getByRole("link", { name: /Brown library wallet/ }).click();
  await expect(page.getByRole("heading", { name: "Recovered" })).toBeVisible();
  await expect(page.getByText("Read-only demo", { exact: true })).toBeVisible();
  await page.goto("/report-lost");
  await expect(page.getByRole("link", { name: "Sign in to continue" })).toHaveAttribute("href", "/login?next=/report-lost");
  await expect(page.getByLabel("Item Name")).toHaveCount(0);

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
  const previous = new Date(Date.now() - 3 * 60 * 60 * 1000);
  const lossTime = new Date(previous.getTime() - previous.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  await page.getByLabel("Date & Approximate Time").fill(lossTime);
  const uploadResponse = page.waitForResponse((response) => response.url().endsWith("/api/images/upload"));
  const originalSize = await page.locator("#report-photo").evaluate(async (element: HTMLInputElement) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1600;
    canvas.height = 1100;
    const context = canvas.getContext("2d", { alpha: false })!;
    const image = context.createImageData(canvas.width, canvas.height);
    const pixels = new Uint32Array(image.data.buffer);
    let seed = 12345678;
    for (let index = 0; index < pixels.length; index++) {
      seed ^= seed << 13;
      seed ^= seed >>> 17;
      seed ^= seed << 5;
      pixels[index] = seed | 0xff000000;
    }
    context.putImageData(image, 0, 0);
    const png = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!png) throw new Error("Could not create the sample photo");
    const transfer = new DataTransfer();
    transfer.items.add(new File([png], "large-sample.png", { type: "image/png" }));
    element.files = transfer.files;
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return png.size;
  });
  expect(originalSize).toBeGreaterThan(4_000_000);
  const uploaded = await uploadResponse;
  expect(uploaded.ok()).toBe(true);
  expect(await uploaded.json()).toHaveProperty("image_id", expect.any(String));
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

test("each page template passes mobile accessibility checks", async ({ page }) => {
  test.setTimeout(150_000);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("https://tile.openstreetmap.org/**", (route) => route.abort());
  await page.route("https://*.tile.openstreetmap.org/**", (route) => route.abort());

  const scanRoutes = async (paths: string[]) => {
    for (const path of paths) {
      await test.step(path, async () => {
        const response = await page.goto(path);
        expect(response?.ok()).toBe(true);
        await expect.soft(page.locator("main h1"), path).toHaveCount(1);
        if (path === "/admin") await expect(page.getByRole("region", { name: "Security & Investigation Audit Trail" })).toBeVisible();
        if (path === "/admin/users") await expect(page.getByRole("combobox").first()).toBeVisible();
        const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
        expect.soft(scan.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)]), path).toEqual([]);
        expect.soft(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path).toBe(true);
      });
    }
  };

  await scanRoutes(["/", "/demo", "/demo/library-wallet", "/login", "/lost-items", "/found-items"]);
  await page.getByRole("link", { name: "Sign in", exact: true }).first().focus();
  await expect(page.getByRole("link", { name: "Sign in", exact: true }).first()).toBeFocused();
  await signIn(page, "alex.chen@northbridge.edu", "Detective123!", "/dashboard");
  await scanRoutes([
    "/dashboard", "/report-lost", "/report-found", "/investigations", "/matches/match-wallet-1",
    "/verification/match-wallet-1", "/my-reports", "/notifications", "/recovery",
  ]);

  await signOut(page);
  await signIn(page, "super.admin@northbridge.edu", "Super123!", "/admin");
  await scanRoutes(["/admin", "/admin/users", "/settings"]);
});
