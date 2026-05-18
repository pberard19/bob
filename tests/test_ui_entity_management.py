"""
Tests for entity management UI (Phase 4.3)

Tests:
- Add entity functionality
- View entity details
- List entities with filters
- Delete entity functionality
- Entity form validation
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase

    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def populated_kb(test_kb):
    """Create a KB with sample data for testing."""
    test_kb.add_entity(
        content="Grendel is a gruff bartender.",
        entity_type="npc",
        name="Grendel",
        player_known=True,
        metadata={"hp": 45}
    )

    test_kb.add_entity(
        content="The Rusty Nail is a tavern.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    yield test_kb


def test_add_entity_handler_exists():
    """Test that add_entity handler exists."""
    from src.ui import add_entity_handler
    assert add_entity_handler is not None
    assert callable(add_entity_handler)


def test_add_entity_handler_creates_entity(test_kb):
    """Test that add_entity actually creates an entity."""
    from src.ui import add_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    initial_count = test_kb.count_entities()

    result = add_entity_handler(
        name="Test NPC",
        entity_type="npc",
        content="A test character",
        player_known=True,
        metadata_json=""
    )

    # Should have added one entity
    assert test_kb.count_entities() == initial_count + 1
    assert "success" in result.lower() or "created" in result.lower()


def test_add_entity_validates_required_fields(test_kb):
    """Test that add_entity validates required fields."""
    from src.ui import add_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    # Missing name
    result = add_entity_handler("", "npc", "content", True, "")
    assert "error" in result.lower() or "required" in result.lower()

    # Missing content
    result = add_entity_handler("Name", "npc", "", True, "")
    assert "error" in result.lower() or "required" in result.lower()


def test_add_entity_validates_entity_type(test_kb):
    """Test that add_entity validates entity type."""
    from src.ui import add_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    result = add_entity_handler(
        "Name", "invalid_type", "content", True, ""
    )

    assert "error" in result.lower() or "invalid" in result.lower()


def test_add_entity_handles_metadata_json(test_kb):
    """Test that add_entity can parse metadata JSON."""
    from src.ui import add_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    result = add_entity_handler(
        "Test",
        "npc",
        "content",
        True,
        '{"hp": 50, "ac": 15}'
    )

    assert "success" in result.lower() or "created" in result.lower()

    # Verify metadata was stored
    entities = test_kb.list_all(entity_type="npc")
    assert len(entities) > 0
    assert entities[0]['metadata'].get('hp') == 50


def test_add_entity_handles_invalid_json(test_kb):
    """Test that add_entity handles invalid JSON gracefully."""
    from src.ui import add_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    result = add_entity_handler(
        "Test", "npc", "content", True, "{invalid json"
    )

    # Should either reject or ignore bad JSON
    assert isinstance(result, str)


def test_list_entities_handler_exists():
    """Test that list_entities handler exists."""
    from src.ui import list_entities_handler
    assert list_entities_handler is not None
    assert callable(list_entities_handler)


def test_list_entities_returns_formatted_string(populated_kb):
    """Test that list_entities returns formatted string."""
    from src.ui import list_entities_handler, set_ui_kb

    set_ui_kb(populated_kb)

    result = list_entities_handler("all", "all")

    assert isinstance(result, str)
    assert len(result) > 0


def test_list_entities_shows_all_entities(populated_kb):
    """Test that list_entities shows all entities."""
    from src.ui import list_entities_handler, set_ui_kb

    set_ui_kb(populated_kb)

    result = list_entities_handler("all", "all")

    # Should show both entities
    assert "Grendel" in result
    assert "Rusty Nail" in result


def test_list_entities_filters_by_type(populated_kb):
    """Test that list_entities can filter by type."""
    from src.ui import list_entities_handler, set_ui_kb

    set_ui_kb(populated_kb)

    result = list_entities_handler("npc", "all")

    # Should show NPC
    assert "Grendel" in result
    # Should not show location
    assert "Rusty Nail" not in result


def test_list_entities_filters_by_visibility(populated_kb):
    """Test that list_entities can filter by player_known."""
    from src.ui import list_entities_handler, set_ui_kb

    set_ui_kb(populated_kb)

    # Add a secret entity
    populated_kb.add_entity(
        "Secret info",
        "event",
        "Secret Event",
        player_known=False
    )

    # Filter for player-known only
    result = list_entities_handler("all", "player_known")

    # Should not show secret
    assert "Secret Event" not in result


def test_delete_entity_handler_exists():
    """Test that delete_entity handler exists."""
    from src.ui import delete_entity_handler
    assert delete_entity_handler is not None
    assert callable(delete_entity_handler)


def test_delete_entity_removes_entity(populated_kb):
    """Test that delete_entity actually removes an entity."""
    from src.ui import delete_entity_handler, set_ui_kb

    set_ui_kb(populated_kb)

    # Get an entity ID
    entities = populated_kb.list_all()
    entity_id = entities[0]['id']

    initial_count = populated_kb.count_entities()

    result = delete_entity_handler(entity_id)

    # Should have removed one entity
    assert populated_kb.count_entities() == initial_count - 1
    assert "success" in result.lower() or "deleted" in result.lower()


def test_delete_entity_handles_invalid_id(test_kb):
    """Test that delete_entity handles invalid ID."""
    from src.ui import delete_entity_handler, set_ui_kb

    set_ui_kb(test_kb)

    result = delete_entity_handler("invalid_id_12345")

    assert "error" in result.lower() or "not found" in result.lower()


def test_get_entity_details_handler_exists():
    """Test that get_entity_details handler exists."""
    from src.ui import get_entity_details_handler
    assert get_entity_details_handler is not None
    assert callable(get_entity_details_handler)


def test_get_entity_details_returns_info(populated_kb):
    """Test that get_entity_details returns entity information."""
    from src.ui import get_entity_details_handler, set_ui_kb

    set_ui_kb(populated_kb)

    # Get an entity ID
    entities = populated_kb.list_all()
    entity_id = entities[0]['id']

    result = get_entity_details_handler(entity_id)

    assert isinstance(result, str)
    assert len(result) > 0
    # Should contain entity name
    assert entities[0]['name'] in result


def test_get_entity_details_handles_invalid_id(test_kb):
    """Test that get_entity_details handles invalid ID."""
    from src.ui import get_entity_details_handler, set_ui_kb

    set_ui_kb(test_kb)

    result = get_entity_details_handler("invalid_id")

    assert "error" in result.lower() or "not found" in result.lower()


def test_update_entity_handler_exists():
    from src.ui import update_entity_handler
    assert callable(update_entity_handler)


def test_update_entity_handler_changes_content(populated_kb):
    from src.ui import update_entity_handler, set_ui_kb

    set_ui_kb(populated_kb)
    entities = populated_kb.list_all()
    entity_id = entities[0]['id']

    result = update_entity_handler(entity_id, "", "New content for the entity", True, "")

    assert "updated" in result.lower() or "success" in result.lower()
    updated = populated_kb.get_by_id(entity_id)
    assert "New content" in updated['content']


def test_update_entity_handler_rejects_unknown_id(populated_kb):
    from src.ui import update_entity_handler, set_ui_kb

    set_ui_kb(populated_kb)
    result = update_entity_handler("npc_nonexistent_id", "New Name", "", True, "")

    assert "error" in result.lower() or "not found" in result.lower()


# Note: the chat→browser integration test lives in test_integration_full.py
# where it shares a module-scoped LLM session with related tests.


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
