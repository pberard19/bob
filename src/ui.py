"""
UI module for Bob - D&D Knowledge Agent

Gradio-based web interface for interacting with Bob.

Features:
- Chat interface for conversational interaction
- Entity browser for managing campaign knowledge
- Wiki viewer for displaying formatted entity pages
"""

import gradio as gr
import logging
import sys
from typing import Optional

# Handle imports
try:
    from src import config
    from src.storage import KnowledgeBase
    from src.agent import create_agent
    from src.tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        update_knowledge,
        set_kb
    )
except ImportError:
    import config
    from storage import KnowledgeBase
    from agent import create_agent
    from tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        update_knowledge,
        set_kb
    )


# Logging — writes to stderr (visible in terminal) and data/bob.log
def _setup_logging():
    logger = logging.getLogger("bob")
    logger.setLevel(logging.DEBUG)
    if logger.handlers:
        return logger
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")
    # stderr handler — always visible even when Gradio captures stdout
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    # file handler — survives terminal scrollback
    try:
        from src import config as _cfg
    except ImportError:
        import config as _cfg
    log_path = _cfg.DATA_DIR / "bob.log"
    fh = logging.FileHandler(str(log_path))
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    return logger

log = _setup_logging()

# Global KB instance
_kb: Optional[KnowledgeBase] = None
_agent = None


def set_ui_kb(kb: KnowledgeBase):
    """
    Set the KB instance for the UI (mainly for testing).

    Args:
        kb: KnowledgeBase instance to use
    """
    global _kb, _agent
    _kb = kb
    set_kb(kb)
    # Clear agent so it gets recreated with new KB
    _agent = None


def get_kb() -> KnowledgeBase:
    """Get or create the KnowledgeBase instance."""
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
        set_kb(_kb)
    return _kb


def get_agent():
    """Get or create the agent instance."""
    global _agent
    if _agent is None:
        kb = get_kb()
        _agent = create_agent(kb)
    return _agent


# ============================================================================
# Chat Interface
# ============================================================================

def handle_chat(message, history):
    """
    Handle chat messages with full agent integration.

    Args:
        message: User's message
        history: Chat history (list of tuples)

    Returns:
        Tuple of (updated_history, empty_string)
    """
    # Handle empty messages
    if not message or not message.strip():
        return history, ""

    # Get agent
    agent = get_agent()

    # Convert Gradio history to agent messages format
    from langchain_core.messages import HumanMessage, AIMessage

    agent_messages = []
    for user_msg, bot_msg in history:
        agent_messages.append(HumanMessage(content=user_msg))
        agent_messages.append(AIMessage(content=bot_msg))

    # Add current message
    agent_messages.append(HumanMessage(content=message))

    try:
        log.info("User: %s", message)
        response = agent.invoke({"messages": agent_messages})
        all_messages = response['messages']

        from langchain_core.messages import AIMessage as AM, ToolMessage as TM

        # Log the full message chain so we can see exactly what the agent did
        for i, msg in enumerate(all_messages):
            mtype = type(msg).__name__
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            tool_calls = getattr(msg, 'tool_calls', [])
            if tool_calls:
                log.debug("  [%d] %s | tool_calls=%s", i, mtype, tool_calls)
            else:
                log.debug("  [%d] %s | %s", i, mtype, content[:120].replace('\n', ' '))

        tool_messages = [m for m in all_messages if isinstance(m, TM) and m.content]

        if tool_messages:
            # Tools ran — their output IS the response. Combine if multiple.
            final_response = "\n\n---\n\n".join(m.content for m in tool_messages)
            log.info("Response source: ToolMessage(s) (%d tool(s) called)", len(tool_messages))
        else:
            # No tools — find the last clean AIMessage text.
            final_response = None
            for msg in reversed(all_messages):
                if not isinstance(msg, AM):
                    continue
                content = msg.content if isinstance(msg.content, str) else ""
                if not content:
                    continue
                if getattr(msg, 'tool_calls', None):
                    continue
                # Skip model-encoded tool-call JSON (llama3.1:8b quirk)
                if content.strip().startswith('{"name":'):
                    continue
                final_response = content
                break
            if not final_response:
                final_response = "Done."
            log.info("Response source: AIMessage | %s", final_response[:80].replace('\n', ' '))

        history = history + [(message, final_response)]

    except Exception as e:
        log.exception("Error in handle_chat")
        error_msg = f"Sorry, I encountered an error: {str(e)}"
        history = history + [(message, error_msg)]

    return history, ""


# ============================================================================
# Entity Management
# ============================================================================

def add_entity_handler(name, entity_type, content, player_known, metadata_json):
    """
    Add a new entity to the knowledge base.

    Args:
        name: Entity name
        entity_type: Type of entity
        content: Entity description
        player_known: Whether players know about it
        metadata_json: Optional JSON string with metadata

    Returns:
        Success or error message
    """
    kb = get_kb()

    try:
        # Validate required fields
        if not name or not name.strip():
            return "❌ Error: Name is required"

        if not content or not content.strip():
            return "❌ Error: Content/description is required"

        if entity_type.lower() not in config.ENTITY_TYPES:
            return f"❌ Error: Invalid entity type. Must be one of: {', '.join(config.ENTITY_TYPES)}"

        # Parse metadata JSON if provided
        metadata = None
        if metadata_json and metadata_json.strip():
            try:
                import json
                metadata = json.loads(metadata_json)
            except json.JSONDecodeError as e:
                return f"❌ Error: Invalid JSON in metadata: {str(e)}"

        # Add entity
        entity_id = kb.add_entity(
            content=content.strip(),
            entity_type=entity_type.lower(),
            name=name.strip(),
            player_known=player_known,
            metadata=metadata
        )

        return f"✅ Success! Created {entity_type} '{name}'\nEntity ID: {entity_id}"

    except Exception as e:
        return f"❌ Error: {str(e)}"


def update_entity_handler(entity_id, name, content, player_known, metadata_json):
    """
    Update an existing entity in the knowledge base.

    All fields are optional — leave blank to keep the current value.
    """
    kb = get_kb()

    try:
        if not entity_id or not entity_id.strip():
            return "❌ Error: Entity ID is required"

        entity = kb.get_by_id(entity_id.strip())
        if not entity:
            return f"❌ Error: Entity '{entity_id}' not found"

        new_content = content.strip() if content and content.strip() else None
        new_name = name.strip() if name and name.strip() else None
        new_metadata = None
        if metadata_json and metadata_json.strip():
            try:
                import json as _json
                new_metadata = _json.loads(metadata_json)
            except Exception:
                return "❌ Error: Invalid JSON in metadata"

        kb.update_entity(
            entity_id=entity_id.strip(),
            content=new_content,
            name=new_name,
            player_known=player_known if player_known != entity['player_known'] else None,
            metadata=new_metadata
        )

        updated = kb.get_by_id(entity_id.strip())
        return f"✅ Updated '{updated['name']}' ({updated['type']})"

    except Exception as e:
        return f"❌ Error: {str(e)}"


def list_entities_handler(type_filter, visibility_filter):
    """
    List entities with filters.

    Args:
        type_filter: Entity type filter ("all" or specific type)
        visibility_filter: Visibility filter ("all", "player_known", "secrets")

    Returns:
        Formatted list of entities
    """
    kb = get_kb()

    try:
        # Build filters
        entity_type = None if type_filter == "all" else type_filter.lower()

        # Get entities
        if entity_type:
            entities = kb.list_all(entity_type=entity_type)
        else:
            entities = kb.list_all()

        # Filter by visibility
        if visibility_filter == "player_known":
            entities = [e for e in entities if e['player_known']]
        elif visibility_filter == "secrets":
            entities = [e for e in entities if not e['player_known']]

        if not entities:
            return "No entities found."

        # Format output
        output = f"Found {len(entities)} entit{'y' if len(entities) == 1 else 'ies'}:\n\n"

        for entity in entities:
            visibility = "🔒 SECRET" if not entity['player_known'] else ""
            output += f"**[{entity['type'].upper()}] {entity['name']}** {visibility}\n"
            output += f"ID: `{entity['id']}`\n"
            output += f"{entity['content'][:150]}...\n"

            if entity.get('metadata'):
                import json
                metadata_str = json.dumps(entity['metadata'], indent=2)
                output += f"Metadata: ```json\n{metadata_str}\n```\n"

            output += "\n---\n\n"

        return output

    except Exception as e:
        return f"❌ Error: {str(e)}"


def delete_entity_handler(entity_id):
    """
    Delete an entity by ID.

    Args:
        entity_id: Entity ID to delete

    Returns:
        Success or error message
    """
    kb = get_kb()

    try:
        if not entity_id or not entity_id.strip():
            return "❌ Error: Entity ID is required"

        # Get entity first to show what we're deleting
        entity = kb.get_by_id(entity_id)
        if not entity:
            return f"❌ Error: Entity '{entity_id}' not found"

        # Delete it
        kb.delete_entity(entity_id)

        return f"✅ Success! Deleted {entity['type']} '{entity['name']}'"

    except Exception as e:
        return f"❌ Error: {str(e)}"


def get_entity_details_handler(entity_id):
    """
    Get detailed information about an entity.

    Args:
        entity_id: Entity ID

    Returns:
        Formatted entity details
    """
    kb = get_kb()

    try:
        if not entity_id or not entity_id.strip():
            return "❌ Error: Entity ID is required"

        entity = kb.get_by_id(entity_id)

        if not entity:
            return f"❌ Error: Entity '{entity_id}' not found"

        # Format details
        visibility = "🔒 SECRET (players don't know)" if not entity['player_known'] else "👁️ PUBLIC (players know)"

        output = f"# {entity['name']}\n\n"
        output += f"**Type:** {entity['type'].upper()}\n"
        output += f"**Visibility:** {visibility}\n\n"
        output += f"## Description\n\n{entity['content']}\n\n"

        if entity.get('metadata'):
            import json
            output += f"## Metadata\n\n```json\n{json.dumps(entity['metadata'], indent=2)}\n```\n\n"

        # Get relationships
        relationships = kb.get_relationships(entity_id, direction="both")
        if relationships:
            output += "## Relationships\n\n"

            outbound = [r for r in relationships if r['from_id'] == entity_id]
            inbound = [r for r in relationships if r['to_id'] == entity_id]

            if outbound:
                output += "**Connections:**\n"
                for rel in outbound:
                    output += f"- {rel['relationship_type']}: {rel['to_entity']['name']} [{rel['to_entity']['type']}]\n"
                output += "\n"

            if inbound:
                output += "**Referenced By:**\n"
                for rel in inbound:
                    output += f"- {rel['from_entity']['name']} [{rel['from_entity']['type']}]: {rel['relationship_type']}\n"
                output += "\n"

        output += f"\n---\n\n**ID:** `{entity['id']}`\n"
        output += f"**Created:** {entity['created_at']}\n"

        return output

    except Exception as e:
        return f"❌ Error: {str(e)}"


# ============================================================================
# Entity Browser
# ============================================================================

def search_entities(query, entity_type_filter, player_known_filter):
    """
    Search for entities.

    Args:
        query: Search query
        entity_type_filter: Filter by type
        player_known_filter: Filter by player knowledge

    Returns:
        Search results as formatted string
    """
    kb = get_kb()

    # Build filters
    filters = {}
    if entity_type_filter and entity_type_filter != "All":
        filters['type'] = [entity_type_filter.lower()]
    if player_known_filter != "All":
        filters['player_known'] = (player_known_filter == "Player Known")

    # If query is empty, list all with filters
    if not query or not query.strip():
        # Get all entities with filters
        entity_type = filters.get('type', [None])[0] if 'type' in filters else None
        if entity_type:
            results = kb.list_all(entity_type=entity_type)
        else:
            results = kb.list_all()

        # Apply player_known filter
        if 'player_known' in filters:
            results = [r for r in results if r['player_known'] == filters['player_known']]
    else:
        # Search with query
        results = kb.search(query=query, filters=filters, limit=10)

    if not results:
        return "No results found."

    # Format results
    output = f"Found {len(results)} result(s):\n\n"
    for i, entity in enumerate(results, 1):
        visibility = "🔒 SECRET" if not entity['player_known'] else ""
        output += f"{i}. [{entity['type'].upper()}] {entity['name']} {visibility}\n"
        output += f"   ID: `{entity['id']}`\n"
        output += f"   {entity['content'][:150]}...\n\n"

    return output


# ============================================================================
# App Creation
# ============================================================================

def create_app(kb: Optional[KnowledgeBase] = None) -> gr.Blocks:
    """
    Create the Gradio app.

    Args:
        kb: Optional KnowledgeBase instance (creates default if None)

    Returns:
        Gradio Blocks app
    """
    # Set KB if provided
    if kb is not None:
        global _kb
        _kb = kb
        set_kb(kb)

    # Create the Gradio interface
    with gr.Blocks(
        title="Bob - D&D Knowledge Agent",
        theme=gr.themes.Soft(),
    ) as app:

        # Header
        gr.Markdown("""
        # 🎲 Bob - D&D Knowledge Agent

        Your AI assistant for managing D&D campaign knowledge
        """)

        # Create tabs
        with gr.Tabs():

            # Tab 1: Chat
            with gr.Tab("💬 Chat"):
                gr.Markdown("""
                Chat with Bob to manage your campaign knowledge.

                Ask Bob to:
                - Store information about NPCs, locations, events, etc.
                - Search for information in your campaign
                - Answer questions about your world
                - Generate wiki pages
                """)

                chatbot = gr.Chatbot(
                    label="Conversation",
                    height=400
                )

                with gr.Row():
                    msg = gr.Textbox(
                        label="Message",
                        placeholder="Ask Bob anything...",
                        scale=4
                    )
                    send_btn = gr.Button("Send", scale=1)

                with gr.Row():
                    clear_btn = gr.Button("Clear Chat")

                # Connect chat interface
                send_btn.click(
                    handle_chat,
                    inputs=[msg, chatbot],
                    outputs=[chatbot, msg]
                )
                msg.submit(
                    handle_chat,
                    inputs=[msg, chatbot],
                    outputs=[chatbot, msg]
                )
                clear_btn.click(
                    lambda: ([], ""),
                    inputs=None,
                    outputs=[chatbot, msg]
                )

            # Tab 2: Entity Browser
            with gr.Tab("📚 Entity Browser"):
                gr.Markdown("""
                Search, browse, and manage campaign entities.
                """)

                with gr.Tabs():
                    # Sub-tab: Search
                    with gr.Tab("🔍 Search"):
                        with gr.Row():
                            search_query = gr.Textbox(
                                label="Search Query",
                                placeholder="Search for NPCs, locations, etc...",
                                scale=3
                            )
                            search_btn = gr.Button("Search", scale=1)

                        with gr.Row():
                            type_filter = gr.Dropdown(
                                label="Entity Type",
                                choices=["All"] + [t.upper() for t in config.ENTITY_TYPES],
                                value="All"
                            )
                            known_filter = gr.Dropdown(
                                label="Visibility",
                                choices=["All", "Player Known", "Secrets"],
                                value="All"
                            )

                        results_display = gr.Textbox(
                            label="Results",
                            lines=15,
                            interactive=False
                        )

                        # Connect search
                        search_btn.click(
                            search_entities,
                            inputs=[search_query, type_filter, known_filter],
                            outputs=results_display
                        )

                    # Sub-tab: List All
                    with gr.Tab("📋 List All"):
                        with gr.Row():
                            list_type_filter = gr.Dropdown(
                                label="Entity Type",
                                choices=["all"] + config.ENTITY_TYPES,
                                value="all"
                            )
                            list_visibility_filter = gr.Dropdown(
                                label="Visibility",
                                choices=["all", "player_known", "secrets"],
                                value="all"
                            )
                            list_btn = gr.Button("List Entities")

                        list_display = gr.Markdown(
                            label="Entities",
                            value="*Click 'List Entities' to see all entities*"
                        )

                        list_btn.click(
                            list_entities_handler,
                            inputs=[list_type_filter, list_visibility_filter],
                            outputs=list_display
                        )

                    # Sub-tab: Add New
                    with gr.Tab("➕ Add New"):
                        gr.Markdown("Create a new entity")

                        add_name = gr.Textbox(
                            label="Name",
                            placeholder="Entity name (e.g., Thorin Oakenshield)"
                        )

                        add_type = gr.Dropdown(
                            label="Type",
                            choices=config.ENTITY_TYPES,
                            value="npc"
                        )

                        add_content = gr.Textbox(
                            label="Description",
                            placeholder="Full description of the entity...",
                            lines=5
                        )

                        add_player_known = gr.Checkbox(
                            label="Player Known",
                            value=True,
                            info="Uncheck if this is secret information"
                        )

                        add_metadata = gr.Textbox(
                            label="Metadata (JSON, optional)",
                            placeholder='{"hp": 45, "ac": 14}',
                            lines=3
                        )

                        add_btn = gr.Button("Create Entity", variant="primary")

                        add_result = gr.Textbox(
                            label="Result",
                            interactive=False
                        )

                        add_btn.click(
                            add_entity_handler,
                            inputs=[add_name, add_type, add_content, add_player_known, add_metadata],
                            outputs=add_result
                        ).then(
                            # Clear form after successful creation
                            lambda: ("", "npc", "", True, ""),
                            outputs=[add_name, add_type, add_content, add_player_known, add_metadata]
                        )

                    # Sub-tab: View Details
                    with gr.Tab("🔍 View Details"):
                        gr.Markdown("View detailed information about an entity")

                        details_id = gr.Textbox(
                            label="Entity ID",
                            placeholder="Enter entity ID (e.g., npc_abc123...)"
                        )

                        details_btn = gr.Button("Get Details")

                        details_display = gr.Markdown(
                            label="Entity Details",
                            value="*Enter an entity ID and click 'Get Details'*"
                        )

                        details_btn.click(
                            get_entity_details_handler,
                            inputs=details_id,
                            outputs=details_display
                        )

                    # Sub-tab: Edit
                    with gr.Tab("✏️ Edit"):
                        gr.Markdown(
                            "Update an existing entity. Leave fields blank to keep current values."
                        )

                        edit_id = gr.Textbox(
                            label="Entity ID",
                            placeholder="Enter entity ID (e.g., npc_abc123...)"
                        )
                        edit_name = gr.Textbox(
                            label="New Name (leave blank to keep current)",
                            placeholder="New name..."
                        )
                        edit_content = gr.Textbox(
                            label="New Description (leave blank to keep current)",
                            placeholder="New description...",
                            lines=5
                        )
                        edit_player_known = gr.Checkbox(
                            label="Player Known",
                            value=True
                        )
                        edit_metadata = gr.Textbox(
                            label="New Metadata JSON (leave blank to keep current)",
                            placeholder='{"hp": 45, "ac": 14}',
                            lines=3
                        )

                        edit_btn = gr.Button("Save Changes", variant="primary")
                        edit_result = gr.Textbox(label="Result", interactive=False)

                        edit_btn.click(
                            update_entity_handler,
                            inputs=[edit_id, edit_name, edit_content, edit_player_known, edit_metadata],
                            outputs=edit_result
                        )

                    # Sub-tab: Delete
                    with gr.Tab("🗑️ Delete"):
                        gr.Markdown("⚠️ **Warning:** This action cannot be undone!")

                        delete_id = gr.Textbox(
                            label="Entity ID",
                            placeholder="Enter entity ID to delete"
                        )

                        delete_confirm = gr.Textbox(
                            label="Type 'DELETE' to confirm",
                            placeholder="Type DELETE here to confirm deletion"
                        )

                        delete_btn = gr.Button("Delete Entity", variant="stop")

                        delete_result = gr.Textbox(
                            label="Result",
                            interactive=False
                        )

                        def delete_with_confirmation(entity_id, confirmation):
                            """Delete entity with confirmation."""
                            if confirmation.strip().upper() != "DELETE":
                                return "❌ Error: You must type 'DELETE' to confirm deletion"
                            return delete_entity_handler(entity_id)

                        delete_btn.click(
                            delete_with_confirmation,
                            inputs=[delete_id, delete_confirm],
                            outputs=delete_result
                        )

            # Tab 3: Wiki Viewer
            with gr.Tab("📖 Wiki"):
                gr.Markdown("""
                Generate and view wiki pages for entities.
                """)

                entity_id_input = gr.Textbox(
                    label="Entity ID",
                    placeholder="Enter entity ID (e.g., npc_abc123...)"
                )

                generate_btn = gr.Button("Generate Wiki")

                wiki_display = gr.Markdown(
                    label="Wiki Page",
                    value="*Enter an entity ID and click Generate Wiki*"
                )

                def generate_wiki_page(entity_id):
                    """Generate wiki page for entity."""
                    if not entity_id:
                        return "*Please enter an entity ID*"

                    result = generate_wiki.invoke({"entity_id": entity_id})
                    return result

                generate_btn.click(
                    generate_wiki_page,
                    inputs=entity_id_input,
                    outputs=wiki_display
                )

            # Tab 4: About
            with gr.Tab("ℹ️ About"):
                gr.Markdown("""
                ## About Bob

                Bob is a D&D Knowledge Agent that helps Dungeon Masters manage their campaign knowledge.

                ### Features
                - 💬 **Chat Interface**: Talk to Bob naturally
                - 📚 **Entity Browser**: Search and browse your campaign world
                - 📖 **Wiki Generator**: Create formatted wiki pages
                - 🔍 **Semantic Search**: Find related information easily
                - 🔒 **Secret Management**: Track what players know vs secrets

                ### Technology
                - Built with Python, LangChain, and Gradio
                - Local LLM via Ollama (qwen2.5:14b)
                - Vector search with ChromaDB
                - Structured data with SQLite

                ### Storage
                All campaign data is stored locally in `data/` directory.
                - Vector database: `data/chroma/`
                - Campaign database: `data/campaign.db`
                - Backups: `data/backups/`

                ---
                *Happy adventuring!* 🐉⚔️🎲
                """)

        # Enable queue for concurrent users
        app.queue()

    return app


# ============================================================================
# Main Entry Point
# ============================================================================

def launch(
    kb: Optional[KnowledgeBase] = None,
    share: bool = False,
    port: Optional[int] = None
):
    """
    Launch the Gradio app.

    Args:
        kb: Optional KnowledgeBase instance
        share: Whether to create public share link
        port: Port to run on (uses config.UI_PORT if None)
    """
    app = create_app(kb)

    if port is None:
        port = config.UI_PORT

    app.launch(
        server_name="0.0.0.0",
        server_port=port,
        share=share,
        inbrowser=True
    )


if __name__ == '__main__':
    print("Launching Bob UI...")
    print(f"Access at: http://localhost:{config.UI_PORT}")
    launch()
