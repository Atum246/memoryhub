"""
MemoryHub — Persistent memory for AI agents. One API. Every agent remembers.

🧠 Episodic Memory — conversations, events, interactions
📚 Semantic Memory — facts, knowledge, preferences
🔗 Relational Memory — entity graphs, connections
🔍 Smart Recall — full-text + semantic search
🏢 Multi-Agent — separate namespaces, shared knowledge
🛡️ Secure — auth tokens, encryption, sensitive data detection
"""

__version__ = "1.0.0"
__author__ = "MemoryHub Contributors"

from memoryhub.core.client import MemoryHubClient

__all__ = ["MemoryHubClient", "__version__"]
