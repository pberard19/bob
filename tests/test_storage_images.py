"""
Tests for image storage foundation (Issue #7)

The full image feature (upload UI, AI generation) is not yet implemented.
These tests verify the data layer is ready: image_path column exists and
set/get helpers work correctly.
"""

import pytest


@pytest.fixture
def test_kb(tmp_path):
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()


@pytest.fixture
def entity_id(test_kb):
    return test_kb.add_entity(
        content="Grendel is a bartender.",
        entity_type="npc",
        name="Grendel",
        player_known=True
    )


def test_set_image_path(test_kb, entity_id):
    test_kb.set_image_path(entity_id, "npc_grendel.png")
    assert test_kb.get_image_path(entity_id) == "npc_grendel.png"


def test_get_image_path_returns_none_when_unset(test_kb, entity_id):
    assert test_kb.get_image_path(entity_id) is None


def test_set_image_path_raises_on_unknown_entity(test_kb):
    with pytest.raises(ValueError, match="not found"):
        test_kb.set_image_path("npc_nonexistent", "image.png")


def test_set_image_path_overwrites(test_kb, entity_id):
    test_kb.set_image_path(entity_id, "first.png")
    test_kb.set_image_path(entity_id, "second.png")
    assert test_kb.get_image_path(entity_id) == "second.png"


def test_images_directory_exists(test_kb):
    images_dir = test_kb.data_dir / "images"
    assert images_dir.exists()
