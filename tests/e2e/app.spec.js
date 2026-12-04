const { test, expect } = require("@playwright/test");

test.describe("User access and management", () => {
  test("first account manages users and registered users access only their profile", async ({ page }) => {
    const suffix = Date.now();
    const adminEmail = `admin-${suffix}@example.com`;
    const adminPassword = "Admin-pass-123";
    const memberEmail = `member-${suffix}@example.com`;
    const memberPassword = "Member-pass-123";
    const removableEmail = `remove-${suffix}@example.com`;

    await page.goto("/");
    await expect(page.getByTestId("app-title")).toHaveText("Gestión de usuarios");
    await page.getByTestId("register-tab").click();
    await page.getByTestId("register-name").fill("Workspace Admin");
    await page.getByTestId("register-email").fill(adminEmail);
    await page.getByTestId("register-password").fill(adminPassword);
    await page.getByTestId("register-submit").click();

    await expect(page.getByTestId("admin-panel")).toBeVisible();
    await expect(page.getByTestId("account-role")).toHaveText("Administrador");

    await page.getByTestId("new-user-name").fill("Temporary Member");
    await page.getByTestId("new-user-email").fill(removableEmail);
    await page.getByTestId("new-user-password").fill("Temporary-pass-123");
    await page.getByTestId("create-user-submit").click();

    let userRow = page.locator('[data-testid^="user-row-"]').filter({ hasText: removableEmail });
    await expect(userRow).toBeVisible();
    await userRow.getByRole("button", { name: "Editar" }).click();
    await page.getByTestId("edit-name").fill("Updated Member");
    await page.getByTestId("edit-email").fill(memberEmail);
    await page.getByTestId("edit-user-submit").click();
    userRow = page.locator('[data-testid^="user-row-"]').filter({ hasText: memberEmail });
    await expect(userRow).toContainText("Updated Member");

    page.on("dialog", (dialog) => dialog.accept());
    await userRow.getByRole("button", { name: "Eliminar" }).click();
    await expect(userRow).toHaveCount(0);

    await page.getByTestId("new-user-name").fill("Regular Member");
    await page.getByTestId("new-user-email").fill(memberEmail);
    await page.getByTestId("new-user-password").fill(memberPassword);
    await page.getByTestId("create-user-submit").click();
    await expect(page.locator('[data-testid^="user-row-"]').filter({ hasText: memberEmail })).toBeVisible();

    await page.getByTestId("logout-button").click();
    await page.getByTestId("login-email").fill(memberEmail);
    await page.getByTestId("login-password").fill(memberPassword);
    await page.getByTestId("login-submit").click();

    await expect(page.getByTestId("profile-form")).toBeVisible();
    await expect(page.getByTestId("admin-panel")).toBeHidden();
    const usersResponse = await page.evaluate(async () => {
      const response = await fetch("/api/users");
      return response.status;
    });
    expect(usersResponse).toBe(403);

    await page.getByTestId("logout-button").click();
    await page.getByTestId("login-email").fill(adminEmail);
    await page.getByTestId("login-password").fill(adminPassword);
    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("admin-panel")).toBeVisible();
    await expect(page.locator('[data-testid^="user-row-"]').filter({ hasText: memberEmail })).toBeVisible();
  });

  test("invalid credentials show a helpful login error", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("login-email").fill("missing@example.com");
    await page.getByTestId("login-password").fill("wrong-password");
    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("auth-message")).toContainText("incorrectos");
  });
});
