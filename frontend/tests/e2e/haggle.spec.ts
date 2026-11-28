import { test, expect } from "@playwright/test";

test("haggle frontend smoke flow across screens, dark mode, and simulator presets", async ({
  page,
}) => {
  await page.goto("/");

  // 1. Overview KPIs loaded from seeded backend
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await expect(page.getByText("Total Revenue")).toBeVisible();
  await expect(page.getByText("Manipulations Blocked")).toBeVisible();

  // 2. Navigate to AI Battle Arena and run an autonomous AI vs AI battle
  await page.getByRole("button", { name: "AI Battle Arena" }).click();
  await expect(page.getByRole("heading", { name: "AI Battle Arena" })).toBeVisible();
  await page.getByRole("button", { name: "Start AI vs AI Battle" }).click();
  await expect(page.getByText("BUYER AI •").first()).toBeVisible({ timeout: 10000 });
  await expect(page.getByText("HAGGLE SELLER •").first()).toBeVisible({ timeout: 10000 });

  // 3. Navigate to Simulator Lab and run Fair Deal + Manipulation presets
  await page.getByRole("button", { name: "Simulator Lab" }).click();
  await expect(page.getByRole("heading", { name: "Simulator Lab" })).toBeVisible();
  await page.getByRole("button", { name: "Run Fair Deal" }).click();
  await expect(page.getByText("Latest Run:")).toBeVisible({ timeout: 10000 });
  await page.getByRole("button", { name: "Run Attack Preset" }).click();
  await expect(page.getByText("WALK_AWAY").first()).toBeVisible({
    timeout: 10000,
  });

  // 3. Navigate to Sellers and verify seeded stores
  await page.getByRole("button", { name: "Sellers" }).click();
  await expect(page.getByText("Peak & Pour Outfitters")).toBeVisible();

  // 4. Navigate to Live Negotiations and send a live improvised offer
  await page.getByRole("button", { name: "Live Negotiations" }).click();
  await page.getByRole("button", { name: "New Live Session" }).click();
  await page.getByLabel("Offer price in dollars").fill("34.00");
  await page.getByLabel("Buyer message text").fill("I will take it at list price.");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("OFFER_ACCEPTED")).toBeVisible({ timeout: 10000 });

  // 5. Switch to Settings and toggle Dark theme
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "dark", exact: true }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
});
