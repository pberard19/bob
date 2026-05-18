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

def test_parse_intent_single_object_wrapped_in_list():
    """Single JSON object is returned as a one-element list."""
    from src.agent import _parse_intent
    result = _parse_intent('{"action": "search", "query": "Thrilliam"}')
    assert isinstance(result, list)
    assert result[0] == {"action": "search", "query": "Thrilliam"}


def test_parse_intent_array_returned_as_list():
    """JSON array is returned as-is."""
    from src.agent import _parse_intent
    raw = '[{"action": "search", "query": "X"}, {"action": "update", "name": "Y", "content": "Z"}]'
    result = _parse_intent(raw)
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["action"] == "search"
    assert result[1]["action"] == "update"


def test_parse_intent_python_literals():
    """Model often outputs Python True/False/None instead of JSON true/false/null."""
    from src.agent import _parse_intent
    result = _parse_intent('[{"action": "store", "player_known": True, "entity_type": "npc", "name": "X", "content": "Y"}]')
    assert result[0]["player_known"] is True


def test_parse_intent_embedded_in_prose():
    """Model sometimes wraps JSON in explanation text."""
    from src.agent import _parse_intent
    result = _parse_intent('Here is the action: {"action": "clarify", "question": "Which one?"}')
    assert result[0]["action"] == "clarify"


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


def test_run_agent_multiple_actions(test_kb):
    """Multi-action list: all actions execute and results are combined."""
    from src.agent import run_agent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)

    # Simulate what classify_intent would return for a rich message
    from unittest.mock import patch
    intents = [
        {"action": "store", "entity_type": "location", "name": "Werkington",
         "content": "Werkington is a village.", "player_known": True},
        {"action": "update", "name": "Thrilliam", "content": "Thrilliam lives in Werkington."},
    ]
    with patch("src.agent.classify_intent", return_value=intents):
        result = run_agent("Thrilliam lives in Werkington", [], test_kb)

    # Both results should appear in the combined response
    assert "Werkington" in result
    assert "Thrilliam" in result or "Updated" in result

    # Werkington stored, Thrilliam updated (appended)
    assert test_kb.count_entities() == 2
    thrilliam = next(e for e in test_kb.list_all() if e["name"] == "Thrilliam")
    assert "Werkington" in thrilliam["content"]
    assert "bard" in thrilliam["content"]  # original preserved


def test_run_agent_clarify_blocks_execution(test_kb):
    """If any action is clarify, nothing executes and the question is returned."""
    from src.agent import run_agent
    from src.tools import set_kb
    from unittest.mock import patch
    set_kb(test_kb)

    intents = [
        {"action": "clarify", "question": "Is Werkington new or does it already exist?"},
        {"action": "store", "entity_type": "location", "name": "Werkington",
         "content": "A village.", "player_known": True},
    ]
    with patch("src.agent.classify_intent", return_value=intents):
        result = run_agent("Something ambiguous", [], test_kb)

    assert "Werkington" in result or "already exist" in result
    assert test_kb.count_entities() == 0  # nothing stored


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
    intents = classify_intent("Tell me about Thrilliam")
    assert isinstance(intents, list) and len(intents) >= 1
    first = intents[0]
    assert first["action"] == "search"
    assert "thrilliam" in first.get("query", "").lower()


@pytest.mark.slow
def test_classify_update_intent(test_kb):
    from src.agent import classify_intent
    intents = classify_intent("Update Thrilliam — he has one eye")
    assert isinstance(intents, list) and len(intents) >= 1
    assert intents[0]["action"] in ("update", "clarify")


@pytest.mark.slow
def test_classify_store_intent(test_kb):
    from src.agent import classify_intent
    intents = classify_intent("Store this NPC: Aldric is a blacksmith in the village")
    assert isinstance(intents, list) and len(intents) >= 1
    first = intents[0]
    assert first["action"] == "store"
    assert "npc" in first.get("entity_type", "").lower()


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
