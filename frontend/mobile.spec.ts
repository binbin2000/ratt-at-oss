import { test, expect } from "@playwright/test";
test.use({
  viewport: { width: 390, height: 844 },
  hasTouch: true,
  isMobile: true,
  launchOptions: { executablePath: process.env.CHROME },
});
test("mobilplanering i en separat demoinstans", async ({ page }) => {
  await page.route("https://images.unsplash.com/**", (r) => r.abort());
  await page.goto("http://127.0.0.1:18800");
  await expect(page.getByText("Demoläge", { exact: true })).toBeVisible();
  await expect(page.locator("article")).toHaveCount(7);
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Nästa vecka").click();
  await expect(button("Välj middag")).toHaveCount(7);
  await button("Planera veckan").click();
  await button("Skapa veckoförslag").click();
  await expect(page.locator("article .meal")).toHaveCount(7);
  await page.getByTitle("Lås måndag", { exact: true }).click();
  await expect(page.getByTitle("Lås upp måndag")).toBeVisible();
  await page.getByTitle("Byt middag på tisdag").click();
  await page.locator("textarea").fill("max 25 minuter");
  await button("Ge mig förslag").click();
  await expect(page.locator(".results button")).toHaveCount(3);
  await page.locator(".results button").first().click();
  await page.getByText(/Välj till tisdag/).click();
  await expect(page.locator("dialog")).toHaveCount(0);
  await button("Spara vecka").click();
  const checkboxes = page.getByRole("checkbox");
  for (let i = 1; i < 7; i++) await checkboxes.nth(i).uncheck();
  await button("Spara 1 middag").click();
  await expect(page.locator(".saved")).toHaveCount(1);
  await button("Smakprofil").click();
  await page.getByLabel("Helst inte").fill("oliver");
  await button("Spara smakprofil").click();
  await expect(page.getByText(/Sparat. Nya förslag/)).toBeVisible();
  await page.reload();
  await button("Smakprofil").click();
  await expect(page.getByLabel("Helst inte")).toHaveValue("oliver");
  for (const width of [320, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    await button("Veckan").click();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
  }
});
