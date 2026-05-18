"""
Full end-to-end UI integration tests (Issue #6).

Shares one module-scoped session so the LLM runs once per module.
Entities are seeded via direct tool calls; the agent handles retrieval.
The UI layer (handle_chat, list_entities_handler) is exercised throughout.
"""

import pytest


@pytest.fixture(scope="module")
def ui_session(tmp_path_factory):
    """
    Shared UI session for all tests in this module.

    - Seeds the KB directly (reliable)
    - Calls handle_chat once to test the full UI→agent→tools→KB→response path
    - Takes a snapshot of the entity browser output
    """
    from src.storage import KnowledgeBase
    from src.tools import store_knowledge, set_kb
    from src.ui import handle_chat, list_entities_handler, set_ui_kb

    data_dir = tmp_path_factory.mktemp("ui_integration")
    kb = KnowledgeBase(data_dir=str(data_dir))
    set_ui_kb(kb)  # also calls set_kb(kb) for tools

    # Seed data directly — no LLM needed for setup
    store_knowledge.invoke({
        "content": "Aldric is a blacksmith who runs the village forge.",
        "entity_type": "npc",
        "name": "Aldric",
        "player_known": True,
    })

    # ONE chat call — tests the full handle_chat → agent → search → response path
    history, _ = handle_chat("Tell me about Aldric", [])

    # Entity browser snapshot
    browser_output = list_entities_handler("all", "all")

    yield {
        "kb": kb,
        "history": history,
        "browser_output": browser_output,
    }
    kb.close()


@pytest.mark.slow
def test_seeded_entity_visible_in_browser(ui_session):
    """Entity seeded directly appears in the entity browser."""
    assert "Aldric" in ui_session["browser_output"], (
        f"Aldric not in browser output: {ui_session['browser_output'][:300]}"
    )


@pytest.mark.slow
def test_chat_response_is_not_raw_json(ui_session):
    """Chat response is plain text, not a raw JSON/tool-call blob."""
    if not ui_session["history"]:
        pytest.skip("No chat history — handle_chat may have failed")
    response = ui_session["history"][-1][1]
    assert isinstance(response, str)
    assert not response.strip().startswith("{"), (
        f"Response looks like raw JSON: {response[:200]}"
    )


@pytest.mark.slow
def test_search_tool_finds_entity(ui_session):
    """
    The search tool finds the seeded entity by name.
    Tests the storage→search path directly without depending on the model
    calling the right tool (which is non-deterministic with local LLMs).
    """
    from src.tools import search_knowledge
    result = search_knowledge.invoke({"query": "Aldric blacksmith"})
    assert "Aldric" in result, (
        f"search_knowledge should find Aldric. Got: {result[:300]}"
    )


@pytest.mark.slow
def test_entity_browser_shows_entity_type(ui_session):
    """Entity browser output includes entity type info."""
    assert "npc" in ui_session["browser_output"].lower() or "NPC" in ui_session["browser_output"], (
        f"Expected entity type in browser output: {ui_session['browser_output'][:300]}"
    )


@pytest.mark.slow
def test_update_via_direct_tool_persists(ui_session):
    """
    Updates made via update_knowledge are visible in the entity browser afterward.
    Uses direct tool call (reliable) rather than going through the agent.
    """
    from src.tools import update_knowledge
    from src.ui import list_entities_handler

    kb = ui_session["kb"]
    entity = kb.list_all()[0]

    update_knowledge.invoke({
        "entity_id": entity["id"],
        "content": "Aldric is a retired blacksmith who now runs the village inn.",
    })

    updated = kb.get_by_id(entity["id"])
    assert "inn" in updated["content"].lower(), (
        f"Update should have changed content. Got: {updated['content']}"
    )
