"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient."""

import os

# Disable external OTLP export and point to an isolated test SQLite DB before importing app
os.environ["OTEL_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./test_taskflow.db"
os.environ["APP_ENV"] = "test"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def reset_database():
    """Recreate database tables cleanly before each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    """Return a FastAPI TestClient."""
    with TestClient(app) as test_client:
        yield test_client
