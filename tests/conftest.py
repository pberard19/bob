"""
Pytest configuration for Bob tests

Provides global fixtures and configuration for all tests.

Note: Test directory cleanup is handled by run_all_tests.sh
"""

import pytest


def pytest_configure(config):
    """Configure pytest."""
    # Add markers
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection."""
    # Can add test modifications here if needed
    pass
