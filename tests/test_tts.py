"""
Tests for the TTS (text-to-speech) module.

All tests mock piper-tts and network calls — no model download or speakers needed.
"""

import pytest
import numpy as np
import wave
import io
from unittest.mock import patch, MagicMock


def _make_wav_bytes(sample_rate=22050, duration_samples=22050):
    """Build a minimal valid WAV byte string for testing."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)  # 16-bit
        w.setframerate(sample_rate)
        w.writeframes(np.zeros(duration_samples, dtype=np.int16).tobytes())
    return buf.getvalue()


def test_voice_friendly_strips_bullet_format():
    from src.tts import voice_friendly
    raw = "- **name**\n  Thrilliam\n- **type**\n  npc\n- **content**\n  Thrilliam is a bard."
    result = voice_friendly(raw)
    assert "**" not in result
    assert "Thrilliam is a bard" in result


def test_voice_friendly_entity_list_extracts_content():
    from src.tts import voice_friendly
    raw = (
        "Found 2 result(s):\n\n"
        "- **name**\n  Elara\n- **type**\n  npc\n- **content**\n  Elara is the mayor.\n- **id**\n  npc_1\n"
        "\n---\n"
        "- **name**\n  Silverwood\n- **type**\n  location\n- **content**\n  Silverwood is a village.\n- **id**\n  loc_1"
    )
    result = voice_friendly(raw)
    assert "Elara is the mayor" in result
    assert "**" not in result


def test_voice_friendly_limits_to_two_results():
    from src.tts import voice_friendly
    blocks = "\n---\n".join(
        f"- **name**\n  Entity{i}\n- **type**\n  npc\n- **content**\n  Content {i}.\n- **id**\n  npc_{i}"
        for i in range(5)
    )
    raw = f"Found 5 result(s):\n\n{blocks}"
    result = voice_friendly(raw)
    assert "3 more" in result


def test_voice_friendly_plain_text_strips_markdown():
    from src.tts import voice_friendly
    assert voice_friendly("**Updated** 'Thrilliam' — appended.") == "Updated 'Thrilliam' — appended."


def test_voice_friendly_empty_input():
    from src.tts import voice_friendly
    assert voice_friendly("") == ""
    assert voice_friendly("   ") == ""


def test_synthesize_returns_sample_rate_and_array():
    from src.tts import synthesize

    # AudioChunk-like mock matching the installed piper API
    mock_chunk = MagicMock()
    mock_chunk.sample_rate = 22050
    mock_chunk.audio_int16_bytes = np.zeros(22050, dtype=np.int16).tobytes()

    mock_voice = MagicMock()
    mock_voice.synthesize.return_value = [mock_chunk]

    with patch("src.tts._get_voice", return_value=mock_voice), \
         patch("src.config.TTS_ENABLED", True):
        result = synthesize("Hello Bob")

    assert result is not None
    sample_rate, audio = result
    assert sample_rate == 22050
    assert isinstance(audio, np.ndarray)
    assert audio.dtype == np.int16
    assert len(audio) == 22050


def test_synthesize_returns_none_when_disabled():
    from src.tts import synthesize

    with patch("src.config.TTS_ENABLED", False):
        assert synthesize("Hello") is None


def test_synthesize_returns_none_for_empty_text():
    from src.tts import synthesize

    with patch("src.config.TTS_ENABLED", True), \
         patch("src.tts._get_voice", return_value=MagicMock()):
        assert synthesize("") is None
        assert synthesize("   ") is None


def test_synthesize_handles_error_gracefully():
    """If TTS fails, return None rather than crashing."""
    from src.tts import synthesize

    with patch("src.config.TTS_ENABLED", True), \
         patch("src.tts._get_voice", side_effect=RuntimeError("model not found")):
        result = synthesize("Hello")
    assert result is None


def test_model_files_downloaded_if_missing(tmp_path):
    from src.tts import _ensure_model

    voices_dir = tmp_path / "voices"

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.iter_content.return_value = [b"fake model data"]

    with patch("src.config.VOICES_DIR", voices_dir), \
         patch("src.config.TTS_VOICE", "en_GB-northern_english_male-medium"), \
         patch("src.tts.requests.get", return_value=mock_response) as mock_get:

        _ensure_model()

    assert mock_get.called


def test_model_not_downloaded_if_already_present(tmp_path):
    from src.tts import _ensure_model

    voices_dir = tmp_path / "voices"
    voices_dir.mkdir()
    (voices_dir / "en_GB-northern_english_male-medium.onnx").write_bytes(b"model")
    (voices_dir / "en_GB-northern_english_male-medium.onnx.json").write_text("{}")

    with patch("src.config.VOICES_DIR", voices_dir), \
         patch("src.config.TTS_VOICE", "en_GB-northern_english_male-medium"), \
         patch("src.tts.requests.get") as mock_get:

        _ensure_model()
        mock_get.assert_not_called()
