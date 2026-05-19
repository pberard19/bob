"""
Configuration module for Bob - D&D Knowledge Agent

Environment variable overrides:
- BOB_MAIN_MODEL       LLM for intent classification (default: llama3.1:8b)
- BOB_EMBEDDING_MODEL  Embedding model (default: nomic-embed-text)
- OLLAMA_HOST          Ollama URL (default: http://localhost:11434)
- BOB_UI_PORT          Gradio port (default: 7860)
- BOB_DATA_DIR         Data directory (default: ./data)
- BOB_STT_MODEL        Whisper model size: tiny/base/small/medium (default: tiny)
- BOB_TTS_VOICE        Piper voice ID (default: en_GB-northern_english_male-medium)
- BOB_TTS_ENABLED      Enable TTS responses: true/false (default: true)
"""

import os
from pathlib import Path


# ============================================================================
# Model Configuration
# ============================================================================

# Main reasoning model
# llama3.1:8b - Best tool-calling support with Ollama
# Options: llama3.1:8b (recommended), mistral:7b-instruct, qwen2.5:14b (no tools)
MAIN_MODEL = os.getenv('BOB_MAIN_MODEL', 'llama3.1:8b')

# Vision model for image processing
VISION_MODEL = os.getenv('BOB_VISION_MODEL', 'qwen2-vl:7b')

# Embedding model for semantic search
EMBEDDING_MODEL = os.getenv('BOB_EMBEDDING_MODEL', 'nomic-embed-text')


# ============================================================================
# API Configuration
# ============================================================================

# Ollama base URL
OLLAMA_BASE_URL = os.getenv('OLLAMA_HOST', 'http://localhost:11434')


# ============================================================================
# UI Configuration
# ============================================================================

def _get_port() -> int:
    """Get UI port from environment or default, with validation."""
    port_str = os.getenv('BOB_UI_PORT', '7860')
    try:
        port = int(port_str)
        if not (1024 <= port <= 65535):
            raise ValueError(f"Port {port} outside valid range (1024-65535)")
        return port
    except ValueError as e:
        if 'invalid literal' in str(e):
            raise ValueError(f"Invalid port value: {port_str}. Must be a number between 1024-65535")
        raise

# UI port
UI_PORT = _get_port()


# ============================================================================
# Storage Configuration
# ============================================================================

def _get_data_dir() -> Path:
    """Get data directory path, ensuring it's absolute."""
    data_dir_str = os.getenv('BOB_DATA_DIR', './data')
    data_dir = Path(data_dir_str)

    # Convert to absolute path
    if not data_dir.is_absolute():
        # Resolve relative to project root
        # Assume config.py is in src/, so project root is one level up
        project_root = Path(__file__).parent.parent
        data_dir = (project_root / data_dir).resolve()

    return data_dir


# Data directory (root for all persistent storage)
DATA_DIR = _get_data_dir()

# Derived paths
CHROMA_DIR = DATA_DIR / "chroma"
IMAGES_DIR = DATA_DIR / "images"
BACKUPS_DIR = DATA_DIR / "backups"
VOICES_DIR = DATA_DIR / "voices"


# ============================================================================
# Voice I/O Configuration (Phase A)
# ============================================================================

# Speech-to-text: Whisper model size via faster-whisper
# Options: tiny (~75MB), base (~145MB), small (~465MB), medium (~1.5GB)
STT_MODEL = os.getenv("BOB_STT_MODEL", "tiny")

# Text-to-speech: Piper voice ID
# Format: {lang_region}-{voice_name}-{quality}
TTS_VOICE = os.getenv("BOB_TTS_VOICE", "en_GB-northern_english_male-medium")

# Whether TTS is enabled by default (can be toggled in UI)
TTS_ENABLED = os.getenv("BOB_TTS_ENABLED", "true").lower() == "true"

# SQLite database path
SQLITE_DB_PATH = DATA_DIR / "campaign.db"


# ============================================================================
# Additional Settings
# ============================================================================

# ChromaDB settings
CHROMA_COLLECTION_NAME = "dnd_knowledge"
CHROMA_DISTANCE_METRIC = "cosine"  # cosine, l2, or ip (inner product)

# Disable ChromaDB telemetry
os.environ['ANONYMIZED_TELEMETRY'] = 'False'

# Search settings
DEFAULT_SEARCH_LIMIT = 5
MAX_SEARCH_LIMIT = 50

# Entity types (enum-like)
ENTITY_TYPES = [
    "npc",
    "location",
    "event",
    "item",
    "lore"
]


# ============================================================================
# Utility Functions
# ============================================================================

def get_config_dict() -> dict:
    """
    Export all configuration as a dictionary.

    Useful for debugging and logging configuration state.

    Returns:
        dict: All configuration values
    """
    return {
        # Models
        'MAIN_MODEL': MAIN_MODEL,
        'VISION_MODEL': VISION_MODEL,
        'EMBEDDING_MODEL': EMBEDDING_MODEL,

        # API
        'OLLAMA_BASE_URL': OLLAMA_BASE_URL,

        # UI
        'UI_PORT': UI_PORT,

        # Storage
        'DATA_DIR': str(DATA_DIR),
        'CHROMA_DIR': str(CHROMA_DIR),
        'IMAGES_DIR': str(IMAGES_DIR),
        'BACKUPS_DIR': str(BACKUPS_DIR),
        'SQLITE_DB_PATH': str(SQLITE_DB_PATH),

        # Additional
        'CHROMA_COLLECTION_NAME': CHROMA_COLLECTION_NAME,
        'DEFAULT_SEARCH_LIMIT': DEFAULT_SEARCH_LIMIT,
        'ENTITY_TYPES': ENTITY_TYPES,
    }


def print_config():
    """Print current configuration (useful for debugging)."""
    print("=" * 60)
    print("Bob Configuration")
    print("=" * 60)

    config_dict = get_config_dict()

    print("\nModels:")
    print(f"  Main LLM:    {config_dict['MAIN_MODEL']}")
    print(f"  Vision:      {config_dict['VISION_MODEL']}")
    print(f"  Embeddings:  {config_dict['EMBEDDING_MODEL']}")

    print("\nAPI:")
    print(f"  Ollama URL:  {config_dict['OLLAMA_BASE_URL']}")

    print("\nUI:")
    print(f"  Port:        {config_dict['UI_PORT']}")

    print("\nStorage:")
    print(f"  Data Dir:    {config_dict['DATA_DIR']}")
    print(f"  ChromaDB:    {config_dict['CHROMA_DIR']}")
    print(f"  SQLite:      {config_dict['SQLITE_DB_PATH']}")

    print("\n" + "=" * 60)


# Alias for compatibility
to_dict = get_config_dict


if __name__ == '__main__':
    # When run directly, print configuration
    print_config()
