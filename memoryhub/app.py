"""MemoryHub — Main FastAPI application."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from memoryhub import __version__
from memoryhub.api.admin import router as admin_router
from memoryhub.api.deps import TimingMiddleware
from memoryhub.api.memories import router as memories_router
from memoryhub.config import settings
from memoryhub.models.memory import HealthStatus
from memoryhub.storage.database import close_db, get_db_stats, init_db

logger = logging.getLogger(__name__)

_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("🧠 MemoryHub starting up...")
    logger.info(f"   Version: {__version__}")
    logger.info(f"   Database: {settings.database_url}")
    logger.info(f"   Embedding model: {settings.embedding_model}")
    await init_db()
    logger.info("✅ MemoryHub ready!")

    yield

    # Shutdown
    logger.info("🛑 MemoryHub shutting down...")
    await close_db()
    logger.info("👋 Goodbye!")


# Create FastAPI app
app = FastAPI(
    title="MemoryHub 🧠",
    description=(
        "**Persistent memory for AI agents.**\n\n"
        "MemoryHub gives any AI agent the ability to remember — conversations, facts, "
        "preferences, decisions, and relationships — across sessions.\n\n"
        "## Features\n"
        "- 🧠 **Episodic Memory** — conversations, events, interactions\n"
        "- 📚 **Semantic Memory** — facts, knowledge, preferences\n"
        "- 🔗 **Relational Memory** — entity graphs, connections\n"
        "- 🔍 **Smart Recall** — full-text + semantic search\n"
        "- 🏢 **Multi-Agent** — separate namespaces, shared knowledge\n"
        "- 🛡️ **Secure** — auth tokens, sensitive data detection\n"
        "- 🔄 **Consolidation** — auto-dedup, archive, importance decay\n"
        "- 📋 **Context Builder** — assemble context bundles for agents\n"
    ),
    version=__version__,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Timing middleware
app.add_middleware(TimingMiddleware)

# Routers
app.include_router(memories_router)
app.include_router(admin_router)


# Health check
@app.get("/health", response_model=HealthStatus, tags=["system"])
async def health_check():
    """Health check endpoint. 💚"""
    from memoryhub.storage.database import get_session
    from memoryhub.storage.memory_store import get_memory_stats, list_namespaces

    db_status = "connected"
    total_memories = 0
    total_namespaces = 0

    try:
        async with get_session() as session:
            namespaces = await list_namespaces(session)
            total_namespaces = len(namespaces)
            for ns in namespaces:
                stats = await get_memory_stats(session, ns)
                total_memories += stats.total_memories
    except Exception as e:
        db_status = f"error: {e}"

    from memoryhub.core.embeddings import get_model_info
    emb_info = get_model_info()

    return HealthStatus(
        status="healthy" if db_status == "connected" else "degraded",
        version=__version__,
        database=db_status,
        embeddings="loaded" if emb_info["available"] else "unavailable",
        uptime_seconds=round(time.time() - _start_time, 2),
        total_memories=total_memories,
        total_namespaces=total_namespaces,
    )


# Root
@app.get("/", tags=["system"])
async def root():
    """MemoryHub API root. 🏠"""
    return {
        "name": "MemoryHub 🧠",
        "version": __version__,
        "description": "Persistent memory for AI agents",
        "docs": "/docs",
        "health": "/health",
        "api_prefix": "/api/v1",
        "quickstart": {
            "1_register": "POST /api/v1/agents — Register your agent",
            "2_store": "POST /api/v1/memories — Store a memory",
            "3_search": "GET /api/v1/memories/search?q=your+query — Search memories",
            "4_context": "GET /api/v1/memories/context/build?q=topic — Build context",
        },
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "type": "internal_error",
        },
    )
