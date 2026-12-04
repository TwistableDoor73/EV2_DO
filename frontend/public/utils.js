/**
 * Pure utility functions shared between the browser UI and Jest unit tests.
 */

function computeTaskStats(tasks) {
  const total = Array.isArray(tasks) ? tasks.length : 0;
  const completed = Array.isArray(tasks) ? tasks.filter((t) => Boolean(t.completed)).length : 0;
  return {
    total,
    completed,
    pending: total - completed,
  };
}

function filterTasks(tasks, statusFilter) {
  if (!Array.isArray(tasks)) return [];
  if (statusFilter === "completed") return tasks.filter((t) => Boolean(t.completed));
  if (statusFilter === "pending") return tasks.filter((t) => !t.completed);
  return tasks;
}

function validateTaskTitle(title) {
  if (typeof title !== "string") return false;
  const trimmed = title.trim();
  return trimmed.length >= 2 && trimmed.length <= 120;
}

function formatPriorityLabel(priority) {
  const labels = {
    high: "Alta",
    medium: "Media",
    low: "Baja",
  };
  return labels[priority] || "Media";
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    computeTaskStats,
    filterTasks,
    validateTaskTitle,
    formatPriorityLabel,
  };
} else if (typeof window !== "undefined") {
  window.TaskUtils = {
    computeTaskStats,
    filterTasks,
    validateTaskTitle,
    formatPriorityLabel,
  };
}
