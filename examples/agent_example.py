"""Example: Using MemoryHub in a Claude-style agent loop."""

from memoryhub import MemoryHubClient

# Initialize
memory = MemoryHubClient(
    api_key="mhub_your_api_key_here",
    base_url="http://localhost:7860",
    namespace="my-assistant",
)


def agent_loop(user_message: str, session_id: str = "default"):
    """Simulate an AI agent with persistent memory."""

    # 1. Recall relevant context
    context = memory.context_as_text(
        query=user_message,
        max_memories=10,
        recency_hours=168,  # Last week
    )

    print(f"\n📋 Context:\n{context}\n")

    # 2. Store the user's message
    memory.remember_conversation(
        content=f"User: {user_message}",
        session_id=session_id,
    )

    # 3. Generate response (simulated)
    response = f"I understand you said: {user_message}"

    # 4. Store the agent's response
    memory.remember_conversation(
        content=f"Assistant: {response}",
        session_id=session_id,
    )

    # 5. Extract and store any important info
    if "prefer" in user_message.lower() or "like" in user_message.lower():
        memory.remember_preference(
            content=user_message,
            tags=["preference", "user-setting"],
        )

    return response


# Simulate a conversation
print("🤖 Agent with MemoryHub")
print("=" * 50)

# Session 1
response = agent_loop("Hi, I'm John and I prefer Python over JavaScript")
print(f"Response: {response}\n")

response = agent_loop("I work at Acme Corp on the backend team")
print(f"Response: {response}\n")

# Create a relationship
memory.relate("John", "works_at", "Acme Corp")
memory.relate("John", "prefers", "Python")
memory.relate("John", "works_on", "backend")

# Session 2 (later, in a new session)
print("\n--- New Session ---\n")
response = agent_loop("What do you know about me?", session_id="session-2")
print(f"Response: {response}\n")

# Check stats
print("\n📊 Stats:")
print(memory.stats())
