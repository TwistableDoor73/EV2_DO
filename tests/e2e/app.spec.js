const { test, expect } = require("@playwright/test");

test.describe("TaskFlow E2E — Frontend & Backend Integration", () => {
  test("Backend health and CRUD endpoints respond properly", async ({ request }) => {
    const health = await request.get("/health");
    expect(health.status()).toBe(200);
    const healthData = await health.json();
    expect(healthData.status).toBe("healthy");
    expect(healthData.database).toBe("ok");

    const createRes = await request.post("/api/tasks", {
      data: {
        title: "API E2E Task",
        description: "Creada vía Playwright APIRequestContext",
        priority: "high",
      },
    });
    expect(createRes.status()).toBe(201);
    const created = await createRes.json();
    expect(created.title).toBe("API E2E Task");

    const delRes = await request.delete(`/api/tasks/${created.id}`);
    expect(delRes.status()).toBe(204);
  });

  test("UI renders header, API status, and manages complete task lifecycle", async ({ page }) => {
    await page.goto("/");

    // Verify visual components
    await expect(page.getByTestId("app-title")).toHaveText("TaskFlow OpsBoard");
    await expect(page.getByTestId("api-status")).toContainText("API Activa");

    const uniqueTitle = `E2E Playwright ${Date.now()}`;

    // Create task through the visual form
    await page.getByTestId("task-title-input").fill(uniqueTitle);
    await page.getByTestId("task-desc-input").fill("Validación visual y backend");
    await page.getByTestId("task-priority-select").selectOption("high");
    await page.getByTestId("submit-task-btn").click();

    const taskRow = page.locator(".task-item", { hasText: uniqueTitle });
    await expect(taskRow).toBeVisible();
    await expect(taskRow).toContainText("Alta");

    // Toggle completion
    await taskRow.getByRole("button", { name: "Completar" }).click();
    await expect(taskRow).toHaveClass(/completed/);

    // Filter completed
    await page.getByTestId("filter-status").selectOption("completed");
    await expect(taskRow).toBeVisible();

    // Reset filter and delete task
    await page.getByTestId("filter-status").selectOption("all");
    await taskRow.getByRole("button", { name: "Eliminar" }).click();
    await expect(taskRow).toHaveCount(0);
  });

  test("Observability demo buttons trigger backend endpoints cleanly", async ({ page }) => {
    await page.goto("/");

    await page.getByTestId("btn-simulate-slow").click();
    await expect(page.getByTestId("telemetry-feedback")).toContainText("Traza lenta registrada");

    await page.getByTestId("btn-simulate-error").click();
    await expect(page.getByTestId("telemetry-feedback")).toContainText("Error HTTP 500 enviado a OpenObserve");
  });
});
