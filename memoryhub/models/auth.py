"""Authentication models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    """Register a new agent."""
    name: str = Field(..., min_length=1, max_length=128, description="Agent name")
    description: Optional[str] = Field(default=None, max_length=512)
    namespace: str = Field(default="default", description="Default namespace")
    metadata: dict = Field(default_factory=dict)


class Agent(BaseModel):
    """Registered agent."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    namespace: str = "default"
    api_key: str = ""
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active: Optional[datetime] = None
    is_active: bool = True


class TokenResponse(BaseModel):
    """API token response."""
    api_key: str
    agent_id: str
    agent_name: str
    namespace: str
    created_at: datetime


class NamespaceCreate(BaseModel):
    """Create a new namespace."""
    name: str = Field(..., min_length=1, max_length=128, pattern="^[a-zA-Z0-9_-]+$")
    description: Optional[str] = None
    metadata: dict = Field(default_factory=dict)


class Namespace(BaseModel):
    """Namespace info."""
    name: str
    description: Optional[str] = None
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    memory_count: int = 0
