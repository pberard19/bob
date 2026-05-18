"""
Pytest configuration for Bob tests
"""

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: requires real Ollama (LLM inference)")


def pytest_collection_modifyitems(config, items):
    pass


# ---------------------------------------------------------------------------
# Fast embedding mock
#
# Real Ollama embedding calls are the main source of test slowness. This
# fixture replaces _generate_embedding with a word-based hash stub that:
#   - Returns instantly (no HTTP call)
#   - Produces different vectors for different content (not random noise)
#   - Makes word-overlap searches work (store "bartender", search "bartender")
#
# Applied to all tests by default. Tests marked @pytest.mark.slow opt out
# because they invoke the real agent and need actual Ollama anyway.
# ---------------------------------------------------------------------------

def _word_hash_embedding(self, text: str):
    """Deterministic 768-dim embedding based on word presence."""
    import hashlib
    vector = [0.0] * 768
    for word in text.lower().split():
        idx = int(hashlib.md5(word.encode()).hexdigest(), 16) % 768
        vector[idx] = 1.0
    norm = sum(v * v for v in vector) ** 0.5
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


@pytest.fixture(autouse=True)
def fast_storage(request, monkeypatch):
    """
    For all non-slow tests, patch _generate_embedding with a word-hash stub.

    This eliminates Ollama HTTP calls (the main source of test slowness) while
    still allowing ChromaDB to store and query vectors correctly. ChromaDB
    continues to use its PersistentClient on tmp_path — disk I/O on an SSD is
    fast enough and avoids EphemeralClient incompatibilities.

    Tests marked @pytest.mark.slow skip this and use real Ollama.
    """
    if "slow" in request.keywords:
        return

    monkeypatch.setattr(
        "src.storage.KnowledgeBase._generate_embedding",
        _word_hash_embedding
    )
