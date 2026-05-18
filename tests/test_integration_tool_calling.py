"""
Integration tests for agent tool calling.

All tests share one module-scoped session. Entities are stored via direct tool
calls (reliable) so we're not at the mercy of the LLM calling tools on the right
phrase. The agent is then used for retrieval — which is what we actually want
to test: given data in the KB, does the agent find and present it correctly?

One LLM call per module run instead of one per test.
"""

import pytest


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    """
    Shared session for all tests in this module.

    - Stores 2 entities directly via tools (fast, reliable)
    - Runs ONE agent retrieval to test the full agent→tools→KB path
    """
    from src.storage import KnowledgeBase
    from src.agent import create_agent
    from src.tools import store_knowledge, set_kb
    from langchain_core.messages import HumanMessage

    data_dir = tmp_path_factory.mktemp("integration")
    kb = KnowledgeBase(data_dir=str(data_dir))
    agent = create_agent(kb)  # also calls set_kb(kb)

    # Store entities directly — avoids LLM non-determinism in setup
    store_knowledge.invoke({
        "content": "Elara Brightwind is the mayor of Silverwood.",
        "entity_type": "npc",
        "name": "Elara Brightwind",
        "player_known": True,
    })
    store_knowledge.invoke({
        "content": "Silverwood is a quiet town nestled in the hills.",
        "entity_type": "location",
        "name": "Silverwood",
        "player_known": True,
    })

    # ONE agent retrieval — tests the agent→search→response path
    r_retrieval = agent.invoke({
        "messages": [HumanMessage(content="Who is the mayor?")]
    })

    yield {
        "kb": kb,
        "agent": agent,
        "r_retrieval": r_retrieval,
    }
    kb.close()


@pytest.mark.slow
def test_entities_stored_in_kb(session):
    """Both entities were stored and are readable from the KB."""
    all_entities = session["kb"].list_all()
    names = [e["name"] for e in all_entities]
    assert any("Elara" in n for n in names), f"Elara missing. Got: {names}"
    assert any("Silverwood" in n for n in names), f"Silverwood missing. Got: {names}"


@pytest.mark.slow
def test_npc_and_location_both_stored(session):
    """Both entity types are present."""
    types = {e["type"] for e in session["kb"].list_all()}
    assert "npc" in types
    assert "location" in types


@pytest.mark.slow
def test_agent_retrieval_mentions_entity(session):
    """Agent response to 'Who is the mayor?' contains relevant info."""
    from langchain_core.messages import AIMessage, ToolMessage

    all_msgs = session["r_retrieval"]["messages"]
    full_text = ""
    for msg in all_msgs:
        if isinstance(msg, (AIMessage, ToolMessage)):
            content = msg.content if isinstance(msg.content, str) else ""
            full_text += content

    assert "Elara" in full_text or "mayor" in full_text.lower(), (
        f"Expected Elara or mayor in agent output. Got:\n{full_text[:500]}"
    )


@pytest.mark.slow
def test_agent_retrieval_not_empty(session):
    """Agent produced some response."""
    all_msgs = session["r_retrieval"]["messages"]
    assert len(all_msgs) > 1, "Agent should have produced more than one message"


@pytest.mark.slow
def test_search_finds_stored_npc(session):
    """Direct search (not via agent) finds the NPC."""
    from src.tools import search_knowledge
    result = search_knowledge.invoke({"query": "mayor"})
    assert "Elara" in result or "mayor" in result.lower()
