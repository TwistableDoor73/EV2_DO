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
