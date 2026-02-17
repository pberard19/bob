"""
Tests for store_knowledge tool (Phase 2.1)

Tests:
- Tool callable with correct signature
- Stores entity in database
- Returns success message
- Extracts name from content (LLM call)
- Handles metadata correctly
- Validates entity_type
- Rejects empty content
"""

import pytest
import shutil
import tempfile
from pathlib import Path

@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


def test_store_knowledge_tool_exists():
    """Test that store_knowledge tool can be imported."""
    from src.tools import store_knowledge
    assert store_knowledge is not None


def test_store_knowledge_is_tool():
    """Test that store_knowledge is a LangChain tool."""
    from src.tools import store_knowledge

    # Should have tool metadata
    assert hasattr(store_knowledge, 'name')
    assert hasattr(store_knowledge, 'description')
    assert callable(store_knowledge)


def test_store_knowledge_basic_invocation(test_kb):
    """Test basic store_knowledge invocation."""
    from src.tools import store_knowledge, set_kb

    # Set the KB instance for the tool
    set_kb(test_kb)

    # Invoke tool
    result = store_knowledge.invoke({
        "content": "Grendel Ironfoot is a gruff bartender who runs The Rusty Nail tavern.",
        "entity_type": "npc",
        "name": "Grendel Ironfoot",
        "player_known": True
    })

    assert isinstance(result, str)
    assert "stored" in result.lower() or "created" in result.lower()


def test_store_knowledge_creates_entity(test_kb):
    """Test that store_knowledge creates an entity in the database."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    initial_count = test_kb.count_entities()

    store_knowledge.invoke({
        "content": "The Rusty Nail is a cozy tavern in the town square.",
        "entity_type": "location",
        "name": "The Rusty Nail",
        "player_known": True
    })

    # Should have one more entity
    assert test_kb.count_entities() == initial_count + 1


def test_store_knowledge_with_metadata(test_kb):
    """Test storing entity with metadata."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    result = store_knowledge.invoke({
        "content": "Elara Brightwind is the mayor.",
        "entity_type": "npc",
        "name": "Elara Brightwind",
        "player_known": True,
        "metadata": {"occupation": "mayor", "alignment": "good"}
    })

    assert "stored" in result.lower() or "created" in result.lower()

    # Verify metadata was stored
    entities = test_kb.list_all()
    elara = [e for e in entities if "Elara" in e['name']][0]
    assert elara['metadata']['occupation'] == 'mayor'


def test_store_knowledge_validates_entity_type(test_kb):
    """Test that invalid entity type is rejected."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    result = store_knowledge.invoke({
        "content": "Test content",
        "entity_type": "invalid_type",
        "name": "Test",
        "player_known": True
    })

    # Should return error message
    assert "error" in result.lower() or "invalid" in result.lower()


def test_store_knowledge_rejects_empty_content(test_kb):
    """Test that empty content is rejected."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    result = store_knowledge.invoke({
        "content": "",
        "entity_type": "npc",
        "name": "Test",
        "player_known": True
    })

    assert "error" in result.lower() or "empty" in result.lower()


def test_store_knowledge_player_known_defaults_to_true(test_kb):
    """Test that player_known defaults to True if not provided."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    # Don't provide player_known
    store_knowledge.invoke({
        "content": "A simple NPC",
        "entity_type": "npc",
        "name": "Simple NPC",
    })

    # Should default to True
    entities = test_kb.list_all()
    simple_npc = entities[0]
    assert simple_npc['player_known'] == True


def test_store_knowledge_returns_entity_id(test_kb):
    """Test that result includes entity ID."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    result = store_knowledge.invoke({
        "content": "Test entity",
        "entity_type": "lore",
        "name": "Test",
        "player_known": True
    })

    # Should mention ID or contain ID-like string
    # (entity IDs are like "npc_uuid" or "lore_uuid")
    assert "lore_" in result or "stored" in result.lower()


def test_store_knowledge_handles_all_entity_types(test_kb):
    """Test that all entity types can be stored."""
    from src.tools import store_knowledge, set_kb
    from src.config import ENTITY_TYPES

    set_kb(test_kb)

    for entity_type in ENTITY_TYPES:
        result = store_knowledge.invoke({
            "content": f"A test {entity_type}",
            "entity_type": entity_type,
            "name": f"Test {entity_type}",
            "player_known": True
        })

        assert "stored" in result.lower() or "created" in result.lower()


def test_store_knowledge_with_secret(test_kb):
    """Test storing secret entity (player_known=False)."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    store_knowledge.invoke({
        "content": "A secret cult meets in the basement.",
        "entity_type": "event",
        "name": "Secret Meeting",
        "player_known": False
    })

    # Verify it's marked as secret
    entities = test_kb.list_all()
    secret = [e for e in entities if "Secret" in e['name']][0]
    assert secret['player_known'] == False


def test_store_knowledge_tool_schema():
    """Test that tool has proper schema for LangChain."""
    from src.tools import store_knowledge

    # Should have args schema
    assert hasattr(store_knowledge, 'args_schema') or hasattr(store_knowledge, 'args')

    # Should have description
    assert store_knowledge.description is not None
    assert len(store_knowledge.description) > 0


def test_multiple_stores(test_kb):
    """Test storing multiple entities in sequence."""
    from src.tools import store_knowledge, set_kb

    set_kb(test_kb)

    # Store multiple
    store_knowledge.invoke({
        "content": "First NPC",
        "entity_type": "npc",
        "name": "NPC 1",
        "player_known": True
    })

    store_knowledge.invoke({
        "content": "Second NPC",
        "entity_type": "npc",
        "name": "NPC 2",
        "player_known": True
    })

    store_knowledge.invoke({
        "content": "A location",
        "entity_type": "location",
        "name": "Place",
        "player_known": True
    })

    assert test_kb.count_entities() == 3


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
