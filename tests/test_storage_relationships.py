"""
Tests for entity relationships (Phase 1.5)

Tests:
- Can link two entities
- Relationship types validated
- Can query outbound relationships (entity -> others)
- Can query inbound relationships (others -> entity)
- Can query bidirectional
- Cyclic relationships handled
- Self-relationships handled
- Invalid entity IDs rejected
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
    """Create a KB with sample entities for testing relationships."""
    # Add entities
    grendel_id = test_kb.add_entity(
        content="Grendel Ironfoot is a gruff bartender.",
        entity_type="npc",
        name="Grendel Ironfoot",
        player_known=True
    )

    son_id = test_kb.add_entity(
        content="Thomir is Grendel's missing son.",
        entity_type="npc",
        name="Thomir",
        player_known=True
    )

    tavern_id = test_kb.add_entity(
        content="The Rusty Nail is a cozy tavern.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    sword_id = test_kb.add_entity(
        content="A magical flaming sword.",
        entity_type="item",
        name="Flame Blade",
        player_known=True
    )

    # Store IDs for tests
    test_kb._test_ids = {
        'grendel': grendel_id,
        'son': son_id,
        'tavern': tavern_id,
        'sword': sword_id
    }

    yield test_kb


def test_add_relationship_method_exists(test_kb):
    """Test that add_relationship method exists."""
    assert hasattr(test_kb, 'add_relationship')
    assert callable(test_kb.add_relationship)


def test_get_relationships_method_exists(test_kb):
    """Test that get_relationships method exists."""
    assert hasattr(test_kb, 'get_relationships')
    assert callable(test_kb.get_relationships)


def test_add_simple_relationship(populated_kb):
    """Test adding a simple relationship between two entities."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # Add relationship
    relationship_id = populated_kb.add_relationship(
        from_id=grendel_id,
        to_id=son_id,
        relationship_type="parent_of"
    )

    assert relationship_id is not None
    assert isinstance(relationship_id, int)


def test_relationship_stored_in_database(populated_kb):
    """Test that relationship is stored in database."""
    grendel_id = populated_kb._test_ids['grendel']
    tavern_id = populated_kb._test_ids['tavern']

    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")

    # Check in SQLite
    cursor = populated_kb.db_conn.cursor()
    cursor.execute("""
        SELECT from_id, to_id, relationship_type
        FROM relationships
        WHERE from_id = ? AND to_id = ?
    """, (grendel_id, tavern_id))

    row = cursor.fetchone()

    assert row is not None
    assert row['from_id'] == grendel_id
    assert row['to_id'] == tavern_id
    assert row['relationship_type'] == 'works_at'


def test_get_outbound_relationships(populated_kb):
    """Test getting outbound relationships (entity -> others)."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']
    tavern_id = populated_kb._test_ids['tavern']

    # Add relationships
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")
    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")

    # Get outbound relationships
    relationships = populated_kb.get_relationships(grendel_id, direction="outbound")

    assert len(relationships) == 2

    # Check relationship details
    rel_types = [r['relationship_type'] for r in relationships]
    assert 'parent_of' in rel_types
    assert 'works_at' in rel_types


def test_get_inbound_relationships(populated_kb):
    """Test getting inbound relationships (others -> entity)."""
    grendel_id = populated_kb._test_ids['grendel']
    tavern_id = populated_kb._test_ids['tavern']

    # Grendel works at tavern
    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")

    # Get inbound relationships to tavern (who works here?)
    relationships = populated_kb.get_relationships(tavern_id, direction="inbound")

    assert len(relationships) == 1
    assert relationships[0]['from_id'] == grendel_id
    assert relationships[0]['relationship_type'] == 'works_at'


def test_get_bidirectional_relationships(populated_kb):
    """Test getting all relationships (inbound and outbound)."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # Add bidirectional relationships
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")
    populated_kb.add_relationship(son_id, grendel_id, "child_of")

    # Get all relationships for Grendel
    relationships = populated_kb.get_relationships(grendel_id, direction="both")

    # Should have both outbound and inbound
    assert len(relationships) == 2


def test_relationships_include_entity_details(populated_kb):
    """Test that relationships include related entity details."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    populated_kb.add_relationship(grendel_id, son_id, "parent_of")

    # Get relationships with entity details
    relationships = populated_kb.get_relationships(grendel_id, direction="outbound")

    assert len(relationships) > 0
    rel = relationships[0]

    # Should include related entity info
    assert 'to_entity' in rel
    assert rel['to_entity']['name'] == 'Thomir'


def test_relationship_types_are_flexible(populated_kb):
    """Test that various relationship types work."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']
    tavern_id = populated_kb._test_ids['tavern']
    sword_id = populated_kb._test_ids['sword']

    # Various relationship types
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")
    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")
    populated_kb.add_relationship(grendel_id, sword_id, "owns")
    populated_kb.add_relationship(son_id, grendel_id, "child_of")

    # All should be stored
    rels = populated_kb.get_relationships(grendel_id, direction="outbound")
    assert len(rels) == 3


def test_duplicate_relationship_handled(populated_kb):
    """Test that duplicate relationships are handled gracefully."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # Add same relationship twice
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")

    # Try to add again - should handle gracefully
    try:
        populated_kb.add_relationship(grendel_id, son_id, "parent_of")
        # If no error, check only one exists
        cursor = populated_kb.db_conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM relationships
            WHERE from_id = ? AND to_id = ? AND relationship_type = ?
        """, (grendel_id, son_id, "parent_of"))
        count = cursor.fetchone()[0]
        assert count == 1
    except Exception as e:
        # If it raises an error, that's also acceptable
        # (UNIQUE constraint violation is fine)
        pass


def test_self_relationship(populated_kb):
    """Test that entity can have relationship with itself."""
    grendel_id = populated_kb._test_ids['grendel']

    # Entity can reference itself
    rel_id = populated_kb.add_relationship(grendel_id, grendel_id, "self_aware")

    assert rel_id is not None


def test_cyclic_relationships(populated_kb):
    """Test that cyclic relationships work (A->B, B->A)."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # A -> B
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")

    # B -> A (cycle)
    populated_kb.add_relationship(son_id, grendel_id, "child_of")

    # Both should exist
    grendel_rels = populated_kb.get_relationships(grendel_id, direction="outbound")
    son_rels = populated_kb.get_relationships(son_id, direction="outbound")

    assert len(grendel_rels) >= 1
    assert len(son_rels) >= 1


def test_invalid_from_id_raises_error(populated_kb):
    """Test that invalid from_id raises error."""
    son_id = populated_kb._test_ids['son']

    with pytest.raises(ValueError) as exc_info:
        populated_kb.add_relationship(
            from_id="invalid_id",
            to_id=son_id,
            relationship_type="test"
        )

    assert 'from_id' in str(exc_info.value).lower() or 'invalid' in str(exc_info.value).lower()


def test_invalid_to_id_raises_error(populated_kb):
    """Test that invalid to_id raises error."""
    grendel_id = populated_kb._test_ids['grendel']

    with pytest.raises(ValueError) as exc_info:
        populated_kb.add_relationship(
            from_id=grendel_id,
            to_id="invalid_id",
            relationship_type="test"
        )

    assert 'to_id' in str(exc_info.value).lower() or 'invalid' in str(exc_info.value).lower()


def test_empty_relationship_type_raises_error(populated_kb):
    """Test that empty relationship type raises error."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    with pytest.raises(ValueError) as exc_info:
        populated_kb.add_relationship(grendel_id, son_id, "")

    # Check that error message mentions relationship type (with space or underscore)
    error_msg = str(exc_info.value).lower()
    assert 'relationship' in error_msg and 'type' in error_msg


def test_get_relationships_empty(populated_kb):
    """Test getting relationships when none exist."""
    grendel_id = populated_kb._test_ids['grendel']

    # No relationships added yet
    relationships = populated_kb.get_relationships(grendel_id)

    assert isinstance(relationships, list)
    assert len(relationships) == 0


def test_delete_relationship(populated_kb):
    """Test that relationships can be deleted."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # Add relationship
    rel_id = populated_kb.add_relationship(grendel_id, son_id, "parent_of")

    # Delete it
    assert hasattr(populated_kb, 'delete_relationship')
    populated_kb.delete_relationship(rel_id)

    # Should be gone
    relationships = populated_kb.get_relationships(grendel_id)
    assert len(relationships) == 0


def test_cascade_delete_on_entity_deletion(populated_kb):
    """Test that relationships are deleted when entity is deleted."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']

    # Add relationship
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")

    # Delete son entity
    assert hasattr(populated_kb, 'delete_entity')
    populated_kb.delete_entity(son_id)

    # Relationship should be gone (CASCADE delete)
    relationships = populated_kb.get_relationships(grendel_id)
    assert len(relationships) == 0


def test_count_relationships(populated_kb):
    """Test counting relationships for an entity."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']
    tavern_id = populated_kb._test_ids['tavern']

    # Add multiple relationships
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")
    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")

    # Count
    count = len(populated_kb.get_relationships(grendel_id))
    assert count == 2


def test_filter_relationships_by_type(populated_kb):
    """Test filtering relationships by type."""
    grendel_id = populated_kb._test_ids['grendel']
    son_id = populated_kb._test_ids['son']
    tavern_id = populated_kb._test_ids['tavern']

    # Add different types
    populated_kb.add_relationship(grendel_id, son_id, "parent_of")
    populated_kb.add_relationship(grendel_id, tavern_id, "works_at")

    # Get only parent_of relationships
    relationships = populated_kb.get_relationships(
        grendel_id,
        relationship_type="parent_of"
    )

    assert len(relationships) == 1
    assert relationships[0]['relationship_type'] == 'parent_of'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
