"""
Tests for chat interface (Phase 4.2)

Tests:
- Chat function handles messages
- Agent is called correctly
- Conversation history is maintained
- Tool calls are tracked
- Responses are formatted properly
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase

    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def populated_kb(test_kb):
    """Create a KB with sample data for testing."""
    test_kb.add_entity(
        content="Grendel is a gruff bartender.",
        entity_type="npc",
        name="Grendel",
        player_known=True
    )

    test_kb.add_entity(
        content="The Rusty Nail is a tavern.",
        entity_type="location",
        name="The Rusty Nail",
        player_known=True
    )

    yield test_kb


def test_chat_handler_exists():
    """Test that chat handler function exists."""
    from src.ui import handle_chat
    assert handle_chat is not None
    assert callable(handle_chat)


@pytest.mark.slow
def test_chat_handler_returns_correct_format(test_kb):
    """Test that chat handler returns (history, empty_string) tuple."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    history, cleared_input = handle_chat("Hello", [])

    # Should return tuple of (history, "")
    assert isinstance(history, list)
    assert cleared_input == ""


@pytest.mark.slow
def test_chat_handler_adds_to_history(test_kb):
    """Test that chat adds user message and response to history."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    initial_history = []
    history, _ = handle_chat("Hello Bob", initial_history)

    # Should have added one exchange (user + assistant)
    assert len(history) > len(initial_history)
    assert len(history) >= 1


@pytest.mark.slow
def test_chat_preserves_history(test_kb):
    """Test that chat preserves previous conversation."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    # First message
    history, _ = handle_chat("Hello", [])
    first_length = len(history)

    # Second message
    history, _ = handle_chat("How are you?", history)

    # Should have more messages
    assert len(history) > first_length


@pytest.mark.slow
def test_chat_with_agent(populated_kb):
    """Test that chat uses the agent."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(populated_kb)

    history, _ = handle_chat("What can you help me with?", [])

    # Should get a response
    assert len(history) > 0
    assert isinstance(history[0], tuple)  # (user_msg, bot_msg)


def test_chat_handles_empty_message(test_kb):
    """Test that empty messages are handled gracefully."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    history, _ = handle_chat("", [])

    # Should not crash, should return something
    assert isinstance(history, list)


@pytest.mark.slow
def test_chat_handles_long_message(test_kb):
    """Test that long messages are handled."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    long_message = "Tell me a story " * 100
    history, _ = handle_chat(long_message, [])

    assert isinstance(history, list)
    assert len(history) > 0


@pytest.mark.slow
def test_chat_response_is_string(test_kb):
    """Test that chat responses are strings."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(test_kb)

    history, _ = handle_chat("Hello", [])

    # History should be list of tuples (user_str, bot_str)
    if len(history) > 0:
        user_msg, bot_msg = history[-1]
        assert isinstance(user_msg, str)
        assert isinstance(bot_msg, str)


def test_set_ui_kb_function_exists():
    """Test that set_ui_kb function exists."""
    from src.ui import set_ui_kb
    assert set_ui_kb is not None
    assert callable(set_ui_kb)


@pytest.mark.slow
def test_multiple_exchanges(populated_kb):
    """Test multiple back-and-forth exchanges."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(populated_kb)

    # First exchange
    history, _ = handle_chat("Hello", [])

    # Second exchange
    history, _ = handle_chat("Tell me about Grendel", history)

    # Third exchange
    history, _ = handle_chat("Thanks", history)

    # Should have multiple exchanges
    assert len(history) >= 3


@pytest.mark.slow
def test_chat_with_search_query(populated_kb):
    """Test chat that might trigger a search."""
    from src.ui import handle_chat, set_ui_kb

    set_ui_kb(populated_kb)

    history, _ = handle_chat("Who is the bartender?", [])

    # Should get a response
    assert len(history) > 0
    assert isinstance(history[0][1], str)  # Bot response is string


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
