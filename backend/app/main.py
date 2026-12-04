"""TaskFlow FastAPI Application with OpenTelemetry instrumentation."""

import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from opentelemetry import trace
from sqlalchemy import text
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Task
from .schemas import HealthOut, TaskCreate, TaskOut, TaskUpdate
from .telemetry import configure_telemetry
from .auth import router as auth_router

logger = logging.getLogger("taskflow.api")
tracer = trace.get_tracer("taskflow.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema on startup."""
    Base.metadata.create_all(bind=engine)
    logger.info("TaskFlow API started and database schema verified")
    yield
    logger.info("TaskFlow API shutting down")


app = FastAPI(
    title="TaskFlow User Management API",
    version="1.0.0",
    description="API de autenticación y administración de usuarios instrumentada con OpenTelemetry.",
    lifespan=lifespan,
)
app.include_router(auth_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

telemetry = configure_telemetry(app, db_engine=engine)


@app.middleware("http")
async def observe_http_requests(request: Request, call_next):
    """Record latency, request volume, error rates, statusCode, and timestamp per endpoint."""
    start = time.perf_counter()
    endpoint = request.url.path
    method = request.method
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    except Exception:
        logger.exception(
            "Unhandled exception while processing request",
            extra={"endpoint": endpoint, "method": method, "statusCode": 500},
        )
        raise
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        route = request.scope.get("route")
        route_path = route.path if route else endpoint
        now_iso = datetime.now(timezone.utc).isoformat()

        attrs = {
            "endpoint": route_path,
            "method": method,
            "statusCode": str(status_code),
        }

        telemetry.request_counter.add(1, attributes=attrs)
        telemetry.latency_histogram.record(duration_ms, attributes=attrs)
        if status_code >= 400:
            telemetry.error_counter.add(1, attributes=attrs)

        logger.info(
            "HTTP %s %s -> %s (%.2f ms) at %s",
            method,
            route_path,
            status_code,
            duration_ms,
            now_iso,
            extra={
                "endpoint": route_path,
                "method": method,
                "statusCode": status_code,
                "duration_ms": duration_ms,
            },
        )


@app.get("/health", response_model=HealthOut, tags=["system"])
def health_check(db: Session = Depends(get_db)) -> HealthOut:
    """Verify service and database connectivity."""
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        db_status = "error"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc

    return HealthOut(
        status="healthy",
        service=os.getenv("OTEL_SERVICE_NAME", "taskflow-api"),
        environment=os.getenv("APP_ENV", "development"),
        database=db_status,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/tasks", response_model=list[TaskOut], tags=["tasks"])
def list_tasks(db: Session = Depends(get_db)) -> list[Task]:
    """List all tasks ordered from newest to oldest."""
    with tracer.start_as_current_span("service.list_tasks") as span:
        tasks = db.query(Task).order_by(Task.id.desc()).all()
        span.set_attribute("tasks.count", len(tasks))
        return tasks


@app.post("/api/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED, tags=["tasks"])
def create_task(payload: TaskCreate, db: Session = Depends(get_db)) -> Task:
    """Create a new task in the database."""
    with tracer.start_as_current_span("service.create_task") as span:
        span.set_attribute("task.priority", payload.priority)
        task = Task(
            title=payload.title.strip(),
            description=payload.description.strip(),
            priority=payload.priority,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        span.set_attribute("task.id", task.id)
        logger.info("Created task id=%s priority=%s", task.id, task.priority)
        return task


@app.patch("/api/tasks/{task_id}", response_model=TaskOut, tags=["tasks"])
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)) -> Task:
    """Update task attributes or completion state."""
    with tracer.start_as_current_span("service.update_task") as span:
        span.set_attribute("task.id", task_id)
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            logger.warning("Task id=%s not found for update", task_id)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(task, field, value.strip() if isinstance(value, str) else value)

        db.commit()
        db.refresh(task)
        logger.info("Updated task id=%s completed=%s", task.id, task.completed)
        return task


@app.delete("/api/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["tasks"])
def delete_task(task_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a task by ID."""
    with tracer.start_as_current_span("service.delete_task") as span:
        span.set_attribute("task.id", task_id)
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            logger.warning("Task id=%s not found for deletion", task_id)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        db.delete(task)
        db.commit()
        logger.info("Deleted task id=%s", task_id)


@app.get("/api/simulate-slow", tags=["observability-demo"])
def simulate_slow_request(delay_ms: int = 350, db: Session = Depends(get_db)) -> dict:
    """Simulate a slow database-backed endpoint for latency & trace demonstrations."""
    bounded_delay = max(50, min(delay_ms, 3000))
    with tracer.start_as_current_span("service.slow_operation") as span:
        span.set_attribute("simulated.delay_ms", bounded_delay)
        time.sleep(bounded_delay / 1000.0)
        count = db.query(Task).count()
        return {"status": "ok", "delay_ms": bounded_delay, "task_count": count}


@app.get("/api/simulate-error", tags=["observability-demo"])
def simulate_server_error():
    """Simulate a controlled 500 error to verify OpenObserve alerts and error metrics."""
    with tracer.start_as_current_span("service.simulated_error") as span:
        span.set_attribute("error", True)
        try:
            raise RuntimeError("Simulated internal server exception for observability verification")
        except RuntimeError as exc:
            span.record_exception(exc)
            logger.exception("Intentional simulated exception triggered on /api/simulate-error")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Simulated server error recorded in OpenObserve"},
            )
