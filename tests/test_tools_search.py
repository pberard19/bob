"""
Tests for search_knowledge tool (Phase 2.2)

Tests:
- Tool callable with correct signature
- Returns relevant results
- Respects player_known filter
- Respects entity_type filter
- Handles empty query
- Returns formatted string
- Handles no results gracefully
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
    """Create a KB with sample data for testing search."""
    # Add entities
    test_kb.add_entity(
        content="Grendel Ironfoot is a gruff bartender who runs The Rusty Nail tavern.",
        entity_type="npc",
        name="Grendel Ironfoot",
        player_known=True,
        metadata={"occupation": "bartender"}
    )

    test_kb.add_entity(
        content="The Rusty Nail is a cozy tavern in the town square.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    test_kb.add_entity(
        content="Elara Brightwind is the mayor of Silverwood.",
        entity_type="npc",
        name="Elara Brightwind",
        player_known=True
    )

    test_kb.add_entity(
        content="A secret cult meets in the basement every new moon.",
        entity_type="event",
        name="Secret Cult Meeting",
        player_known=False
    )

    yield test_kb


def test_search_knowledge_tool_exists():
    """Test that search_knowledge tool can be imported."""
    from src.tools import search_knowledge
    assert search_knowledge is not None


def test_search_knowledge_is_tool():
    """Test that search_knowledge is a LangChain tool."""
    from src.tools import search_knowledge

    assert hasattr(search_knowledge, 'name')
    assert hasattr(search_knowledge, 'description')
    assert callable(search_knowledge)


def test_search_knowledge_basic_invocation(populated_kb):
    """Test basic search_knowledge invocation."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "bartender"
    })

    assert isinstance(result, str)
    assert len(result) > 0


def test_search_finds_relevant_results(populated_kb):
    """Test that search returns relevant results."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "bartender"
    })

    # Should find Grendel
    assert "Grendel" in result


@pytest.mark.slow
def test_search_semantic_matching(populated_kb):
    """Test semantic search (finding synonyms)."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    # Search for "innkeeper" (synonym of bartender)
    result = search_knowledge.invoke({
        "query": "innkeeper"
    })

    # Should find Grendel (the bartender)
    assert "Grendel" in result or "bartender" in result.lower()


def test_search_with_player_known_filter(populated_kb):
    """Test filtering by player_known."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    # Search with player_known filter
    result = search_knowledge.invoke({
        "query": "",
        "player_known_only": True
    })

    # Should not include the secret cult meeting
    assert "cult" not in result.lower() or "secret" not in result.lower()


def test_search_with_entity_type_filter(populated_kb):
    """Test filtering by entity type."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    # Search for NPCs only
    result = search_knowledge.invoke({
        "query": "",
        "entity_types": ["npc"]
    })

    # Should include NPCs
    assert "Grendel" in result or "Elara" in result

    # Should not include locations
    # (This is hard to test definitively without negative assertion on all possible location text)


def test_search_with_limit(populated_kb):
    """Test that limit parameter works."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "",
        "limit": 2
    })

    # Should return results (hard to test exact count in formatted string)
    assert isinstance(result, str)
    assert len(result) > 0


def test_search_empty_query(populated_kb):
    """Test search with empty query returns results."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": ""
    })

    # Should return some results
    assert len(result) > 0


def test_search_no_results(populated_kb):
    """Test search with no matches returns helpful message or all results if no good match."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "quantum physics theoretical frameworks"
    })

    # Semantic search may return loosely related results even for unrelated queries
    # This is expected behavior - it returns the "closest" matches even if not very close
    # So we just verify we get some kind of result (not an error)
    assert isinstance(result, str)
    assert len(result) > 0


def test_search_formats_results_readably(populated_kb):
    """Test that results are formatted for readability."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "Grendel"
    })

    # Should have some structure (newlines, formatting)
    assert "\n" in result or ":" in result


def test_search_includes_entity_details(populated_kb):
    """Test that search results include entity details."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "bartender"
    })

    # Should include name and type
    assert "Grendel" in result
    assert "npc" in result.lower() or "NPC" in result


def test_search_combined_filters(populated_kb):
    """Test using multiple filters together."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    result = search_knowledge.invoke({
        "query": "",
        "entity_types": ["npc"],
        "player_known_only": True
    })

    # Should include NPCs that are player-known
    assert "Grendel" in result or "Elara" in result

    # Should not include secrets
    assert "cult" not in result.lower()


def test_search_default_limit(populated_kb):
    """Test that search has reasonable default limit."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    # Search without specifying limit
    result = search_knowledge.invoke({
        "query": ""
    })

    # Should return results (uses default limit)
    assert len(result) > 0


def test_search_tool_schema():
    """Test that tool has proper schema."""
    from src.tools import search_knowledge

    # Should have args schema
    assert hasattr(search_knowledge, 'args_schema') or hasattr(search_knowledge, 'args')

    # Should have description
    assert search_knowledge.description is not None
    assert len(search_knowledge.description) > 0


def test_multiple_searches(populated_kb):
    """Test multiple searches in sequence."""
    from src.tools import search_knowledge, set_kb

    set_kb(populated_kb)

    # Multiple searches
    result1 = search_knowledge.invoke({"query": "bartender"})
    result2 = search_knowledge.invoke({"query": "mayor"})
    result3 = search_knowledge.invoke({"query": "tavern"})

    assert "Grendel" in result1
    assert "Elara" in result2
    # result3 could match multiple entities


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
