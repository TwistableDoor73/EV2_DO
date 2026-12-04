"""Unit and API integration tests for the TaskFlow FastAPI backend."""


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] == "ok"
    assert body["service"] == "taskflow-api"


def test_task_crud_lifecycle(client):
    # Create
    create_resp = client.post(
        "/api/tasks",
        json={
            "title": "Configurar OpenObserve",
            "description": "Importar dashboard y alertas",
            "priority": "high",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["title"] == "Configurar OpenObserve"
    assert created["priority"] == "high"
    assert created["completed"] is False
    task_id = created["id"]

    # List
    list_resp = client.get("/api/tasks")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == task_id

    # Update
    patch_resp = client.patch(f"/api/tasks/{task_id}", json={"completed": True})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["completed"] is True

    # Delete
    del_resp = client.delete(f"/api/tasks/{task_id}")
    assert del_resp.status_code == 204

    # Confirm empty
    assert client.get("/api/tasks").json() == []


def test_create_task_validation_error(client):
    resp = client.post("/api/tasks", json={"title": "A", "priority": "high"})
    assert resp.status_code == 422


def test_update_and_delete_missing_task_returns_404(client):
    assert client.patch("/api/tasks/9999", json={"completed": True}).status_code == 404
    assert client.delete("/api/tasks/9999").status_code == 404


def test_observability_demo_endpoints(client):
    slow_resp = client.get("/api/simulate-slow?delay_ms=50")
    assert slow_resp.status_code == 200
    assert slow_resp.json()["delay_ms"] == 50

    err_resp = client.get("/api/simulate-error")
    assert err_resp.status_code == 500
    assert "Simulated server error" in err_resp.json()["detail"]


def _register(client, email, full_name="Test User", password="secure-pass-123"):
    return client.post(
        "/api/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )


def test_registration_login_and_admin_user_crud(client):
    admin_response = _register(client, "admin@example.com", "First Admin")
    assert admin_response.status_code == 201
    admin = admin_response.json()
    assert admin["role"] == "admin"
    assert "password_hash" not in admin
    assert client.cookies.get("taskflow_session")
    assert client.get("/api/auth/me").json()["email"] == "admin@example.com"

    created_response = client.post(
        "/api/users",
        json={
            "email": "member@example.com",
            "full_name": "Team Member",
            "password": "another-pass-123",
        },
    )
    assert created_response.status_code == 201
    member = created_response.json()
    assert member["role"] == "user"

    listed = client.get("/api/users")
    assert listed.status_code == 200
    assert {user["email"] for user in listed.json()} == {
        "admin@example.com",
        "member@example.com",
    }

    updated = client.patch(
        f"/api/users/{member['id']}",
        json={"full_name": "Updated Member", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Updated Member"
    assert updated.json()["is_active"] is False

    deleted = client.delete(f"/api/users/{member['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/users").json() == [admin]


def test_regular_user_can_only_edit_own_profile(client):
    admin_response = _register(client, "admin@example.com", "First Admin")
    member_response = _register(client, "member@example.com", "Member")
    assert member_response.status_code == 201
    member_id = member_response.json()["id"]
    admin_id = admin_response.json()["id"]
    assert member_response.json()["role"] == "user"

    assert client.get("/api/users").status_code == 403
    self_update = client.patch(
        f"/api/users/{member_id}",
        json={"full_name": "My Updated Name"},
    )
    assert self_update.status_code == 200
    assert self_update.json()["full_name"] == "My Updated Name"

    other_update = client.patch(
        f"/api/users/{admin_id}",
        json={"full_name": "Unauthorized Change"},
    )
    assert other_update.status_code == 403
    assert client.delete(f"/api/users/{admin_id}").status_code == 403


def test_authentication_rejects_bad_credentials_and_revokes_logout(client):
    assert client.get("/api/auth/me").status_code == 401
    assert _register(client, "admin@example.com").status_code == 201
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/api/auth/login",
        json={"email": "ADMIN@example.com", "password": "secure-pass-123"},
    )
    assert good_login.status_code == 200
    assert client.get("/api/auth/me").status_code == 200

    user_id = good_login.json()["id"]
    password_update = client.patch(
        f"/api/users/{user_id}",
        json={"password": "new-secure-pass-456"},
    )
    assert password_update.status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    assert client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "secure-pass-123"},
    ).status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "new-secure-pass-456"},
    ).status_code == 200


def test_registration_normalizes_email_and_rejects_duplicates(client):
    first = _register(client, " Person@Example.com ")
    assert first.status_code == 201
    duplicate = _register(client, "person@example.com")
    assert duplicate.status_code == 409


def test_last_admin_cannot_be_deactivated_or_deleted(client):
    admin = _register(client, "admin@example.com").json()
    deactivate = client.patch(
        f"/api/users/{admin['id']}",
        json={"is_active": False},
    )
    assert deactivate.status_code == 400
    delete = client.delete(f"/api/users/{admin['id']}")
    assert delete.status_code == 400
