"""API dependencies and middleware."""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Optional

from fastapi import Depends, HTTPException, Security, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from memoryhub.core.auth import authenticate_agent
from memoryhub.models.auth import Agent
from memoryhub.storage.database import get_session

logger = logging.getLogger(__name__)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_db() -> AsyncSession:
    """Get database session dependency."""
    async with get_session() as session:
        yield session


async def get_current_agent(
    api_key: Optional[str] = Security(api_key_header),
    db: AsyncSession = Depends(get_db),
) -> Agent:
    """Authenticate and get current agent."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key. Provide X-API-Key header.")

    agent = await authenticate_agent(db, api_key)
    if not agent:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key.")

    return agent


async def get_optional_agent(
    api_key: Optional[str] = Security(api_key_header),
    db: AsyncSession = Depends(get_db),
) -> Optional[Agent]:
    """Optionally authenticate an agent."""
    if not api_key:
        return None
    return await authenticate_agent(db, api_key)


class TimingMiddleware:
    """Add request timing headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        start = time.time()

        async def send_with_timing(message):
            if message["type"] == "http.response.start":
                elapsed = time.time() - start
                headers = dict(message.get("headers", []))
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-response-time", f"{elapsed:.3f}s".encode()),
                ]
            await send(message)

        await self.app(scope, receive, send_with_timing)
