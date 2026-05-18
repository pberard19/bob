"""
Tests for entity result formatting (Issue #2)

Tool responses that return entity data should use a bulleted list format:
  - **key**
    value

Applies to search_knowledge, query_structured (get_by_id, list_by_type).
Store/update confirmation messages are plain text and not affected.
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def kb_with_data(test_kb):
    test_kb.add_entity(
        content="Thrilliam the Bard, a beholder of beauty with a mesmerizing voice.",
        entity_type="npc",
        name="Thrilliam",
        player_known=True
    )
    test_kb.add_entity(
        content="The Rusty Nail is a tavern in the town square.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )
    return test_kb


def test_search_result_uses_bullet_format(kb_with_data):
    from src.tools import search_knowledge, set_kb
    set_kb(kb_with_data)

    result = search_knowledge.invoke({"query": "Thrilliam"})

    assert "- **name**" in result
    assert "- **type**" in result
    assert "- **content**" in result
    assert "- **player_known**" in result


def test_search_result_shows_entity_name(kb_with_data):
    from src.tools import search_knowledge, set_kb
    set_kb(kb_with_data)

    result = search_knowledge.invoke({"query": "Thrilliam"})

    assert "Thrilliam" in result


def test_search_multiple_results_separated(kb_with_data):
    from src.tools import search_knowledge, set_kb
    set_kb(kb_with_data)

    result = search_knowledge.invoke({"query": "npc location", "limit": 5})

    # Multiple results should be separated
    assert "---" in result


def test_get_by_id_uses_bullet_format(kb_with_data):
    from src.tools import query_structured, set_kb
    set_kb(kb_with_data)

    entity = kb_with_data.list_all()[0]
    result = query_structured.invoke({"query_type": "get_by_id", "entity_id": entity['id']})

    assert "- **name**" in result
    assert "- **content**" in result


def test_list_by_type_uses_bullet_format(kb_with_data):
    from src.tools import query_structured, set_kb
    set_kb(kb_with_data)

    result = query_structured.invoke({"query_type": "list_by_type", "entity_type": "npc"})

    assert "- **name**" in result


def test_player_known_displayed_as_yes_no(kb_with_data):
    from src.tools import search_knowledge, set_kb
    set_kb(kb_with_data)

    result = search_knowledge.invoke({"query": "Thrilliam"})

    # Should not show raw True/False
    assert "True" not in result and "False" not in result
    assert "Yes" in result or "No" in result


def test_secret_entity_marked(test_kb):
    from src.tools import search_knowledge, set_kb
    test_kb.add_entity(
        content="The cult meets at midnight.",
        entity_type="event",
        name="Cult Meeting",
        player_known=False
    )
    set_kb(test_kb)

    result = search_knowledge.invoke({"query": "cult"})

    assert "secret" in result.lower() or "No" in result
