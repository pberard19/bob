"""
Tests for the STT (speech-to-text) module.

All tests mock faster-whisper so no real model or microphone is needed.
"""

import pytest
import numpy as np
from unittest.mock import patch, MagicMock


def make_audio(seconds=1.0, sample_rate=16000, dtype=np.int16):
    """Generate silent audio data in Gradio's (sample_rate, array) format."""
    samples = int(seconds * sample_rate)
    return (sample_rate, np.zeros(samples, dtype=dtype))


def test_transcribe_returns_string():
    from src.stt import transcribe

    mock_model = MagicMock()
    mock_segment = MagicMock()
    mock_segment.text = " Hello Bob "
    mock_model.transcribe.return_value = ([mock_segment], MagicMock())

    with patch("src.stt._get_model", return_value=mock_model):
        result = transcribe(make_audio())

    assert isinstance(result, str)
    assert result == "Hello Bob"


def test_transcribe_none_returns_empty():
    from src.stt import transcribe
    assert transcribe(None) == ""


def test_transcribe_combines_segments():
    from src.stt import transcribe

    mock_model = MagicMock()
    seg1, seg2 = MagicMock(), MagicMock()
    seg1.text = " Thrilliam "
    seg2.text = " lives in Werkington."
    mock_model.transcribe.return_value = ([seg1, seg2], MagicMock())

    with patch("src.stt._get_model", return_value=mock_model):
        result = transcribe(make_audio())

    assert "Thrilliam" in result
    assert "Werkington" in result


def test_transcribe_resamples_48khz_input():
    """Gradio microphone typically records at 48kHz; must be resampled to 16kHz."""
    from src.stt import transcribe

    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([], MagicMock())

    audio_48k = (48000, np.zeros(48000, dtype=np.int16))

    with patch("src.stt._get_model", return_value=mock_model):
        transcribe(audio_48k)

    # Model should have received a ~16000-sample array
    call_args = mock_model.transcribe.call_args[0][0]
    assert isinstance(call_args, np.ndarray)
    assert call_args.dtype == np.float32
    assert abs(len(call_args) - 16000) < 100  # roughly 16k samples


def test_transcribe_handles_stereo():
    """Stereo audio (2 channels) should be converted to mono."""
    from src.stt import transcribe

    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([], MagicMock())

    stereo = (16000, np.zeros((16000, 2), dtype=np.int16))

    with patch("src.stt._get_model", return_value=mock_model):
        transcribe(stereo)

    call_args = mock_model.transcribe.call_args[0][0]
    assert call_args.ndim == 1


def test_model_loaded_lazily():
    """Model should not be loaded until first transcription."""
    import src.stt as stt_module

    original = stt_module._model
    stt_module._model = None  # reset

    # WhisperModel is imported inside _get_model, so patch at its source
    with patch("faster_whisper.WhisperModel") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.transcribe.return_value = ([], MagicMock())
        mock_cls.return_value = mock_instance

        stt_module.transcribe(make_audio())
        mock_cls.assert_called_once()

    stt_module._model = original  # restore
