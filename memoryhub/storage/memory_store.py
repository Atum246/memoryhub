"""Memory storage operations."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import and_, delete, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from memoryhub.models.memory import (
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
from memoryhub.storage.models import (
    EmbeddingRow,
    MemoryEntityRow,
    MemoryMetaRow,
    MemoryRow,
    MemoryTagRow,
    RelationMetaRow,
    RelationRow,
)

logger = logging.getLogger(__name__)


def _content_hash(content: str) -> str:
    """Generate SHA-256 hash of content for deduplication."""
    return hashlib.sha256(content.strip().lower().encode()).hexdigest()


def _row_to_memory(row: MemoryRow, include_embedding: bool = False) -> Memory:
    """Convert a database row to a Memory model."""
    metadata = {}
    for meta in row.metadata_entries:
        metadata[meta.key] = meta.value

    related_ids = []  # Would come from memory_relations table

    return Memory(
        id=row.id,
        content=row.content,
        memory_type=MemoryType(row.memory_type),
        category=MemoryCategory(row.category),
        importance=ImportanceLevel(row.importance),
        tags=[t.tag for t in row.tags],
        metadata=metadata,
        namespace=row.namespace,
        agent_id=row.agent_id,
        user_id=row.user_id,
        session_id=row.session_id,
        source=row.source,
        related_memory_ids=related_ids,
        entities=[e.entity for e in row.entities],
        sentiment=row.sentiment,
        created_at=row.created_at,
        updated_at=row.updated_at,
        accessed_at=row.accessed_at,
        access_count=row.access_count,
        expires_at=row.expires_at,
        is_consolidated=row.is_consolidated,
        embedding_id=row.embedding_id,
    )


async def create_memory(session: AsyncSession, data: MemoryCreate) -> Memory:
    """Create a new memory."""
    memory_id = str(uuid.uuid4())
    now = datetime.utcnow()

    row = MemoryRow(
        id=memory_id,
        content=data.content,
        content_hash=_content_hash(data.content),
        memory_type=data.memory_type.value,
        category=data.category.value,
        importance=data.importance.value,
        namespace=data.namespace,
        agent_id=data.agent_id,
        user_id=data.user_id,
        session_id=data.session_id,
        source=data.source,
        sentiment=data.sentiment,
        created_at=now,
        updated_at=now,
        expires_at=data.expires_at,
    )
    session.add(row)
    await session.flush()

    # Add tags
    for tag in data.tags:
        session.add(MemoryTagRow(memory_id=memory_id, tag=tag.lower().strip()))

    # Add entities
    for entity in data.entities:
        session.add(MemoryEntityRow(
            id=str(uuid.uuid4()),
            memory_id=memory_id,
            entity=entity.strip(),
        ))

    # Add metadata
    for key, value in data.metadata.items():
        session.add(MemoryMetaRow(
            id=str(uuid.uuid4()),
            memory_id=memory_id,
            key=key,
            value=str(value) if value is not None else None,
        ))

    await session.flush()

    # Reload with relationships
    result = await session.execute(
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(MemoryRow.id == memory_id)
    )
    row = result.scalar_one()
    return _row_to_memory(row)


async def get_memory(session: AsyncSession, memory_id: str, namespace: str = "default") -> Optional[Memory]:
    """Get a memory by ID."""
    result = await session.execute(
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(and_(MemoryRow.id == memory_id, MemoryRow.namespace == namespace))
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None

    # Update access tracking
    row.accessed_at = datetime.utcnow()
    row.access_count += 1

    return _row_to_memory(row)


async def update_memory(session: AsyncSession, memory_id: str, data: MemoryUpdate, namespace: str = "default") -> Optional[Memory]:
    """Update an existing memory."""
    result = await session.execute(
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(and_(MemoryRow.id == memory_id, MemoryRow.namespace == namespace))
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None

    # Update fields
    if data.content is not None:
        row.content = data.content
        row.content_hash = _content_hash(data.content)
    if data.memory_type is not None:
        row.memory_type = data.memory_type.value
    if data.category is not None:
        row.category = data.category.value
    if data.importance is not None:
        row.importance = data.importance.value
    if data.sentiment is not None:
        row.sentiment = data.sentiment
    if data.expires_at is not None:
        row.expires_at = data.expires_at

    row.updated_at = datetime.utcnow()

    # Update tags
    if data.tags is not None:
        await session.execute(
            delete(MemoryTagRow).where(MemoryTagRow.memory_id == memory_id)
        )
        for tag in data.tags:
            session.add(MemoryTagRow(memory_id=memory_id, tag=tag.lower().strip()))

    # Update entities
    if data.entities is not None:
        await session.execute(
            delete(MemoryEntityRow).where(MemoryEntityRow.memory_id == memory_id)
        )
        for entity in data.entities:
            session.add(MemoryEntityRow(
                id=str(uuid.uuid4()),
                memory_id=memory_id,
                entity=entity.strip(),
            ))

    # Update metadata
    if data.metadata is not None:
        await session.execute(
            delete(MemoryMetaRow).where(MemoryMetaRow.memory_id == memory_id)
        )
        for key, value in data.metadata.items():
            session.add(MemoryMetaRow(
                id=str(uuid.uuid4()),
                memory_id=memory_id,
                key=key,
                value=str(value) if value is not None else None,
            ))

    await session.flush()

    # Reload
    result = await session.execute(
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(MemoryRow.id == memory_id)
    )
    row = result.scalar_one()
    return _row_to_memory(row)


async def delete_memory(session: AsyncSession, memory_id: str, namespace: str = "default") -> bool:
    """Delete a memory."""
    result = await session.execute(
        select(MemoryRow.id).where(and_(MemoryRow.id == memory_id, MemoryRow.namespace == namespace))
    )
    if result.scalar_one_or_none() is None:
        return False

    await session.execute(
        delete(MemoryRow).where(MemoryRow.id == memory_id)
    )
    return True


async def search_memories(
    session: AsyncSession,
    params: MemorySearch,
    embedding_search_fn=None,
) -> MemorySearchResult:
    """Search memories with filters and optional semantic search."""
    import time
    start = time.time()

    query = select(MemoryRow).options(
        selectinload(MemoryRow.tags),
        selectinload(MemoryRow.entities),
        selectinload(MemoryRow.metadata_entries),
    )

    # Apply filters
    conditions = [MemoryRow.namespace == params.namespace]

    if params.memory_type:
        conditions.append(MemoryRow.memory_type == params.memory_type.value)
    if params.category:
        conditions.append(MemoryRow.category == params.category.value)
    if params.min_importance:
        conditions.append(MemoryRow.importance >= params.min_importance.value)
    if params.agent_id:
        conditions.append(MemoryRow.agent_id == params.agent_id)
    if params.user_id:
        conditions.append(MemoryRow.user_id == params.user_id)
    if params.session_id:
        conditions.append(MemoryRow.session_id == params.session_id)
    if params.created_after:
        conditions.append(MemoryRow.created_at >= params.created_after)
    if params.created_before:
        conditions.append(MemoryRow.created_at <= params.created_before)
    if not params.include_expired:
        conditions.append(
            or_(MemoryRow.expires_at.is_(None), MemoryRow.expires_at > datetime.utcnow())
        )
    if not params.include_expired:
        conditions.append(MemoryRow.is_archived == False)  # noqa: E712

    # Text search
    if params.query:
        conditions.append(
            or_(
                MemoryRow.content.ilike(f"%{params.query}%"),
                MemoryRow.id.in_(
                    select(MemoryTagRow.memory_id).where(
                        MemoryTagRow.tag.ilike(f"%{params.query}%")
                    )
                ),
                MemoryRow.id.in_(
                    select(MemoryEntityRow.memory_id).where(
                        MemoryEntityRow.entity.ilike(f"%{params.query}%")
                    )
                ),
            )
        )

    # Tag filter
    if params.tags:
        for tag in params.tags:
            conditions.append(
                MemoryRow.id.in_(
                    select(MemoryTagRow.memory_id).where(MemoryTagRow.tag == tag.lower().strip())
                )
            )

    # Entity filter
    if params.entities:
        for entity in params.entities:
            conditions.append(
                MemoryRow.id.in_(
                    select(MemoryEntityRow.memory_id).where(
                        MemoryEntityRow.entity.ilike(f"%{entity}%")
                    )
                )
            )

    query = query.where(and_(*conditions))

    # Get total count
    count_query = select(func.count()).select_from(MemoryRow).where(and_(*conditions))
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Sort
    sort_map = {
        "created_at": MemoryRow.created_at,
        "updated_at": MemoryRow.updated_at,
        "importance": MemoryRow.importance,
        "access_count": MemoryRow.access_count,
    }
    if params.sort_by in sort_map:
        order_col = sort_map[params.sort_by]
        if params.sort_order == "desc":
            query = query.order_by(order_col.desc())
        else:
            query = query.order_by(order_col.asc())
    else:
        # Default: importance desc, then created_at desc
        query = query.order_by(MemoryRow.importance.desc(), MemoryRow.created_at.desc())

    # Pagination
    query = query.offset(params.offset).limit(params.limit)

    result = await session.execute(query)
    rows = result.scalars().unique().all()
    memories = [_row_to_memory(row) for row in rows]

    # If semantic search requested and we have results + embedding function, re-rank
    if params.use_semantic_search and params.query and embedding_search_fn and memories:
        try:
            memory_ids = [m.id for m in memories]
            scored = await embedding_search_fn(params.query, memory_ids, params.namespace)
            if scored:
                score_map = {sid: score for sid, score in scored}
                for m in memories:
                    m.similarity_score = score_map.get(m.id, 0.0)
                # Filter by threshold
                memories = [m for m in memories if (m.similarity_score or 0) >= params.similarity_threshold]
                # Re-sort by similarity
                memories.sort(key=lambda m: m.similarity_score or 0, reverse=True)
        except Exception as e:
            logger.warning(f"Semantic search failed, falling back to text search: {e}")

    elapsed_ms = (time.time() - start) * 1000

    return MemorySearchResult(
        memories=memories,
        total=total,
        limit=params.limit,
        offset=params.offset,
        query=params.query,
        search_time_ms=round(elapsed_ms, 2),
    )


async def get_memory_stats(session: AsyncSession, namespace: str = "default") -> MemoryStats:
    """Get memory statistics for a namespace."""
    # Total count
    total_result = await session.execute(
        select(func.count()).select_from(MemoryRow).where(MemoryRow.namespace == namespace)
    )
    total = total_result.scalar() or 0

    # By type
    type_result = await session.execute(
        select(MemoryRow.memory_type, func.count())
        .where(MemoryRow.namespace == namespace)
        .group_by(MemoryRow.memory_type)
    )
    by_type = {row[0]: row[1] for row in type_result.all()}

    # By category
    cat_result = await session.execute(
        select(MemoryRow.category, func.count())
        .where(MemoryRow.namespace == namespace)
        .group_by(MemoryRow.category)
    )
    by_category = {row[0]: row[1] for row in cat_result.all()}

    # By importance
    imp_result = await session.execute(
        select(MemoryRow.importance, func.count())
        .where(MemoryRow.namespace == namespace)
        .group_by(MemoryRow.importance)
    )
    by_importance = {str(row[0]): row[1] for row in imp_result.all()}

    # Date range
    date_result = await session.execute(
        select(func.min(MemoryRow.created_at), func.max(MemoryRow.created_at))
        .where(MemoryRow.namespace == namespace)
    )
    dates = date_result.one()
    oldest = dates[0] if dates else None
    newest = dates[1] if dates else None

    # Avg importance
    avg_result = await session.execute(
        select(func.avg(MemoryRow.importance)).where(MemoryRow.namespace == namespace)
    )
    avg_imp = avg_result.scalar() or 0.0

    # Relations count
    rel_result = await session.execute(
        select(func.count()).select_from(RelationRow).where(RelationRow.namespace == namespace)
    )
    total_relations = rel_result.scalar() or 0

    # Entities count
    ent_result = await session.execute(
        select(func.count(func.distinct(MemoryEntityRow.entity)))
        .select_from(MemoryEntityRow)
        .join(MemoryRow, MemoryEntityRow.memory_id == MemoryRow.id)
        .where(MemoryRow.namespace == namespace)
    )
    total_entities = ent_result.scalar() or 0

    return MemoryStats(
        namespace=namespace,
        total_memories=total,
        by_type=by_type,
        by_category=by_category,
        by_importance=by_importance,
        oldest_memory=oldest,
        newest_memory=newest,
        total_relations=total_relations,
        total_entities=total_entities,
        avg_importance=round(float(avg_imp), 2),
    )


# === Relation operations ===

async def create_relation(session: AsyncSession, data: RelationCreate) -> Relation:
    """Create a new relation."""
    rel_id = str(uuid.uuid4())
    now = datetime.utcnow()

    row = RelationRow(
        id=rel_id,
        source_entity=data.source_entity.strip(),
        relationship=data.relationship.strip(),
        target_entity=data.target_entity.strip(),
        strength=data.strength,
        namespace=data.namespace,
        created_at=now,
        updated_at=now,
    )
    session.add(row)

    # If bidirectional, create reverse
    if data.bidirectional:
        reverse_row = RelationRow(
            id=str(uuid.uuid4()),
            source_entity=data.target_entity.strip(),
            relationship=data.relationship.strip(),
            target_entity=data.source_entity.strip(),
            strength=data.strength,
            namespace=data.namespace,
            created_at=now,
            updated_at=now,
        )
        session.add(reverse_row)

    # Add metadata
    for key, value in data.metadata.items():
        session.add(RelationMetaRow(
            id=str(uuid.uuid4()),
            relation_id=rel_id,
            key=key,
            value=str(value),
        ))

    await session.flush()

    return Relation(
        id=rel_id,
        source_entity=data.source_entity.strip(),
        relationship=data.relationship.strip(),
        target_entity=data.target_entity.strip(),
        strength=data.strength,
        namespace=data.namespace,
        metadata=data.metadata,
        created_at=now,
        updated_at=now,
    )


async def search_relations(session: AsyncSession, params: RelationSearch) -> list[Relation]:
    """Search for relations."""
    query = select(RelationRow).where(
        RelationRow.namespace == params.namespace,
        RelationRow.strength >= params.min_strength,
    )

    if params.entity:
        query = query.where(
            or_(
                RelationRow.source_entity.ilike(f"%{params.entity}%"),
                RelationRow.target_entity.ilike(f"%{params.entity}%"),
            )
        )
    if params.relationship:
        query = query.where(RelationRow.relationship.ilike(f"%{params.relationship}%"))

    query = query.order_by(RelationRow.strength.desc()).limit(params.limit)

    result = await session.execute(query)
    rows = result.scalars().all()

    return [
        Relation(
            id=r.id,
            source_entity=r.source_entity,
            relationship=r.relationship,
            target_entity=r.target_entity,
            strength=r.strength,
            namespace=r.namespace,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


async def delete_relation(session: AsyncSession, relation_id: str, namespace: str = "default") -> bool:
    """Delete a relation."""
    result = await session.execute(
        select(RelationRow.id).where(
            and_(RelationRow.id == relation_id, RelationRow.namespace == namespace)
        )
    )
    if result.scalar_one_or_none() is None:
        return False

    await session.execute(delete(RelationRow).where(RelationRow.id == relation_id))
    return True


# === Bulk operations ===

async def bulk_create_memories(session: AsyncSession, memories: list[MemoryCreate]) -> list[Memory]:
    """Create multiple memories in a single transaction."""
    results = []
    for data in memories:
        memory = await create_memory(session, data)
        results.append(memory)
    return results


async def list_namespaces(session: AsyncSession) -> list[str]:
    """List all namespaces with memories."""
    result = await session.execute(
        select(func.distinct(MemoryRow.namespace)).order_by(MemoryRow.namespace)
    )
    return [row[0] for row in result.all() if row[0]]


async def delete_namespace(session: AsyncSession, namespace: str) -> int:
    """Delete all memories in a namespace."""
    result = await session.execute(
        delete(MemoryRow).where(MemoryRow.namespace == namespace)
    )
    return result.rowcount
