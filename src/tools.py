"""
Tools module for Bob - D&D Knowledge Agent

LangChain tools that allow an AI agent to interact with the knowledge base.

Tools:
- store_knowledge: Store campaign information
- search_knowledge: Search semantically
- query_structured: Query specific data
- generate_wiki_page: Create wiki pages
"""

from typing import Optional, Dict, Any
from langchain.tools import tool
from pydantic import BaseModel, Field

# Handle imports whether run as module or script
try:
    from src import config
    from src.storage import KnowledgeBase
except ImportError:
    import config
    from storage import KnowledgeBase


# Global KB instance (set by agent or tests)
_kb: Optional[KnowledgeBase] = None


def set_kb(kb: KnowledgeBase):
    """Set the KnowledgeBase instance for tools to use."""
    global _kb
    _kb = kb


def get_kb() -> KnowledgeBase:
    """Get the current KnowledgeBase instance."""
    global _kb
    if _kb is None:
        # Create default KB if not set
        _kb = KnowledgeBase()
    return _kb


# ============================================================================
# Tool Input Schemas (Pydantic models for LangChain)
# ============================================================================

class StoreKnowledgeInput(BaseModel):
    """Input schema for store_knowledge tool."""

    content: str = Field(
        description="Full description of the entity (e.g., 'Grendel Ironfoot is a gruff bartender who runs The Rusty Nail tavern.')"
    )
    entity_type: str = Field(
        description=f"Type of entity. Must be one of: {', '.join(config.ENTITY_TYPES)}"
    )
    name: str = Field(
        description="Short name or title of the entity (e.g., 'Grendel Ironfoot')"
    )
    player_known: bool = Field(
        default=True,
        description="Whether players know about this entity. True for public info, False for secrets (default: True)"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional additional structured data (e.g., {'hp': 45, 'ac': 14})"
    )


class SearchKnowledgeInput(BaseModel):
    """Input schema for search_knowledge tool."""

    query: str = Field(
        description="Search query text. Use keywords or questions (e.g., 'bartender', 'who is the mayor?', 'tavern in town')"
    )
    player_known_only: bool = Field(
        default=False,
        description="If True, only return information players know about (filter out secrets)"
    )
    entity_types: Optional[list[str]] = Field(
        default=None,
        description=f"Optional filter by entity type(s). Can be one or more of: {', '.join(config.ENTITY_TYPES)}"
    )
    limit: int = Field(
        default=5,
        description="Maximum number of results to return (default: 5)"
    )


class QueryStructuredInput(BaseModel):
    """Input schema for query_structured tool."""

    query_type: str = Field(
        description="Type of query: 'get_by_id' (get specific entity), 'relationships' (get entity relationships), 'list_by_type' (list all of a type)"
    )
    entity_id: Optional[str] = Field(
        default=None,
        description="Entity ID (required for 'get_by_id' and 'relationships' queries)"
    )
    direction: Optional[str] = Field(
        default="outbound",
        description="Direction for relationships: 'outbound' (entity -> others), 'inbound' (others -> entity), 'both' (default: outbound)"
    )
    entity_type: Optional[str] = Field(
        default=None,
        description=f"Entity type for 'list_by_type' query. One of: {', '.join(config.ENTITY_TYPES)}"
    )


class GenerateWikiInput(BaseModel):
    """Input schema for generate_wiki tool."""

    entity_id: str = Field(
        description="Entity ID to generate wiki page for"
    )


# ============================================================================
# Internal helpers
# ============================================================================

def _format_entity_bullets(entity: dict) -> str:
    """
    Format a single entity as a bulleted key-value list.

    Each top-level key is bolded on its own bullet line; the value follows
    on the next line unformatted. This is the standard display format for
    entity data returned to the user (issue #2).
    """
    lines = []
    display_keys = ['name', 'type', 'content', 'player_known']
    for key in display_keys:
        if key not in entity:
            continue
        value = entity[key]
        if key == 'player_known':
            value = 'Yes' if value else 'No (secret)'
        lines.append(f"- **{key}**")
        lines.append(f"  {value}")
    if entity.get('metadata'):
        lines.append("- **metadata**")
        for k, v in entity['metadata'].items():
            lines.append(f"  {k}: {v}")
    lines.append("- **id**")
    lines.append(f"  {entity['id']}")
    return "\n".join(lines)


def _resolve_entity(kb, entity_ref: str):
    """
    Resolve an entity by ID or name. Returns (entity_dict, None) on a single
    match, or (None, message) when zero or multiple candidates are found so the
    caller can relay the clarification back to the user.

    Resolution priority:
      1. Exact UUID / ID lookup
      2. Strip agent-guessed type prefix  (e.g. 'npc_Thrilliam' → 'Thrilliam')
      3. Exact name match (case-insensitive)
      4. Partial name match (query contained in name)
      5. Semantic search as a last resort
    """
    import re

    # 1. Exact ID lookup
    entity = kb.get_by_id(entity_ref)
    if entity:
        return entity, None

    # 2. Strip guessed type prefix (e.g. 'npc_Thrilliam' — not a real UUID)
    clean_ref = entity_ref
    for etype in config.ENTITY_TYPES:
        prefix = etype + "_"
        if entity_ref.lower().startswith(prefix) and not re.search(r"[0-9a-f]{8}-", entity_ref):
            clean_ref = entity_ref[len(prefix):]
            break

    all_entities = kb.list_all()

    def _fmt_options(matches):
        return "\n".join(
            f"  - {e['name']} [{e['type']}]  ID: {e['id']}" for e in matches[:5]
        )

    # 3. Exact name match
    exact = [e for e in all_entities if e["name"].lower() == clean_ref.lower()]
    if len(exact) == 1:
        return exact[0], None
    if len(exact) > 1:
        return None, (
            f"Multiple entities named '{clean_ref}':\n{_fmt_options(exact)}\n"
            f"Please reply with the exact entity ID of the one you want to update."
        )

    # 4. Partial name match
    partial = [e for e in all_entities if clean_ref.lower() in e["name"].lower()]
    if len(partial) == 1:
        return partial[0], None
    if len(partial) > 1:
        return None, (
            f"Found {len(partial)} entities matching '{clean_ref}':\n{_fmt_options(partial)}\n"
            f"Which one did you mean? Reply with the entity ID."
        )

    # 5. Semantic search fallback
    try:
        results = kb.search(query=clean_ref, limit=3)
        if results:
            return None, (
                f"No entity named '{clean_ref}' found. Closest matches:\n{_fmt_options(results)}\n"
                f"Did you mean one of these? Reply with the entity ID."
            )
    except Exception:
        pass

    return None, (
        f"No entity found matching '{clean_ref}'. "
        f"Use search_knowledge to find it first."
    )


def _autolink(kb, new_entity_id: str, content: str) -> list[str]:
    """
    Scan content for existing entity names and create relationships where found.

    Matches whole names only (word-boundary check) to avoid false positives
    like 'Thrill' matching 'Thrilliam'. Returns list of linked entity names.
    """
    import re

    existing = kb.list_all()
    linked_names = []

    for entity in existing:
        if entity['id'] == new_entity_id:
            continue
        # Whole-word, case-insensitive match
        pattern = r'\b' + re.escape(entity['name']) + r'\b'
        if re.search(pattern, content, re.IGNORECASE):
            try:
                kb.add_relationship(new_entity_id, entity['id'], "mentions")
                linked_names.append(entity['name'])
            except Exception:
                pass  # Duplicate or invalid relationship — skip silently

    return linked_names


# ============================================================================
# Tools
# ============================================================================

@tool(args_schema=StoreKnowledgeInput)
def store_knowledge(
    content: str,
    entity_type: str,
    name: str,
    player_known: bool = True,
    metadata: Optional[Dict[str, Any]] = None
) -> str:
    """
    Store information about the D&D campaign world.

    Use this tool to save information about NPCs, locations, events, items, or lore.

    Examples:
    - "Grendel Ironfoot is a gruff bartender who runs The Rusty Nail tavern."
    - "The Rusty Nail is a cozy tavern in the town square with 20 rooms."
    - "The party discovered a secret cult meeting in the basement."

    Args:
        content: Full description of the entity
        entity_type: Type (npc, location, event, item, lore)
        name: Short name/title
        player_known: Whether players know this (True for public, False for secrets)
        metadata: Optional additional data

    Returns:
        Success message with entity ID
    """
    kb = get_kb()

    try:
        # Validate inputs
        if not content or not content.strip():
            return "Error: Content cannot be empty."

        if not name or not name.strip():
            return "Error: Name cannot be empty."

        if entity_type not in config.ENTITY_TYPES:
            return (
                f"Error: Invalid entity_type '{entity_type}'. "
                f"Must be one of: {', '.join(config.ENTITY_TYPES)}"
            )

        # Duplicate check — same name and type already exists
        existing = kb.list_all(entity_type=entity_type)
        duplicate = next(
            (e for e in existing if e['name'].lower() == name.strip().lower()), None
        )
        if duplicate:
            return (
                f"An entity named '{name}' ({entity_type}) already exists "
                f"(ID: {duplicate['id']}). "
                f"Use update_knowledge to modify it instead of creating a duplicate."
            )

        # Store entity
        entity_id = kb.add_entity(
            content=content,
            entity_type=entity_type,
            name=name,
            player_known=player_known,
            metadata=metadata
        )

        # Auto-link: find existing entities whose names appear as whole words in content
        linked = _autolink(kb, entity_id, content)

        visibility = "player-known" if player_known else "secret"
        result = (
            f"Successfully stored {entity_type} '{name}' ({visibility}). "
            f"Entity ID: {entity_id}. "
            f"The user can verify by clicking 'List Entities' in the Entity Browser tab."
        )
        if linked:
            names = ", ".join(linked)
            result += f" Auto-linked to: {names}."
        return result

    except RuntimeError as e:
        # Embedding/Ollama failure — surface clearly so the agent relays it
        return (
            f"FAILED to store '{name}': {str(e)} "
            f"Check that Ollama is running and nomic-embed-text is available."
        )
    except Exception as e:
        return f"FAILED to store '{name}': {str(e)}"


@tool(args_schema=SearchKnowledgeInput)
def search_knowledge(
    query: str,
    player_known_only: bool = False,
    entity_types: Optional[list[str]] = None,
    limit: int = 5
) -> str:
    """
    Search the campaign knowledge base semantically.

    Use this to find information about NPCs, locations, events, items, or lore.
    The search uses semantic similarity, so it finds related concepts even if
    the exact words don't match.

    Examples:
    - "Who is the bartender?" (finds NPCs who are bartenders)
    - "tavern in town" (finds locations that are taverns)
    - "secret meetings" (finds events involving secrets)

    Args:
        query: Search query text
        player_known_only: Only return player-known information (filter secrets)
        entity_types: Optional filter by type (e.g., ["npc", "location"])
        limit: Max results (default: 5)

    Returns:
        Formatted string with search results
    """
    kb = get_kb()

    try:
        # Build filters
        filters = {}

        if player_known_only:
            filters['player_known'] = True

        if entity_types:
            # Validate entity types
            invalid_types = [t for t in entity_types if t not in config.ENTITY_TYPES]
            if invalid_types:
                return (
                    f"Error: Invalid entity types: {', '.join(invalid_types)}. "
                    f"Valid types: {', '.join(config.ENTITY_TYPES)}"
                )
            filters['type'] = entity_types

        # Search
        results = kb.search(
            query=query,
            filters=filters,
            limit=limit
        )

        if not results:
            return "No results found."

        blocks = [f"Found {len(results)} result(s):\n"]
        blocks.append("\n---\n".join(_format_entity_bullets(e) for e in results))
        return "\n".join(blocks)

    except Exception as e:
        return f"Error searching: {str(e)}"


@tool(args_schema=QueryStructuredInput)
def query_structured(
    query_type: str,
    entity_id: Optional[str] = None,
    direction: str = "outbound",
    entity_type: Optional[str] = None
) -> str:
    """
    Query specific structured data from the knowledge base.

    Use this for precise queries when you know what you're looking for:
    - Get a specific entity by ID
    - Get an entity's relationships
    - List all entities of a specific type

    Examples:
    - Get entity: query_type="get_by_id", entity_id="npc_123..."
    - Get relationships: query_type="relationships", entity_id="npc_123...", direction="outbound"
    - List all NPCs: query_type="list_by_type", entity_type="npc"

    Args:
        query_type: Type of query (get_by_id, relationships, list_by_type)
        entity_id: Entity ID (for get_by_id and relationships)
        direction: Relationship direction (outbound/inbound/both)
        entity_type: Entity type (for list_by_type)

    Returns:
        Formatted string with query results
    """
    kb = get_kb()

    try:
        if query_type == "get_by_id":
            # Get specific entity
            if not entity_id:
                return "Error: entity_id is required for get_by_id query."

            entity = kb.get_by_id(entity_id)

            if not entity:
                return f"Error: Entity '{entity_id}' not found."

            return _format_entity_bullets(entity)

        elif query_type == "relationships":
            # Get entity relationships
            if not entity_id:
                return "Error: entity_id is required for relationships query."

            # Verify entity exists
            entity = kb.get_by_id(entity_id)
            if not entity:
                return f"Error: Entity '{entity_id}' not found."

            # Get relationships
            relationships = kb.get_relationships(
                entity_id,
                direction=direction
            )

            if not relationships:
                return f"No relationships found for {entity['name']} (direction: {direction})."

            output_lines = [
                f"Relationships for {entity['name']} ({direction}):",
                ""
            ]

            for rel in relationships:
                if direction == "outbound" or (direction == "both" and rel['from_id'] == entity_id):
                    # Show who this entity relates to
                    output_lines.append(
                        f"  → {rel['relationship_type']}: {rel['to_entity']['name']} "
                        f"[{rel['to_entity']['type']}]"
                    )

                if direction == "inbound" or (direction == "both" and rel['to_id'] == entity_id):
                    # Show who relates to this entity
                    output_lines.append(
                        f"  ← {rel['from_entity']['name']} [{rel['from_entity']['type']}]: "
                        f"{rel['relationship_type']}"
                    )

            return "\n".join(output_lines)

        elif query_type == "list_by_type":
            # List all entities of a type
            if not entity_type:
                return "Error: entity_type is required for list_by_type query."

            if entity_type not in config.ENTITY_TYPES:
                return (
                    f"Error: Invalid entity_type '{entity_type}'. "
                    f"Must be one of: {', '.join(config.ENTITY_TYPES)}"
                )

            entities = kb.list_all(entity_type=entity_type)

            if not entities:
                return f"No {entity_type} entities found."

            header = f"All {entity_type} entities ({len(entities)} total):\n"
            body = "\n---\n".join(_format_entity_bullets(e) for e in entities)
            return header + body

        else:
            return (
                f"Error: Invalid query_type '{query_type}'. "
                f"Must be one of: get_by_id, relationships, list_by_type"
            )

    except Exception as e:
        return f"Error in query: {str(e)}"


@tool(args_schema=GenerateWikiInput)
def generate_wiki(entity_id: str) -> str:
    """
    Generate a formatted wiki page for an entity.

    Creates a markdown-formatted wiki page that includes:
    - Entity name and type
    - Full description
    - Metadata/stats
    - Relationships to other entities

    Use this to create comprehensive reference pages for campaign entities.

    Args:
        entity_id: ID of the entity to generate wiki for

    Returns:
        Markdown-formatted wiki page
    """
    kb = get_kb()

    try:
        # Get entity
        entity = kb.get_by_id(entity_id)

        if not entity:
            return f"Error: Entity '{entity_id}' not found."

        # Build wiki page
        lines = []

        # Header
        visibility = " 🔒 SECRET" if not entity['player_known'] else ""
        lines.append(f"# {entity['name']}{visibility}")
        lines.append("")
        lines.append(f"**Type:** {entity['type'].upper()}")
        lines.append("")

        # Description
        lines.append("## Description")
        lines.append("")
        lines.append(entity['content'])
        lines.append("")

        # Metadata
        if entity.get('metadata'):
            lines.append("## Stats & Info")
            lines.append("")
            for key, value in entity['metadata'].items():
                lines.append(f"- **{key.replace('_', ' ').title()}:** {value}")
            lines.append("")

        # Relationships
        relationships = kb.get_relationships(entity_id, direction="both")

        if relationships:
            lines.append("## Relationships")
            lines.append("")

            # Group by direction
            outbound = [r for r in relationships if r['from_id'] == entity_id]
            inbound = [r for r in relationships if r['to_id'] == entity_id]

            if outbound:
                lines.append("### Connections")
                lines.append("")
                for rel in outbound:
                    lines.append(
                        f"- **{rel['relationship_type'].replace('_', ' ').title()}:** "
                        f"{rel['to_entity']['name']} "
                        f"*[{rel['to_entity']['type']}]*"
                    )
                lines.append("")

            if inbound:
                lines.append("### Referenced By")
                lines.append("")
                for rel in inbound:
                    lines.append(
                        f"- **{rel['from_entity']['name']}** "
                        f"*[{rel['from_entity']['type']}]* "
                        f"({rel['relationship_type'].replace('_', ' ')})"
                    )
                lines.append("")

        # Metadata footer
        lines.append("---")
        lines.append("")
        lines.append(f"**Entity ID:** `{entity['id']}`  ")
        lines.append(f"**Created:** {entity['created_at']}")

        return "\n".join(lines)

    except Exception as e:
        return f"Error generating wiki: {str(e)}"


class UpdateKnowledgeInput(BaseModel):
    """Input schema for update_knowledge tool."""

    entity_id: str = Field(
        description=(
            "Entity ID or name to update. Accepts: a real UUID (e.g. 'npc_abc123...'), "
            "the entity's name (e.g. 'Thrilliam'), or a partial name. "
            "If multiple entities match the name the tool will list them and ask for clarification."
        )
    )
    content: Optional[str] = Field(
        default=None,
        description="New description for the entity. Omit to keep existing."
    )
    name: Optional[str] = Field(
        default=None,
        description="New name for the entity. Omit to keep existing."
    )
    player_known: Optional[bool] = Field(
        default=None,
        description="New visibility flag. Omit to keep existing."
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="New metadata dict. Omit to keep existing."
    )


@tool(args_schema=UpdateKnowledgeInput)
def update_knowledge(
    entity_id: str,
    content: Optional[str] = None,
    name: Optional[str] = None,
    player_known: Optional[bool] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> str:
    """
    Update an existing entity in the knowledge base.

    Accepts a real entity ID, an entity name, or a partial name.
    If the name matches multiple entities, returns a list and asks which one.
    Only the fields you provide will change; omitted fields keep their current values.

    Args:
        entity_id: Real UUID, entity name, or partial name
        content: New description (re-embeds for search)
        name: New name
        player_known: New visibility
        metadata: New metadata (replaces existing)

    Returns:
        Success message, clarification request, or error
    """
    kb = get_kb()

    # Resolve by ID or name — handles guessed IDs, names, partial names
    entity, clarification = _resolve_entity(kb, entity_id)
    if clarification:
        return clarification  # Agent will relay this to the user

    actual_id = entity["id"]
    try:
        kb.update_entity(
            entity_id=actual_id,
            content=content,
            name=name,
            player_known=player_known,
            metadata=metadata
        )
        updated = kb.get_by_id(actual_id)
        return (
            f"Successfully updated '{updated['name']}' ({updated['type']}). "
            f"Entity ID: {actual_id}"
        )
    except ValueError as e:
        return f"FAILED to update: {str(e)}"
    except RuntimeError as e:
        return f"FAILED to update '{entity_id}': {str(e)}"
    except Exception as e:
        return f"FAILED to update '{entity_id}': {str(e)}"


if __name__ == '__main__':
    # Demo usage
    print("Bob Tools Demo - Complete Toolkit")
    print("=" * 60)

    # Create KB
    kb = KnowledgeBase()
    set_kb(kb)

    # Test store_knowledge
    print("\n1. STORING ENTITIES")
    print("=" * 60)

    result = store_knowledge.invoke({
        "content": "Grendel Ironfoot is a gruff but kind-hearted bartender who runs The Rusty Nail tavern. He's known for his strong ale and stronger opinions.",
        "entity_type": "npc",
        "name": "Grendel Ironfoot",
        "player_known": True,
        "metadata": {"hp": 45, "ac": 14, "occupation": "bartender"}
    })
    grendel_id = result.split("Entity ID: ")[1].strip() if "Entity ID:" in result else None
    print(f"✓ Stored Grendel")

    result = store_knowledge.invoke({
        "content": "The Rusty Nail is a cozy tavern in the town square.",
        "entity_type": "location",
        "name": "The Rusty Nail",
        "player_known": True
    })
    tavern_id = result.split("Entity ID: ")[1].strip() if "Entity ID:" in result else None
    print(f"✓ Stored Tavern")

    result = store_knowledge.invoke({
        "content": "Thomir is Grendel's missing son who disappeared three years ago.",
        "entity_type": "npc",
        "name": "Thomir",
        "player_known": True
    })
    son_id = result.split("Entity ID: ")[1].strip() if "Entity ID:" in result else None
    print(f"✓ Stored Thomir")

    # Add relationships
    if grendel_id and tavern_id:
        kb.add_relationship(grendel_id, tavern_id, "works_at")
        print(f"✓ Added relationship: Grendel works_at Tavern")
    if grendel_id and son_id:
        kb.add_relationship(grendel_id, son_id, "parent_of")
        kb.add_relationship(son_id, grendel_id, "child_of")
        print(f"✓ Added family relationships")

    print(f"\n✓ Total: {kb.count_entities()} entities")

    # Test search_knowledge
    print("\n2. SEMANTIC SEARCH")
    print("=" * 60)
    result = search_knowledge.invoke({"query": "bartender", "limit": 2})
    print(result)

    # Test query_structured
    print("\n3. STRUCTURED QUERIES")
    print("=" * 60)

    if grendel_id:
        print("Get relationships:")
        result = query_structured.invoke({
            "query_type": "relationships",
            "entity_id": grendel_id,
            "direction": "outbound"
        })
        print(result)

    # Test generate_wiki
    print("\n4. WIKI GENERATION")
    print("=" * 60)

    if grendel_id:
        result = generate_wiki.invoke({"entity_id": grendel_id})
        print(result)

    kb.close()
    print("\n" + "=" * 60)
    print("✓ All 4 tools demonstrated successfully!")
    print("  1. store_knowledge - Store campaign information")
    print("  2. search_knowledge - Semantic search")
    print("  3. query_structured - Precise queries")
    print("  4. generate_wiki - Create wiki pages")
