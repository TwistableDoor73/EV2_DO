class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

const elements = {
  authScreen: document.getElementById("auth-screen"),
  appShell: document.getElementById("app-shell"),
  loginTab: document.getElementById("login-tab"),
  registerTab: document.getElementById("register-tab"),
  loginForm: document.getElementById("login-form"),
  registerForm: document.getElementById("register-form"),
  authMessage: document.getElementById("auth-message"),
  accountName: document.getElementById("account-name"),
  accountRole: document.getElementById("account-role"),
  profileAvatar: document.getElementById("profile-avatar"),
  profileForm: document.getElementById("profile-form"),
  profileName: document.getElementById("profile-name"),
  profileEmail: document.getElementById("profile-email"),
  profilePassword: document.getElementById("profile-password"),
  adminPanel: document.getElementById("admin-panel"),
  createUserForm: document.getElementById("create-user-form"),
  userList: document.getElementById("user-list"),
  usersEmpty: document.getElementById("users-empty"),
  dashboardMessage: document.getElementById("dashboard-message"),
  userDialog: document.getElementById("user-dialog"),
  editUserForm: document.getElementById("edit-user-form"),
  editName: document.getElementById("edit-name"),
  editEmail: document.getElementById("edit-email"),
  editPassword: document.getElementById("edit-password"),
  editActive: document.getElementById("edit-active"),
};

let currentUser = null;
let editingUserId = null;

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, { ...options, headers });
  let result = null;
  if (response.status !== 204) {
    result = await response.json().catch(() => null);
  }

  if (!response.ok) {
    const detail = result && result.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(". ")
      : detail || "No se pudo completar la solicitud.";
    throw new ApiError(message, response.status);
  }
  return result;
}

function formValues(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function setAuthMessage(message = "", kind = "") {
  elements.authMessage.textContent = message;
  elements.authMessage.className = `message${kind ? ` ${kind}` : ""}`;
}

function setDashboardMessage(message = "", kind = "") {
  elements.dashboardMessage.textContent = message;
  elements.dashboardMessage.className = `notice${kind ? ` ${kind}` : ""}`;
  elements.dashboardMessage.hidden = !message;
}

function showAuth() {
  elements.appShell.hidden = true;
  elements.authScreen.hidden = false;
  elements.loginForm.reset();
  elements.registerForm.reset();
  setAuthTab("login");
}

function showDashboard(user) {
  currentUser = user;
  elements.authScreen.hidden = true;
  elements.appShell.hidden = false;
  elements.accountName.textContent = user.full_name;
  elements.accountRole.textContent = user.role === "admin" ? "Administrador" : "Usuario";
  elements.profileAvatar.textContent = user.full_name.trim().charAt(0).toUpperCase() || "U";
  elements.profileName.value = user.full_name;
  elements.profileEmail.value = user.email;
  elements.profilePassword.value = "";
  elements.adminPanel.hidden = user.role !== "admin";
  setDashboardMessage("");
}

function setAuthTab(tab) {
  const showLogin = tab === "login";
  elements.loginTab.classList.toggle("active", showLogin);
  elements.registerTab.classList.toggle("active", !showLogin);
  elements.loginTab.setAttribute("aria-selected", String(showLogin));
  elements.registerTab.setAttribute("aria-selected", String(!showLogin));
  elements.loginForm.hidden = !showLogin;
  elements.registerForm.hidden = showLogin;
  setAuthMessage("");
}

async function authenticate(path, form) {
  try {
    const user = await request(path, {
      method: "POST",
      body: JSON.stringify(formValues(form)),
    });
    form.reset();
    showDashboard(user);
    if (user.role === "admin") {
      await loadUsers();
    }
  } catch (error) {
    setAuthMessage(error.message);
  }
}

async function loadUsers() {
  try {
    const users = await request("/api/users");
    renderUsers(users);
  } catch (error) {
    if (error.status === 401) {
      showAuth();
      setAuthMessage("Tu sesión expiró. Inicia sesión nuevamente.");
      return;
    }
    setDashboardMessage(error.message);
  }
}

function makeCell(className, value) {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = value;
  return cell;
}

function renderUsers(users) {
  elements.userList.replaceChildren();
  elements.usersEmpty.hidden = users.length > 0;

  users.forEach((user) => {
    const row = document.createElement("tr");
    row.dataset.testid = `user-row-${user.id}`;
    row.appendChild(makeCell("user-name-cell", user.full_name));
    row.appendChild(makeCell("user-email-cell", user.email));

    const roleCell = document.createElement("td");
    const roleTag = document.createElement("span");
    roleTag.className = `role-tag${user.role === "admin" ? " admin" : ""}`;
    roleTag.textContent = user.role === "admin" ? "Administrador" : "Usuario";
    roleCell.appendChild(roleTag);
    row.appendChild(roleCell);

    const stateCell = document.createElement("td");
    const stateTag = document.createElement("span");
    stateTag.className = `state-tag ${user.is_active ? "active" : "inactive"}`;
    stateTag.textContent = user.is_active ? "Activa" : "Inactiva";
    stateCell.appendChild(stateTag);
    row.appendChild(stateCell);

    const actionsCell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "row-actions";
    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "button button-quiet";
    editButton.textContent = "Editar";
    editButton.dataset.testid = `edit-user-${user.id}`;
    editButton.addEventListener("click", () => openEditDialog(user));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "button button-danger";
    deleteButton.textContent = "Eliminar";
    deleteButton.dataset.testid = `delete-user-${user.id}`;
    deleteButton.disabled = user.id === currentUser.id;
    deleteButton.title = deleteButton.disabled ? "No puedes eliminar tu propia cuenta" : "";
    deleteButton.addEventListener("click", () => deleteUser(user));

    actions.append(editButton, deleteButton);
    actionsCell.appendChild(actions);
    row.appendChild(actionsCell);
    elements.userList.appendChild(row);
  });
}

function openEditDialog(user) {
  editingUserId = user.id;
  elements.editName.value = user.full_name;
  elements.editEmail.value = user.email;
  elements.editPassword.value = "";
  elements.editActive.checked = user.is_active;
  elements.editActive.disabled = user.id === currentUser.id;
  elements.userDialog.showModal();
}

async function deleteUser(user) {
  if (!window.confirm(`¿Eliminar la cuenta de ${user.full_name}?`)) return;
  try {
    await request(`/api/users/${user.id}`, { method: "DELETE" });
    setDashboardMessage("Usuario eliminado.", "success");
    await loadUsers();
  } catch (error) {
    setDashboardMessage(error.message);
  }
}

elements.loginTab.addEventListener("click", () => setAuthTab("login"));
elements.registerTab.addEventListener("click", () => setAuthTab("register"));
elements.loginForm.addEventListener("submit", (event) => {
  event.preventDefault();
  authenticate("/api/auth/login", elements.loginForm);
});
elements.registerForm.addEventListener("submit", (event) => {
  event.preventDefault();
  authenticate("/api/auth/register", elements.registerForm);
});

elements.profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    full_name: elements.profileName.value,
    email: elements.profileEmail.value,
  };
  if (elements.profilePassword.value) payload.password = elements.profilePassword.value;

  try {
    const user = await request(`/api/users/${currentUser.id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    showDashboard(user);
    setDashboardMessage("Tu perfil se actualizó correctamente.", "success");
  } catch (error) {
    setDashboardMessage(error.message);
  }
});

elements.createUserForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await request("/api/users", {
      method: "POST",
      body: JSON.stringify(formValues(elements.createUserForm)),
    });
    elements.createUserForm.reset();
    setDashboardMessage("Usuario creado correctamente.", "success");
    await loadUsers();
  } catch (error) {
    setDashboardMessage(error.message);
  }
});

elements.editUserForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    full_name: elements.editName.value,
    email: elements.editEmail.value,
    is_active: elements.editActive.checked,
  };
  if (elements.editPassword.value) payload.password = elements.editPassword.value;

  try {
    const updatedUser = await request(`/api/users/${editingUserId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    elements.userDialog.close();
    if (updatedUser.id === currentUser.id) showDashboard(updatedUser);
    setDashboardMessage("Usuario actualizado correctamente.", "success");
    await loadUsers();
  } catch (error) {
    setDashboardMessage(error.message);
  }
});

document.getElementById("close-dialog").addEventListener("click", () => elements.userDialog.close());
document.getElementById("cancel-dialog").addEventListener("click", () => elements.userDialog.close());
document.getElementById("logout-button").addEventListener("click", async () => {
  try {
    await request("/api/auth/logout", { method: "POST" });
    currentUser = null;
    showAuth();
  } catch (error) {
    setDashboardMessage(error.message);
  }
});

async function initialize() {
  try {
    const user = await request("/api/auth/me");
    showDashboard(user);
    if (user.role === "admin") await loadUsers();
  } catch (error) {
    showAuth();
    if (error.status !== 401) {
      setAuthMessage(`No se pudo conectar con el servidor: ${error.message}`);
    }
  }
}

initialize();
