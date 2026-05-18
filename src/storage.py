"""
Storage module for Bob - D&D Knowledge Agent

This module handles all data persistence:
- ChromaDB for vector embeddings and semantic search
- SQLite for structured data and relationships
- File system for images and backups

Main class: KnowledgeBase
- Manages both databases
- Provides unified interface for data operations
- Handles initialization and cleanup
"""

import sqlite3
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

import chromadb
from chromadb.config import Settings

# Handle imports whether run as module or script
try:
    from src import config
except ImportError:
    import config


class KnowledgeBase:
    """
    Unified interface to campaign knowledge storage.

    Manages both ChromaDB (for semantic search) and SQLite (for structured data).

    Usage:
        # Create instance
        kb = KnowledgeBase()

        # Or with custom path
        kb = KnowledgeBase(data_dir="/path/to/data")

        # Use as context manager (auto-closes)
        with KnowledgeBase() as kb:
            # ... use kb ...
            pass
    """

    def __init__(self, data_dir: Optional[str] = None):
        """
        Initialize the knowledge base.

        Args:
            data_dir: Path to data directory. If None, uses config.DATA_DIR
        """
        # Set data directory
        if data_dir is None:
            self.data_dir = config.DATA_DIR
        else:
            self.data_dir = Path(data_dir).resolve()

        # Create directories if they don't exist
        self._create_directories()

        # Initialize ChromaDB
        self.chroma_client = self._init_chromadb()
        self.collection = self._get_or_create_collection()

        # Initialize SQLite
        self.db_conn = self._init_sqlite()
        self._create_tables()
        self._create_indices()

    def _create_directories(self):
        """Create necessary directories if they don't exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "chroma").mkdir(exist_ok=True)
        (self.data_dir / "images").mkdir(exist_ok=True)
        (self.data_dir / "backups").mkdir(exist_ok=True)

    def _init_chromadb(self) -> chromadb.ClientAPI:
        """
        Initialize ChromaDB client.

        Returns:
            ChromaDB client instance
        """
        chroma_path = self.data_dir / "chroma"

        # Create persistent client with telemetry disabled
        client = chromadb.PersistentClient(
            path=str(chroma_path),
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )

        return client

    def _get_or_create_collection(self) -> chromadb.Collection:
        """
        Get or create the ChromaDB collection.

        Returns:
            ChromaDB collection instance
        """
        collection = self.chroma_client.get_or_create_collection(
            name=config.CHROMA_COLLECTION_NAME,
            metadata={
                "hnsw:space": config.CHROMA_DISTANCE_METRIC
            }
        )

        return collection

    def _init_sqlite(self) -> sqlite3.Connection:
        """
        Initialize SQLite database connection.

        Returns:
            SQLite connection instance
        """
        db_path = self.data_dir / "campaign.db"

        # Create connection
        conn = sqlite3.connect(
            str(db_path),
            check_same_thread=False  # Allow use from multiple threads
        )

        # Enable foreign keys
        conn.execute("PRAGMA foreign_keys = ON")

        # Use row factory for dict-like access
        conn.row_factory = sqlite3.Row

        return conn

    def _create_tables(self):
        """Create SQLite tables if they don't exist."""
        cursor = self.db_conn.cursor()

        # Entities table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                name TEXT NOT NULL,
                content TEXT NOT NULL,
                player_known BOOLEAN NOT NULL DEFAULT 1,
                metadata TEXT,  -- JSON
                image_path TEXT,  -- relative path under data/images/
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Relationships table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_id TEXT NOT NULL,
                to_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (from_id) REFERENCES entities(id) ON DELETE CASCADE,
                FOREIGN KEY (to_id) REFERENCES entities(id) ON DELETE CASCADE,
                UNIQUE(from_id, to_id, relationship_type)
            )
        """)

        self.db_conn.commit()

    def _create_indices(self):
        """Create database indices for performance."""
        cursor = self.db_conn.cursor()

        # Index on entity type (for filtering by type)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entities_type
            ON entities(type)
        """)

        # Index on player_known (for filtering secrets)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entities_player_known
            ON entities(player_known)
        """)

        # Index on entity name (for quick lookups)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entities_name
            ON entities(name)
        """)

        # Composite index for common queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entities_type_player_known
            ON entities(type, player_known)
        """)

        # Index on relationship from_id (for traversal)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_relationships_from_id
            ON relationships(from_id)
        """)

        # Index on relationship to_id (for reverse traversal)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_relationships_to_id
            ON relationships(to_id)
        """)

        self.db_conn.commit()

    def close(self):
        """Close database connections and cleanup resources."""
        # Close SQLite connection
        if hasattr(self, 'db_conn') and self.db_conn:
            try:
                # Commit any pending transactions
                self.db_conn.commit()
            except Exception:
                pass

            try:
                # Close the connection
                self.db_conn.close()
            except Exception:
                pass

            # Clear reference
            self.db_conn = None

        # Clear ChromaDB references
        if hasattr(self, 'chroma_client'):
            self.chroma_client = None

        if hasattr(self, 'collection'):
            self.collection = None

        # Force garbage collection to help release file handles
        import gc
        gc.collect()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close connections."""
        self.close()
        return False  # Don't suppress exceptions

    def __del__(self):
        """Destructor - ensure connections are closed."""
        try:
            self.close()
        except Exception:
            pass

    # ========================================================================
    # Entity Storage (Write Operations)
    # ========================================================================

    def add_entity(
        self,
        content: str,
        entity_type: str,
        name: str,
        player_known: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Add a new entity to the knowledge base.

        Stores the entity in both ChromaDB (with embedding) and SQLite
        (with structured data).

        Args:
            content: Full text description of the entity
            entity_type: Type of entity (npc, location, event, item, lore)
            name: Short name/title of the entity
            player_known: Whether players know about this (default: True)
            metadata: Optional dict of additional structured data

        Returns:
            str: The entity ID

        Raises:
            ValueError: If validation fails (invalid type, empty content, etc.)
        """
        # Validate inputs
        self._validate_entity_input(content, entity_type, name)

        # Generate unique ID
        entity_id = self._generate_entity_id(entity_type)

        # Generate embedding for the content
        embedding = self._generate_embedding(content)

        # Prepare metadata for ChromaDB
        chroma_metadata = {
            'type': entity_type,
            'name': name,
            'player_known': player_known
        }

        # Store in ChromaDB
        self.collection.add(
            ids=[entity_id],
            documents=[content],
            embeddings=[embedding],
            metadatas=[chroma_metadata]
        )

        # Prepare metadata for SQLite (JSON string)
        metadata_json = json.dumps(metadata) if metadata else None

        # Store in SQLite
        cursor = self.db_conn.cursor()
        cursor.execute("""
            INSERT INTO entities (id, type, name, content, player_known, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (entity_id, entity_type, name, content, player_known, metadata_json))

        self.db_conn.commit()

        return entity_id

    def update_entity(
        self,
        entity_id: str,
        content: Optional[str] = None,
        name: Optional[str] = None,
        player_known: Optional[bool] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Update an existing entity in both SQLite and ChromaDB.

        Only provided fields are changed; omitted fields keep their current values.
        If content changes, the ChromaDB embedding is regenerated.

        Args:
            entity_id: ID of the entity to update
            content: New description (re-embeds if provided)
            name: New name
            player_known: New visibility flag
            metadata: New metadata dict (replaces existing)

        Raises:
            ValueError: If entity_id does not exist
        """
        existing = self.get_by_id(entity_id)
        if not existing:
            raise ValueError(f"Entity '{entity_id}' not found")

        new_content = content if content is not None else existing['content']
        new_name = name if name is not None else existing['name']
        new_player_known = player_known if player_known is not None else existing['player_known']
        new_metadata = metadata if metadata is not None else existing.get('metadata')

        # Update SQLite
        metadata_json = json.dumps(new_metadata) if new_metadata else None
        cursor = self.db_conn.cursor()
        cursor.execute("""
            UPDATE entities
            SET content=?, name=?, player_known=?, metadata=?, updated_at=?
            WHERE id=?
        """, (new_content, new_name, new_player_known, metadata_json,
              datetime.now().isoformat(), entity_id))
        self.db_conn.commit()

        # Update ChromaDB (regenerate embedding if content changed)
        embedding = self._generate_embedding(new_content)
        self.collection.update(
            ids=[entity_id],
            documents=[new_content],
            embeddings=[embedding],
            metadatas=[{
                'type': existing['type'],
                'name': new_name,
                'player_known': new_player_known
            }]
        )

    def set_image_path(self, entity_id: str, image_path: str) -> None:
        """
        Associate an image file with an entity.

        Args:
            entity_id: Entity to update
            image_path: Path relative to data/images/ (e.g. 'npc_abc123.png')

        Raises:
            ValueError: If entity not found
        """
        if not self.get_by_id(entity_id):
            raise ValueError(f"Entity '{entity_id}' not found")
        cursor = self.db_conn.cursor()
        cursor.execute(
            "UPDATE entities SET image_path=?, updated_at=? WHERE id=?",
            (image_path, datetime.now().isoformat(), entity_id)
        )
        self.db_conn.commit()

    def get_image_path(self, entity_id: str) -> Optional[str]:
        """
        Return the image path for an entity, or None if not set.

        Args:
            entity_id: Entity to look up

        Returns:
            Relative image path or None
        """
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT image_path FROM entities WHERE id=?", (entity_id,))
        row = cursor.fetchone()
        if row is None:
            return None
        return row['image_path']

    def _validate_entity_input(self, content: str, entity_type: str, name: str):
        """
        Validate entity input parameters.

        Args:
            content: Entity content
            entity_type: Entity type
            name: Entity name

        Raises:
            ValueError: If validation fails
        """
        # Check content
        if not content or not content.strip():
            raise ValueError("Content cannot be empty")

        # Check name
        if not name or not name.strip():
            raise ValueError("Name cannot be empty")

        # Check entity type
        if entity_type not in config.ENTITY_TYPES:
            raise ValueError(
                f"Invalid entity_type: {entity_type}. "
                f"Must be one of: {', '.join(config.ENTITY_TYPES)}"
            )

    def _generate_entity_id(self, entity_type: str) -> str:
        """
        Generate a unique entity ID.

        Format: {entity_type}_{uuid}

        Args:
            entity_type: The type of entity

        Returns:
            str: Unique entity ID
        """
        import uuid
        unique_id = str(uuid.uuid4())
        return f"{entity_type}_{unique_id}"

    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for text using Ollama.

        Args:
            text: Text to embed

        Returns:
            List[float]: Embedding vector
        """
        import requests

        # Use Ollama embeddings API
        url = f"{config.OLLAMA_BASE_URL}/api/embeddings"

        payload = {
            "model": config.EMBEDDING_MODEL,
            "prompt": text
        }

        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()

            data = response.json()
            embedding = data.get('embedding')

            if not embedding:
                raise ValueError("No embedding returned from Ollama")

            return embedding

        except requests.exceptions.RequestException as e:
            # If Ollama is not available, raise clear error
            raise RuntimeError(
                f"Failed to generate embedding. Is Ollama running? "
                f"Error: {str(e)}"
            )

    def count_entities(self) -> int:
        """
        Count total number of entities in the knowledge base.

        Returns:
            int: Number of entities
        """
        cursor = self.db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM entities")
        count = cursor.fetchone()[0]
        return count

    # ========================================================================
    # Entity Retrieval (Read Operations)
    # ========================================================================

    def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = None
    ) -> List[Dict[str, Any]]:
        """
        Search for entities using semantic similarity.

        Args:
            query: Search query text (empty string returns all)
            filters: Optional filters:
                - type: Entity type(s) - string or list of strings
                - player_known: Boolean to filter by player knowledge
            limit: Maximum number of results (default: config.DEFAULT_SEARCH_LIMIT)

        Returns:
            List[Dict]: List of matching entities with all fields
        """
        if limit is None:
            limit = config.DEFAULT_SEARCH_LIMIT

        # Build ChromaDB where clause from filters
        where_clause = self._build_chroma_filter(filters)

        # Perform semantic search
        if query and query.strip():
            # Generate embedding for the query using Ollama
            query_embedding = self._generate_embedding(query)

            # Query with semantic search using embedding
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas']
            )
        else:
            # No query - just get entities (filtered)
            results = self.collection.get(
                limit=limit,
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas']
            )

        # Extract IDs from results
        if query and query.strip():
            # query() returns nested structure
            entity_ids = results['ids'][0] if results['ids'] else []
        else:
            # get() returns flat structure
            entity_ids = results['ids'] if results['ids'] else []

        # Fetch full entity data from SQLite
        entities = []
        for entity_id in entity_ids:
            entity = self.get_by_id(entity_id)
            if entity:
                entities.append(entity)

        return entities

    def get_by_id(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a specific entity by ID.

        Args:
            entity_id: The entity ID

        Returns:
            Dict with entity data, or None if not found
        """
        cursor = self.db_conn.cursor()
        cursor.execute("""
            SELECT id, type, name, content, player_known, metadata, created_at, updated_at
            FROM entities
            WHERE id = ?
        """, (entity_id,))

        row = cursor.fetchone()

        if row is None:
            return None

        # Convert row to dict
        entity = dict(row)

        # Parse metadata JSON
        if entity['metadata']:
            entity['metadata'] = json.loads(entity['metadata'])

        return entity

    def list_all(
        self,
        entity_type: Optional[str] = None,
        player_known: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        """
        List all entities, optionally filtered by type or player_known.

        Args:
            entity_type: Optional filter by entity type
            player_known: Optional filter by player knowledge

        Returns:
            List[Dict]: All matching entities
        """
        cursor = self.db_conn.cursor()

        # Build query
        query = "SELECT id, type, name, content, player_known, metadata, created_at, updated_at FROM entities"
        params = []
        conditions = []

        if entity_type:
            conditions.append("type = ?")
            params.append(entity_type)

        if player_known is not None:
            conditions.append("player_known = ?")
            params.append(player_known)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY created_at DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        # Convert to list of dicts
        entities = []
        for row in rows:
            entity = dict(row)
            # Parse metadata
            if entity['metadata']:
                entity['metadata'] = json.loads(entity['metadata'])
            entities.append(entity)

        return entities

    def _build_chroma_filter(self, filters: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        Build ChromaDB where clause from filter dict.

        Args:
            filters: Filter dictionary

        Returns:
            ChromaDB where clause or None
        """
        if not filters:
            return None

        conditions = []

        # Handle entity type filter
        if 'type' in filters:
            type_filter = filters['type']
            if isinstance(type_filter, list):
                # Multiple types
                conditions.append({'type': {'$in': type_filter}})
            else:
                # Single type
                conditions.append({'type': type_filter})

        # Handle player_known filter
        if 'player_known' in filters:
            conditions.append({'player_known': filters['player_known']})

        # If no conditions, return None
        if not conditions:
            return None

        # If only one condition, return it directly
        if len(conditions) == 1:
            return conditions[0]

        # Multiple conditions - use $and operator
        return {'$and': conditions}

    # ========================================================================
    # Relationships
    # ========================================================================

    def add_relationship(
        self,
        from_id: str,
        to_id: str,
        relationship_type: str
    ) -> int:
        """
        Add a relationship between two entities.

        Args:
            from_id: Source entity ID
            to_id: Target entity ID
            relationship_type: Type of relationship (e.g., 'parent_of', 'works_at')

        Returns:
            int: The relationship ID

        Raises:
            ValueError: If entity IDs are invalid or relationship_type is empty
        """
        # Validate inputs
        if not relationship_type or not relationship_type.strip():
            raise ValueError("Relationship type cannot be empty")

        # Validate that entities exist
        if not self.get_by_id(from_id):
            raise ValueError(f"Invalid from_id: Entity '{from_id}' does not exist")

        if not self.get_by_id(to_id):
            raise ValueError(f"Invalid to_id: Entity '{to_id}' does not exist")

        # Insert relationship
        cursor = self.db_conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO relationships (from_id, to_id, relationship_type)
                VALUES (?, ?, ?)
            """, (from_id, to_id, relationship_type))

            self.db_conn.commit()

            # Return the relationship ID
            return cursor.lastrowid

        except sqlite3.IntegrityError:
            # Duplicate relationship (UNIQUE constraint)
            # Return existing relationship ID
            cursor.execute("""
                SELECT id FROM relationships
                WHERE from_id = ? AND to_id = ? AND relationship_type = ?
            """, (from_id, to_id, relationship_type))
            row = cursor.fetchone()
            return row[0] if row else None

    def get_relationships(
        self,
        entity_id: str,
        direction: str = "outbound",
        relationship_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get relationships for an entity.

        Args:
            entity_id: The entity ID
            direction: Direction of relationships:
                - "outbound": entity -> others
                - "inbound": others -> entity
                - "both": all relationships
            relationship_type: Optional filter by relationship type

        Returns:
            List[Dict]: List of relationships with entity details
        """
        cursor = self.db_conn.cursor()

        # Build query based on direction
        if direction == "outbound":
            query = """
                SELECT r.id, r.from_id, r.to_id, r.relationship_type, r.created_at
                FROM relationships r
                WHERE r.from_id = ?
            """
            params = [entity_id]
        elif direction == "inbound":
            query = """
                SELECT r.id, r.from_id, r.to_id, r.relationship_type, r.created_at
                FROM relationships r
                WHERE r.to_id = ?
            """
            params = [entity_id]
        elif direction == "both":
            query = """
                SELECT r.id, r.from_id, r.to_id, r.relationship_type, r.created_at
                FROM relationships r
                WHERE r.from_id = ? OR r.to_id = ?
            """
            params = [entity_id, entity_id]
        else:
            raise ValueError(f"Invalid direction: {direction}. Must be 'outbound', 'inbound', or 'both'")

        # Add relationship type filter if specified
        if relationship_type:
            query += " AND r.relationship_type = ?"
            params.append(relationship_type)

        query += " ORDER BY r.created_at DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        # Convert to list of dicts with entity details
        relationships = []
        for row in rows:
            rel = dict(row)

            # Add related entity details
            if direction == "outbound" or (direction == "both" and rel['from_id'] == entity_id):
                # Get the "to" entity
                to_entity = self.get_by_id(rel['to_id'])
                if to_entity:
                    rel['to_entity'] = {
                        'id': to_entity['id'],
                        'type': to_entity['type'],
                        'name': to_entity['name'],
                        'content': to_entity['content']
                    }

            if direction == "inbound" or (direction == "both" and rel['to_id'] == entity_id):
                # Get the "from" entity
                from_entity = self.get_by_id(rel['from_id'])
                if from_entity:
                    rel['from_entity'] = {
                        'id': from_entity['id'],
                        'type': from_entity['type'],
                        'name': from_entity['name'],
                        'content': from_entity['content']
                    }

            relationships.append(rel)

        return relationships

    def delete_relationship(self, relationship_id: int):
        """
        Delete a relationship by ID.

        Args:
            relationship_id: The relationship ID to delete
        """
        cursor = self.db_conn.cursor()
        cursor.execute("DELETE FROM relationships WHERE id = ?", (relationship_id,))
        self.db_conn.commit()

    def delete_entity(self, entity_id: str):
        """
        Delete an entity and all its relationships.

        Args:
            entity_id: The entity ID to delete
        """
        cursor = self.db_conn.cursor()

        # Delete from ChromaDB
        try:
            self.collection.delete(ids=[entity_id])
        except Exception:
            # Entity might not be in ChromaDB
            pass

        # Delete from SQLite (relationships will CASCADE delete)
        cursor.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
        self.db_conn.commit()

    # ========================================================================
    # Backup & Export
    # ========================================================================

    def export_to_json(self) -> Dict[str, Any]:
        """
        Export entire knowledge base to a JSON-serializable dict.

        Returns:
            Dict containing all entities and relationships
        """
        from datetime import datetime

        # Export all entities
        cursor = self.db_conn.cursor()
        cursor.execute("""
            SELECT id, type, name, content, player_known, metadata, created_at, updated_at
            FROM entities
            ORDER BY created_at
        """)

        entities = []
        for row in cursor.fetchall():
            entity = dict(row)
            # Parse metadata JSON
            if entity['metadata']:
                entity['metadata'] = json.loads(entity['metadata'])
            entities.append(entity)

        # Export all relationships
        cursor.execute("""
            SELECT id, from_id, to_id, relationship_type, created_at
            FROM relationships
            ORDER BY created_at
        """)

        relationships = []
        for row in cursor.fetchall():
            relationships.append(dict(row))

        # Create export data
        export_data = {
            'version': '1.0',
            'exported_at': datetime.now().isoformat(),
            'entity_count': len(entities),
            'relationship_count': len(relationships),
            'entities': entities,
            'relationships': relationships
        }

        return export_data

    def import_from_json(
        self,
        data: Dict[str, Any],
        mode: str = 'skip'
    ) -> Dict[str, Any]:
        """
        Import knowledge base from JSON data.

        Args:
            data: Export data from export_to_json()
            mode: Import mode:
                - 'skip': Skip entities that already exist (by ID)
                - 'replace': Replace existing entities

        Returns:
            Dict with import statistics
        """
        # Validate version (warn if different, but don't block)
        if data.get('version') != '1.0':
            import warnings
            warnings.warn(f"Import data version {data.get('version')} may not be fully compatible")

        entities_imported = 0
        entities_skipped = 0
        relationships_imported = 0

        # Import entities
        for entity_data in data.get('entities', []):
            entity_id = entity_data['id']

            # Check if entity already exists
            existing = self.get_by_id(entity_id)

            if existing and mode == 'skip':
                entities_skipped += 1
                continue

            if existing and mode == 'replace':
                # Delete existing
                self.delete_entity(entity_id)

            # Import entity
            # We need to add it directly to avoid generating new embeddings
            # (which would require Ollama and might differ)

            # Add to SQLite
            cursor = self.db_conn.cursor()
            metadata_json = json.dumps(entity_data['metadata']) if entity_data.get('metadata') else None

            cursor.execute("""
                INSERT INTO entities (id, type, name, content, player_known, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                entity_data['id'],
                entity_data['type'],
                entity_data['name'],
                entity_data['content'],
                entity_data['player_known'],
                metadata_json,
                entity_data.get('created_at')
            ))

            # Add to ChromaDB (generate embedding)
            try:
                embedding = self._generate_embedding(entity_data['content'])
                self.collection.add(
                    ids=[entity_data['id']],
                    documents=[entity_data['content']],
                    embeddings=[embedding],
                    metadatas=[{
                        'type': entity_data['type'],
                        'name': entity_data['name'],
                        'player_known': entity_data['player_known']
                    }]
                )
            except Exception as e:
                # If embedding fails, still keep SQLite record
                import warnings
                warnings.warn(f"Failed to generate embedding for {entity_id}: {e}")

            entities_imported += 1

        self.db_conn.commit()

        # Import relationships
        for rel_data in data.get('relationships', []):
            # Check if both entities exist
            if not self.get_by_id(rel_data['from_id']) or not self.get_by_id(rel_data['to_id']):
                continue  # Skip relationships to missing entities

            # Add relationship
            try:
                cursor = self.db_conn.cursor()
                cursor.execute("""
                    INSERT OR IGNORE INTO relationships (from_id, to_id, relationship_type, created_at)
                    VALUES (?, ?, ?, ?)
                """, (
                    rel_data['from_id'],
                    rel_data['to_id'],
                    rel_data['relationship_type'],
                    rel_data.get('created_at')
                ))
                if cursor.rowcount > 0:
                    relationships_imported += 1
            except Exception:
                # Skip if relationship already exists
                pass

        self.db_conn.commit()

        return {
            'entities_imported': entities_imported,
            'entities_skipped': entities_skipped,
            'relationships_imported': relationships_imported
        }

    def export_to_file(self, filepath: str):
        """
        Export knowledge base to a JSON file.

        Args:
            filepath: Path to output file
        """
        data = self.export_to_json()

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def import_from_file(self, filepath: str, mode: str = 'skip') -> Dict[str, Any]:
        """
        Import knowledge base from a JSON file.

        Args:
            filepath: Path to import file
            mode: Import mode ('skip' or 'replace')

        Returns:
            Dict with import statistics
        """
        with open(filepath, 'r') as f:
            data = json.load(f)

        return self.import_from_json(data, mode=mode)


# Convenience function for creating KB instances
def create_knowledge_base(data_dir: Optional[str] = None) -> KnowledgeBase:
    """
    Create a KnowledgeBase instance.

    Args:
        data_dir: Optional custom data directory

    Returns:
        KnowledgeBase instance
    """
    return KnowledgeBase(data_dir=data_dir)


if __name__ == '__main__':
    # Demo usage
    print("Initializing Bob Knowledge Base...")

    with KnowledgeBase() as kb:
        print(f"✓ Data directory: {kb.data_dir}")
        print(f"✓ ChromaDB collection: {kb.collection.name}")
        print(f"✓ SQLite database: {kb.data_dir / 'campaign.db'}")

        # Show table info
        cursor = kb.db_conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table'
            ORDER BY name
        """)

        tables = [row[0] for row in cursor.fetchall()]
        print(f"✓ Tables created: {', '.join(tables)}")

        # Demo: Add test entities
        print("\n" + "="*60)
        print("Adding test entities...")

        grendel_id = kb.add_entity(
            content="Grendel Ironfoot is a gruff but kind-hearted bartender who runs The Rusty Nail tavern.",
            entity_type="npc",
            name="Grendel Ironfoot",
            player_known=True,
            metadata={"occupation": "bartender", "location": "The Rusty Nail"}
        )
        print(f"✓ Added NPC: {grendel_id}")

        tavern_id = kb.add_entity(
            content="The Rusty Nail is a cozy tavern in the town square.",
            entity_type="location",
            name="The Rusty Nail",
            player_known=True
        )
        print(f"✓ Added Location: {tavern_id}")

        son_id = kb.add_entity(
            content="Thomir is Grendel's missing son.",
            entity_type="npc",
            name="Thomir",
            player_known=True
        )
        print(f"✓ Added NPC: {son_id}")

        print(f"✓ Total entities: {kb.count_entities()}")

        # Demo: Add relationships
        print("\n" + "="*60)
        print("Adding relationships...")

        rel1 = kb.add_relationship(grendel_id, tavern_id, "works_at")
        print(f"✓ Added relationship: Grendel works_at Tavern (ID: {rel1})")

        rel2 = kb.add_relationship(grendel_id, son_id, "parent_of")
        print(f"✓ Added relationship: Grendel parent_of Thomir (ID: {rel2})")

        rel3 = kb.add_relationship(son_id, grendel_id, "child_of")
        print(f"✓ Added relationship: Thomir child_of Grendel (ID: {rel3})")

        # Demo: Query relationships
        print("\n" + "="*60)
        print("Querying relationships...")

        grendel_rels = kb.get_relationships(grendel_id, direction="outbound")
        print(f"\nGrendel's outbound relationships: {len(grendel_rels)}")
        for rel in grendel_rels:
            print(f"  - {rel['relationship_type']}: {rel['to_entity']['name']}")

        tavern_rels = kb.get_relationships(tavern_id, direction="inbound")
        print(f"\nTavern's inbound relationships: {len(tavern_rels)}")
        for rel in tavern_rels:
            print(f"  - {rel['from_entity']['name']}: {rel['relationship_type']}")

        # Demo: Search
        print("\n" + "="*60)
        print("Testing search...")

        results = kb.search(query="bartender")
        print(f"\nSearch 'bartender': Found {len(results)} results")
        if results:
            result = [r for r in results if 'Grendel' in r['name']][0]
            print(f"  Top result: {result['name']}")

    print("\n✓ Knowledge Base demo complete!")
    print("\nNote: Run tests with 'pytest tests/test_storage_relationships.py -v'")
