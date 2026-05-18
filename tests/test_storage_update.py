"""
Tests for entity update operations (Issue #3)

Tests:
- update_entity modifies SQLite content
- update_entity regenerates ChromaDB embedding
- Partial updates (only name, only content, etc.)
- update_entity raises on unknown entity_id
- updated_at timestamp changes
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def entity_id(test_kb):
    return test_kb.add_entity(
        content="Grendel is a gruff bartender.",
        entity_type="npc",
        name="Grendel",
        player_known=True,
        metadata={"hp": 40}
    )


def test_update_entity_method_exists(test_kb):
    assert hasattr(test_kb, 'update_entity')
    assert callable(test_kb.update_entity)


def test_update_content(test_kb, entity_id):
    test_kb.update_entity(entity_id, content="Grendel is a retired soldier turned bartender.")
    entity = test_kb.get_by_id(entity_id)
    assert "retired soldier" in entity['content']


def test_update_name(test_kb, entity_id):
    test_kb.update_entity(entity_id, name="Grendel Ironfoot")
    entity = test_kb.get_by_id(entity_id)
    assert entity['name'] == "Grendel Ironfoot"


def test_update_player_known(test_kb, entity_id):
    test_kb.update_entity(entity_id, player_known=False)
    entity = test_kb.get_by_id(entity_id)
    assert entity['player_known'] == False


def test_update_metadata(test_kb, entity_id):
    test_kb.update_entity(entity_id, metadata={"hp": 60, "ac": 14})
    entity = test_kb.get_by_id(entity_id)
    assert entity['metadata']['hp'] == 60
    assert entity['metadata']['ac'] == 14


def test_partial_update_preserves_other_fields(test_kb, entity_id):
    original = test_kb.get_by_id(entity_id)
    test_kb.update_entity(entity_id, name="Grendel Ironfoot")
    updated = test_kb.get_by_id(entity_id)
    assert updated['content'] == original['content']
    assert updated['player_known'] == original['player_known']
    assert updated['type'] == original['type']


def test_update_nonexistent_entity_raises(test_kb):
    with pytest.raises(ValueError, match="not found"):
        test_kb.update_entity("npc_does_not_exist", content="new content")


def test_update_reflects_in_list_all(test_kb, entity_id):
    test_kb.update_entity(entity_id, name="Grendel the Bold")
    entities = test_kb.list_all()
    assert any(e['name'] == "Grendel the Bold" for e in entities)


def test_update_reflects_in_search(test_kb, entity_id):
    test_kb.update_entity(entity_id, content="Grendel is an alchemist who brews potions.")
    results = test_kb.search("alchemist potions")
    assert any("alchemist" in r['content'].lower() for r in results)


def test_update_updated_at_changes(test_kb, entity_id):
    import time
    original = test_kb.get_by_id(entity_id)
    time.sleep(0.1)
    test_kb.update_entity(entity_id, name="New Name")
    updated = test_kb.get_by_id(entity_id)
    assert updated['updated_at'] != original['updated_at']
