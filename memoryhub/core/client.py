"""MemoryHub Python SDK — Easy integration for any AI agent. 🐍"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


class MemoryHubClient:
    """MemoryHub SDK client for Python.

    Usage:
        from memoryhub import MemoryHubClient

        # Initialize
        client = MemoryHubClient(api_key="mhub_xxx", base_url="http://localhost:7860")

        # Store a memory
        memory = client.remember("John prefers dark mode", category="preference")

        # Search memories
        results = client.recall("John preferences")

        # Build context
        context = client.context("What does John like?")
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "http://localhost:7860",
        timeout: float = 30.0,
        namespace: Optional[str] = None,
    ):
        """Initialize MemoryHub client.

        Args:
            api_key: Your agent's API key (from POST /api/v1/agents)
            base_url: MemoryHub server URL
            timeout: Request timeout in seconds
            namespace: Default namespace (uses agent's namespace if not set)
        """
        self.base_url = base_url.rstrip("/")
        self.namespace = namespace
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-API-Key": api_key, "Content-Type": "application/json"},
            timeout=timeout,
        )
        self._async_client: Optional[httpx.AsyncClient] = None
        self._api_key = api_key

    def _url(self, path: str) -> str:
        """Build full URL."""
        return f"{self.base_url}{path}"

    # === Core Operations ===

    def remember(
        self,
        content: str,
        memory_type: str = "episodic",
        category: str = "conversation",
        importance: int = 3,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict[str, Any]] = None,
        entities: Optional[list[str]] = None,
        sentiment: Optional[float] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        source: Optional[str] = None,
        expires_at: Optional[str] = None,
    ) -> dict:
        """Store a new memory. 🧠

        Args:
            content: The memory content (required)
            memory_type: episodic, semantic, relational, procedural
            category: conversation, decision, preference, fact, task, error, learning, etc.
            importance: 1 (trivial) to 5 (critical)
            tags: List of tags
            metadata: Key-value metadata
            entities: Named entities
            sentiment: -1.0 (negative) to 1.0 (positive)
            session_id: Session identifier
            user_id: User identifier
            source: Source of the memory
            expires_at: ISO 8601 expiration time

        Returns:
            Created memory dict
        """
        data = {
            "content": content,
            "memory_type": memory_type,
            "category": category,
            "importance": importance,
            "tags": tags or [],
            "metadata": metadata or {},
            "entities": entities or [],
        }
        if sentiment is not None:
            data["sentiment"] = sentiment
        if session_id:
            data["session_id"] = session_id
        if user_id:
            data["user_id"] = user_id
        if source:
            data["source"] = source
        if self.namespace:
            data["namespace"] = self.namespace
        if expires_at:
            data["expires_at"] = expires_at

        resp = self._client.post("/api/v1/memories", json=data)
        resp.raise_for_status()
        return resp.json()

    def recall(
        self,
        query: Optional[str] = None,
        memory_type: Optional[str] = None,
        category: Optional[str] = None,
        min_importance: Optional[int] = None,
        tags: Optional[list[str]] = None,
        limit: int = 20,
        semantic: bool = True,
    ) -> dict:
        """Search and recall memories. 🔍

        Args:
            query: Search query
            memory_type: Filter by type
            category: Filter by category
            min_importance: Minimum importance level (1-5)
            tags: Filter by tags (comma-separated in API)
            limit: Max results
            semantic: Use semantic search

        Returns:
            Search results dict with 'memories' list
        """
        params = {"limit": limit, "semantic": semantic}
        if query:
            params["q"] = query
        if memory_type:
            params["memory_type"] = memory_type
        if category:
            params["category"] = category
        if min_importance:
            params["min_importance"] = min_importance
        if tags:
            params["tags"] = ",".join(tags)

        resp = self._client.get("/api/v1/memories/search", params=params)
        resp.raise_for_status()
        return resp.json()

    def recall_as_text(
        self,
        query: Optional[str] = None,
        limit: int = 10,
        **kwargs,
    ) -> str:
        """Recall memories and return as formatted text. 📝

        Perfect for injecting into LLM prompts.
        """
        results = self.recall(query=query, limit=limit, **kwargs)
        memories = results.get("memories", [])

        if not memories:
            return "No relevant memories found."

        lines = [f"📋 Found {results.get('total', 0)} relevant memories:\n"]
        for i, m in enumerate(memories, 1):
            importance = "⭐" * m.get("importance", 3)
            tags = ", ".join(m.get("tags", []))
            score = f" (relevance: {m.get('similarity_score', 0):.0%})" if m.get("similarity_score") else ""
            lines.append(f"{i}. [{m.get('category', '?')}] {m['content']}")
            lines.append(f"   {importance} | {tags}{score}")
            lines.append("")

        return "\n".join(lines)

    def get(self, memory_id: str) -> dict:
        """Get a specific memory by ID. 📄"""
        resp = self._client.get(f"/api/v1/memories/{memory_id}")
        resp.raise_for_status()
        return resp.json()

    def update(self, memory_id: str, **kwargs) -> dict:
        """Update a memory. ✏️"""
        resp = self._client.patch(f"/api/v1/memories/{memory_id}", json=kwargs)
        resp.raise_for_status()
        return resp.json()

    def forget(self, memory_id: str) -> bool:
        """Delete a memory. 🗑️"""
        resp = self._client.delete(f"/api/v1/memories/{memory_id}")
        return resp.status_code == 204

    # === Context ===

    def context(
        self,
        query: str,
        max_memories: int = 10,
        max_tokens: int = 4000,
        recency_hours: int = 72,
    ) -> dict:
        """Build a context bundle for your agent. 📋

        Args:
            query: What context do you need?
            max_memories: Max memories to include
            max_tokens: Max token estimate
            recency_hours: How recent should memories be?

        Returns:
            Context bundle with memories, relations, and summary
        """
        params = {
            "q": query,
            "max_memories": max_memories,
            "max_tokens": max_tokens,
            "recency_hours": recency_hours,
        }
        resp = self._client.get("/api/v1/memories/context/build", params=params)
        resp.raise_for_status()
        return resp.json()

    def context_as_text(self, query: str, **kwargs) -> str:
        """Build context and return as formatted text for LLM prompts. 📝"""
        ctx = self.context(query, **kwargs)
        parts = []

        if ctx.get("summary"):
            parts.append(f"## Context Summary\n{ctx['summary']}\n")

        if ctx.get("memories"):
            parts.append("## Relevant Memories")
            for m in ctx["memories"]:
                score = f" [{m.get('similarity_score', 0):.0%}]" if m.get("similarity_score") else ""
                parts.append(f"- [{m['category']}] {m['content']}{score}")
            parts.append("")

        if ctx.get("relations"):
            parts.append("## Related Entities")
            for r in ctx["relations"]:
                parts.append(f"- {r['source_entity']} → {r['relationship']} → {r['target_entity']}")
            parts.append("")

        parts.append(f"⏱️ Context built in {ctx.get('build_time_ms', 0):.0f}ms | ~{ctx.get('token_estimate', 0)} tokens")
        return "\n".join(parts)

    # === Relations ===

    def relate(
        self,
        source: str,
        relationship: str,
        target: str,
        strength: float = 1.0,
        bidirectional: bool = False,
        metadata: Optional[dict] = None,
    ) -> dict:
        """Create an entity relationship. 🔗"""
        data = {
            "source_entity": source,
            "relationship": relationship,
            "target_entity": target,
            "strength": strength,
            "bidirectional": bidirectional,
            "metadata": metadata or {},
        }
        if self.namespace:
            data["namespace"] = self.namespace

        resp = self._client.post("/api/v1/memories/relations", json=data)
        resp.raise_for_status()
        return resp.json()

    def get_relations(
        self,
        entity: Optional[str] = None,
        relationship: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict]:
        """Search entity relationships. 🕸️"""
        params = {"limit": limit}
        if entity:
            params["entity"] = entity
        if relationship:
            params["relationship"] = relationship

        resp = self._client.get("/api/v1/memories/relations/search", params=params)
        resp.raise_for_status()
        return resp.json()

    # === Management ===

    def stats(self) -> dict:
        """Get memory statistics. 📊"""
        resp = self._client.get("/api/v1/memories/stats")
        resp.raise_for_status()
        return resp.json()

    def consolidate(self) -> dict:
        """Run memory consolidation. 🔄"""
        resp = self._client.post("/api/v1/memories/consolidate")
        resp.raise_for_status()
        return resp.json()

    def health(self) -> dict:
        """Check server health. 💚"""
        resp = self._client.get("/health")
        resp.raise_for_status()
        return resp.json()

    # === Convenience Methods ===

    def remember_preference(self, preference: str, **kwargs) -> dict:
        """Store a user preference. ⚙️"""
        return self.remember(
            content=preference,
            memory_type="semantic",
            category="preference",
            importance=4,
            **kwargs,
        )

    def remember_fact(self, fact: str, **kwargs) -> dict:
        """Store a fact. 📚"""
        return self.remember(
            content=fact,
            memory_type="semantic",
            category="fact",
            importance=3,
            **kwargs,
        )

    def remember_decision(self, decision: str, **kwargs) -> dict:
        """Store a decision. ✅"""
        return self.remember(
            content=decision,
            memory_type="episodic",
            category="decision",
            importance=4,
            **kwargs,
        )

    def remember_error(self, error: str, **kwargs) -> dict:
        """Store an error/learning. 🐛"""
        return self.remember(
            content=error,
            memory_type="episodic",
            category="error",
            importance=4,
            tags=["error", "debug"],
            **kwargs,
        )

    def remember_conversation(self, content: str, **kwargs) -> dict:
        """Store a conversation memory. 💬"""
        return self.remember(
            content=content,
            memory_type="episodic",
            category="conversation",
            importance=2,
            **kwargs,
        )

    def close(self):
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # === Async support ===

    async def async_remember(self, content: str, **kwargs) -> dict:
        """Async version of remember."""
        if self._async_client is None:
            self._async_client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"X-API-Key": self._api_key, "Content-Type": "application/json"},
            )
        data = {"content": content, **kwargs}
        if self.namespace and "namespace" not in data:
            data["namespace"] = self.namespace
        resp = await self._async_client.post("/api/v1/memories", json=data)
        resp.raise_for_status()
        return resp.json()

    async def async_recall(self, query: Optional[str] = None, **kwargs) -> dict:
        """Async version of recall."""
        if self._async_client is None:
            self._async_client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"X-API-Key": self._api_key, "Content-Type": "application/json"},
            )
        params = {**kwargs}
        if query:
            params["q"] = query
        resp = await self._async_client.get("/api/v1/memories/search", params=params)
        resp.raise_for_status()
        return resp.json()

    async def async_close(self):
        """Close the async HTTP client."""
        if self._async_client:
            await self._async_client.aclose()
