"""Context builder — assembles context bundles for agents."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from memoryhub.core.embeddings import encode_text
from memoryhub.core.consolidation import semantic_search
from memoryhub.models.memory import (
    ContextBundle,
    ImportanceLevel,
    Memory,
    MemoryType,
    Relation,
)
from memoryhub.storage.memory_store import _row_to_memory, search_relations
from memoryhub.storage.models import MemoryRow, RelationRow
from memoryhub.models.memory import RelationSearch, MemoryCategory

logger = logging.getLogger(__name__)


async def build_context(
    session: AsyncSession,
    query: str,
    namespace: str = "default",
    max_memories: int = 10,
    max_relations: int = 10,
    max_tokens: int = 4000,
    recency_hours: int = 72,
    include_types: Optional[list[MemoryType]] = None,
    min_importance: ImportanceLevel = ImportanceLevel.LOW,
) -> ContextBundle:
    """Build a context bundle for an agent based on a query.

    Prioritizes:
    1. Recent memories related to the query (semantic search)
    2. High-importance memories
    3. Related entity relationships
    4. User/agent preferences
    """
    start = time.time()

    # Gather candidate memories
    memories = []

    # 1. Recent high-importance memories
    conditions = [
        MemoryRow.namespace == namespace,
        MemoryRow.is_archived == False,  # noqa: E712
        MemoryRow.importance >= min_importance.value,
    ]
    if include_types:
        conditions.append(MemoryRow.memory_type.in_([t.value for t in include_types]))

    recent_cutoff = datetime.utcnow() - timedelta(hours=recency_hours)

    # Recent memories
    recent_query = (
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(and_(*conditions, MemoryRow.created_at >= recent_cutoff))
        .order_by(MemoryRow.importance.desc(), MemoryRow.created_at.desc())
        .limit(max_memories)
    )
    result = await session.execute(recent_query)
    recent_rows = result.scalars().unique().all()
    memories.extend(_row_to_memory(row) for row in recent_rows)

    # 2. Semantic search for relevant memories
    if query:
        all_ids_result = await session.execute(
            select(MemoryRow.id).where(and_(*conditions))
        )
        all_ids = [r[0] for r in all_ids_result.all()]

        if all_ids:
            scored = await semantic_search(session, query, all_ids, namespace, top_k=max_memories)
            if scored:
                score_map = {sid: score for sid, score in scored}
                # Get the memory rows
                scored_ids = [sid for sid, _ in scored]
                scored_result = await session.execute(
                    select(MemoryRow)
                    .options(
                        selectinload(MemoryRow.tags),
                        selectinload(MemoryRow.entities),
                        selectinload(MemoryRow.metadata_entries),
                    )
                    .where(MemoryRow.id.in_(scored_ids))
                )
                scored_rows = scored_result.scalars().unique().all()
                for row in scored_rows:
                    mem = _row_to_memory(row)
                    mem.similarity_score = score_map.get(mem.id, 0.0)
                    # Don't add duplicates
                    if mem.id not in {m.id for m in memories}:
                        memories.append(mem)

    # 3. Always include preference memories
    pref_result = await session.execute(
        select(MemoryRow)
        .options(
            selectinload(MemoryRow.tags),
            selectinload(MemoryRow.entities),
            selectinload(MemoryRow.metadata_entries),
        )
        .where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.category == MemoryCategory.PREFERENCE.value,
                MemoryRow.is_archived == False,  # noqa: E712
            )
        )
        .order_by(MemoryRow.updated_at.desc())
        .limit(5)
    )
    pref_rows = pref_result.scalars().unique().all()
    for row in pref_rows:
        mem = _row_to_memory(row)
        if mem.id not in {m.id for m in memories}:
            memories.append(mem)

    # Sort final list: importance > recency > similarity
    memories.sort(
        key=lambda m: (
            m.similarity_score or 0,
            m.importance.value,
            m.created_at.timestamp(),
        ),
        reverse=True,
    )
    memories = memories[:max_memories]

    # 4. Gather related entity relationships
    relations = []
    if memories:
        all_entities = set()
        for m in memories:
            all_entities.update(m.entities)

        if all_entities:
            for entity in list(all_entities)[:5]:  # Limit entity lookups
                entity_relations = await search_relations(
                    session,
                    RelationSearch(entity=entity, namespace=namespace, limit=max_relations),
                )
                for rel in entity_relations:
                    if rel.id not in {r.id for r in relations}:
                        relations.append(rel)

    relations = relations[:max_relations]

    # 5. Build summary
    summary = _build_summary(query, memories, relations)

    # 6. Estimate tokens (rough: 4 chars per token)
    token_estimate = sum(len(m.content) for m in memories) // 4
    token_estimate += sum(len(r.source_entity) + len(r.relationship) + len(r.target_entity) for r in relations) // 4

    elapsed_ms = (time.time() - start) * 1000

    return ContextBundle(
        query=query,
        namespace=namespace,
        memories=memories,
        relations=relations,
        summary=summary,
        token_estimate=token_estimate,
        build_time_ms=round(elapsed_ms, 2),
    )


def _build_summary(query: str, memories: list[Memory], relations: list[Relation]) -> str:
    """Build a natural language summary of the context."""
    parts = []

    if query:
        parts.append(f"Context for query: '{query}'")

    if memories:
        types = {}
        for m in memories:
            types[m.memory_type.value] = types.get(m.memory_type.value, 0) + 1
        type_str = ", ".join(f"{count} {t}" for t, count in types.items())
        parts.append(f"Found {len(memories)} relevant memories ({type_str}).")

        # Key themes
        all_tags = []
        for m in memories:
            all_tags.extend(m.tags)
        if all_tags:
            from collections import Counter
            top_tags = Counter(all_tags).most_common(5)
            parts.append(f"Key themes: {', '.join(t for t, _ in top_tags)}.")

        # Recent decisions
        decisions = [m for m in memories if m.category == MemoryCategory.DECISION]
        if decisions:
            parts.append(f"Recent decisions: {len(decisions)} found.")

        # Preferences
        prefs = [m for m in memories if m.category == MemoryCategory.PREFERENCE]
        if prefs:
            parts.append(f"User preferences: {len(prefs)} known.")

    if relations:
        parts.append(f"Related entities: {len(relations)} connections found.")
        # Sample a few
        for rel in relations[:3]:
            parts.append(f"  - {rel.source_entity} → {rel.relationship} → {rel.target_entity}")

    if not memories and not relations:
        parts.append("No existing context found for this query. Starting fresh.")

    return "\n".join(parts)
