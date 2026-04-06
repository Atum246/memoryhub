# 📋 Changelog

All notable changes to MemoryHub will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-04-06 🎉

### ✨ Added
- **Core Memory System** — Store, retrieve, update, and delete memories
- **Memory Types** — Episodic, Semantic, Relational, Procedural
- **Memory Categories** — Conversation, Decision, Preference, Fact, Task, Error, Learning, Person, Project, System
- **Importance Scoring** — 5-level importance system (Trivial to Critical)
- **Tagging System** — Flexible tag-based organization
- **Full-Text Search** — ILIKE-based content search across memories, tags, and entities
- **Semantic Search** — Sentence transformer embeddings (all-MiniLM-L6-v2) for similarity matching
- **Entity Extraction** — Auto-extract entities (people, emails, URLs, tech keywords, etc.)
- **Sentiment Analysis** — Rule-based sentiment detection
- **Relationship Graph** — Create and query entity-to-entity relationships
- **Context Builder** — Assemble context bundles for agent prompts
- **Memory Consolidation** — Dedup, archive stale, importance decay, importance boosting
- **Multi-Agent Support** — Namespace-based isolation per agent
- **API Key Authentication** — Secure agent registration and authentication
- **Sensitive Data Detection** — Auto-detect API keys, passwords, tokens, private keys, etc.
- **Optional Redaction** — Auto-redact sensitive content before storage
- **Python SDK** — `MemoryHubClient` with `remember()`, `recall()`, `context()`, `relate()`, etc.
- **CLI Tool** — Full `memoryhub` command with `serve`, `remember`, `recall`, `context`, `stats`, `relate`, etc.
- **FastAPI REST API** — Full OpenAPI/Swagger documentation at `/docs`
- **SQLite Storage** — Local-first with WAL mode and optimizations
- **Embedding Cache** — LRU cache for embedding vectors
- **Docker Support** — Dockerfile and docker-compose.yml
- **Comprehensive Tests** — 17 tests covering all API endpoints
- **Health Check** — `/health` endpoint with system status
- **Async Support** — Async methods in the Python SDK

### 🔧 Technical
- FastAPI 0.110+ backend
- SQLAlchemy 2.0+ async ORM
- Sentence Transformers for embeddings
- Pydantic v2 for validation
- Typer + Rich for CLI
- httpx for SDK HTTP client
- bcrypt for API key hashing
- JWT token support

## [Unreleased]

### 🔮 Planned
- JavaScript/TypeScript SDK (npm)
- Web dashboard for memory browsing
- PostgreSQL production support
- Memory visualization graph
- Plugin system for custom extractors
- Multi-tenant cloud deployment
- Webhook events for memory changes
- Memory sharing between agents
- Export/import functionality
- Rate limiting and quotas
