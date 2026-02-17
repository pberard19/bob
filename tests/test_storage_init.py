"""
Tests for database initialization (Phase 1.2)

Tests:
- ChromaDB client initializes
- SQLite connection establishes
- Tables are created correctly
- Multiple instances use same data
- Can reinitialize without errors
- Data directory is created if missing
"""

import pytest
import shutil
import sqlite3
from pathlib import Path
import tempfile

@pytest.fixture
def test_kb(tmp_path):
    """Create a KnowledgeBase instance for testing."""
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


def test_import_storage():
    """Test that storage module can be imported."""
    from src import storage
    assert storage is not None


def test_knowledge_base_class_exists():
    """Test that KnowledgeBase class exists."""
    from src.storage import KnowledgeBase
    assert KnowledgeBase is not None


def test_knowledge_base_initialization(tmp_path):
    """Test that KnowledgeBase can be initialized."""
    from src.storage import KnowledgeBase

    kb = KnowledgeBase(data_dir=str(tmp_path))
    assert kb is not None


def test_data_directories_created(tmp_path):
    """Test that data directories are created automatically."""
    from src.storage import KnowledgeBase

    # Directories shouldn't exist yet
    assert not (tmp_path / "chroma").exists()

    # Initialize KB
    kb = KnowledgeBase(data_dir=str(tmp_path))

    # Directories should now exist
    assert tmp_path.exists()
    assert (tmp_path / "chroma").exists()


def test_chromadb_client_initialized(test_kb):
    """Test that ChromaDB client is initialized."""
    # Should have a chroma client
    assert hasattr(test_kb, 'chroma_client')
    assert test_kb.chroma_client is not None


def test_chromadb_collection_created(test_kb):
    """Test that ChromaDB collection is created."""
    # Should have a collection
    assert hasattr(test_kb, 'collection')
    assert test_kb.collection is not None

    # Collection should have correct name
    assert test_kb.collection.name == "dnd_knowledge"


def test_sqlite_connection_established(test_kb):
    """Test that SQLite database is created and connected."""
    # Should have a database connection
    assert hasattr(test_kb, 'db_conn')
    assert test_kb.db_conn is not None

    # Database file should exist
    db_path = test_kb.data_dir / "campaign.db"
    assert db_path.exists()


def test_sqlite_entities_table_created(test_kb):
    """Test that entities table is created in SQLite."""
    cursor = test_kb.db_conn.cursor()

    # Check if entities table exists
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='entities'
    """)

    result = cursor.fetchone()
    assert result is not None
    assert result[0] == 'entities'


def test_sqlite_entities_table_schema(test_kb):
    """Test that entities table has correct schema."""
    cursor = test_kb.db_conn.cursor()

    # Get table info
    cursor.execute("PRAGMA table_info(entities)")
    columns = {row[1]: row[2] for row in cursor.fetchall()}

    # Check required columns exist
    assert 'id' in columns
    assert 'type' in columns
    assert 'name' in columns
    assert 'content' in columns
    assert 'player_known' in columns
    assert 'metadata' in columns
    assert 'created_at' in columns


def test_sqlite_relationships_table_created(test_kb):
    """Test that relationships table is created in SQLite."""
    cursor = test_kb.db_conn.cursor()

    # Check if relationships table exists
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='relationships'
    """)

    result = cursor.fetchone()
    assert result is not None
    assert result[0] == 'relationships'


def test_sqlite_relationships_table_schema(test_kb):
    """Test that relationships table has correct schema."""
    cursor = test_kb.db_conn.cursor()

    # Get table info
    cursor.execute("PRAGMA table_info(relationships)")
    columns = {row[1]: row[2] for row in cursor.fetchall()}

    # Check required columns
    assert 'id' in columns
    assert 'from_id' in columns
    assert 'to_id' in columns
    assert 'relationship_type' in columns
    assert 'created_at' in columns


def test_multiple_instances_same_data(tmp_path):
    """Test that multiple KB instances can access same data."""
    from src.storage import KnowledgeBase

    # Create first instance
    kb1 = KnowledgeBase(data_dir=str(tmp_path))

    # Create second instance
    kb2 = KnowledgeBase(data_dir=str(tmp_path))

    # Both should work
    assert kb1 is not None
    assert kb2 is not None

    # Both should point to same database file
    db_path = tmp_path / "campaign.db"
    assert db_path.exists()


def test_reinitialize_without_errors(tmp_path):
    """Test that we can reinitialize KB without errors."""
    from src.storage import KnowledgeBase

    # Initialize once
    kb1 = KnowledgeBase(data_dir=str(tmp_path))

    # Close it
    kb1.close()

    # Initialize again - should not error
    kb2 = KnowledgeBase(data_dir=str(tmp_path))

    assert kb2 is not None


def test_close_method_exists(test_kb):
    """Test that KB has a close method."""
    assert hasattr(test_kb, 'close')
    assert callable(test_kb.close)


def test_close_connections(test_kb):
    """Test that close properly closes connections."""
    # Should work before closing
    assert test_kb.db_conn is not None

    # Close
    test_kb.close()

    # SQLite connection should be closed (attempting query should fail)
    with pytest.raises(Exception):  # Could be ProgrammingError or similar
        test_kb.db_conn.execute("SELECT 1")


def test_context_manager_support(tmp_path):
    """Test that KB can be used as context manager."""
    from src.storage import KnowledgeBase

    # Should support 'with' statement
    with KnowledgeBase(data_dir=str(tmp_path)) as kb:
        assert kb is not None
        assert kb.db_conn is not None

    # Connection should be closed after context
    with pytest.raises(Exception):
        kb.db_conn.execute("SELECT 1")


def test_data_dir_property(test_kb):
    """Test that KB exposes data_dir as property."""
    assert hasattr(test_kb, 'data_dir')
    assert isinstance(test_kb.data_dir, Path)


def test_chromadb_telemetry_disabled(test_kb):
    """Test that ChromaDB telemetry is disabled."""
    import os
    # Should be set by config
    assert os.getenv('ANONYMIZED_TELEMETRY') == 'False'


def test_chroma_collection_metadata(test_kb):
    """Test that ChromaDB collection has correct metadata."""
    metadata = test_kb.collection.metadata

    # Should use cosine distance
    assert metadata.get('hnsw:space') == 'cosine'


def test_sqlite_foreign_keys_enabled(test_kb):
    """Test that SQLite foreign key constraints are enabled."""
    cursor = test_kb.db_conn.cursor()
    cursor.execute("PRAGMA foreign_keys")
    result = cursor.fetchone()

    # Foreign keys should be ON (1)
    assert result[0] == 1


def test_indices_created(test_kb):
    """Test that database indices are created for performance."""
    cursor = test_kb.db_conn.cursor()

    # Get list of indices
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='index'
    """)

    indices = [row[0] for row in cursor.fetchall()]

    # Should have index on entity type (for filtering)
    assert any('type' in idx.lower() for idx in indices)

    # Should have index on player_known (for filtering)
    assert any('player_known' in idx.lower() for idx in indices)


def test_missing_data_dir_created_automatically():
    """Test that missing data directory is created automatically."""
    # Create a temp path that doesn't exist
    temp_path = Path(tempfile.gettempdir()) / "bob_test_missing" / "data"

    # Ensure it doesn't exist
    if temp_path.exists():
        shutil.rmtree(temp_path.parent)

    try:
        from src.storage import KnowledgeBase

        # Initialize with non-existent path
        kb = KnowledgeBase(data_dir=str(temp_path))

        # Path should now exist
        assert temp_path.exists()
        assert (temp_path / "chroma").exists()

        kb.close()
    finally:
        # Cleanup
        if temp_path.exists():
            shutil.rmtree(temp_path.parent, ignore_errors=True)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
