"""Authentication and authorization."""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from memoryhub.config import settings
from memoryhub.models.auth import Agent, AgentCreate, TokenResponse
from memoryhub.storage.models import AgentMetaRow, AgentRow

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def generate_api_key() -> str:
    """Generate a new API key."""
    random_part = secrets.token_urlsafe(32)
    return f"{settings.api_key_prefix}{random_part}"


def hash_api_key(api_key: str) -> str:
    """Hash an API key for storage."""
    return hashlib.sha256(api_key.encode()).hexdigest()


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm="HS256")


def verify_token(token: str) -> Optional[dict]:
    """Verify a JWT token."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        return payload
    except JWTError:
        return None


async def register_agent(session: AsyncSession, data: AgentCreate) -> TokenResponse:
    """Register a new agent and return API key."""
    api_key = generate_api_key()
    api_key_hash = hash_api_key(api_key)
    agent_id = str(uuid.uuid4())

    row = AgentRow(
        id=agent_id,
        name=data.name,
        description=data.description,
        namespace=data.namespace,
        api_key_hash=api_key_hash,
        api_key_prefix=api_key[:len(settings.api_key_prefix) + 4],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    session.add(row)

    # Add metadata
    for key, value in data.metadata.items():
        session.add(AgentMetaRow(
            id=str(uuid.uuid4()),
            agent_id=agent_id,
            key=key,
            value=str(value),
        ))

    await session.flush()

    return TokenResponse(
        api_key=api_key,
        agent_id=agent_id,
        agent_name=data.name,
        namespace=data.namespace,
        created_at=row.created_at,
    )


async def authenticate_agent(session: AsyncSession, api_key: str) -> Optional[Agent]:
    """Authenticate an agent by API key."""
    if not api_key or not api_key.startswith(settings.api_key_prefix):
        return None

    key_hash = hash_api_key(api_key)

    result = await session.execute(
        select(AgentRow).where(
            and_(
                AgentRow.api_key_hash == key_hash,
                AgentRow.is_active == True,  # noqa: E712
            )
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None

    # Update last active
    row.last_active = datetime.utcnow()

    return Agent(
        id=row.id,
        name=row.name,
        description=row.description,
        namespace=row.namespace,
        api_key=api_key,
        created_at=row.created_at,
        last_active=row.last_active,
        is_active=row.is_active,
    )


async def revoke_agent(session: AsyncSession, agent_id: str) -> bool:
    """Revoke an agent's API key."""
    result = await session.execute(
        select(AgentRow).where(AgentRow.id == agent_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return False

    row.is_active = False
    return True


async def list_agents(session: AsyncSession, namespace: Optional[str] = None) -> list[Agent]:
    """List registered agents."""
    query = select(AgentRow).where(AgentRow.is_active == True)  # noqa: E712
    if namespace:
        query = query.where(AgentRow.namespace == namespace)
    query = query.order_by(AgentRow.created_at.desc())

    result = await session.execute(query)
    rows = result.scalars().all()

    return [
        Agent(
            id=r.id,
            name=r.name,
            description=r.description,
            namespace=r.namespace,
            api_key=f"{r.api_key_prefix}...",
            created_at=r.created_at,
            last_active=r.last_active,
            is_active=r.is_active,
        )
        for r in rows
    ]
