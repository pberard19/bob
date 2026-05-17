#!/usr/bin/env python3
"""
Launch Bob's web interface.

Usage:
    python run_ui.py [--port PORT] [--share]
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ui import launch
from src import config


def main():
    """Launch the UI."""
    parser = argparse.ArgumentParser(description="Launch Bob's web interface")
    parser.add_argument(
        '--port',
        type=int,
        default=config.UI_PORT,
        help=f'Port to run on (default: {config.UI_PORT})'
    )
    parser.add_argument(
        '--share',
        action='store_true',
        help='Create a public share link'
    )

    args = parser.parse_args()

    print("=" * 60)
    print("Bob - D&D Knowledge Agent")
    print("=" * 60)
    print()
    print(f"Starting web interface on port {args.port}...")
    print(f"Access at: http://localhost:{args.port}")
    print()

    if args.share:
        print("🌐 Public share link will be generated...")
        print()

    print("Press Ctrl+C to stop")
    print("=" * 60)
    print()

    try:
        launch(port=args.port, share=args.share)
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down Bob...")
        print("Goodbye!")


if __name__ == '__main__':
    main()
