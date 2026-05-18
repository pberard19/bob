"""
Tests for auto-linking related records on store (Issue #4)

When a new entity is stored and its content mentions the name of an existing
entity, a relationship should be automatically created between them.
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def kb_with_thrilliam(test_kb):
    test_kb.add_entity(
        content="Thrilliam the Bard, a beholder of beauty with a mesmerizing voice.",
        entity_type="npc",
        name="Thrilliam",
        player_known=True
    )
    return test_kb


def test_autolink_creates_relationship_when_name_mentioned(kb_with_thrilliam):
    """Storing Blinksy (who mentions Thrilliam) should create a relationship."""
    from src.tools import store_knowledge, set_kb

    set_kb(kb_with_thrilliam)

    result = store_knowledge.invoke({
        "content": "Blinksy the Toy Maker is Thrilliam's uncle.",
        "entity_type": "npc",
        "name": "Blinksy",
        "player_known": True
    })

    assert "Blinksy" in result

    # A relationship should have been created
    entities = kb_with_thrilliam.list_all()
    blinksy = next(e for e in entities if e['name'] == "Blinksy")
    thrilliam = next(e for e in entities if e['name'] == "Thrilliam")

    rels = kb_with_thrilliam.get_relationships(blinksy['id'], direction="both")
    linked_ids = {r['from_id'] for r in rels} | {r['to_id'] for r in rels}
    assert thrilliam['id'] in linked_ids, "Thrilliam should be linked to Blinksy"


def test_autolink_reports_detected_links(kb_with_thrilliam):
    """store_knowledge result should mention auto-detected relationships."""
    from src.tools import store_knowledge, set_kb

    set_kb(kb_with_thrilliam)

    result = store_knowledge.invoke({
        "content": "Blinksy the Toy Maker is Thrilliam's uncle.",
        "entity_type": "npc",
        "name": "Blinksy",
        "player_known": True
    })

    assert "Thrilliam" in result, "Result should mention the auto-linked entity"


def test_autolink_no_false_positives(test_kb):
    """Storing an entity with no name matches creates no relationships."""
    from src.tools import store_knowledge, set_kb

    test_kb.add_entity(
        content="Zarkon is a wizard.",
        entity_type="npc",
        name="Zarkon",
        player_known=True
    )
    set_kb(test_kb)

    store_knowledge.invoke({
        "content": "Elara is a ranger who lives in the forest.",
        "entity_type": "npc",
        "name": "Elara",
        "player_known": True
    })

    entities = test_kb.list_all()
    elara = next(e for e in entities if e['name'] == "Elara")
    rels = test_kb.get_relationships(elara['id'], direction="both")
    assert len(rels) == 0, "No relationships should be created when no names match"


def test_autolink_partial_name_no_match(kb_with_thrilliam):
    """Partial name matches (substrings) should not create relationships."""
    from src.tools import store_knowledge, set_kb

    set_kb(kb_with_thrilliam)

    store_knowledge.invoke({
        "content": "Thrill is a feeling of excitement, not a person.",
        "entity_type": "lore",
        "name": "Thrill Definition",
        "player_known": True
    })

    entities = kb_with_thrilliam.list_all()
    lore = next(e for e in entities if "Thrill Definition" in e['name'])
    rels = kb_with_thrilliam.get_relationships(lore['id'], direction="both")
    assert len(rels) == 0, "Partial name match 'Thrill' should not link to 'Thrilliam'"
