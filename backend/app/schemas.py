"""Pydantic request and response schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class TaskCreate(BaseModel):
    """Payload to create a new task."""

    title: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    priority: Literal["low", "medium", "high"] = "medium"


class TaskUpdate(BaseModel):
    """Payload to partially update an existing task."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    priority: Optional[Literal["low", "medium", "high"]] = None
    completed: Optional[bool] = None


class TaskOut(BaseModel):
    """Serialized task returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    priority: str
    completed: bool
    created_at: datetime
    updated_at: datetime


class HealthOut(BaseModel):
    """Health check response."""

    status: str
    service: str
    environment: str
    database: str
    timestamp: datetime
