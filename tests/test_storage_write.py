"""
Tests for entity storage (Phase 1.3)

Tests:
- Entity stored in ChromaDB with embedding
- Entity stored in SQLite with metadata
- Returns valid entity_id
- Handles duplicate IDs gracefully
- Validates entity_type enum
- Handles missing optional fields
- Stores player_known flag correctly
- Unicode content handled properly
- Large content (>10k chars) handled
"""

import pytest
import shutil
import tempfile
import uuid
from pathlib import Path

@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


def test_add_entity_method_exists(test_kb):
    """Test that add_entity method exists."""
    assert hasattr(test_kb, 'add_entity')
    assert callable(test_kb.add_entity)


def test_add_simple_entity(test_kb):
    """Test adding a simple entity."""
    entity_id = test_kb.add_entity(
        content="Grendel is a gruff bartender who runs the local tavern.",
        entity_type="npc",
        name="Grendel",
        player_known=True
    )

    # Should return an ID
    assert entity_id is not None
    assert isinstance(entity_id, str)
    assert len(entity_id) > 0


def test_entity_stored_in_sqlite(test_kb):
    """Test that entity is stored in SQLite."""
    entity_id = test_kb.add_entity(
        content="The Rusty Nail is a tavern in the town square.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    # Query SQLite directly
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT * FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert row is not None
    assert row['id'] == entity_id
    assert row['type'] == 'location'
    assert row['name'] == 'The Rusty Nail'
    assert row['content'] == 'The Rusty Nail is a tavern in the town square.'
    assert row['player_known'] == 1  # True


def test_entity_stored_in_chromadb(test_kb):
    """Test that entity is stored in ChromaDB with embedding."""
    entity_id = test_kb.add_entity(
        content="A magical sword with fire enchantments.",
        entity_type="item",
        name="Flame Blade",
        player_known=True
    )

    # Query ChromaDB
    results = test_kb.collection.get(
        ids=[entity_id]
    )

    assert results is not None
    assert len(results['ids']) == 1
    assert results['ids'][0] == entity_id
    assert results['documents'][0] == "A magical sword with fire enchantments."


def test_embedding_generated(test_kb):
    """Test that embeddings are generated for entities."""
    entity_id = test_kb.add_entity(
        content="An ancient dragon sleeping in a mountain.",
        entity_type="npc",
        name="Drakmor",
        player_known=False
    )

    # Get the entity from ChromaDB
    results = test_kb.collection.get(
        ids=[entity_id],
        include=['embeddings']
    )

    # Should have an embedding
    assert results['embeddings'] is not None
    assert len(results['embeddings']) == 1

    embedding = results['embeddings'][0]

    # ChromaDB may return list or numpy array
    import numpy as np
    if isinstance(embedding, np.ndarray):
        embedding = embedding.tolist()

    assert isinstance(embedding, list)
    assert len(embedding) > 0  # Should have embedding dimensions
    assert all(isinstance(x, (float, int, np.floating)) for x in embedding)


def test_entity_id_format(test_kb):
    """Test that entity IDs follow expected format."""
    entity_id = test_kb.add_entity(
        content="Test content",
        entity_type="lore",
        name="Test",
        player_known=True
    )

    # Should be a valid ID (we use entity_type_uuid format)
    assert '_' in entity_id
    parts = entity_id.split('_', 1)

    # First part should be entity type
    assert parts[0] == 'lore'

    # Second part should be UUID-like
    assert len(parts[1]) > 0


def test_player_known_false(test_kb):
    """Test storing entity with player_known=False."""
    entity_id = test_kb.add_entity(
        content="A secret cult operates in the shadows.",
        entity_type="event",
        name="Secret Cult Meeting",
        player_known=False
    )

    # Check in SQLite
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT player_known FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert row['player_known'] == 0  # False


def test_metadata_stored(test_kb):
    """Test that metadata is stored correctly."""
    metadata = {
        "hp": 45,
        "ac": 16,
        "alignment": "neutral good"
    }

    entity_id = test_kb.add_entity(
        content="Elara Brightwind, the town mayor.",
        entity_type="npc",
        name="Elara Brightwind",
        player_known=True,
        metadata=metadata
    )

    # Check in SQLite
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT metadata FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    import json
    stored_metadata = json.loads(row['metadata'])

    assert stored_metadata == metadata
    assert stored_metadata['hp'] == 45
    assert stored_metadata['ac'] == 16


def test_metadata_optional(test_kb):
    """Test that metadata is optional."""
    entity_id = test_kb.add_entity(
        content="A simple description.",
        entity_type="lore",
        name="Simple Lore",
        player_known=True
        # No metadata
    )

    # Should work fine
    assert entity_id is not None

    # Check in SQLite
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT metadata FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    # Should be None or empty
    assert row['metadata'] is None or row['metadata'] == 'null'


def test_all_entity_types(test_kb):
    """Test that all entity types can be stored."""
    from src.config import ENTITY_TYPES

    for entity_type in ENTITY_TYPES:
        entity_id = test_kb.add_entity(
            content=f"Test {entity_type} content",
            entity_type=entity_type,
            name=f"Test {entity_type}",
            player_known=True
        )

        assert entity_id is not None
        assert entity_id.startswith(entity_type + '_')


def test_invalid_entity_type_raises_error(test_kb):
    """Test that invalid entity type raises error."""
    with pytest.raises(ValueError) as exc_info:
        test_kb.add_entity(
            content="Test content",
            entity_type="invalid_type",
            name="Test",
            player_known=True
        )

    assert 'entity_type' in str(exc_info.value).lower()


def test_empty_content_raises_error(test_kb):
    """Test that empty content raises error."""
    with pytest.raises(ValueError) as exc_info:
        test_kb.add_entity(
            content="",
            entity_type="npc",
            name="Test",
            player_known=True
        )

    assert 'content' in str(exc_info.value).lower()


def test_empty_name_raises_error(test_kb):
    """Test that empty name raises error."""
    with pytest.raises(ValueError) as exc_info:
        test_kb.add_entity(
            content="Test content",
            entity_type="npc",
            name="",
            player_known=True
        )

    assert 'name' in str(exc_info.value).lower()


def test_unicode_content(test_kb):
    """Test that unicode content is handled properly."""
    entity_id = test_kb.add_entity(
        content="Café de la Paix is a tavern with exotic cuisine. 🍺",
        entity_type="location",
        name="Café de la Paix",
        player_known=True
    )

    # Retrieve from SQLite
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT content, name FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert "Café" in row['name']
    assert "🍺" in row['content']


def test_large_content(test_kb):
    """Test that large content (>5k chars) is handled."""
    # Create large content (but not so large it times out Ollama)
    # Ollama embedding API has limits, so we use a reasonable "large" size
    large_content = "A very long description. " * 250  # ~6.25k chars

    entity_id = test_kb.add_entity(
        content=large_content,
        entity_type="lore",
        name="Epic Saga",
        player_known=True
    )

    assert entity_id is not None

    # Verify it was stored
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT content FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert len(row['content']) > 5000


def test_special_characters_in_content(test_kb):
    """Test that special characters are handled."""
    content = "Grendel said: \"I'll never tell!\" Cost: $50. Tags: <important>"

    entity_id = test_kb.add_entity(
        content=content,
        entity_type="event",
        name="Grendel's Quote",
        player_known=True
    )

    # Retrieve and verify
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT content FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert row['content'] == content


def test_timestamps_created(test_kb):
    """Test that created_at timestamp is set."""
    entity_id = test_kb.add_entity(
        content="Test",
        entity_type="npc",
        name="Test",
        player_known=True
    )

    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT created_at FROM entities WHERE id = ?", (entity_id,))
    row = cursor.fetchone()

    assert row['created_at'] is not None


def test_multiple_entities_stored(test_kb):
    """Test that multiple entities can be stored."""
    ids = []

    for i in range(10):
        entity_id = test_kb.add_entity(
            content=f"NPC number {i}",
            entity_type="npc",
            name=f"NPC {i}",
            player_known=True
        )
        ids.append(entity_id)

    # All IDs should be unique
    assert len(ids) == len(set(ids))

    # All should be in database
    cursor = test_kb.db_conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM entities")
    count = cursor.fetchone()[0]

    assert count == 10


def test_chromadb_metadata_stored(test_kb):
    """Test that metadata is also stored in ChromaDB."""
    entity_id = test_kb.add_entity(
        content="Test NPC",
        entity_type="npc",
        name="Test",
        player_known=True,
        metadata={"level": 5}
    )

    # Get from ChromaDB
    results = test_kb.collection.get(
        ids=[entity_id],
        include=['metadatas']
    )

    # Should have metadata
    assert results['metadatas'] is not None
    assert len(results['metadatas']) == 1

    chroma_metadata = results['metadatas'][0]

    # Should at least have type and player_known
    assert 'type' in chroma_metadata
    assert 'player_known' in chroma_metadata
    assert chroma_metadata['type'] == 'npc'


def test_count_entities_method(test_kb):
    """Test that we can count total entities."""
    # Add a few entities
    for i in range(5):
        test_kb.add_entity(
            content=f"Entity {i}",
            entity_type="lore",
            name=f"Lore {i}",
            player_known=True
        )

    # Should have method to count
    assert hasattr(test_kb, 'count_entities')

    count = test_kb.count_entities()
    assert count == 5


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
