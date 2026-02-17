"""
Tests for query_structured tool (Phase 2.3)

Tests:
- Tool callable with correct signature
- Can get entity by ID
- Can query relationships
- Can list all entities of a type
- Returns formatted results
- Handles invalid inputs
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

@pytest.fixture
def populated_kb(test_kb):
    """Create a KB with sample data including relationships."""
    # Add entities
    grendel_id = test_kb.add_entity(
        content="Grendel Ironfoot is a gruff bartender.",
        entity_type="npc",
        name="Grendel Ironfoot",
        player_known=True,
        metadata={"hp": 45, "ac": 14}
    )

    tavern_id = test_kb.add_entity(
        content="The Rusty Nail is a cozy tavern.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    son_id = test_kb.add_entity(
        content="Thomir is Grendel's missing son.",
        entity_type="npc",
        name="Thomir",
        player_known=True
    )

    # Add relationships
    test_kb.add_relationship(grendel_id, tavern_id, "works_at")
    test_kb.add_relationship(grendel_id, son_id, "parent_of")

    # Store IDs for tests
    test_kb._test_ids = {
        'grendel': grendel_id,
        'tavern': tavern_id,
        'son': son_id
    }

    yield test_kb


def test_query_structured_tool_exists():
    """Test that query_structured tool can be imported."""
    from src.tools import query_structured
    assert query_structured is not None


def test_query_structured_is_tool():
    """Test that query_structured is a LangChain tool."""
    from src.tools import query_structured

    assert hasattr(query_structured, 'name')
    assert hasattr(query_structured, 'description')
    assert callable(query_structured)


def test_query_by_entity_id(populated_kb):
    """Test querying entity by ID."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = query_structured.invoke({
        "query_type": "get_by_id",
        "entity_id": grendel_id
    })

    assert isinstance(result, str)
    assert "Grendel" in result


def test_query_relationships(populated_kb):
    """Test querying entity relationships."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = query_structured.invoke({
        "query_type": "relationships",
        "entity_id": grendel_id
    })

    assert "works_at" in result or "parent_of" in result


def test_query_relationships_outbound(populated_kb):
    """Test querying outbound relationships."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = query_structured.invoke({
        "query_type": "relationships",
        "entity_id": grendel_id,
        "direction": "outbound"
    })

    # Should show who Grendel relates to
    assert "Rusty Nail" in result or "Thomir" in result


def test_query_relationships_inbound(populated_kb):
    """Test querying inbound relationships."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    tavern_id = populated_kb._test_ids['tavern']

    result = query_structured.invoke({
        "query_type": "relationships",
        "entity_id": tavern_id,
        "direction": "inbound"
    })

    # Should show who works at tavern
    assert "Grendel" in result or "works_at" in result


def test_list_by_type(populated_kb):
    """Test listing all entities of a type."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "list_by_type",
        "entity_type": "npc"
    })

    # Should list both NPCs
    assert "Grendel" in result
    assert "Thomir" in result


def test_list_by_type_location(populated_kb):
    """Test listing locations."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "list_by_type",
        "entity_type": "location"
    })

    assert "Rusty Nail" in result


def test_query_invalid_entity_id(populated_kb):
    """Test querying with invalid entity ID."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "get_by_id",
        "entity_id": "invalid_id"
    })

    assert "not found" in result.lower() or "error" in result.lower()


def test_query_relationships_no_entity_id(populated_kb):
    """Test that relationships query requires entity_id."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "relationships"
        # Missing entity_id
    })

    assert "error" in result.lower() or "required" in result.lower()


def test_query_list_invalid_type(populated_kb):
    """Test listing with invalid entity type."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "list_by_type",
        "entity_type": "invalid_type"
    })

    assert "error" in result.lower() or "invalid" in result.lower()


def test_query_includes_metadata(populated_kb):
    """Test that query results include metadata."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = query_structured.invoke({
        "query_type": "get_by_id",
        "entity_id": grendel_id
    })

    # Should show metadata
    assert "hp" in result.lower() or "45" in result


def test_query_formatted_output(populated_kb):
    """Test that output is formatted readably."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    result = query_structured.invoke({
        "query_type": "list_by_type",
        "entity_type": "npc"
    })

    # Should have structure
    assert "\n" in result


def test_query_tool_schema():
    """Test that tool has proper schema."""
    from src.tools import query_structured

    assert hasattr(query_structured, 'args_schema') or hasattr(query_structured, 'args')
    assert query_structured.description is not None


def test_multiple_queries(populated_kb):
    """Test multiple queries in sequence."""
    from src.tools import query_structured, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    # Get entity
    result1 = query_structured.invoke({
        "query_type": "get_by_id",
        "entity_id": grendel_id
    })

    # Get relationships
    result2 = query_structured.invoke({
        "query_type": "relationships",
        "entity_id": grendel_id
    })

    # List NPCs
    result3 = query_structured.invoke({
        "query_type": "list_by_type",
        "entity_type": "npc"
    })

    assert "Grendel" in result1
    assert "works_at" in result2 or "parent_of" in result2
    assert "Grendel" in result3


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
