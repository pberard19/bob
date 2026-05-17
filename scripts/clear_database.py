#!/usr/bin/env python3
"""
Clear all entities from Bob's database.

WARNING: This will delete ALL campaign data!
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage import KnowledgeBase


def main():
    """Clear all entities."""
    print("=" * 60)
    print("Clear Bob's Database")
    print("=" * 60)
    print()
    print("⚠️  WARNING: This will delete ALL campaign data!")
    print()

    # Confirm
    response = input("Type 'DELETE ALL' to confirm: ")

    if response.strip() != "DELETE ALL":
        print("\n❌ Cancelled. Database not cleared.")
        return

    print("\nClearing database...")

    kb = KnowledgeBase()

    # Get all entities
    entities = kb.list_all()
    count = len(entities)

    print(f"Found {count} entities to delete...")

    # Delete each one
    for i, entity in enumerate(entities, 1):
        kb.delete_entity(entity['id'])
        print(f"  Deleted {i}/{count}: {entity['name']}")

    kb.close()

    print()
    print("=" * 60)
    print("✅ Database cleared successfully!")
    print(f"✅ Deleted {count} entities")
    print("=" * 60)


if __name__ == '__main__':
    main()
