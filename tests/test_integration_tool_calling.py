"""
Integration tests for AI agent tool calling (Issue #4)

Tests the complete loop:
1. User asks agent to store an NPC
2. Agent actually calls store_knowledge tool
3. Entity is created in database
4. User asks agent to retrieve the NPC
5. Agent searches and finds it
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase

    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


def test_agent_actually_stores_entity(test_kb):
    """
    Integration test: Agent should actually call store_knowledge and create entity.

    This test verifies that when a user asks the agent to store information,
    the agent actually calls the tool and the entity appears in the database.
    """
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    # Create agent
    agent = create_agent(test_kb)

    # Check initial state
    initial_count = test_kb.count_entities()
    assert initial_count == 0, "Database should start empty"

    # Ask agent to store an NPC
    response = agent.invoke({
        "messages": [HumanMessage(content="Store this NPC: Thorin is a dwarf warrior")]
    })

    # Verify entity was actually created
    final_count = test_kb.count_entities()
    assert final_count == 1, f"Expected 1 entity, got {final_count}. Agent may be hallucinating instead of calling tools."

    # Verify the entity details
    entities = test_kb.list_all()
    entity = entities[0]

    assert entity['type'] == 'npc'
    assert 'Thorin' in entity['name']
    assert 'dwarf' in entity['content'].lower() or 'warrior' in entity['content'].lower()


def test_agent_stores_and_retrieves_entity(test_kb):
    """
    Integration test: Complete loop of storing and retrieving.

    1. Agent stores an NPC
    2. Agent searches for it
    3. Agent finds and returns the information
    """
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    agent = create_agent(test_kb)

    # Step 1: Store an NPC
    response1 = agent.invoke({
        "messages": [HumanMessage(content="Store this NPC: Elara is the mayor of Silverwood")]
    })

    # Verify it was stored
    assert test_kb.count_entities() == 1, "Entity should be created"

    # Step 2: Ask agent to find it
    messages = response1['messages']
    messages.append(HumanMessage(content="Who is the mayor?"))

    response2 = agent.invoke({"messages": messages})

    # The response should contain information about Elara
    final_message = response2['messages'][-1]
    response_text = final_message.content.lower() if hasattr(final_message, 'content') else str(final_message).lower()

    assert 'elara' in response_text, "Response should mention Elara"
    assert 'mayor' in response_text, "Response should mention mayor"


def test_agent_stores_multiple_entity_types(test_kb):
    """
    Test that agent can store different entity types.
    """
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    agent = create_agent(test_kb)

    # Store NPC
    response = agent.invoke({
        "messages": [HumanMessage(content="Store this NPC: Grendel is a bartender")]
    })

    # Store Location
    messages = response['messages']
    messages.append(HumanMessage(content="Store this location: The Rusty Nail is a tavern"))

    response = agent.invoke({"messages": messages})

    # Should have 2 entities
    assert test_kb.count_entities() == 2, "Should have created 2 entities"

    # Verify types
    entities = test_kb.list_all()
    types = [e['type'] for e in entities]

    assert 'npc' in types, "Should have created NPC"
    assert 'location' in types, "Should have created location"


def test_agent_search_after_store(test_kb):
    """
    Test that agent can search for entities it just stored.
    """
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    agent = create_agent(test_kb)

    # Store entity
    response = agent.invoke({
        "messages": [HumanMessage(content="Remember that Thorin is a dwarf blacksmith")]
    })

    assert test_kb.count_entities() == 1, "Entity should be stored"

    # Search for it
    messages = response['messages']
    messages.append(HumanMessage(content="Tell me about the blacksmith"))

    response = agent.invoke({"messages": messages})

    # Should find Thorin
    final_message = response['messages'][-1]
    response_text = final_message.content.lower() if hasattr(final_message, 'content') else str(final_message).lower()

    assert 'thorin' in response_text or 'blacksmith' in response_text, "Should find the entity"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
