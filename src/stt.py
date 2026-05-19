"""
Speech-to-text module for Bob.

Uses faster-whisper (local Whisper) to transcribe microphone audio.
Accepts audio in Gradio's format: (sample_rate, numpy_array).
Model is loaded lazily on first use.
"""

import logging
import numpy as np

log = logging.getLogger("bob")

try:
    from src import config
except ImportError:
    import config

_model = None


def _get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        log.info("Loading Whisper model: %s", config.STT_MODEL)
        _model = WhisperModel(config.STT_MODEL, device="auto", compute_type="int8")
        log.info("Whisper model loaded")
    return _model


def transcribe(audio) -> str:
    """
    Transcribe audio to text.

    Args:
        audio: (sample_rate, numpy_array) as returned by Gradio's Audio component,
               or None if no audio was recorded.

    Returns:
        Transcribed text string, or empty string if audio is None/silent.
    """
    if audio is None:
        return ""

    sample_rate, data = audio

    # Stereo → mono
    if data.ndim > 1:
        data = data.mean(axis=1)

    # Convert to float32 in [-1, 1]
    if data.dtype != np.float32:
        data = data.astype(np.float32) / 32768.0

    # Resample to 16kHz (Whisper's expected rate)
    if sample_rate != 16000:
        target_length = int(len(data) * 16000 / sample_rate)
        data = np.interp(
            np.linspace(0, len(data), target_length),
            np.arange(len(data)),
            data,
        ).astype(np.float32)

    model = _get_model()
    segments, _ = model.transcribe(data, beam_size=5, language="en")
    text = " ".join(seg.text for seg in segments).strip()
    log.info("Transcribed: %s", text[:80])
    return text
