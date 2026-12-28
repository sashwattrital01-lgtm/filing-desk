import { test, expect } from "@playwright/test";
test("Trace a supported answer to its source", async ({ page }) => {
  await page.goto("/");
  const next = page.waitForResponse((r) => r.url().endsWith("/ask"));
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const data = await (await next).json();
  expect(data.sources.length).toBeGreaterThan(0);
  await expect(page.getByTestId("answer")).toContainText(data.answer);
  await expect(page.getByTestId("answer").locator("a").first()).toHaveAttribute(
    "href",
    data.sources[0].url,
  );
  await page.getByRole("button", { name: "Example 2" }).click();
  await expect(page.getByTestId("answer")).toHaveCount(0);
});
