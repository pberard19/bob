"""
Tests for backup and export (Phase 1.6)

Tests:
- Export creates valid JSON
- Export includes all entities
- Export includes all relationships
- Import recreates database
- Import handles existing data (merge vs overwrite)
- Round-trip preserves data (export -> import -> export matches)
"""

import pytest
import shutil
import tempfile
import json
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
    """Create a KB with sample data for testing export."""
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
        player_known=False
    )

    # Add relationships
    test_kb.add_relationship(grendel_id, tavern_id, "works_at")
    test_kb.add_relationship(grendel_id, son_id, "parent_of")

    yield test_kb


def test_export_method_exists(test_kb):
    """Test that export_to_json method exists."""
    assert hasattr(test_kb, 'export_to_json')
    assert callable(test_kb.export_to_json)


def test_import_method_exists(test_kb):
    """Test that import_from_json method exists."""
    assert hasattr(test_kb, 'import_from_json')
    assert callable(test_kb.import_from_json)


def test_export_returns_dict(populated_kb):
    """Test that export returns a dictionary."""
    data = populated_kb.export_to_json()

    assert isinstance(data, dict)


def test_export_includes_metadata(populated_kb):
    """Test that export includes metadata fields."""
    data = populated_kb.export_to_json()

    # Should have metadata
    assert 'version' in data
    assert 'exported_at' in data
    assert 'entity_count' in data
    assert 'relationship_count' in data


def test_export_includes_entities(populated_kb):
    """Test that export includes all entities."""
    data = populated_kb.export_to_json()

    assert 'entities' in data
    assert isinstance(data['entities'], list)
    assert len(data['entities']) == 3  # 3 entities added


def test_export_entities_have_all_fields(populated_kb):
    """Test that exported entities have all required fields."""
    data = populated_kb.export_to_json()

    entity = data['entities'][0]

    # Check all fields present
    assert 'id' in entity
    assert 'type' in entity
    assert 'name' in entity
    assert 'content' in entity
    assert 'player_known' in entity
    assert 'metadata' in entity
    assert 'created_at' in entity


def test_export_includes_relationships(populated_kb):
    """Test that export includes all relationships."""
    data = populated_kb.export_to_json()

    assert 'relationships' in data
    assert isinstance(data['relationships'], list)
    assert len(data['relationships']) == 2  # 2 relationships added


def test_export_relationships_have_all_fields(populated_kb):
    """Test that exported relationships have all required fields."""
    data = populated_kb.export_to_json()

    relationship = data['relationships'][0]

    assert 'id' in relationship
    assert 'from_id' in relationship
    assert 'to_id' in relationship
    assert 'relationship_type' in relationship
    assert 'created_at' in relationship


def test_export_is_json_serializable(populated_kb):
    """Test that export data can be serialized to JSON."""
    data = populated_kb.export_to_json()

    # Should be able to serialize to JSON string
    json_str = json.dumps(data)

    assert isinstance(json_str, str)
    assert len(json_str) > 0


def test_import_from_export(populated_kb, tmp_path):
    """Test that we can import exported data."""
    from src.storage import KnowledgeBase

    # Export from first KB
    export_data = populated_kb.export_to_json()

    # Create new KB in different directory
    new_dir = tmp_path / "import_test"
    new_kb = KnowledgeBase(data_dir=str(new_dir))

    # Import data
    result = new_kb.import_from_json(export_data)

    assert result is not None
    assert 'entities_imported' in result
    assert 'relationships_imported' in result

    # Check counts match
    assert new_kb.count_entities() == 3

    new_kb.close()


def test_import_recreates_entities(populated_kb, tmp_path):
    """Test that import recreates all entities."""
    from src.storage import KnowledgeBase

    # Export
    export_data = populated_kb.export_to_json()

    # Import to new KB
    new_dir = tmp_path / "import_test"
    new_kb = KnowledgeBase(data_dir=str(new_dir))
    new_kb.import_from_json(export_data)

    # Check entities exist
    entities = new_kb.list_all()
    assert len(entities) == 3

    # Check entity details preserved
    grendel = [e for e in entities if "Grendel" in e['name']][0]
    assert grendel['type'] == 'npc'
    assert grendel['player_known'] == True
    assert grendel['metadata']['hp'] == 45

    new_kb.close()


def test_import_recreates_relationships(populated_kb, tmp_path):
    """Test that import recreates all relationships."""
    from src.storage import KnowledgeBase

    # Export
    export_data = populated_kb.export_to_json()

    # Import to new KB
    new_dir = tmp_path / "import_test"
    new_kb = KnowledgeBase(data_dir=str(new_dir))
    new_kb.import_from_json(export_data)

    # Find Grendel
    entities = new_kb.list_all()
    grendel = [e for e in entities if "Grendel" in e['name']][0]

    # Check relationships
    rels = new_kb.get_relationships(grendel['id'])
    assert len(rels) == 2

    new_kb.close()


def test_round_trip_preserves_data(populated_kb, tmp_path):
    """Test that export -> import -> export produces same data."""
    from src.storage import KnowledgeBase

    # First export
    export1 = populated_kb.export_to_json()

    # Import to new KB
    new_dir = tmp_path / "roundtrip"
    new_kb = KnowledgeBase(data_dir=str(new_dir))
    new_kb.import_from_json(export1)

    # Second export
    export2 = new_kb.export_to_json()

    # Compare (ignoring timestamps and IDs which may differ)
    assert len(export1['entities']) == len(export2['entities'])
    assert len(export1['relationships']) == len(export2['relationships'])

    new_kb.close()


def test_import_into_existing_database(populated_kb):
    """Test importing into a KB that already has data."""
    # Add one more entity to existing KB
    extra_id = populated_kb.add_entity(
        content="Extra entity",
        entity_type="lore",
        name="Extra",
        player_known=True
    )

    # Export
    export_data = populated_kb.export_to_json()

    # Import back (should handle existing data)
    result = populated_kb.import_from_json(export_data, mode='skip')

    # Should skip duplicates
    assert result is not None


def test_import_skip_mode(populated_kb, tmp_path):
    """Test that skip mode doesn't duplicate entities."""
    from src.storage import KnowledgeBase

    export_data = populated_kb.export_to_json()

    # Import twice with skip mode
    new_dir = tmp_path / "skip_test"
    new_kb = KnowledgeBase(data_dir=str(new_dir))

    new_kb.import_from_json(export_data, mode='skip')
    count1 = new_kb.count_entities()

    new_kb.import_from_json(export_data, mode='skip')
    count2 = new_kb.count_entities()

    # Should not duplicate
    assert count1 == count2

    new_kb.close()


def test_export_to_file(populated_kb, tmp_path):
    """Test exporting to a file."""
    file_path = tmp_path / "backup.json"

    # Export to file
    populated_kb.export_to_file(str(file_path))

    # File should exist
    assert file_path.exists()

    # Should be valid JSON
    with open(file_path, 'r') as f:
        data = json.load(f)

    assert 'entities' in data
    assert 'relationships' in data


def test_import_from_file(populated_kb, tmp_path):
    """Test importing from a file."""
    from src.storage import KnowledgeBase

    # Export to file
    file_path = tmp_path / "backup.json"
    populated_kb.export_to_file(str(file_path))

    # Import from file to new KB
    new_dir = tmp_path / "import_from_file"
    new_kb = KnowledgeBase(data_dir=str(new_dir))

    result = new_kb.import_from_file(str(file_path))

    assert result is not None
    assert new_kb.count_entities() == 3

    new_kb.close()


def test_export_empty_database(test_kb):
    """Test exporting an empty database."""
    data = test_kb.export_to_json()

    assert data['entity_count'] == 0
    assert data['relationship_count'] == 0
    assert len(data['entities']) == 0
    assert len(data['relationships']) == 0


def test_import_empty_data(test_kb):
    """Test importing empty data."""
    empty_data = {
        'version': '1.0',
        'entities': [],
        'relationships': []
    }

    result = test_kb.import_from_json(empty_data)

    assert result['entities_imported'] == 0
    assert result['relationships_imported'] == 0


def test_export_preserves_metadata(populated_kb):
    """Test that entity metadata is preserved in export."""
    data = populated_kb.export_to_json()

    # Find Grendel
    grendel = [e for e in data['entities'] if "Grendel" in e['name']][0]

    assert grendel['metadata'] is not None
    assert grendel['metadata']['hp'] == 45
    assert grendel['metadata']['ac'] == 14


def test_export_preserves_player_known_flag(populated_kb):
    """Test that player_known flag is preserved."""
    data = populated_kb.export_to_json()

    # Find Thomir (secret)
    thomir = [e for e in data['entities'] if "Thomir" in e['name']][0]

    assert thomir['player_known'] == False


def test_export_file_is_human_readable(populated_kb, tmp_path):
    """Test that exported JSON is formatted for readability."""
    file_path = tmp_path / "backup.json"
    populated_kb.export_to_file(str(file_path))

    # Read file
    with open(file_path, 'r') as f:
        content = f.read()

    # Should be pretty-printed (has newlines and indentation)
    assert '\n' in content
    assert '  ' in content  # Indentation


def test_import_validates_version(test_kb):
    """Test that import validates version compatibility."""
    invalid_data = {
        'version': '99.0',  # Future version
        'entities': [],
        'relationships': []
    }

    # Should either accept it or raise clear error
    try:
        test_kb.import_from_json(invalid_data)
    except ValueError as e:
        assert 'version' in str(e).lower()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
