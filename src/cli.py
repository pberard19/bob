#!/usr/bin/env python3
"""
Bob CLI - Interactive command-line interface for the D&D Knowledge Agent

Usage:
    python cli.py

Commands:
    store <entity_type> <name>: <description>  - Store an entity
    search <query>                              - Search for information
    get <entity_id>                             - Get entity by ID
    list <entity_type>                          - List all of a type
    wiki <entity_id>                            - Generate wiki page
    help                                        - Show this help
    exit / quit                                 - Exit Bob
"""

import sys
from pathlib import Path

# Handle imports
try:
    from src.storage import KnowledgeBase
    from src.tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        set_kb
    )
    from src.agent import create_agent
    from src import config
except ImportError:
    from storage import KnowledgeBase
    from tools import (
        store_knowledge,
        search_knowledge,
        query_structured,
        generate_wiki,
        set_kb
    )
    from agent import create_agent
    import config

from langchain_core.messages import HumanMessage


def print_banner():
    """Print welcome banner."""
    print("\n" + "=" * 60)
    print("        BOB - D&D Campaign Knowledge Agent")
    print("=" * 60)
    print("\nWelcome! I'm Bob, your AI assistant for managing D&D campaigns.")
    print("Type 'help' to see available commands.\n")


def print_help():
    """Print help message."""
    print("\nAvailable Commands:")
    print("-" * 60)
    print("  store <type> <name>: <description>")
    print("    Store campaign information")
    print("    Example: store npc Thorin: A dwarf warrior")
    print()
    print("  search <query>")
    print("    Search for information")
    print("    Example: search bartender")
    print()
    print("  get <entity_id>")
    print("    Get specific entity by ID")
    print("    Example: get npc_123...")
    print()
    print("  list <type>")
    print("    List all entities of a type (npc, location, event, item, lore)")
    print("    Example: list npc")
    print()
    print("  wiki <entity_id>")
    print("    Generate wiki page for entity")
    print("    Example: wiki npc_123...")
    print()
    print("  chat <message>")
    print("    Chat with Bob (conversational mode)")
    print("    Example: chat What can you help me with?")
    print()
    print("  help")
    print("    Show this help message")
    print()
    print("  exit / quit")
    print("    Exit Bob")
    print("-" * 60 + "\n")


def handle_store(args, kb):
    """Handle store command."""
    try:
        # Parse: store <type> <name>: <description>
        parts = ' '.join(args).split(':', 1)
        if len(parts) != 2:
            print("❌ Format: store <type> <name>: <description>")
            return

        type_and_name = parts[0].strip().split(None, 1)
        if len(type_and_name) != 2:
            print("❌ Format: store <type> <name>: <description>")
            return

        entity_type = type_and_name[0]
        name = type_and_name[1]
        description = parts[1].strip()

        # Validate type
        if entity_type not in config.ENTITY_TYPES:
            print(f"❌ Invalid type. Must be one of: {', '.join(config.ENTITY_TYPES)}")
            return

        # Store
        result = store_knowledge.invoke({
            "content": description,
            "entity_type": entity_type,
            "name": name,
            "player_known": True
        })

        print(f"✓ {result}")

    except Exception as e:
        print(f"❌ Error: {e}")


def handle_search(args):
    """Handle search command."""
    try:
        query = ' '.join(args)
        result = search_knowledge.invoke({"query": query, "limit": 5})
        print(result)
    except Exception as e:
        print(f"❌ Error: {e}")


def handle_get(args):
    """Handle get command."""
    try:
        if not args:
            print("❌ Usage: get <entity_id>")
            return

        entity_id = args[0]
        result = query_structured.invoke({
            "query_type": "get_by_id",
            "entity_id": entity_id
        })
        print(result)
    except Exception as e:
        print(f"❌ Error: {e}")


def handle_list(args):
    """Handle list command."""
    try:
        if not args:
            print("❌ Usage: list <type>")
            return

        entity_type = args[0]
        result = query_structured.invoke({
            "query_type": "list_by_type",
            "entity_type": entity_type
        })
        print(result)
    except Exception as e:
        print(f"❌ Error: {e}")


def handle_wiki(args):
    """Handle wiki command."""
    try:
        if not args:
            print("❌ Usage: wiki <entity_id>")
            return

        entity_id = args[0]
        result = generate_wiki.invoke({"entity_id": entity_id})
        print(result)
    except Exception as e:
        print(f"❌ Error: {e}")


def handle_chat(args, agent, conversation_history):
    """Handle chat command."""
    try:
        message = ' '.join(args)
        conversation_history.append(HumanMessage(content=message))

        response = agent.invoke({"messages": conversation_history})

        # Update conversation history
        conversation_history.clear()
        conversation_history.extend(response['messages'])

        # Print response
        print(f"\nBob: {response['messages'][-1].content}\n")

    except Exception as e:
        print(f"❌ Error: {e}")


def main():
    """Main CLI loop."""
    # Initialize
    kb = KnowledgeBase()
    set_kb(kb)
    agent = create_agent(kb)
    conversation_history = []

    print_banner()

    try:
        while True:
            try:
                # Get input
                user_input = input("bob> ").strip()

                if not user_input:
                    continue

                # Parse command
                parts = user_input.split(None, 1)
                command = parts[0].lower()
                args = parts[1].split() if len(parts) > 1 else []

                # Handle commands
                if command in ['exit', 'quit']:
                    print("\n👋 Goodbye! Happy adventuring!")
                    break

                elif command == 'help':
                    print_help()

                elif command == 'store':
                    handle_store(args, kb)

                elif command == 'search':
                    handle_search(args)

                elif command == 'get':
                    handle_get(args)

                elif command == 'list':
                    handle_list(args)

                elif command == 'wiki':
                    handle_wiki(args)

                elif command == 'chat':
                    handle_chat(args, agent, conversation_history)

                else:
                    print(f"❌ Unknown command: {command}")
                    print("   Type 'help' for available commands")

            except KeyboardInterrupt:
                print("\n\n👋 Goodbye! Happy adventuring!")
                break

            except EOFError:
                print("\n\n👋 Goodbye! Happy adventuring!")
                break

    finally:
        kb.close()


if __name__ == '__main__':
    main()
