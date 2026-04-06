"""Memory data models."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class MemoryType(str, Enum):
    """Types of memory."""
    EPISODIC = "episodic"       # Conversations, events, interactions
    SEMANTIC = "semantic"       # Facts, knowledge, preferences
    RELATIONAL = "relational"   # Entity relationships
    PROCEDURAL = "procedural"   # How-to, workflows, patterns


class MemoryCategory(str, Enum):
    """Memory categories for organization."""
    CONVERSATION = "conversation"
    DECISION = "decision"
    PREFERENCE = "preference"
    FACT = "fact"
    TASK = "task"
    ERROR = "error"
    LEARNING = "learning"
    PERSON = "person"
    PROJECT = "project"
    SYSTEM = "system"
    CUSTOM = "custom"


class ImportanceLevel(int, Enum):
    """Memory importance levels."""
    TRIVIAL = 1
    LOW = 2
    NORMAL = 3
    HIGH = 4
    CRITICAL = 5


class MemoryCreate(BaseModel):
    """Create a new memory."""
    content: str = Field(..., min_length=1, max_length=524288, description="Memory content")
    memory_type: MemoryType = Field(default=MemoryType.EPISODIC, description="Type of memory")
    category: MemoryCategory = Field(default=MemoryCategory.CONVERSATION, description="Memory category")
    importance: ImportanceLevel = Field(default=ImportanceLevel.NORMAL, description="Importance level")
    tags: list[str] = Field(default_factory=list, description="Tags for categorization")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    namespace: str = Field(default="default", description="Memory namespace")
    agent_id: Optional[str] = Field(default=None, description="Agent that created this memory")
    user_id: Optional[str] = Field(default=None, description="Associated user")
    session_id: Optional[str] = Field(default=None, description="Session identifier")
    source: Optional[str] = Field(default=None, description="Source of the memory")
    related_memory_ids: list[str] = Field(default_factory=list, description="Related memory IDs")
    expires_at: Optional[datetime] = Field(default=None, description="Memory expiration time")
    entities: list[str] = Field(default_factory=list, description="Extracted entities")
    sentiment: Optional[float] = Field(default=None, ge=-1.0, le=1.0, description="Sentiment score")


class MemoryUpdate(BaseModel):
    """Update an existing memory."""
    content: Optional[str] = Field(default=None, min_length=1, max_length=524288)
    memory_type: Optional[MemoryType] = None
    category: Optional[MemoryCategory] = None
    importance: Optional[ImportanceLevel] = None
    tags: Optional[list[str]] = None
    metadata: Optional[dict[str, Any]] = None
    entities: Optional[list[str]] = None
    sentiment: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    related_memory_ids: Optional[list[str]] = None
    expires_at: Optional[datetime] = None


class Memory(BaseModel):
    """Full memory object."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    memory_type: MemoryType
    category: MemoryCategory
    importance: ImportanceLevel
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    namespace: str = "default"
    agent_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    source: Optional[str] = None
    related_memory_ids: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    sentiment: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    accessed_at: Optional[datetime] = None
    access_count: int = 0
    expires_at: Optional[datetime] = None
    is_consolidated: bool = False
    embedding_id: Optional[str] = None
    similarity_score: Optional[float] = None  # Only used in search results


class MemorySearch(BaseModel):
    """Search parameters for memories."""
    query: Optional[str] = Field(default=None, description="Search query")
    memory_type: Optional[MemoryType] = None
    category: Optional[MemoryCategory] = None
    min_importance: Optional[ImportanceLevel] = None
    tags: Optional[list[str]] = None
    namespace: str = "default"
    agent_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    entities: Optional[list[str]] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    include_expired: bool = False
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    sort_by: str = Field(default="relevance", pattern="^(relevance|created_at|updated_at|importance|access_count)$")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")
    use_semantic_search: bool = Field(default=True, description="Use embedding-based semantic search")
    similarity_threshold: float = Field(default=0.3, ge=0.0, le=1.0)


class MemorySearchResult(BaseModel):
    """Search results."""
    memories: list[Memory]
    total: int
    limit: int
    offset: int
    query: Optional[str] = None
    search_time_ms: float


class RelationCreate(BaseModel):
    """Create a relationship between entities."""
    source_entity: str = Field(..., min_length=1)
    relationship: str = Field(..., min_length=1, description="e.g., 'works_at', 'uses', 'knows'")
    target_entity: str = Field(..., min_length=1)
    strength: float = Field(default=1.0, ge=0.0, le=1.0, description="Relationship strength")
    namespace: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)
    bidirectional: bool = Field(default=False)


class Relation(BaseModel):
    """Entity relationship."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_entity: str
    relationship: str
    target_entity: str
    strength: float = 1.0
    namespace: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class RelationSearch(BaseModel):
    """Search for relationships."""
    entity: Optional[str] = None
    relationship: Optional[str] = None
    namespace: str = "default"
    min_strength: float = Field(default=0.0, ge=0.0, le=1.0)
    limit: int = Field(default=50, ge=1, le=200)


class MemoryStats(BaseModel):
    """Memory statistics for a namespace."""
    namespace: str
    total_memories: int
    by_type: dict[str, int]
    by_category: dict[str, int]
    by_importance: dict[str, int]
    oldest_memory: Optional[datetime] = None
    newest_memory: Optional[datetime] = None
    total_relations: int
    total_entities: int
    avg_importance: float
    storage_size_bytes: int = 0


class ConsolidationReport(BaseModel):
    """Report from memory consolidation."""
    namespace: str
    memories_reviewed: int
    memories_merged: int
    memories_archived: int
    memories_deleted: int
    duplicates_found: int
    duration_ms: float


class ContextBundle(BaseModel):
    """A bundle of context for an agent."""
    query: str
    namespace: str
    memories: list[Memory]
    relations: list[Relation]
    summary: str
    token_estimate: int
    build_time_ms: float


class HealthStatus(BaseModel):
    """Health check response."""
    status: str = "healthy"
    version: str
    database: str = "connected"
    embeddings: str = "loaded"
    uptime_seconds: float
    total_memories: int
    total_namespaces: int
