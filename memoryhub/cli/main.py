"""MemoryHub CLI — Command-line interface for MemoryHub. 💻"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from typing import Optional

import typer
from rich.console import Console
from rich.json import JSON
from rich.panel import Panel
from rich.table import Table

app = typer.Typer(
    name="memoryhub",
    help="🧠 MemoryHub — Persistent memory for AI agents",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

console = Console()

# Config
CONFIG_FILE = os.path.expanduser("~/.memoryhub/config.json")


def _load_config() -> dict:
    """Load CLI config."""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {}


def _save_config(config: dict):
    """Save CLI config."""
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def _get_client():
    """Get MemoryHub client from config."""
    config = _load_config()
    api_key = config.get("api_key") or os.environ.get("MEMORYHUB_API_KEY")
    base_url = config.get("base_url") or os.environ.get("MEMORYHUB_URL", "http://localhost:7860")

    if not api_key:
        console.print("[red]❌ No API key configured![/red]")
        console.print("Run: [cyan]memoryhub configure[/cyan] or set MEMORYHUB_API_KEY")
        raise typer.Exit(1)

    from memoryhub import MemoryHubClient
    return MemoryHubClient(api_key=api_key, base_url=base_url)


# === Configure ===

@app.command()
def configure(
    api_key: str = typer.Option(..., prompt=True, help="Your API key"),
    base_url: str = typer.Option("http://localhost:7860", prompt=True, help="MemoryHub server URL"),
):
    """🔧 Configure the CLI with your API key and server URL."""
    config = {"api_key": api_key, "base_url": base_url}
    _save_config(config)
    console.print("[green]✅ Configuration saved![/green]")
    console.print(f"   Server: {base_url}")
    console.print(f"   API Key: {api_key[:12]}...")


# === Memory Commands ===

@app.command()
def remember(
    content: str = typer.Argument(..., help="Memory content"),
    memory_type: str = typer.Option("episodic", "--type", "-t", help="Memory type"),
    category: str = typer.Option("conversation", "--category", "-c", help="Memory category"),
    importance: int = typer.Option(3, "--importance", "-i", help="Importance (1-5)"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Comma-separated tags"),
    session_id: Optional[str] = typer.Option(None, "--session", "-s", help="Session ID"),
):
    """🧠 Store a memory."""
    client = _get_client()
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    memory = client.remember(
        content=content,
        memory_type=memory_type,
        category=category,
        importance=importance,
        tags=tag_list,
        session_id=session_id,
    )

    console.print(Panel(
        f"[bold green]✅ Memory stored![/bold green]\n\n"
        f"ID: [cyan]{memory['id']}[/cyan]\n"
        f"Type: {memory['memory_type']} | Category: {memory['category']}\n"
        f"Importance: {'⭐' * memory['importance']}",
        title="🧠 Memory",
    ))


@app.command()
def recall(
    query: Optional[str] = typer.Argument(None, help="Search query"),
    memory_type: Optional[str] = typer.Option(None, "--type", "-t"),
    category: Optional[str] = typer.Option(None, "--category", "-c"),
    importance: Optional[int] = typer.Option(None, "--min-importance", "-i"),
    tags: Optional[str] = typer.Option(None, "--tags"),
    limit: int = typer.Option(10, "--limit", "-n"),
    text_output: bool = typer.Option(False, "--text", help="Output as plain text"),
):
    """🔍 Search and recall memories."""
    client = _get_client()
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    if text_output:
        result = client.recall_as_text(
            query=query,
            memory_type=memory_type,
            category=category,
            min_importance=importance,
            tags=tag_list,
            limit=limit,
        )
        console.print(result)
        return

    results = client.recall(
        query=query,
        memory_type=memory_type,
        category=category,
        min_importance=importance,
        tags=tag_list,
        limit=limit,
    )

    memories = results.get("memories", [])
    total = results.get("total", 0)
    search_time = results.get("search_time_ms", 0)

    if not memories:
        console.print("[yellow]📭 No memories found.[/yellow]")
        return

    table = Table(
        title=f"🔍 Found {total} memories ({search_time:.0f}ms)",
        show_lines=True,
    )
    table.add_column("ID", style="cyan", width=8)
    table.add_column("Content", style="white", max_width=60)
    table.add_column("Type", style="blue")
    table.add_column("Category", style="magenta")
    table.add_column("Importance", style="yellow")
    table.add_column("Tags", style="green")
    table.add_column("Score", style="red")

    for m in memories:
        mem_id = m["id"][:8]
        content = m["content"][:80] + ("..." if len(m["content"]) > 80 else "")
        tags_str = ", ".join(m.get("tags", []))
        score = f"{m.get('similarity_score', 0):.0%}" if m.get("similarity_score") else "-"
        importance_str = "⭐" * m["importance"]

        table.add_row(
            mem_id, content, m["memory_type"],
            m["category"], importance_str, tags_str, score,
        )

    console.print(table)


@app.command()
def context(
    query: str = typer.Argument(..., help="Query to build context for"),
    max_memories: int = typer.Option(10, "--max", "-n"),
    text_output: bool = typer.Option(False, "--text", help="Output as plain text"),
):
    """📋 Build context for an agent."""
    client = _get_client()

    if text_output:
        result = client.context_as_text(query, max_memories=max_memories)
        console.print(result)
        return

    ctx = client.context(query, max_memories=max_memories)

    console.print(Panel(
        f"[bold]Query:[/bold] {ctx['query']}\n"
        f"[bold]Memories:[/bold] {len(ctx['memories'])}\n"
        f"[bold]Relations:[/bold] {len(ctx['relations'])}\n"
        f"[bold]Est. Tokens:[/bold] {ctx['token_estimate']}\n"
        f"[bold]Build Time:[/bold] {ctx['build_time_ms']:.0f}ms\n\n"
        f"[bold]Summary:[/bold]\n{ctx['summary']}",
        title="📋 Context Bundle",
    ))


@app.command()
def forget(
    memory_id: str = typer.Argument(..., help="Memory ID to delete"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
):
    """🗑️ Delete a memory."""
    client = _get_client()

    if not force:
        memory = client.get(memory_id)
        console.print(f"Memory: {memory['content'][:100]}...")
        if not typer.confirm("Delete this memory?"):
            raise typer.Abort()

    deleted = client.forget(memory_id)
    if deleted:
        console.print("[green]✅ Memory deleted.[/green]")
    else:
        console.print("[red]❌ Memory not found.[/red]")


# === Relations ===

@app.command()
def relate(
    source: str = typer.Argument(..., help="Source entity"),
    relationship: str = typer.Argument(..., help="Relationship type"),
    target: str = typer.Argument(..., help="Target entity"),
    strength: float = typer.Option(1.0, "--strength", "-s", help="Relationship strength (0-1)"),
    bidirectional: bool = typer.Option(False, "--bidirectional", "-b"),
):
    """🔗 Create an entity relationship."""
    client = _get_client()
    rel = client.relate(source, relationship, target, strength, bidirectional)
    console.print(Panel(
        f"[green]✅ Relationship created![/green]\n\n"
        f"{rel['source_entity']} → {rel['relationship']} → {rel['target_entity']}\n"
        f"Strength: {rel['strength']:.1f}",
        title="🔗 Relation",
    ))


# === Stats & Admin ===

@app.command()
def stats():
    """📊 Show memory statistics."""
    client = _get_client()
    s = client.stats()

    console.print(Panel(
        f"[bold]Namespace:[/bold] {s['namespace']}\n"
        f"[bold]Total Memories:[/bold] {s['total_memories']}\n"
        f"[bold]Total Relations:[/bold] {s['total_relations']}\n"
        f"[bold]Total Entities:[/bold] {s['total_entities']}\n"
        f"[bold]Avg Importance:[/bold] {s['avg_importance']}\n"
        f"[bold]Oldest:[/bold] {s.get('oldest_memory', 'N/A')}\n"
        f"[bold]Newest:[/bold] {s.get('newest_memory', 'N/A')}",
        title="📊 Memory Statistics",
    ))

    if s.get("by_type"):
        table = Table(title="By Type")
        table.add_column("Type")
        table.add_column("Count")
        for t, count in s["by_type"].items():
            table.add_row(t, str(count))
        console.print(table)

    if s.get("by_category"):
        table = Table(title="By Category")
        table.add_column("Category")
        table.add_column("Count")
        for c, count in s["by_category"].items():
            table.add_row(c, str(count))
        console.print(table)


@app.command()
def consolidate():
    """🔄 Run memory consolidation."""
    client = _get_client()
    report = client.consolidate()

    console.print(Panel(
        f"[bold]Namespace:[/bold] {report['namespace']}\n"
        f"[bold]Reviewed:[/bold] {report['memories_reviewed']}\n"
        f"[bold]Merged:[/bold] {report['memories_merged']}\n"
        f"[bold]Archived:[/bold] {report['memories_archived']}\n"
        f"[bold]Deleted:[/bold] {report['memories_deleted']}\n"
        f"[bold]Duplicates:[/bold] {report['duplicates_found']}\n"
        f"[bold]Duration:[/bold] {report['duration_ms']:.0f}ms",
        title="🔄 Consolidation Report",
    ))


@app.command()
def health():
    """💚 Check server health."""
    client = _get_client()
    h = client.health()

    status_color = "green" if h["status"] == "healthy" else "yellow"
    console.print(Panel(
        f"[bold]Status:[/bold] [{status_color}]{h['status']}[/{status_color}]\n"
        f"[bold]Version:[/bold] {h['version']}\n"
        f"[bold]Database:[/bold] {h['database']}\n"
        f"[bold]Embeddings:[/bold] {h['embeddings']}\n"
        f"[bold]Uptime:[/bold] {h['uptime_seconds']:.0f}s\n"
        f"[bold]Memories:[/bold] {h['total_memories']}\n"
        f"[bold]Namespaces:[/bold] {h['total_namespaces']}",
        title="💚 Health Check",
    ))


# === Server ===

@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Host to bind"),
    port: int = typer.Option(7860, "--port", "-p", help="Port to bind"),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload"),
    log_level: str = typer.Option("info", "--log-level", help="Log level"),
):
    """🚀 Start the MemoryHub server."""
    import uvicorn

    console.print(Panel(
        f"[bold green]🧠 Starting MemoryHub Server[/bold green]\n\n"
        f"Host: {host}\n"
        f"Port: {port}\n"
        f"Docs: http://{host}:{port}/docs\n"
        f"Reload: {reload}",
        title="🚀 MemoryHub",
    ))

    uvicorn.run(
        "memoryhub.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level=log_level,
    )


@app.command()
def register(
    name: str = typer.Option(..., prompt=True, help="Agent name"),
    description: Optional[str] = typer.Option(None, "--desc", "-d", help="Agent description"),
    namespace: str = typer.Option("default", "--namespace", "-n", help="Default namespace"),
    server: str = typer.Option("http://localhost:7860", "--server", "-s", help="Server URL"),
):
    """🤖 Register a new agent and get an API key."""
    import httpx

    data = {"name": name, "namespace": namespace}
    if description:
        data["description"] = description

    resp = httpx.post(f"{server}/api/v1/agents", json=data)
    resp.raise_for_status()
    result = resp.json()

    console.print(Panel(
        f"[bold green]✅ Agent registered![/bold green]\n\n"
        f"Name: {result['agent_name']}\n"
        f"ID: {result['agent_id']}\n"
        f"Namespace: {result['namespace']}\n"
        f"API Key: [bold yellow]{result['api_key']}[/bold yellow]\n\n"
        f"[red]⚠️ Save this API key — it won't be shown again![/red]",
        title="🤖 Agent Registration",
    ))

    # Auto-configure
    if typer.confirm("Configure CLI with this key?"):
        config = {"api_key": result["api_key"], "base_url": server}
        _save_config(config)
        console.print("[green]✅ CLI configured![/green]")


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", "-v", help="Show version"),
):
    """🧠 MemoryHub — Persistent memory for AI agents."""
    if version:
        from memoryhub import __version__
        console.print(f"MemoryHub v{__version__}")


if __name__ == "__main__":
    app()
