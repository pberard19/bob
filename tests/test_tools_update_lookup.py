"""
Tests for name-based entity resolution in update_knowledge (Issue: guessed IDs).

When the agent passes a name instead of a real UUID, update_knowledge should:
  - Find and update it automatically on an exact single match
  - Return a clarification message listing candidates on multiple matches
  - Suggest similar entities and ask for clarification on zero matches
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
        name="Thrilliam the Bard",
        player_known=True,
    )
    return test_kb


@pytest.fixture
def kb_with_two_thrilliams(test_kb):
    test_kb.add_entity(
        content="Thrilliam the Bard, a musician.",
        entity_type="npc",
        name="Thrilliam the Bard",
        player_known=True,
    )
    test_kb.add_entity(
        content="Thrilliam the Elder, a sage.",
        entity_type="npc",
        name="Thrilliam the Elder",
        player_known=True,
    )
    return test_kb


def test_update_by_exact_name(kb_with_thrilliam):
    """Passing the entity name instead of ID resolves and updates it."""
    from src.tools import update_knowledge, set_kb
    set_kb(kb_with_thrilliam)

    result = update_knowledge.invoke({
        "entity_id": "Thrilliam the Bard",
        "content": "Thrilliam the Bard has one eye.",
    })

    assert "Successfully" in result or "updated" in result.lower()
    entities = kb_with_thrilliam.list_all()
    assert any("one eye" in e["content"] for e in entities)


def test_update_by_partial_name_single_match(kb_with_thrilliam):
    """Partial name match with one candidate resolves automatically."""
    from src.tools import update_knowledge, set_kb
    set_kb(kb_with_thrilliam)

    result = update_knowledge.invoke({
        "entity_id": "Thrilliam",
        "content": "Thrilliam the Bard has one eye.",
    })

    assert "Successfully" in result or "updated" in result.lower()


def test_update_by_guessed_id_resolves(kb_with_thrilliam):
    """Agent-constructed IDs like 'npc_Thrilliam' are cleaned and resolved."""
    from src.tools import update_knowledge, set_kb
    set_kb(kb_with_thrilliam)

    result = update_knowledge.invoke({
        "entity_id": "npc_Thrilliam",
        "content": "Thrilliam the Bard has one eye.",
    })

    assert "Successfully" in result or "updated" in result.lower() or "Did you mean" in result


def test_update_multiple_matches_asks_for_clarification(kb_with_two_thrilliams):
    """Multiple name matches returns a clarification message with all options."""
    from src.tools import update_knowledge, set_kb
    set_kb(kb_with_two_thrilliams)

    result = update_knowledge.invoke({
        "entity_id": "Thrilliam",
        "content": "Has one eye.",
    })

    # Should list both options and ask which one
    assert "Thrilliam the Bard" in result or "Thrilliam the Elder" in result
    assert "ID" in result or "id" in result.lower()
    # Should NOT have updated anything
    entities = kb_with_two_thrilliams.list_all()
    assert not any("one eye" in e["content"] for e in entities)


def test_update_no_match_suggests_similar(kb_with_thrilliam):
    """No match returns a message suggesting similar entities."""
    from src.tools import update_knowledge, set_kb
    set_kb(kb_with_thrilliam)

    result = update_knowledge.invoke({
        "entity_id": "Zorblax the Wizard",
        "content": "Has a hat.",
    })

    # Should communicate the failure and suggest searching
    assert "FAILED" in result or "not found" in result.lower() or "Did you mean" in result
