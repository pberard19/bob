"""
Tests for the agent module — two-path architecture.

Non-slow tests cover: intent parsing, execute_read, execute_write, and the
run_agent routing logic. No Ollama needed for these.

Slow tests cover: classify_intent and run_agent with the real LLM.
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


# ---------------------------------------------------------------------------
# Intent parser
# ---------------------------------------------------------------------------

def test_parse_intent_array():
    from src.agent import _parse_intent
    result = _parse_intent('[{"action": "search", "query": "Thrilliam"}]')
    assert isinstance(result, list)
    assert result[0]["action"] == "search"


def test_parse_intent_single_object_wrapped():
    from src.agent import _parse_intent
    result = _parse_intent('{"action": "search", "query": "Thrilliam"}')
    assert isinstance(result, list)
    assert result[0]["action"] == "search"


def test_parse_intent_python_literals():
    from src.agent import _parse_intent
    result = _parse_intent('[{"action": "write", "player_known": True, "name": "X", "content": "Y", "entity_type": "npc"}]')
    assert result[0]["player_known"] is True


def test_parse_intent_embedded_in_prose():
    from src.agent import _parse_intent
    result = _parse_intent('Here is the action: {"action": "clarify", "question": "Which one?"}')
    assert result[0]["action"] == "clarify"


def test_parse_intent_returns_none_on_garbage():
    from src.agent import _parse_intent
    assert _parse_intent("I have no idea") is None


# ---------------------------------------------------------------------------
# execute_read
# ---------------------------------------------------------------------------

def test_execute_read_search(test_kb):
    from src.agent import execute_read
    from src.tools import set_kb
    test_kb.add_entity("Grendel is a bartender.", "npc", "Grendel", True)
    set_kb(test_kb)
    result = execute_read({"action": "search", "query": "Grendel"}, test_kb)
    assert "Grendel" in result


def test_execute_read_list(test_kb):
    from src.agent import execute_read
    from src.tools import set_kb
    test_kb.add_entity("Grendel is a bartender.", "npc", "Grendel", True)
    set_kb(test_kb)
    result = execute_read({"action": "list", "entity_type": "npc"}, test_kb)
    assert "Grendel" in result


def test_execute_read_list_all_empty(test_kb):
    from src.agent import execute_read
    from src.tools import set_kb
    set_kb(test_kb)
    result = execute_read({"action": "list"}, test_kb)
    assert "No entities" in result


# ---------------------------------------------------------------------------
# execute_write — KB-aware routing
# ---------------------------------------------------------------------------

def test_execute_write_stores_new_entity(test_kb):
    from src.agent import execute_write
    from src.tools import set_kb
    set_kb(test_kb)
    execute_write({
        "action": "write", "entity_type": "npc",
        "name": "Elara", "content": "Elara is the mayor.", "player_known": True,
    }, test_kb)
    assert test_kb.count_entities() == 1


def test_execute_write_appends_to_existing_by_exact_name(test_kb):
    from src.agent import execute_write
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    execute_write({
        "action": "write", "entity_type": "npc",
        "name": "Thrilliam", "content": "He has one eye.", "player_known": True,
    }, test_kb)
    entity = test_kb.list_all()[0]
    assert "bard" in entity["content"]       # original preserved
    assert "one eye" in entity["content"]    # new fact appended
    assert test_kb.count_entities() == 1     # no duplicate created


def test_execute_write_appends_to_partial_match(test_kb):
    from src.agent import execute_write
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam the Bard is a musician.", "npc", "Thrilliam the Bard", True)
    set_kb(test_kb)
    execute_write({
        "action": "write", "entity_type": "npc",
        "name": "Thrilliam", "content": "He has one eye.", "player_known": True,
    }, test_kb)
    entity = test_kb.list_all()[0]
    assert "one eye" in entity["content"]
    assert test_kb.count_entities() == 1


def test_execute_write_clarifies_multiple_matches(test_kb):
    from src.agent import execute_write
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam the Bard.", "npc", "Thrilliam the Bard", True)
    test_kb.add_entity("Thrilliam the Elder.", "npc", "Thrilliam the Elder", True)
    set_kb(test_kb)
    result = execute_write({
        "action": "write", "entity_type": "npc",
        "name": "Thrilliam", "content": "He has one eye.", "player_known": True,
    }, test_kb)
    assert "Thrilliam the Bard" in result or "Thrilliam the Elder" in result
    # Neither entity should have been updated
    for e in test_kb.list_all():
        assert "one eye" not in e["content"]


def test_execute_write_missing_name_returns_message(test_kb):
    from src.agent import execute_write
    from src.tools import set_kb
    set_kb(test_kb)
    result = execute_write({"action": "write", "name": "", "content": "something"}, test_kb)
    assert "specify" in result.lower() or "name" in result.lower()


# ---------------------------------------------------------------------------
# run_agent routing
# ---------------------------------------------------------------------------

def test_run_agent_clarify_blocks_execution(test_kb):
    from src.agent import run_agent
    from src.tools import set_kb
    from unittest.mock import patch
    set_kb(test_kb)
    intents = [{"action": "clarify", "question": "Did you mean the NPC or the location?"}]
    with patch("src.agent.classify_intent", return_value=intents):
        result = run_agent("something ambiguous", [], test_kb)
    assert "NPC" in result or "location" in result
    assert test_kb.count_entities() == 0


def test_run_agent_write_only_skips_synthesis(test_kb):
    """Write-only operations return brief confirmations without a synthesis LLM call."""
    from src.agent import run_agent
    from src.tools import set_kb
    from unittest.mock import patch
    set_kb(test_kb)
    intents = [{"action": "write", "entity_type": "npc", "name": "Aldric",
                "content": "Aldric is a blacksmith.", "player_known": True}]
    with patch("src.agent.classify_intent", return_value=intents), \
         patch("src.agent.synthesize_response") as mock_synth:
        run_agent("Store Aldric the blacksmith", [], test_kb)
    mock_synth.assert_not_called()
    assert test_kb.count_entities() == 1


def test_run_agent_read_calls_synthesis(test_kb):
    """Read operations pass retrieved data through synthesize_response."""
    from src.agent import run_agent
    from src.tools import set_kb
    from unittest.mock import patch
    test_kb.add_entity("Elara is the mayor.", "npc", "Elara", True)
    set_kb(test_kb)
    intents = [{"action": "search", "query": "mayor"}]
    with patch("src.agent.classify_intent", return_value=intents), \
         patch("src.agent.synthesize_response", return_value="Elara is the mayor.") as mock_synth:
        result = run_agent("Who is the mayor?", [], test_kb)
    mock_synth.assert_called_once()
    assert result == "Elara is the mayor."


def test_run_agent_multi_write_no_synthesis(test_kb):
    """Multiple writes in one message — all execute, no synthesis call."""
    from src.agent import run_agent
    from src.tools import set_kb
    from unittest.mock import patch
    set_kb(test_kb)
    intents = [
        {"action": "write", "entity_type": "location", "name": "Werkington",
         "content": "Werkington is a village.", "player_known": True},
        {"action": "write", "entity_type": "npc", "name": "Thrilliam",
         "content": "Thrilliam lives in Werkington.", "player_known": True},
    ]
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    with patch("src.agent.classify_intent", return_value=intents), \
         patch("src.agent.synthesize_response") as mock_synth:
        run_agent("Thrilliam lives in Werkington", [], test_kb)
    mock_synth.assert_not_called()
    assert test_kb.count_entities() == 2  # Werkington stored, Thrilliam updated


# ---------------------------------------------------------------------------
# Slow: real LLM
# ---------------------------------------------------------------------------

@pytest.mark.slow
def test_classify_search_intent():
    from src.agent import classify_intent
    intents = classify_intent("Tell me about Thrilliam")
    assert isinstance(intents, list) and len(intents) >= 1
    assert intents[0]["action"] == "search"


@pytest.mark.slow
def test_classify_write_intent():
    from src.agent import classify_intent
    intents = classify_intent("Store this NPC: Aldric is a blacksmith")
    assert isinstance(intents, list) and len(intents) >= 1
    assert intents[0]["action"] == "write"
    assert "npc" in intents[0].get("entity_type", "").lower()


@pytest.mark.slow
def test_classify_question_is_not_write():
    """A question about an entity must not produce a write action."""
    from src.agent import classify_intent
    intents = classify_intent("What is Blake's job?")
    actions = [i["action"] for i in intents]
    assert "write" not in actions
    assert "search" in actions


@pytest.mark.slow
def test_run_agent_search_synthesizes(test_kb):
    from src.agent import run_agent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam the Bard, a one-eyed bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    result = run_agent("Tell me about Thrilliam", [], test_kb)
    assert isinstance(result, str)
    assert "Thrilliam" in result or "bard" in result.lower()
    # Should NOT contain raw field labels
    assert "**name**" not in result
    assert "entity_id" not in result.lower()


@pytest.mark.slow
def test_run_agent_write_appends_not_duplicates(test_kb):
    from src.agent import run_agent
    from src.tools import set_kb
    test_kb.add_entity("Thrilliam is a bard.", "npc", "Thrilliam", True)
    set_kb(test_kb)
    run_agent("Thrilliam has one eye", [], test_kb)
    assert test_kb.count_entities() == 1
    entity = test_kb.list_all()[0]
    assert "bard" in entity["content"]
    assert "one eye" in entity["content"]
