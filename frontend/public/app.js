/* global TaskUtils */

const state = {
  tasks: [],
  filter: "all",
};

const elements = {
  apiStatus: document.getElementById("api-status"),
  statTotal: document.getElementById("stat-total"),
  statCompleted: document.getElementById("stat-completed"),
  statPending: document.getElementById("stat-pending"),
  taskForm: document.getElementById("task-form"),
  titleInput: document.getElementById("task-title"),
  descInput: document.getElementById("task-description"),
  prioritySelect: document.getElementById("task-priority"),
  filterSelect: document.getElementById("filter-status"),
  taskList: document.getElementById("task-list"),
  emptyState: document.getElementById("empty-state"),
  btnSlow: document.getElementById("btn-slow"),
  btnError: document.getElementById("btn-error"),
  feedback: document.getElementById("telemetry-feedback"),
};

async function checkHealth() {
  try {
    const res = await fetch("/health");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    elements.apiStatus.className = "status-pill healthy";
    elements.apiStatus.querySelector("span:last-child").textContent = `API Activa (${data.database})`;
  } catch (err) {
    elements.apiStatus.className = "status-pill error";
    elements.apiStatus.querySelector("span:last-child").textContent = "API Sin Conexión";
  }
}

async function fetchTasks() {
  const res = await fetch("/api/tasks");
  if (!res.ok) throw new Error("Error cargando tareas");
  state.tasks = await res.json();
  render();
}

function renderStats() {
  const stats = TaskUtils.computeTaskStats(state.tasks);
  elements.statTotal.textContent = String(stats.total);
  elements.statCompleted.textContent = String(stats.completed);
  elements.statPending.textContent = String(stats.pending);
}

function renderTasks() {
  const visibleTasks = TaskUtils.filterTasks(state.tasks, state.filter);
  elements.taskList.innerHTML = "";

  if (visibleTasks.length === 0) {
    elements.emptyState.classList.remove("hidden");
    return;
  }
  elements.emptyState.classList.add("hidden");

  visibleTasks.forEach((task) => {
    const li = document.createElement("li");
    li.className = `task-item${task.completed ? " completed" : ""}`;
    li.dataset.testid = `task-item-${task.id}`;

    const infoDiv = document.createElement("div");

    const titleEl = document.createElement("p");
    titleEl.className = "task-title";
    titleEl.textContent = task.title;

    const descEl = document.createElement("p");
    descEl.className = "task-desc";
    descEl.textContent = task.description || "Sin descripción";

    const badgeEl = document.createElement("span");
    badgeEl.className = `badge badge-${task.priority}`;
    badgeEl.textContent = TaskUtils.formatPriorityLabel(task.priority);

    infoDiv.appendChild(titleEl);
    infoDiv.appendChild(descEl);
    infoDiv.appendChild(badgeEl);

    const actionsDiv = document.createElement("div");
    actionsDiv.className = "task-actions";

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "btn btn-secondary btn-small";
    toggleBtn.dataset.testid = `toggle-task-${task.id}`;
    toggleBtn.textContent = task.completed ? "Reabrir" : "Completar";
    toggleBtn.addEventListener("click", () => toggleTask(task));

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "btn btn-danger btn-small";
    deleteBtn.dataset.testid = `delete-task-${task.id}`;
    deleteBtn.textContent = "Eliminar";
    deleteBtn.addEventListener("click", () => deleteTask(task.id));

    actionsDiv.appendChild(toggleBtn);
    actionsDiv.appendChild(deleteBtn);

    li.appendChild(infoDiv);
    li.appendChild(actionsDiv);
    elements.taskList.appendChild(li);
  });
}

function render() {
  renderStats();
  renderTasks();
}

async function createTask(event) {
  event.preventDefault();
  const title = elements.titleInput.value;
  if (!TaskUtils.validateTaskTitle(title)) {
    elements.feedback.textContent = "El título debe tener entre 2 y 120 caracteres.";
    return;
  }

  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: title.trim(),
      description: elements.descInput.value.trim(),
      priority: elements.prioritySelect.value,
    }),
  });

  if (res.ok) {
    elements.taskForm.reset();
    elements.prioritySelect.value = "medium";
    await fetchTasks();
  }
}

async function toggleTask(task) {
  const res = await fetch(`/api/tasks/${task.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ completed: !task.completed }),
  });
  if (res.ok) {
    await fetchTasks();
  }
}

async function deleteTask(id) {
  const res = await fetch(`/api/tasks/${id}`, { method: "DELETE" });
  if (res.ok) {
    await fetchTasks();
  }
}

async function triggerSlowRequest() {
  elements.feedback.textContent = "Ejecutando petición lenta...";
  const res = await fetch("/api/simulate-slow?delay_ms=400");
  const data = await res.json();
  elements.feedback.textContent = `Traza lenta registrada (${data.delay_ms} ms)`;
}

async function triggerErrorRequest() {
  elements.feedback.textContent = "Generando error 500 controlado...";
  const res = await fetch("/api/simulate-error");
  elements.feedback.textContent = `Error HTTP ${res.status} enviado a OpenObserve`;
}

elements.taskForm.addEventListener("submit", createTask);
elements.filterSelect.addEventListener("change", (e) => {
  state.filter = e.target.value;
  renderTasks();
});
elements.btnSlow.addEventListener("click", triggerSlowRequest);
elements.btnError.addEventListener("click", triggerErrorRequest);

checkHealth();
fetchTasks();
