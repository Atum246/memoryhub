"""Memory API routes."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from memoryhub.api.deps import get_current_agent, get_db
from memoryhub.config import settings
from memoryhub.core.consolidation import consolidate_namespace, store_embedding
from memoryhub.core.context import build_context
from memoryhub.core.extraction import extract_entities, extract_sentiment
from memoryhub.core.sensitive import sanitize_content
from memoryhub.models.auth import Agent
from memoryhub.models.memory import (
    ContextBundle,
    ConsolidationReport,
    ImportanceLevel,
    Memory,
    MemoryCategory,
    MemoryCreate,
    MemorySearch,
    MemorySearchResult,
    MemoryStats,
    MemoryType,
    MemoryUpdate,
    Relation,
    RelationCreate,
    RelationSearch,
)
from memoryhub.storage.memory_store import (
    bulk_create_memories,
    create_memory,
    create_relation,
    delete_memory,
    delete_relation,
    get_memory,
    get_memory_stats,
    list_namespaces,
    search_memories,
    search_relations,
    update_memory,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/memories", tags=["memories"])


@router.post("", response_model=Memory, status_code=201)
async def create_new_memory(
    data: MemoryCreate,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Store a new memory. 🧠

    - **content**: The memory content (required)
    - **memory_type**: episodic, semantic, relational, procedural
    - **category**: conversation, decision, preference, fact, etc.
    - **importance**: 1 (trivial) to 5 (critical)
    - **tags**: List of tags for organization
    - **metadata**: Key-value pairs for additional data
    - **entities**: Extracted entities (auto-extracted if not provided)
    - **sentiment**: Sentiment score (-1.0 to 1.0, auto-detected if not provided)
    """
    # Use agent's namespace if not specified
    if data.namespace == "default":
        data.namespace = agent.namespace

    # Use agent_id from auth
    if not data.agent_id:
        data.agent_id = agent.id

    # Sensitive data check
    if settings.enable_sensitive_detection:
        content, detections = sanitize_content(data.content, redact=settings.redact_on_store)
        if detections:
            logger.warning(f"Sensitive data detected in memory: {[d['type'] for d in detections]}")
            if settings.redact_on_store:
                data.content = content

    # Auto-extract entities if not provided
    if not data.entities:
        extracted = extract_entities(data.content)
        data.entities = [e["entity"] for e in extracted]

    # Auto-detect sentiment if not provided
    if data.sentiment is None:
        data.sentiment = extract_sentiment(data.content)

    memory = await create_memory(db, data)

    # Generate embedding asynchronously (best effort)
    try:
        await store_embedding(db, memory.id, memory.content)
    except Exception as e:
        logger.warning(f"Failed to generate embedding: {e}")

    return memory


@router.post("/bulk", response_model=list[Memory], status_code=201)
async def bulk_create(
    memories: list[MemoryCreate],
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Store multiple memories at once. 📦"""
    if len(memories) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 memories per bulk request.")

    for data in memories:
        if data.namespace == "default":
            data.namespace = agent.namespace
        if not data.agent_id:
            data.agent_id = agent.id
        if not data.entities:
            extracted = extract_entities(data.content)
            data.entities = [e["entity"] for e in extracted]
        if data.sentiment is None:
            data.sentiment = extract_sentiment(data.content)

    return await bulk_create_memories(db, memories)


@router.get("/search", response_model=MemorySearchResult)
async def search(
    q: Optional[str] = Query(None, description="Search query"),
    memory_type: Optional[MemoryType] = None,
    category: Optional[MemoryCategory] = None,
    min_importance: Optional[ImportanceLevel] = None,
    tags: Optional[str] = Query(None, description="Comma-separated tags"),
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    created_after: Optional[datetime] = None,
    created_before: Optional[datetime] = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: str = Query(default="relevance", pattern="^(relevance|created_at|updated_at|importance|access_count)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    semantic: bool = Query(True, description="Use semantic search"),
    threshold: float = Query(0.3, ge=0.0, le=1.0),
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Search memories with full-text and semantic search. 🔍

    Supports filtering by type, category, importance, tags, date range, and more.
    """
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    params = MemorySearch(
        query=q,
        memory_type=memory_type,
        category=category,
        min_importance=min_importance,
        tags=tag_list,
        namespace=agent.namespace,
        session_id=session_id,
        user_id=user_id,
        created_after=created_after,
        created_before=created_before,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
        use_semantic_search=semantic,
        similarity_threshold=threshold,
    )

    # Import semantic search function
    from memoryhub.core.consolidation import semantic_search as sem_search

    async def embedding_search_fn(query_text, memory_ids, namespace):
        return await sem_search(db, query_text, memory_ids, namespace)

    return await search_memories(db, params, embedding_search_fn if semantic else None)


# === Context & Stats (MUST be before /{memory_id} catch-all) ===

@router.get("/context/build", response_model=ContextBundle)
async def get_context(
    q: str = Query(..., description="Query to build context for"),
    max_memories: int = Query(10, ge=1, le=50),
    max_relations: int = Query(10, ge=0, le=50),
    max_tokens: int = Query(4000, ge=100, le=32000),
    recency_hours: int = Query(72, ge=1, le=720),
    min_importance: ImportanceLevel = ImportanceLevel.LOW,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Build a context bundle for an agent. 📋

    Assembles relevant memories and relationships for a given query,
    prioritized by relevance, recency, and importance.
    """
    return await build_context(
        session=db,
        query=q,
        namespace=agent.namespace,
        max_memories=max_memories,
        max_relations=max_relations,
        max_tokens=max_tokens,
        recency_hours=recency_hours,
        min_importance=min_importance,
    )


@router.get("/stats", response_model=MemoryStats)
async def get_stats(
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Get memory statistics for your namespace. 📊"""
    return await get_memory_stats(db, agent.namespace)


@router.post("/consolidate", response_model=ConsolidationReport)
async def run_consolidation(
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Run memory consolidation — dedup, archive stale, boost important. 🔄"""
    return await consolidate_namespace(db, agent.namespace)


# === Relations (MUST be before /{memory_id} catch-all) ===

@router.post("/relations", response_model=Relation, status_code=201)
async def create_new_relation(
    data: RelationCreate,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Create a relationship between entities. 🔗"""
    if data.namespace == "default":
        data.namespace = agent.namespace
    return await create_relation(db, data)


@router.get("/relations/search", response_model=list[Relation])
async def search_entity_relations(
    entity: Optional[str] = None,
    relationship: Optional[str] = None,
    min_strength: float = Query(0.0, ge=0.0, le=1.0),
    limit: int = Query(50, ge=1, le=200),
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Search for entity relationships. 🕸️"""
    params = RelationSearch(
        entity=entity,
        relationship=relationship,
        namespace=agent.namespace,
        min_strength=min_strength,
        limit=limit,
    )
    return await search_relations(db, params)


@router.delete("/relations/{relation_id}", status_code=204)
async def delete_single_relation(
    relation_id: str,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Delete a relationship. 🔗❌"""
    deleted = await delete_relation(db, relation_id, agent.namespace)
    if not deleted:
        raise HTTPException(status_code=404, detail="Relation not found.")


# === Individual Memory CRUD (catch-all /{memory_id} MUST be last) ===

@router.get("/{memory_id}", response_model=Memory)
async def get_single_memory(
    memory_id: str,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific memory by ID. 📄"""
    memory = await get_memory(db, memory_id, agent.namespace)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return memory


@router.patch("/{memory_id}", response_model=Memory)
async def update_single_memory(
    memory_id: str,
    data: MemoryUpdate,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing memory. ✏️"""
    memory = await update_memory(db, memory_id, data, agent.namespace)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return memory


@router.delete("/{memory_id}", status_code=204)
async def delete_single_memory(
    memory_id: str,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Delete a memory. 🗑️"""
    deleted = await delete_memory(db, memory_id, agent.namespace)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found.")
