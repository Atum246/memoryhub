"""Example: Using MemoryHub with LangChain agents."""

# pip install memoryhub langchain openai

from memoryhub import MemoryHubClient
from langchain.agents import AgentExecutor, create_openai_agent
from langchain.llms import OpenAI
from langchain.tools import Tool
from langchain.prompts import PromptTemplate

# Initialize MemoryHub client
memory = MemoryHubClient(
    api_key="mhub_your_api_key_here",
    base_url="http://localhost:7860",
)


def store_memory(content: str) -> str:
    """Store something in MemoryHub."""
    result = memory.remember(content, category="conversation")
    return f"Stored: {result['id']}"


def search_memory(query: str) -> str:
    """Search memories in MemoryHub."""
    return memory.recall_as_text(query, limit=5)


def get_context(query: str) -> str:
    """Get relevant context from MemoryHub."""
    return memory.context_as_text(query)


# Create LangChain tools
tools = [
    Tool(
        name="StoreMemory",
        func=store_memory,
        description="Store a fact or conversation. Input: the content to remember.",
    ),
    Tool(
        name="SearchMemory",
        func=search_memory,
        description="Search past memories. Input: search query.",
    ),
    Tool(
        name="GetContext",
        func=get_context,
        description="Get relevant context for a topic. Input: the topic.",
    ),
]

# Create agent
llm = OpenAI(temperature=0)
agent = create_openai_agent(llm, tools, prompt=PromptTemplate.from_template("""
You are a helpful assistant with persistent memory.
Use the StoreMemory tool to remember important information.
Use the SearchMemory tool to recall past information.
Use the GetContext tool to get relevant context.

{input}
"""))

agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

# Run
response = agent_executor.run("My name is John and I prefer dark mode")
print(response)
