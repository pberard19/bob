"""
UI module for Bob - D&D Knowledge Agent

Gradio-based web interface for interacting with Bob.
"""

import gradio as gr
import logging
import sys
from typing import Optional

try:
    from src import config
    from src.storage import KnowledgeBase
    from src.agent import run_agent, bulk_import
    from src.tools import (
        store_knowledge, search_knowledge, query_structured,
        generate_wiki, update_knowledge, set_kb,
    )
except ImportError:
    import config
    from storage import KnowledgeBase
    from agent import run_agent, bulk_import
    from tools import (
        store_knowledge, search_knowledge, query_structured,
        generate_wiki, update_knowledge, set_kb,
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

# Global KB instance — no agent object needed with the new approach
_kb: Optional[KnowledgeBase] = None


def set_ui_kb(kb: KnowledgeBase):
    """Set the KB instance (used in tests and when injecting a custom KB)."""
    global _kb
    _kb = kb
    set_kb(kb)


def get_kb() -> KnowledgeBase:
    """Get or create the shared KnowledgeBase instance."""
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
        set_kb(_kb)
    return _kb


# ============================================================================
# Chat Interface
# ============================================================================

def _to_gradio_audio(tts_result):
    """
    Pass synthesize() output through to Gradio's Audio component.
    Gradio 4.x accepts (sample_rate, int16_array) directly — passing float32
    triggers a lossy auto-conversion that produces silence.
    """
    return tts_result  # (sample_rate, np.int16) or None


def handle_chat(message, history):
    """
    Handle a text message. Returns (history, cleared_input).
    Core logic shared by text and voice paths.
    """
    if not message or not message.strip():
        return history, ""

    kb = get_kb()

    try:
        log.info("User: %s", message)
        response = run_agent(message, history, kb)
        log.info("Response: %s", response[:120].replace('\n', ' '))
        history = history + [(message, response)]
    except Exception as e:
        log.exception("Error in handle_chat")
        response = f"Sorry, I encountered an error: {str(e)}"
        history = history + [(message, response)]

    return history, ""


def handle_chat_with_tts(message, history, tts_enabled):
    """
    Text input path with optional TTS. Returns (history, cleared_input, audio_or_none).
    """
    history, cleared = handle_chat(message, history)

    audio = None
    if tts_enabled and history:
        try:
            from src.tts import synthesize, voice_friendly
        except ImportError:
            from tts import synthesize, voice_friendly
        spoken = voice_friendly(history[-1][1])
        log.debug("TTS text: %s", spoken[:120])
        audio = _to_gradio_audio(synthesize(spoken))

    return history, cleared, audio


def handle_voice_input(audio, history, tts_enabled):
    """
    Voice input path: transcribe → chat → optional TTS.
    Returns (history, cleared_audio_input, audio_response).
    """
    if audio is None:
        return history, None, None

    try:
        from src.stt import transcribe
    except ImportError:
        from stt import transcribe

    text = transcribe(audio)
    if not text:
        return history, None, None

    log.info("Voice transcribed: %s", text)
    history, _ = handle_chat(text, history)

    audio_response = None
    if tts_enabled and history:
        try:
            from src.tts import synthesize, voice_friendly
        except ImportError:
            from tts import synthesize, voice_friendly
        spoken = voice_friendly(history[-1][1])
        log.debug("TTS text: %s", spoken[:120])
        audio_response = _to_gradio_audio(synthesize(spoken))

    return history, None, audio_response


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
# Bulk Import
# ============================================================================

def handle_bulk_import(text):
    """Extract entities from pasted text and store them in the knowledge base."""
    if not text or not text.strip():
        return "❌ Please paste some text to import."
    kb = get_kb()
    try:
        result = bulk_import(text, kb)
        return result
    except Exception as e:
        log.exception("Error in handle_bulk_import")
        return f"❌ Error during import: {str(e)}"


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

                # Voice I/O row
                with gr.Row():
                    voice_input = gr.Audio(
                        sources=["microphone"],
                        type="numpy",
                        label="🎤 Push to Talk",
                        scale=3,
                    )
                    tts_toggle = gr.Checkbox(
                        label="🔊 Voice responses",
                        value=config.TTS_ENABLED,
                        scale=1,
                    )

                # TTS audio output — visible so the browser permits autoplay
                voice_output = gr.Audio(
                    label="Bob's voice",
                    autoplay=True,
                    visible=True,
                )

                with gr.Row():
                    clear_btn = gr.Button("Clear Chat")

                # Text input handlers
                send_btn.click(
                    handle_chat_with_tts,
                    inputs=[msg, chatbot, tts_toggle],
                    outputs=[chatbot, msg, voice_output]
                )
                msg.submit(
                    handle_chat_with_tts,
                    inputs=[msg, chatbot, tts_toggle],
                    outputs=[chatbot, msg, voice_output]
                )

                # Voice input handler — fires when recording stops
                voice_input.change(
                    handle_voice_input,
                    inputs=[voice_input, chatbot, tts_toggle],
                    outputs=[chatbot, voice_input, voice_output],
                )

                clear_btn.click(
                    lambda: ([], "", None),
                    inputs=None,
                    outputs=[chatbot, msg, voice_output]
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

            # Tab 3: Bulk Import
            with gr.Tab("📥 Import"):
                gr.Markdown("""
                Paste a block of campaign text (notes, a story, a Google Doc excerpt) and Bob
                will extract every named entity and store it in the knowledge base.

                Supports: NPCs, locations, items, events, and lore.
                Duplicates are skipped automatically.
                """)

                import_text = gr.Textbox(
                    label="Campaign Text",
                    placeholder="Paste your campaign notes, session recap, world-building text...",
                    lines=15,
                )

                import_btn = gr.Button("Import Entities", variant="primary")

                import_result = gr.Textbox(
                    label="Import Result",
                    interactive=False,
                    lines=5,
                )

                import_btn.click(
                    handle_bulk_import,
                    inputs=import_text,
                    outputs=import_result,
                )

            # Tab 4: Wiki Viewer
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
                - 📥 **Bulk Import**: Paste campaign text and extract all entities at once
                - 📖 **Wiki Generator**: Create formatted wiki pages
                - 🔍 **Semantic Search**: Find related information easily
                - 🔒 **Secret Management**: Track what players know vs secrets

                ### Technology
                - Built with Python, LangChain, and Gradio
                - Intent classification via Ollama (llama3.1:8b)
                - Semantic search with ChromaDB + nomic-embed-text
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
