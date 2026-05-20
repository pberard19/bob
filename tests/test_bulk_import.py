"""
Tests for bulk import feature (Backlog #14)

A static short story is passed to bulk_import(). Each test verifies that
a specific category of entity (NPCs, locations, items) was extracted and
stored in the knowledge base.

All tests are @pytest.mark.slow — they call the real LLM via Ollama.
"""

import pytest
from src.storage import KnowledgeBase

# ---------------------------------------------------------------------------
# Static fixture story
#
# Contains: 2 NPCs (Mira Ashgrove, Corvan Brightwater), 2 locations
# (Thornhaven, Silver Lantern Inn), 1 item (Moonfire Ale), 1 lore entry
# (The Witch Queen Selvara legend). Deliberately plain prose so the LLM
# doesn't need context from prior campaign knowledge.
# ---------------------------------------------------------------------------

THORNHAVEN_STORY = """
The village of Thornhaven sits at the edge of the Darkwood, a sprawling forest
that locals have feared after sundown for generations.

The village elder, Mira Ashgrove, has governed Thornhaven for thirty years with
a firm but fair hand. She is known for her silver hair, her encyclopedic memory
of local law, and her deep distrust of outsiders.

At the center of town stands the Silver Lantern Inn, run by a jovial half-elf
named Corvan Brightwater. Corvan has a talent for remembering every guest's
preferred drink and a habit of charging travelers a little extra when he thinks
they won't notice.

The inn is famous across the region for its Moonfire Ale, a rare amber brew
infused with glowing mushroom spores. Locals say a single pint gives the
drinker unusually vivid dreams, sometimes prophetic ones.

Legend holds that the Darkwood was once the domain of the Witch Queen Selvara,
a powerful enchantress who was banished by the gods three centuries ago. Her
spirit is said to still wander the forest on moonless nights, calling the names
of those who wronged her.
"""

# Names we expect the LLM to extract — checked case-insensitively.
EXPECTED_NPCS = ["Mira Ashgrove", "Corvan Brightwater"]
EXPECTED_LOCATIONS = ["Thornhaven", "Silver Lantern Inn"]
EXPECTED_ITEMS = ["Moonfire Ale"]


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def test_kb(tmp_path):
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _stored_names(kb: KnowledgeBase) -> list[str]:
    return [e["name"].lower() for e in kb.list_all()]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.slow
def test_bulk_import_returns_summary(test_kb):
    """bulk_import returns a non-empty summary describing what was imported."""
    from src.agent import bulk_import

    result = bulk_import(THORNHAVEN_STORY, test_kb)

    assert result, "bulk_import returned empty string"
    assert any(
        word in result.lower()
        for word in ["import", "store", "creat", "added", "entit"]
    ), f"Summary doesn't mention importing: {result!r}"


@pytest.mark.slow
def test_bulk_import_stores_multiple_entities(test_kb):
    """At least 3 entities are created after importing the story."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)

    all_entities = test_kb.list_all()
    assert len(all_entities) >= 3, (
        f"Expected at least 3 entities, got {len(all_entities)}: "
        f"{[e['name'] for e in all_entities]}"
    )


@pytest.mark.slow
def test_bulk_import_stores_npcs(test_kb):
    """Both named NPCs from the story appear in the knowledge base."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)

    names = _stored_names(test_kb)
    for npc in EXPECTED_NPCS:
        assert any(npc.lower() in stored for stored in names), (
            f"NPC '{npc}' not found in KB after import. Stored: {names}"
        )


@pytest.mark.slow
def test_bulk_import_stores_locations(test_kb):
    """At least one of the named locations from the story appears in the knowledge base."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)

    names = _stored_names(test_kb)
    found = [
        loc for loc in EXPECTED_LOCATIONS
        if any(loc.lower() in stored for stored in names)
    ]
    assert found, (
        f"No expected locations found. Expected one of {EXPECTED_LOCATIONS}. "
        f"Stored: {names}"
    )


@pytest.mark.slow
def test_bulk_import_stores_item(test_kb):
    """The named item (Moonfire Ale) appears in the knowledge base."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)

    names = _stored_names(test_kb)
    assert any("moonfire ale" in stored for stored in names), (
        f"Item 'Moonfire Ale' not found after import. Stored: {names}"
    )


@pytest.mark.slow
def test_bulk_import_covers_multiple_types(test_kb):
    """Entities of at least 2 different types are created."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)

    types_found = {e["type"] for e in test_kb.list_all()}
    assert len(types_found) >= 2, (
        f"Expected entities of at least 2 types, got: {types_found}"
    )


@pytest.mark.slow
def test_bulk_import_idempotent(test_kb):
    """Running bulk_import twice does not create duplicate entities."""
    from src.agent import bulk_import

    bulk_import(THORNHAVEN_STORY, test_kb)
    count_after_first = len(test_kb.list_all())

    bulk_import(THORNHAVEN_STORY, test_kb)
    count_after_second = len(test_kb.list_all())

    assert count_after_second == count_after_first, (
        f"Second import created duplicates: {count_after_first} → {count_after_second}"
    )
