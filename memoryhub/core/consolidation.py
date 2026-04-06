"""Memory consolidation engine — merges, deduplicates, and archives memories."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from memoryhub.config import settings
from memoryhub.core.embeddings import encode_text, similarity
from memoryhub.models.memory import ConsolidationReport, ImportanceLevel
from memoryhub.storage.models import EmbeddingRow, MemoryRow

logger = logging.getLogger(__name__)


async def consolidate_namespace(
    session: AsyncSession,
    namespace: str = "default",
    similarity_threshold: float = 0.92,
    archive_stale_days: int = 180,
) -> ConsolidationReport:
    """Consolidate memories in a namespace.

    Operations:
    1. Find and merge near-duplicate memories
    2. Archive old, low-importance memories
    3. Clean up expired memories
    4. Update importance scores based on access patterns
    """
    start = time.time()
    reviewed = 0
    merged = 0
    archived = 0
    deleted_count = 0
    duplicates = 0

    # 1. Clean up expired memories
    expire_result = await session.execute(
        delete(MemoryRow).where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.expires_at.is_not(None),
                MemoryRow.expires_at < datetime.utcnow(),
            )
        )
    )
    deleted_count += expire_result.rowcount

    # 2. Get all active memories for this namespace
    result = await session.execute(
        select(MemoryRow)
        .options(selectinload(MemoryRow.tags), selectinload(MemoryRow.entities))
        .where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.is_archived == False,  # noqa: E712
            )
        )
        .order_by(MemoryRow.created_at)
    )
    memories = result.scalars().all()
    reviewed = len(memories)

    if reviewed < 2:
        return ConsolidationReport(
            namespace=namespace,
            memories_reviewed=reviewed,
            memories_merged=0,
            memories_archived=0,
            memories_deleted=deleted_count,
            duplicates_found=0,
            duration_ms=round((time.time() - start) * 1000, 2),
        )

    # 3. Find near-duplicates by content hash
    hash_groups: dict[str, list[MemoryRow]] = {}
    for mem in memories:
        if mem.content_hash not in hash_groups:
            hash_groups[mem.content_hash] = []
        hash_groups[mem.content_hash].append(mem)

    # Merge duplicates
    for content_hash, group in hash_groups.items():
        if len(group) > 1:
            duplicates += len(group) - 1
            # Keep the one with highest importance, then most recent
            keeper = max(group, key=lambda m: (m.importance, m.created_at))
            to_remove = [m for m in group if m.id != keeper.id]

            for m in to_remove:
                # Absorb tags from duplicates
                existing_tags = {t.tag for t in keeper.tags}
                for tag in m.tags:
                    if tag.tag not in existing_tags:
                        tag.memory_id = keeper.id

                # Absorb entities
                existing_entities = {e.entity for e in keeper.entities}
                for entity in m.entities:
                    if entity.entity not in existing_entities:
                        entity.memory_id = keeper.id

                # Update keeper importance if duplicate was more important
                if m.importance > keeper.importance:
                    keeper.importance = m.importance

                # Delete duplicate
                await session.delete(m)
                merged += 1

    await session.flush()

    # 4. Archive stale low-importance memories
    stale_cutoff = datetime.utcnow() - timedelta(days=archive_stale_days)
    archive_result = await session.execute(
        update(MemoryRow)
        .where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.is_archived == False,  # noqa: E712
                MemoryRow.created_at < stale_cutoff,
                MemoryRow.importance <= ImportanceLevel.LOW.value,
                MemoryRow.access_count < 2,
            )
        )
        .values(is_archived=True)
    )
    archived += archive_result.rowcount

    # 5. Boost importance of frequently accessed memories
    await session.execute(
        update(MemoryRow)
        .where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.access_count >= 5,
                MemoryRow.importance < ImportanceLevel.HIGH.value,
            )
        )
        .values(importance=min(ImportanceLevel.HIGH.value, MemoryRow.importance + 1))
    )

    # 6. Decay importance of old, rarely accessed memories
    decay_cutoff = datetime.utcnow() - timedelta(days=settings.importance_decay_days)
    await session.execute(
        update(MemoryRow)
        .where(
            and_(
                MemoryRow.namespace == namespace,
                MemoryRow.created_at < decay_cutoff,
                MemoryRow.access_count == 0,
                MemoryRow.importance > ImportanceLevel.TRIVIAL.value,
            )
        )
        .values(importance=MemoryRow.importance - 1)
    )

    await session.flush()

    elapsed_ms = (time.time() - start) * 1000

    report = ConsolidationReport(
        namespace=namespace,
        memories_reviewed=reviewed,
        memories_merged=merged,
        memories_archived=archived,
        memories_deleted=deleted_count,
        duplicates_found=duplicates,
        duration_ms=round(elapsed_ms, 2),
    )

    logger.info(
        f"Consolidation complete for '{namespace}': "
        f"reviewed={reviewed}, merged={merged}, archived={archived}, "
        f"deleted={deleted_count}, time={elapsed_ms:.0f}ms"
    )

    return report


async def store_embedding(
    session: AsyncSession,
    memory_id: str,
    content: str,
) -> Optional[str]:
    """Generate and store embedding for a memory."""
    embedding = encode_text(content)
    if embedding is None:
        return None

    import uuid
    emb_id = str(uuid.uuid4())

    from memoryhub.core.embeddings import embedding_to_json
    row = EmbeddingRow(
        id=emb_id,
        memory_id=memory_id,
        vector=embedding_to_json(embedding),
        model_name=settings.embedding_model,
        dimension=len(embedding),
    )
    session.add(row)

    # Update memory with embedding_id
    await session.execute(
        update(MemoryRow)
        .where(MemoryRow.id == memory_id)
        .values(embedding_id=emb_id)
    )

    return emb_id


async def semantic_search(
    session: AsyncSession,
    query: str,
    memory_ids: list[str],
    namespace: str,
    top_k: int = 20,
    threshold: float = 0.3,
) -> list[tuple[str, float]]:
    """Perform semantic search on specific memories."""
    from memoryhub.core.embeddings import json_to_embedding

    query_emb = encode_text(query)
    if query_emb is None:
        return []

    # Load embeddings for the given memory IDs
    result = await session.execute(
        select(EmbeddingRow)
        .join(MemoryRow, EmbeddingRow.memory_id == MemoryRow.id)
        .where(
            and_(
                MemoryRow.id.in_(memory_ids),
                MemoryRow.namespace == namespace,
            )
        )
    )
    rows = result.scalars().all()

    candidates = {}
    for row in rows:
        try:
            candidates[row.memory_id] = json_to_embedding(row.vector)
        except Exception:
            continue

    return find_similar_list(query_emb, candidates, top_k, threshold)


def find_similar_list(
    query_embedding,
    candidates: dict[str, object],
    top_k: int = 20,
    threshold: float = 0.3,
) -> list[tuple[str, float]]:
    """Find similar embeddings (standalone to avoid circular imports)."""
    import numpy as np

    if not candidates:
        return []

    scores = []
    for doc_id, emb in candidates.items():
        sim = float(np.dot(query_embedding, emb) / (np.linalg.norm(query_embedding) * np.linalg.norm(emb) + 1e-10))
        if sim >= threshold:
            scores.append((doc_id, sim))

    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:top_k]
