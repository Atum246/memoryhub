"""Admin and auth API routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from memoryhub.api.deps import get_current_agent, get_db
from memoryhub.core.auth import list_agents, register_agent, revoke_agent
from memoryhub.models.auth import Agent, AgentCreate, NamespaceCreate, TokenResponse
from memoryhub.storage.memory_store import delete_namespace, list_namespaces

router = APIRouter(prefix="/api/v1", tags=["admin"])


@router.post("/agents", response_model=TokenResponse, status_code=201)
async def register_new_agent(
    data: AgentCreate,
    db: AsyncSession = Depends(get_db),
):
    """Register a new agent and get an API key. 🤖

    The returned API key is shown only once — store it securely!
    """
    return await register_agent(db, data)


@router.get("/agents", response_model=list[Agent])
async def list_registered_agents(
    namespace: Optional[str] = None,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """List all registered agents. 👥"""
    return await list_agents(db, namespace)


@router.delete("/agents/{agent_id}", status_code=204)
async def revoke_agent_key(
    agent_id: str,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Revoke an agent's API key. 🔐❌"""
    if agent_id == agent.id:
        raise HTTPException(status_code=400, detail="Cannot revoke your own key.")
    revoked = await revoke_agent(db, agent_id)
    if not revoked:
        raise HTTPException(status_code=404, detail="Agent not found.")


@router.get("/namespaces", response_model=list[str])
async def get_namespaces(
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """List all namespaces. 📂"""
    return await list_namespaces(db)


@router.delete("/namespaces/{namespace}", status_code=204)
async def remove_namespace(
    namespace: str,
    agent: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Delete an entire namespace and all its memories. ⚠️"""
    if namespace == agent.namespace:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete your own default namespace.",
        )
    await delete_namespace(db, namespace)


@router.get("/me", response_model=Agent)
async def get_my_info(
    agent: Agent = Depends(get_current_agent),
):
    """Get info about your authenticated agent. 🪪"""
    return agent
