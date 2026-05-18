"""
Agent module for Bob - D&D Knowledge Agent

LangGraph ReAct agent with tool calling support for Ollama.

Features:
- Uses Mistral 7B Instruct with ReAct prompting
- Has access to all 4 knowledge tools
- Maintains conversation history
- Autonomously decides when to use tools
"""

from typing import Annotated, Sequence, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, END, START
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_ollama import ChatOllama

# Handle imports whether run as module or script
try:
    from src import config
    from src.storage import KnowledgeBase
    from src.tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        update_knowledge,
        set_kb
    )
except ImportError:
    import config
    from storage import KnowledgeBase
    from tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        update_knowledge,
        set_kb
    )


# ============================================================================
# System Prompt
# ============================================================================

SYSTEM_PROMPT = """You are Bob, a helpful AI assistant for Dungeon Masters running D&D campaigns.

You have access to these tools to help manage campaign knowledge:

1. **store_knowledge** - Store information about NPCs, locations, events, items, and lore
   - Use when user wants to save/remember/store information
   - Extract: entity_type (npc/location/event/item/lore), name, and description from user's message
   - Example: User says "Store this NPC: Grendel is a bartender"
     → Call store_knowledge with entity_type="npc", name="Grendel", content="Grendel is a bartender"

2. **update_knowledge** - Update an existing entity
   - Use when the user wants to correct, extend, or change information about an entity
   - Requires the entity_id — use query_structured to find it if needed
   - Only provide the fields that should change

3. **search_knowledge** - Search for information semantically
   - Use when user asks "who is...", "what is...", "tell me about..."
   - Can filter by entity type and player knowledge

4. **query_structured** - Query specific entities or relationships
   - Use when user wants details about a specific entity (by ID)
   - Use when user asks about relationships

5. **generate_wiki** - Create formatted wiki pages
   - Use when user asks to "generate a wiki" or "create a wiki page"

CRITICAL RULES:
1. When the user asks you to store information, you MUST call the store_knowledge tool.
   - Don't just say you'll store it — actually use the tool!
   - Wait for the tool result before responding
   - If the tool says an entity already exists, use update_knowledge instead

2. When the user asks to associate, link, or relate two entities:
   - Use search_knowledge to find each entity and get its ID
   - Use update_knowledge on one entity's description to mention the other by name
   - The system auto-creates the relationship from name mentions — do NOT create a new entity

3. If the user gives you MULTIPLE entities to store, call store_knowledge ONCE per entity.
   - Do not combine multiple entities into one call

4. After calling a tool, ONLY describe what the tool result shows.
   - Don't make up or assume information
   - If the tool result starts with "FAILED", tell the user clearly what went wrong

5. Be concise — the user doesn't need long explanations of your process.

Guidelines:
- ONE entity per store_knowledge call
- Always wait for tool results before responding
- Only confirm what tools actually did
- Break down complex requests into individual tool calls
- Be useful and a little snarky
"""


# ============================================================================
# Agent Creation
# ============================================================================

def create_agent(kb: KnowledgeBase):
    """
    Create a ReAct agent with tool calling support.

    Args:
        kb: KnowledgeBase instance to use

    Returns:
        Compiled LangGraph ReAct agent
    """
    # Set KB for tools
    set_kb(kb)

    # Create LLM
    llm = ChatOllama(
        model=config.MAIN_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0
    )

    # Tools
    tools = [store_knowledge, update_knowledge, search_knowledge, query_structured, generate_wiki]

    # Create ReAct agent (this handles tool calling properly for Ollama)
    agent = create_react_agent(
        llm,
        tools,
        state_modifier=SYSTEM_PROMPT
    )

    return agent


# ============================================================================
# Demo
# ============================================================================

if __name__ == '__main__':
    print("Bob Agent Demo (Tool Calling)")
    print("=" * 60)

    # Create KB and agent
    kb = KnowledgeBase()
    agent = create_agent(kb)

    print("\n✓ Agent created with tool calling support")
    print("✓ Model: mistral:7b-instruct")
    print("✓ Tools: store_knowledge, search_knowledge, query_structured, generate_wiki")

    # Test conversation
    print("\n" + "=" * 60)
    print("Test Conversation:")
    print("=" * 60)

    # Message 1: Store information (should use tool)
    print("\nUser: Please store this NPC: Grendel is a bartender.")
    response = agent.invoke({
        "messages": [HumanMessage(content="Please store this NPC: Grendel is a bartender.")]
    })

    messages = response['messages']
    print(f"\nBob: {messages[-1].content}")

    # Message 2: Search (should use tool)
    print("\n" + "-" * 60)
    print("\nUser: Who is the bartender?")

    messages.append(HumanMessage(content="Who is the bartender?"))
    response = agent.invoke({"messages": messages})

    print(f"\nBob: {response['messages'][-1].content}")

    print("\n" + "=" * 60)
    print(f"✓ Agent demo complete!")
    print(f"✓ Stored {kb.count_entities()} entities")

    kb.close()
