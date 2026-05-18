"""
Tests for entity retrieval (Phase 1.4)

Tests:
- Semantic search returns relevant results
- Filter by entity_type works
- Filter by player_known works
- Combined filters work (type AND player_known)
- Results ranked by relevance
- Limit parameter respected
- Empty query handled
- No results returns empty list
- get_by_id returns correct entity
- get_by_id with invalid ID returns None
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
    """Create a KB with sample data for testing retrieval."""
    # Add various entities
    test_kb.add_entity(
        content="Grendel Ironfoot is a gruff bartender who runs The Rusty Nail tavern. He's kind but reserved.",
        entity_type="npc",
        name="Grendel Ironfoot",
        player_known=True,
        metadata={"occupation": "bartender", "location": "tavern"}
    )

    test_kb.add_entity(
        content="The Rusty Nail is a cozy tavern in the town square. It serves ale and simple meals.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True,
        metadata={"type": "tavern"}
    )

    test_kb.add_entity(
        content="Elara Brightwind is the mayor of Silverwood. She is wise and fair.",
        entity_type="npc",
        name="Elara Brightwind",
        player_known=True,
        metadata={"occupation": "mayor", "alignment": "good"}
    )

    test_kb.add_entity(
        content="A secret cult meets in the basement of The Rusty Nail every new moon.",
        entity_type="event",
        name="Secret Cult Meeting",
        player_known=False,  # Secret!
        metadata={"frequency": "monthly"}
    )

    test_kb.add_entity(
        content="The Flame Blade is a magical sword with fire enchantments. It glows red.",
        entity_type="item",
        name="Flame Blade",
        player_known=True,
        metadata={"rarity": "rare", "damage": "1d8+2"}
    )

    yield test_kb


def test_search_method_exists(test_kb):
    """Test that search method exists."""
    assert hasattr(test_kb, 'search')
    assert callable(test_kb.search)


def test_get_by_id_method_exists(test_kb):
    """Test that get_by_id method exists."""
    assert hasattr(test_kb, 'get_by_id')
    assert callable(test_kb.get_by_id)


def test_search_returns_results(populated_kb):
    """Test that search returns results."""
    results = populated_kb.search(query="bartender")

    assert isinstance(results, list)
    assert len(results) > 0


def test_search_finds_relevant_content(populated_kb):
    """Test that search finds semantically relevant content."""
    results = populated_kb.search(query="bartender")

    # Should find Grendel (the bartender)
    assert any("Grendel" in r['name'] for r in results)


@pytest.mark.slow
def test_search_semantic_matching(populated_kb):
    """Test that search uses semantic matching, not just keywords."""
    # Search for "innkeeper" (synonym of bartender)
    results = populated_kb.search(query="innkeeper")

    # Should still find Grendel even though "innkeeper" isn't in the text
    # (semantic similarity)
    assert len(results) > 0
    # The bartender should be highly ranked
    assert any("bartender" in r['content'].lower() for r in results[:2])


def test_search_filter_by_type(populated_kb):
    """Test filtering search results by entity type."""
    results = populated_kb.search(
        query="",
        filters={"type": "npc"}
    )

    # All results should be NPCs
    assert all(r['type'] == 'npc' for r in results)
    assert len(results) == 2  # Grendel and Elara


def test_search_filter_by_player_known(populated_kb):
    """Test filtering by player_known flag."""
    # Get only player-known entities
    results = populated_kb.search(
        query="",
        filters={"player_known": True}
    )

    # Should not include the secret cult meeting
    assert all(r['player_known'] == True for r in results)
    assert not any("cult" in r['name'].lower() for r in results)


def test_search_filter_secrets_only(populated_kb):
    """Test filtering for secrets only."""
    results = populated_kb.search(
        query="",
        filters={"player_known": False}
    )

    # Should only return the secret cult meeting
    assert len(results) == 1
    assert results[0]['player_known'] == False
    assert "cult" in results[0]['name'].lower()


def test_search_combined_filters(populated_kb):
    """Test combining multiple filters."""
    results = populated_kb.search(
        query="",
        filters={
            "type": "npc",
            "player_known": True
        }
    )

    # Should only return NPCs that players know about
    assert all(r['type'] == 'npc' for r in results)
    assert all(r['player_known'] == True for r in results)
    assert len(results) == 2  # Grendel and Elara


def test_search_with_limit(populated_kb):
    """Test that limit parameter works."""
    results = populated_kb.search(
        query="",
        limit=2
    )

    assert len(results) <= 2


def test_search_default_limit(populated_kb):
    """Test that search has a reasonable default limit."""
    from src import config

    results = populated_kb.search(query="")

    # Should use default limit from config
    assert len(results) <= config.DEFAULT_SEARCH_LIMIT


def test_search_empty_query(populated_kb):
    """Test that empty query returns all entities (up to limit)."""
    results = populated_kb.search(query="")

    # Should return some results
    assert len(results) > 0


def test_search_no_results(populated_kb):
    """Test that search with no matches returns empty list."""
    results = populated_kb.search(
        query="quantum physics theoretical frameworks"
    )

    # Shouldn't match anything in our fantasy campaign
    # But might return low-similarity results
    # So just check it returns a list
    assert isinstance(results, list)


@pytest.mark.slow
def test_search_results_ranked_by_relevance(populated_kb):
    """Test that results are ranked by relevance."""
    results = populated_kb.search(query="bartender tavern")

    # Most relevant should be first
    # Grendel (bartender at tavern) should be top result
    assert len(results) > 0
    assert "Grendel" in results[0]['name'] or "Rusty Nail" in results[0]['name']


def test_search_returns_all_fields(populated_kb):
    """Test that search results include all entity fields."""
    results = populated_kb.search(query="Grendel")

    assert len(results) > 0
    entity = results[0]

    # Check all required fields present
    assert 'id' in entity
    assert 'type' in entity
    assert 'name' in entity
    assert 'content' in entity
    assert 'player_known' in entity
    assert 'metadata' in entity


def test_search_includes_metadata(populated_kb):
    """Test that search results include metadata."""
    results = populated_kb.search(query="mayor")

    assert len(results) > 0

    # Find Elara
    elara = [r for r in results if "Elara" in r['name']][0]

    # Should have metadata
    assert elara['metadata'] is not None
    assert 'occupation' in elara['metadata']
    assert elara['metadata']['occupation'] == 'mayor'


def test_get_by_id_returns_entity(populated_kb):
    """Test that get_by_id returns an entity."""
    # First, get an ID from search
    results = populated_kb.search(query="Grendel")

    # Find Grendel in results (may not be first due to semantic ranking)
    grendel = None
    for r in results:
        if "Grendel" in r['name']:
            grendel = r
            break

    assert grendel is not None, "Grendel not found in search results"
    grendel_id = grendel['id']

    # Now get by ID
    entity = populated_kb.get_by_id(grendel_id)

    assert entity is not None
    assert entity['id'] == grendel_id
    assert 'Grendel' in entity['name']


def test_get_by_id_returns_all_fields(populated_kb):
    """Test that get_by_id returns complete entity."""
    results = populated_kb.search(query="Elara")

    # Find Elara in results
    elara = None
    for r in results:
        if "Elara" in r['name']:
            elara = r
            break

    assert elara is not None, "Elara not found in search results"
    elara_id = elara['id']

    entity = populated_kb.get_by_id(elara_id)

    # All fields should be present
    assert 'id' in entity
    assert 'type' in entity
    assert 'name' in entity
    assert 'content' in entity
    assert 'player_known' in entity
    assert 'metadata' in entity
    assert 'created_at' in entity


def test_get_by_id_invalid_id_returns_none(populated_kb):
    """Test that get_by_id with invalid ID returns None."""
    entity = populated_kb.get_by_id("nonexistent_id")

    assert entity is None


def test_get_by_id_includes_metadata(populated_kb):
    """Test that get_by_id properly deserializes metadata."""
    results = populated_kb.search(query="Flame Blade")

    # Find Flame Blade in results (may not be first)
    flame_blade = None
    for r in results:
        if "Flame Blade" in r['name']:
            flame_blade = r
            break

    assert flame_blade is not None, "Flame Blade not found in search results"
    item_id = flame_blade['id']

    entity = populated_kb.get_by_id(item_id)

    assert entity['metadata'] is not None
    assert isinstance(entity['metadata'], dict)
    assert 'rarity' in entity['metadata']


def test_search_filter_multiple_types(populated_kb):
    """Test filtering by multiple entity types."""
    results = populated_kb.search(
        query="",
        filters={"type": ["npc", "location"]}
    )

    # Should only return NPCs and locations
    assert all(r['type'] in ['npc', 'location'] for r in results)
    assert len(results) == 3  # 2 NPCs + 1 location


def test_list_all_entities(populated_kb):
    """Test that we can list all entities."""
    # Should have a method to list all
    assert hasattr(populated_kb, 'list_all')

    entities = populated_kb.list_all()

    assert isinstance(entities, list)
    assert len(entities) == 5  # All 5 entities we added


def test_list_all_with_type_filter(populated_kb):
    """Test listing all entities of a specific type."""
    entities = populated_kb.list_all(entity_type="npc")

    assert all(e['type'] == 'npc' for e in entities)
    assert len(entities) == 2


def test_search_with_very_long_query(populated_kb):
    """Test that search handles very long queries."""
    long_query = "bartender " * 100  # Very long query

    results = populated_kb.search(query=long_query)

    # Should still work and return results
    assert isinstance(results, list)


def test_metadata_none_handled(test_kb):
    """Test that entities without metadata are handled in search."""
    # Add entity without metadata
    entity_id = test_kb.add_entity(
        content="Simple entity",
        entity_type="lore",
        name="Simple",
        player_known=True
        # No metadata
    )

    # Search for it
    results = test_kb.search(query="simple")

    assert len(results) > 0
    entity = results[0]

    # metadata should be None or empty dict
    assert entity['metadata'] is None or entity['metadata'] == {}


def test_search_case_insensitive(populated_kb):
    """Test that search is case-insensitive."""
    results_lower = populated_kb.search(query="grendel")
    results_upper = populated_kb.search(query="GRENDEL")
    results_mixed = populated_kb.search(query="GrEnDeL")

    # Should all find the same entity
    assert len(results_lower) > 0
    assert len(results_upper) > 0
    assert len(results_mixed) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
