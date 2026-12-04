const {
  computeTaskStats,
  filterTasks,
  validateTaskTitle,
  formatPriorityLabel,
} = require("../../frontend/public/utils");

describe("TaskFlow Frontend Utils", () => {
  test("computeTaskStats calculates total, completed, and pending", () => {
    const tasks = [
      { id: 1, title: "T1", completed: true },
      { id: 2, title: "T2", completed: false },
      { id: 3, title: "T3", completed: false },
    ];
    expect(computeTaskStats(tasks)).toEqual({
      total: 3,
      completed: 1,
      pending: 2,
    });
  });

  test("filterTasks filters by completed and pending", () => {
    const tasks = [
      { id: 1, completed: true },
      { id: 2, completed: false },
    ];
    expect(filterTasks(tasks, "completed")).toHaveLength(1);
    expect(filterTasks(tasks, "pending")).toHaveLength(1);
    expect(filterTasks(tasks, "all")).toHaveLength(2);
  });

  test("validateTaskTitle enforces min 2 and max 120 characters", () => {
    expect(validateTaskTitle("A")).toBe(false);
    expect(validateTaskTitle("  OK  ")).toBe(true);
    expect(validateTaskTitle("X".repeat(121))).toBe(false);
  });

  test("formatPriorityLabel returns localized labels", () => {
    expect(formatPriorityLabel("high")).toBe("Alta");
    expect(formatPriorityLabel("medium")).toBe("Media");
    expect(formatPriorityLabel("low")).toBe("Baja");
    expect(formatPriorityLabel("unknown")).toBe("Media");
  });
});
