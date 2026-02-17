"""
Tests for generate_wiki tool (Phase 2.4)

Tests:
- Tool callable with correct signature
- Generates wiki for entity
- Includes relationships
- Formats as markdown
- Handles entities without relationships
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
        content="Grendel Ironfoot is a gruff but kind-hearted bartender who runs The Rusty Nail tavern. He's known for his strong ale and stronger opinions.",
        entity_type="npc",
        name="Grendel Ironfoot",
        player_known=True,
        metadata={"hp": 45, "ac": 14, "occupation": "bartender"}
    )

    tavern_id = test_kb.add_entity(
        content="The Rusty Nail is a cozy tavern in the town square. It serves ale and simple meals.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    son_id = test_kb.add_entity(
        content="Thomir is Grendel's missing son who disappeared three years ago.",
        entity_type="npc",
        name="Thomir",
        player_known=True
    )

    # Add relationships
    test_kb.add_relationship(grendel_id, tavern_id, "works_at")
    test_kb.add_relationship(grendel_id, son_id, "parent_of")
    test_kb.add_relationship(son_id, grendel_id, "child_of")

    # Store IDs for tests
    test_kb._test_ids = {
        'grendel': grendel_id,
        'tavern': tavern_id,
        'son': son_id
    }

    yield test_kb


def test_generate_wiki_tool_exists():
    """Test that generate_wiki tool can be imported."""
    from src.tools import generate_wiki
    assert generate_wiki is not None


def test_generate_wiki_is_tool():
    """Test that generate_wiki is a LangChain tool."""
    from src.tools import generate_wiki

    assert hasattr(generate_wiki, 'name')
    assert hasattr(generate_wiki, 'description')
    assert callable(generate_wiki)


def test_generate_wiki_basic(populated_kb):
    """Test basic wiki generation."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    assert isinstance(result, str)
    assert len(result) > 0


def test_wiki_includes_name(populated_kb):
    """Test that wiki includes entity name."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    assert "Grendel" in result


def test_wiki_includes_content(populated_kb):
    """Test that wiki includes entity content."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    assert "bartender" in result.lower()


def test_wiki_includes_type(populated_kb):
    """Test that wiki includes entity type."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    assert "npc" in result.lower() or "NPC" in result


def test_wiki_includes_relationships(populated_kb):
    """Test that wiki includes relationships."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    # Should mention relationships
    assert "works_at" in result or "Rusty Nail" in result or "relationship" in result.lower()


def test_wiki_includes_metadata(populated_kb):
    """Test that wiki includes metadata."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    # Should show metadata
    assert "hp" in result.lower() or "45" in result


def test_wiki_is_markdown_formatted(populated_kb):
    """Test that wiki is formatted as markdown."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']

    result = generate_wiki.invoke({
        "entity_id": grendel_id
    })

    # Should have markdown headers
    assert "#" in result


def test_wiki_for_entity_without_relationships(populated_kb):
    """Test wiki for entity with no relationships."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    # Add entity without relationships
    solo_id = populated_kb.add_entity(
        content="A standalone item.",
        entity_type="item",
        name="Magic Ring",
        player_known=True
    )

    result = generate_wiki.invoke({
        "entity_id": solo_id
    })

    # Should still work
    assert "Magic Ring" in result


def test_wiki_invalid_entity_id(populated_kb):
    """Test wiki with invalid entity ID."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    result = generate_wiki.invoke({
        "entity_id": "invalid_id"
    })

    assert "error" in result.lower() or "not found" in result.lower()


def test_wiki_shows_secret_status(populated_kb):
    """Test that wiki indicates if entity is secret."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    # Add secret entity
    secret_id = populated_kb.add_entity(
        content="Secret information.",
        entity_type="event",
        name="Secret",
        player_known=False
    )

    result = generate_wiki.invoke({
        "entity_id": secret_id
    })

    # Should indicate it's secret
    assert "secret" in result.lower() or "🔒" in result


def test_wiki_tool_schema():
    """Test that tool has proper schema."""
    from src.tools import generate_wiki

    assert hasattr(generate_wiki, 'args_schema') or hasattr(generate_wiki, 'args')
    assert generate_wiki.description is not None


def test_multiple_wiki_generations(populated_kb):
    """Test generating multiple wikis."""
    from src.tools import generate_wiki, set_kb

    set_kb(populated_kb)

    grendel_id = populated_kb._test_ids['grendel']
    tavern_id = populated_kb._test_ids['tavern']

    result1 = generate_wiki.invoke({"entity_id": grendel_id})
    result2 = generate_wiki.invoke({"entity_id": tavern_id})

    assert "Grendel" in result1
    assert "Rusty Nail" in result2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
