"""
Tests for the agent module — intent classification approach.

Non-slow tests verify the parsing and routing logic without calling Ollama.
Slow tests verify end-to-end behaviour with the real LLM.
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


# ---------------------------------------------------------------------------
# Non-slow: test the JSON parser and intent dispatcher (no Ollama needed)
# ---------------------------------------------------------------------------

def test_parse_intent_clean_json():
    from src.agent import _parse_intent
    result = _parse_intent('{"action": "search", "query": "Thrilliam"}')
    assert result == {"action": "search", "query": "Thrilliam"}


def test_parse_intent_python_literals():
    """Model often outputs Python True/False/None instead of JSON true/false/null."""
    from src.agent import _parse_intent
    result = _parse_intent('{"action": "store", "player_known": True, "entity_type": "npc", "name": "X", "content": "Y"}')
    assert result["player_known"] is True


def test_parse_intent_embedded_in_prose():
    """Model sometimes wraps JSON in explanation text."""
    from src.agent import _parse_intent
    result = _parse_intent('Here is the action: {"action": "clarify", "question": "Which one?"}')
    assert result["action"] == "clarify"


def test_parse_intent_returns_none_on_garbage():
    from src.agent import _parse_intent
    assert _parse_intent("I don't know what to do") is None


def test_execute_search(test_kb):
    from src.agent import execute_intent
    from src.tools import set_kb
    test_kb.add_entity("Grendel is a bartender.", "npc", "Grendel", True)
    set_kb(test_kb)
    result = execute_intent({"action": "search", "query": "Grendel"}, test_kb)
    assert "Grendel" in result


def test_execute_list(test_kb):
    from src.agent import execute_intent
    from src.tools import set_kb
    test_kb.add_entity("Grendel is a bartender.", "npc", "Grendel", True)
    set_kb(test_kb)
    result = execute_intent({"action": "list", "entity_type": "npc"}, test_kb)
    assert "Grendel" in result


def test_execute_list_all(test_kb):
    from src.agent import execute_intent
    from src.tools import set_kb
    test_kb.add_entity("Grendel is a bartender.", "npc", "Grendel", True)
    set_kb(test_kb)
    result = execute_intent({"action": "list"}, test_kb)
    assert "Grendel" in result


def test_execute_store(test_kb):
    from src.agent import execute_intent
    from src.tools import set_kb
    set_kb(test_kb)
    result = execute_intent({
        "action": "store",
        "entity_type": "npc",
        "name": "Elara",
        "content": "Elara is the mayor.",
        "player_known": True,
    }, test_kb)
    assert test_kb.count_entities() == 1


def test_execute_update_appends(test_kb):
    """Update appends new content; original content is preserved."""
    from src.agent import execute_intent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    execute_intent({"action": "update", "name": "Thrilliam", "content": "He has one eye."}, test_kb)
    entity = test_kb.list_all()[0]
    assert "bard" in entity["content"]       # original preserved
    assert "one eye" in entity["content"]    # new fact appended


def test_execute_update_does_not_replace(test_kb):
    """Update must never wipe the original description."""
    from src.agent import execute_intent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard with a silver lute.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    execute_intent({"action": "update", "name": "Thrilliam", "content": "He has one eye."}, test_kb)
    entity = test_kb.list_all()[0]
    assert "silver lute" in entity["content"]


def test_execute_clarify():
    """Clarify returns the question directly."""
    from src.agent import execute_intent
    result = execute_intent({"action": "clarify", "question": "Did you mean the NPC or the location?"}, None)
    assert "NPC" in result or "location" in result


def test_execute_update_missing_name(test_kb):
    from src.agent import execute_intent
    from src.tools import set_kb
    set_kb(test_kb)
    result = execute_intent({"action": "update", "name": "", "content": "something"}, test_kb)
    assert "specify" in result.lower() or "name" in result.lower()


# ---------------------------------------------------------------------------
# Slow: full round-trip with real LLM
# ---------------------------------------------------------------------------

@pytest.mark.slow
def test_classify_search_intent(test_kb):
    from src.agent import classify_intent
    intent = classify_intent("Tell me about Thrilliam")
    assert intent["action"] == "search"
    assert "thrilliam" in intent.get("query", "").lower()


@pytest.mark.slow
def test_classify_update_intent(test_kb):
    from src.agent import classify_intent
    intent = classify_intent("Update Thrilliam — he has one eye")
    assert intent["action"] in ("update", "clarify")


@pytest.mark.slow
def test_classify_store_intent(test_kb):
    from src.agent import classify_intent
    intent = classify_intent("Store this NPC: Aldric is a blacksmith in the village")
    assert intent["action"] == "store"
    assert "npc" in intent.get("entity_type", "").lower()


@pytest.mark.slow
def test_run_agent_search(test_kb):
    from src.agent import run_agent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam the Bard, a beholder of beauty.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    result = run_agent("Tell me about Thrilliam", [], test_kb)
    assert "Thrilliam" in result


@pytest.mark.slow
def test_run_agent_update_appends(test_kb):
    from src.agent import run_agent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    run_agent("Update Thrilliam — he has one eye", [], test_kb)
    entity = test_kb.list_all()[0]
    assert "bard" in entity["content"]
    assert "one eye" in entity["content"]
