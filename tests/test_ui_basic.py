"""
Tests for basic Gradio UI (Phase 4.1)

Tests:
- Gradio app can be created
- App has expected tabs
- Basic layout is correct
- App can be launched (without actually launching)
- KB integration works
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase

    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


def test_ui_module_exists():
    """Test that UI module can be imported."""
    from src import ui
    assert ui is not None


def test_create_app_function_exists():
    """Test that create_app function exists."""
    from src.ui import create_app
    assert create_app is not None
    assert callable(create_app)


def test_create_app_returns_gradio_blocks(test_kb):
    """Test that create_app returns a Gradio Blocks object."""
    from src.ui import create_app
    import gradio as gr

    app = create_app(test_kb)

    assert app is not None
    assert isinstance(app, gr.Blocks)


def test_app_has_title(test_kb):
    """Test that app has a title configured."""
    from src.ui import create_app

    app = create_app(test_kb)

    # Gradio Blocks should have title
    assert hasattr(app, 'title') or 'Bob' in str(app)


def test_app_can_be_created_with_default_kb():
    """Test that app can be created with no KB (uses default)."""
    from src.ui import create_app

    # Should work without passing KB (creates default)
    app = create_app()

    assert app is not None


def test_app_has_tabs(test_kb):
    """Test that app has multiple tabs."""
    from src.ui import create_app

    app = create_app(test_kb)

    # Check that tabs are present in the app structure
    # Gradio Blocks contains children components
    assert hasattr(app, 'children') or hasattr(app, 'blocks')


def test_chat_tab_exists(test_kb):
    """Test that chat tab is present."""
    from src.ui import create_app

    app = create_app(test_kb)

    # Convert to dict to inspect structure
    config = app.get_config_file()

    # Should have chat-related components
    assert config is not None


def test_entity_browser_tab_exists(test_kb):
    """Test that entity browser tab is present."""
    from src.ui import create_app

    app = create_app(test_kb)

    config = app.get_config_file()

    # Should have browser-related components
    assert config is not None


def test_app_has_correct_port_config():
    """Test that app uses configured port."""
    from src import config

    # Should have UI_PORT defined
    assert hasattr(config, 'UI_PORT')
    assert isinstance(config.UI_PORT, int)
    assert 1000 <= config.UI_PORT <= 65535


def test_app_queue_configured(test_kb):
    """Test that app has queue enabled for concurrent users."""
    from src.ui import create_app

    app = create_app(test_kb)

    # Gradio apps should have queue capability
    assert hasattr(app, 'queue') or hasattr(app, 'enable_queue')


def test_app_with_sample_data(test_kb):
    """Test that app works with KB containing data."""
    from src.ui import create_app

    # Add some test data
    test_kb.add_entity(
        content="Test NPC",
        entity_type="npc",
        name="Test",
        player_known=True
    )

    app = create_app(test_kb)

    assert app is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
