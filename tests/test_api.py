"""MemoryHub tests."""

import pytest
import asyncio
from httpx import AsyncClient, ASGITransport

from memoryhub.app import app
from memoryhub.storage.database import init_db, close_db, engine
from memoryhub.storage.database import Base


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
async def setup_db():
    """Set up test database."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    """Create test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def registered_client(client):
    """Create a test client with a registered agent."""
    # Register agent
    resp = await client.post("/api/v1/agents", json={
        "name": "test-agent",
        "namespace": "test",
        "description": "Test agent",
    })
    assert resp.status_code == 201
    data = resp.json()
    api_key = data["api_key"]

    # Return client with auth header
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-API-Key": api_key},
    ) as ac:
        yield ac, data


class TestHealth:
    async def test_health_check(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "version" in data

    async def test_root(self, client):
        resp = await client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "MemoryHub 🧠"


class TestAuth:
    async def test_register_agent(self, client):
        resp = await client.post("/api/v1/agents", json={
            "name": "my-agent",
            "namespace": "default",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["api_key"].startswith("mhub_")
        assert data["agent_name"] == "my-agent"

    async def test_auth_required(self, client):
        resp = await client.get("/api/v1/memories/stats")
        assert resp.status_code == 401

    async def test_invalid_key(self, client):
        resp = await client.get(
            "/api/v1/memories/stats",
            headers={"X-API-Key": "invalid"},
        )
        assert resp.status_code == 401

    async def test_me(self, registered_client):
        client, data = registered_client
        resp = await client.get("/api/v1/me")
        assert resp.status_code == 200
        assert resp.json()["name"] == "test-agent"


class TestMemories:
    async def test_create_memory(self, registered_client):
        client, _ = registered_client
        resp = await client.post("/api/v1/memories", json={
            "content": "John prefers dark mode",
            "memory_type": "semantic",
            "category": "preference",
            "importance": 4,
            "tags": ["preference", "ui"],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["content"] == "John prefers dark mode"
        assert data["memory_type"] == "semantic"
        assert "preference" in data["tags"]

    async def test_search_memories(self, registered_client):
        client, _ = registered_client

        # Create some memories
        for content in [
            "John likes Python programming",
            "John prefers dark mode",
            "Meeting about project Alpha",
        ]:
            await client.post("/api/v1/memories", json={"content": content})

        # Search
        resp = await client.get("/api/v1/memories/search", params={"q": "John"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 2

    async def test_get_memory(self, registered_client):
        client, _ = registered_client

        # Create
        resp = await client.post("/api/v1/memories", json={
            "content": "Test memory for get",
        })
        memory_id = resp.json()["id"]

        # Get
        resp = await client.get(f"/api/v1/memories/{memory_id}")
        assert resp.status_code == 200
        assert resp.json()["content"] == "Test memory for get"

    async def test_update_memory(self, registered_client):
        client, _ = registered_client

        # Create
        resp = await client.post("/api/v1/memories", json={
            "content": "Original content",
        })
        memory_id = resp.json()["id"]

        # Update
        resp = await client.patch(f"/api/v1/memories/{memory_id}", json={
            "content": "Updated content",
            "importance": 5,
        })
        assert resp.status_code == 200
        assert resp.json()["content"] == "Updated content"
        assert resp.json()["importance"] == 5

    async def test_delete_memory(self, registered_client):
        client, _ = registered_client

        # Create
        resp = await client.post("/api/v1/memories", json={
            "content": "Delete me",
        })
        memory_id = resp.json()["id"]

        # Delete
        resp = await client.delete(f"/api/v1/memories/{memory_id}")
        assert resp.status_code == 204

        # Verify gone
        resp = await client.get(f"/api/v1/memories/{memory_id}")
        assert resp.status_code == 404

    async def test_bulk_create(self, registered_client):
        client, _ = registered_client

        resp = await client.post("/api/v1/memories/bulk", json=[
            {"content": "Memory 1"},
            {"content": "Memory 2"},
            {"content": "Memory 3"},
        ])
        assert resp.status_code == 201
        assert len(resp.json()) == 3


class TestRelations:
    async def test_create_relation(self, registered_client):
        client, _ = registered_client

        resp = await client.post("/api/v1/memories/relations", json={
            "source_entity": "John",
            "relationship": "works_at",
            "target_entity": "Acme Corp",
            "strength": 0.9,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["source_entity"] == "John"
        assert data["relationship"] == "works_at"

    async def test_search_relations(self, registered_client):
        client, _ = registered_client

        await client.post("/api/v1/memories/relations", json={
            "source_entity": "John",
            "relationship": "likes",
            "target_entity": "Python",
        })

        resp = await client.get("/api/v1/memories/relations/search", params={
            "entity": "John",
        })
        assert resp.status_code == 200
        assert len(resp.json()) >= 1


class TestContext:
    async def test_build_context(self, registered_client):
        client, _ = registered_client

        # Create memories
        await client.post("/api/v1/memories", json={
            "content": "John uses Python for backend development",
            "category": "preference",
            "importance": 4,
        })

        # Build context
        resp = await client.get("/api/v1/memories/context/build", params={
            "q": "What language does John use?",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "memories" in data
        assert "summary" in data


class TestStats:
    async def test_stats(self, registered_client):
        client, _ = registered_client

        # Create some memories
        for i in range(3):
            await client.post("/api/v1/memories", json={
                "content": f"Stat test memory {i}",
                "category": "fact",
            })

        resp = await client.get("/api/v1/memories/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_memories"] >= 3

    async def test_consolidate(self, registered_client):
        client, _ = registered_client
        resp = await client.post("/api/v1/memories/consolidate")
        assert resp.status_code == 200
        assert "memories_reviewed" in resp.json()
