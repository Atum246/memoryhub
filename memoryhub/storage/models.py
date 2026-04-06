"""SQLAlchemy ORM models for database tables."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from memoryhub.storage.database import Base


class MemoryRow(Base):
    """Memory database row."""
    __tablename__ = "memories"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False)  # SHA-256 for dedup
    memory_type = Column(String(32), nullable=False, index=True, default="episodic")
    category = Column(String(64), nullable=False, index=True, default="conversation")
    importance = Column(Integer, nullable=False, default=3, index=True)
    namespace = Column(String(128), nullable=False, index=True, default="default")
    agent_id = Column(String(36), nullable=True, index=True)
    user_id = Column(String(128), nullable=True, index=True)
    session_id = Column(String(128), nullable=True, index=True)
    source = Column(String(256), nullable=True)
    sentiment = Column(Float, nullable=True)
    is_consolidated = Column(Boolean, default=False)
    is_archived = Column(Boolean, default=False)
    embedding_id = Column(String(36), nullable=True, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    accessed_at = Column(DateTime, nullable=True)
    access_count = Column(Integer, default=0)
    expires_at = Column(DateTime, nullable=True, index=True)

    # Relationships
    tags = relationship("MemoryTagRow", back_populates="memory", cascade="all, delete-orphan")
    embedding = relationship("EmbeddingRow", back_populates="memory", uselist=False, cascade="all, delete-orphan")
    entities = relationship("MemoryEntityRow", back_populates="memory", cascade="all, delete-orphan")
    metadata_entries = relationship("MemoryMetaRow", back_populates="memory", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_memory_namespace_type", "namespace", "memory_type"),
        Index("idx_memory_namespace_importance", "namespace", "importance"),
        Index("idx_memory_namespace_created", "namespace", "created_at"),
        Index("idx_memory_agent_session", "agent_id", "session_id"),
        Index("idx_memory_content_hash", "content_hash"),
    )


class MemoryTagRow(Base):
    """Memory tag."""
    __tablename__ = "memory_tags"

    memory_id = Column(String(36), ForeignKey("memories.id", ondelete="CASCADE"), primary_key=True)
    tag = Column(String(128), primary_key=True)

    memory = relationship("MemoryRow", back_populates="tags")

    __table_args__ = (
        Index("idx_tag_lookup", "tag"),
    )


class MemoryEntityRow(Base):
    """Extracted entity from memory."""
    __tablename__ = "memory_entities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    memory_id = Column(String(36), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False)
    entity = Column(String(256), nullable=False, index=True)
    entity_type = Column(String(64), nullable=True)

    memory = relationship("MemoryRow", back_populates="entities")

    __table_args__ = (
        Index("idx_entity_lookup", "entity"),
        Index("idx_entity_memory", "memory_id"),
    )


class MemoryMetaRow(Base):
    """Key-value metadata for a memory."""
    __tablename__ = "memory_metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    memory_id = Column(String(36), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False)
    key = Column(String(128), nullable=False)
    value = Column(Text, nullable=True)

    memory = relationship("MemoryRow", back_populates="metadata_entries")

    __table_args__ = (
        Index("idx_meta_lookup", "memory_id", "key"),
    )


class EmbeddingRow(Base):
    """Vector embedding for a memory."""
    __tablename__ = "embeddings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    memory_id = Column(String(36), ForeignKey("memories.id", ondelete="CASCADE"), nullable=False, unique=True)
    vector = Column(Text, nullable=False)  # JSON-serialized float array
    model_name = Column(String(128), nullable=False)
    dimension = Column(Integer, nullable=False)

    memory = relationship("MemoryRow", back_populates="embedding")

    __table_args__ = (
        Index("idx_embedding_memory", "memory_id"),
    )


class RelationRow(Base):
    """Entity relationship."""
    __tablename__ = "relations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_entity = Column(String(256), nullable=False, index=True)
    relationship = Column(String(128), nullable=False, index=True)
    target_entity = Column(String(256), nullable=False, index=True)
    strength = Column(Float, default=1.0, nullable=False)
    namespace = Column(String(128), nullable=False, index=True, default="default")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("source_entity", "relationship", "target_entity", "namespace", name="uq_relation"),
        Index("idx_relation_source", "source_entity", "namespace"),
        Index("idx_relation_target", "target_entity", "namespace"),
    )


class RelationMetaRow(Base):
    """Key-value metadata for a relation."""
    __tablename__ = "relation_metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    relation_id = Column(String(36), ForeignKey("relations.id", ondelete="CASCADE"), nullable=False)
    key = Column(String(128), nullable=False)
    value = Column(Text, nullable=True)


class AgentRow(Base):
    """Registered agent."""
    __tablename__ = "agents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(128), nullable=False)
    description = Column(Text, nullable=True)
    namespace = Column(String(128), nullable=False, default="default")
    api_key_hash = Column(String(256), nullable=False, unique=True)
    api_key_prefix = Column(String(16), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_active = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_agent_api_key", "api_key_prefix"),
        Index("idx_agent_namespace", "namespace"),
    )


class AgentMetaRow(Base):
    """Key-value metadata for an agent."""
    __tablename__ = "agent_metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(String(36), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    key = Column(String(128), nullable=False)
    value = Column(Text, nullable=True)
