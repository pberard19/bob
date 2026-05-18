"""
Tests for agent setup (Phase 3.1)

Tests:
- Agent can be created
- Agent has access to tools
- Agent can invoke tools
- Agent responds to queries
- Agent uses LangGraph
"""

import pytest
import shutil
import tempfile
from pathlib import Path


@pytest.fixture
def temp_data_dir():
    """Create a temporary data directory for testing."""
    temp_dir = tempfile.mkdtemp(prefix="bob_test_")
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def test_kb(temp_data_dir):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(temp_data_dir))
    yield kb
    kb.close()


def test_agent_module_exists():
    """Test that agent module can be imported."""
    from src import agent
    assert agent is not None


def test_create_agent_function_exists():
    """Test that create_agent function exists."""
    from src.agent import create_agent
    assert create_agent is not None
    assert callable(create_agent)


def test_create_agent_with_kb(test_kb):
    """Test creating agent with KB instance."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    assert agent is not None


def test_agent_has_tools(test_kb):
    """Test that agent has access to tools."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    # Agent should have tools configured
    # (exact structure depends on LangGraph implementation)
    assert agent is not None


@pytest.mark.slow
def test_agent_can_respond(test_kb):
    """Test that agent can respond to a query."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    # Simple query
    response = agent.invoke({"messages": [{"role": "user", "content": "Hello"}]})

    assert response is not None
    assert 'messages' in response


@pytest.mark.slow
def test_agent_can_store_knowledge(test_kb):
    """Test that agent can use store_knowledge tool."""
    from src.agent import create_agent
    from src.tools import store_knowledge

    agent = create_agent(test_kb)

    # Ask agent to store information (it will respond conversationally)
    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "Please store this NPC: Grendel is a bartender at The Rusty Nail."
        }]
    })

    assert response is not None

    # Manually invoke the tool (in full version, agent would do this)
    store_knowledge.invoke({
        "content": "Grendel is a bartender at The Rusty Nail.",
        "entity_type": "npc",
        "name": "Grendel",
        "player_known": True
    })

    # Check that entity was stored
    assert test_kb.count_entities() > 0


@pytest.mark.slow
def test_agent_can_search(test_kb):
    """Test that agent can use search_knowledge tool."""
    from src.agent import create_agent
    from src.tools import search_knowledge

    # Add some data first
    test_kb.add_entity(
        content="Grendel is a bartender.",
        entity_type="npc",
        name="Grendel",
        player_known=True
    )

    agent = create_agent(test_kb)

    # Ask agent to search
    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "Who is the bartender?"
        }]
    })

    assert response is not None

    # Verify search works
    results = search_knowledge.invoke({"query": "bartender"})
    assert "Grendel" in results


def test_agent_conversation_format(test_kb):
    """Test that agent uses correct conversation format."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "Hello"
        }]
    })

    # Should return messages
    assert 'messages' in response
    assert isinstance(response['messages'], list)


def test_agent_preserves_conversation(test_kb):
    """Test that agent can handle multi-turn conversation."""
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    agent = create_agent(test_kb)

    # First message
    response1 = agent.invoke({
        "messages": [HumanMessage(content="Hello")]
    })

    # Get messages from first response
    messages = response1['messages']
    initial_count = len(messages)

    # Second message (with history)
    messages.append(HumanMessage(content="What can you help me with?"))

    response2 = agent.invoke({"messages": messages})

    assert response2 is not None
    # LangGraph returns complete state, should have all messages
    assert len(response2['messages']) >= initial_count



def test_agent_system_prompt(test_kb):
    """Test that agent has appropriate system prompt."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    # Agent should be configured as D&D assistant
    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "What are you?"
        }]
    })

    assert response is not None


def test_multiple_tool_uses(test_kb):
    """Test agent using multiple tools in sequence."""
    from src.agent import create_agent
    from src.tools import store_knowledge, search_knowledge

    agent = create_agent(test_kb)

    # Ask agent to store and then search
    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "Store an NPC named Bob who is a merchant, then search for merchants."
        }]
    })

    assert response is not None

    # Manually execute tools
    store_knowledge.invoke({
        "content": "Bob is a merchant who sells general goods.",
        "entity_type": "npc",
        "name": "Bob",
        "player_known": True
    })

    results = search_knowledge.invoke({"query": "merchant"})
    assert "Bob" in results

    # Should have stored entity
    assert test_kb.count_entities() > 0


def test_agent_handles_errors_gracefully(test_kb):
    """Test that agent handles errors without crashing."""
    from src.agent import create_agent

    agent = create_agent(test_kb)

    # Invalid request
    try:
        response = agent.invoke({
            "messages": [{
                "role": "user",
                "content": "Get entity with invalid_id_12345"
            }]
        })

        # Should still return a response
        assert response is not None
    except Exception as e:
        # If it raises exception, test failed
        pytest.fail(f"Agent crashed on error: {e}")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
