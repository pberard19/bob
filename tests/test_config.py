"""
Tests for configuration module (Phase 1.1)

Tests:
- Config loads default values
- Config respects environment variables
- Paths resolve correctly
- Invalid config raises appropriate errors
"""

import os
import pytest
from pathlib import Path


def test_import_config():
    """Test that config module can be imported."""
    from src import config
    assert config is not None


def test_default_values():
    """Test that config has sensible defaults."""
    from src import config

    # Model settings
    assert hasattr(config, 'MAIN_MODEL')
    assert isinstance(config.MAIN_MODEL, str)
    assert 'mistral' in config.MAIN_MODEL.lower() or 'llama' in config.MAIN_MODEL.lower()

    assert hasattr(config, 'VISION_MODEL')
    assert isinstance(config.VISION_MODEL, str)

    assert hasattr(config, 'EMBEDDING_MODEL')
    assert isinstance(config.EMBEDDING_MODEL, str)

    # API settings
    assert hasattr(config, 'OLLAMA_BASE_URL')
    assert isinstance(config.OLLAMA_BASE_URL, str)
    assert 'localhost' in config.OLLAMA_BASE_URL or '127.0.0.1' in config.OLLAMA_BASE_URL

    # UI settings
    assert hasattr(config, 'UI_PORT')
    assert isinstance(config.UI_PORT, int)
    assert 1024 <= config.UI_PORT <= 65535  # Valid port range

    # Data paths
    assert hasattr(config, 'DATA_DIR')
    assert isinstance(config.DATA_DIR, Path)


def test_data_dir_is_path_object():
    """Test that DATA_DIR is a Path object for easy manipulation."""
    from src import config

    assert isinstance(config.DATA_DIR, Path)

    # Should be able to construct paths easily
    chroma_path = config.DATA_DIR / "chroma"
    assert isinstance(chroma_path, Path)


def test_derived_paths():
    """Test that config provides derived paths for subdirectories."""
    from src import config

    # Should have paths for subdirectories
    assert hasattr(config, 'CHROMA_DIR')
    assert isinstance(config.CHROMA_DIR, Path)

    assert hasattr(config, 'IMAGES_DIR')
    assert isinstance(config.IMAGES_DIR, Path)

    assert hasattr(config, 'BACKUPS_DIR')
    assert isinstance(config.BACKUPS_DIR, Path)

    # Paths should be relative to DATA_DIR
    assert config.CHROMA_DIR.parent == config.DATA_DIR
    assert config.IMAGES_DIR.parent == config.DATA_DIR
    assert config.BACKUPS_DIR.parent == config.DATA_DIR


def test_sqlite_db_path():
    """Test that config provides path to SQLite database."""
    from src import config

    assert hasattr(config, 'SQLITE_DB_PATH')
    assert isinstance(config.SQLITE_DB_PATH, Path)
    assert config.SQLITE_DB_PATH.suffix == '.db'
    assert config.SQLITE_DB_PATH.parent == config.DATA_DIR


def test_environment_variable_override_port():
    """Test that environment variables can override defaults."""
    from src import config

    # Save original value
    original_port = config.UI_PORT

    # Set environment variable
    os.environ['BOB_UI_PORT'] = '8080'

    # Reload config module to pick up env var
    import importlib
    importlib.reload(config)

    assert config.UI_PORT == 8080

    # Clean up
    del os.environ['BOB_UI_PORT']
    importlib.reload(config)

    # Should be back to original
    assert config.UI_PORT == original_port


def test_environment_variable_override_ollama_url():
    """Test that Ollama URL can be overridden."""
    from src import config

    # Save original
    original_url = config.OLLAMA_BASE_URL

    # Override
    os.environ['OLLAMA_HOST'] = 'http://custom-host:11434'

    import importlib
    importlib.reload(config)

    assert config.OLLAMA_BASE_URL == 'http://custom-host:11434'

    # Clean up
    del os.environ['OLLAMA_HOST']
    importlib.reload(config)
    assert config.OLLAMA_BASE_URL == original_url


def test_environment_variable_override_data_dir():
    """Test that data directory can be overridden."""
    from src import config

    # Save original
    original_dir = config.DATA_DIR

    # Override with custom path
    custom_path = '/tmp/bob-test-data'
    os.environ['BOB_DATA_DIR'] = custom_path

    import importlib
    importlib.reload(config)

    assert config.DATA_DIR == Path(custom_path)

    # Derived paths should also update
    assert config.CHROMA_DIR == Path(custom_path) / "chroma"

    # Clean up
    del os.environ['BOB_DATA_DIR']
    importlib.reload(config)
    assert config.DATA_DIR == original_dir


def test_invalid_port_value():
    """Test that invalid port values are handled."""
    from src import config

    # Try to set invalid port
    os.environ['BOB_UI_PORT'] = 'not-a-number'

    import importlib

    # Should either use default or raise clear error
    try:
        importlib.reload(config)
        # If it doesn't raise, should fall back to default
        assert isinstance(config.UI_PORT, int)
        assert 1024 <= config.UI_PORT <= 65535
    except ValueError as e:
        # Or it should raise a clear error
        assert 'port' in str(e).lower()
    finally:
        # Clean up
        del os.environ['BOB_UI_PORT']
        importlib.reload(config)


def test_config_as_dict():
    """Test that config can be exported as dict for debugging."""
    from src import config

    # Should have a way to see all config values
    assert hasattr(config, 'get_config_dict') or hasattr(config, 'to_dict')

    if hasattr(config, 'get_config_dict'):
        config_dict = config.get_config_dict()
    else:
        config_dict = config.to_dict()

    assert isinstance(config_dict, dict)
    assert 'MAIN_MODEL' in config_dict
    assert 'DATA_DIR' in config_dict
    assert 'UI_PORT' in config_dict


def test_paths_are_absolute():
    """Test that all paths are absolute (no relative paths)."""
    from src import config

    assert config.DATA_DIR.is_absolute()
    assert config.CHROMA_DIR.is_absolute()
    assert config.SQLITE_DB_PATH.is_absolute()


def test_model_settings_valid():
    """Test that model names are valid formats."""
    from src import config

    # Main model should have : separator (e.g., qwen2.5:14b)
    assert ':' in config.MAIN_MODEL or config.MAIN_MODEL.count('-') > 0

    # Vision model
    assert ':' in config.VISION_MODEL or config.VISION_MODEL.count('-') > 0

    # Embedding model
    assert isinstance(config.EMBEDDING_MODEL, str)
    assert len(config.EMBEDDING_MODEL) > 0


def test_config_documentation():
    """Test that config values are documented."""
    from src import config

    # Module should have docstring
    assert config.__doc__ is not None
    assert len(config.__doc__) > 0


if __name__ == '__main__':
    # Allow running tests directly
    pytest.main([__file__, '-v'])
