"""
Text-to-speech module for Bob.

Uses piper-tts with the en_GB-northern_english_male-medium voice.
Model files are downloaded automatically on first use into data/voices/.
Returns audio as (sample_rate, numpy_array) for Gradio's Audio component.
"""

import logging
import requests
import numpy as np
from pathlib import Path

log = logging.getLogger("bob")

try:
    from src import config
except ImportError:
    import config

_voice = None

_HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"


def _parse_voice_id(voice_id: str) -> tuple[str, str, str, str]:
    """
    Parse a piper voice ID into its components.

    'en_GB-northern_english_male-medium'
    → lang_family='en', lang_region='en_GB',
      voice_name='northern_english_male', quality='medium'

    Voice IDs use '-' as a separator between the three components but the
    voice_name itself uses '_'. Splitting naively on '-' breaks names like
    'northern_english_male' into multiple parts. Instead, use the first and
    last '-' as delimiters.
    """
    first = voice_id.index("-")
    last = voice_id.rindex("-")
    lang_region = voice_id[:first]               # 'en_GB'
    lang_family = lang_region.split("_")[0]      # 'en'
    voice_name = voice_id[first + 1:last]        # 'northern_english_male'
    quality = voice_id[last + 1:]                # 'medium'
    return lang_family, lang_region, voice_name, quality


def _ensure_model() -> tuple[Path, Path]:
    """
    Ensure the .onnx and .onnx.json model files exist locally.
    Downloads from Hugging Face if missing.
    Returns (onnx_path, json_path).
    """
    voice_id = config.TTS_VOICE
    lang_family, lang_region, voice_name, quality = _parse_voice_id(voice_id)

    voices_dir = config.VOICES_DIR
    voices_dir.mkdir(parents=True, exist_ok=True)

    onnx_path = voices_dir / f"{voice_id}.onnx"
    json_path = voices_dir / f"{voice_id}.onnx.json"

    base_url = f"{_HF_BASE}/{lang_family}/{lang_region}/{voice_name}/{quality}"

    for path, suffix in [(onnx_path, ".onnx"), (json_path, ".onnx.json")]:
        # Validate existing files — a previous failed download may have saved
        # an HTML error page instead of the real model file.
        if path.exists():
            if suffix == ".onnx.json":
                try:
                    import json as _json
                    _json.loads(path.read_text())
                    continue  # valid JSON, skip download
                except Exception:
                    log.warning("Corrupt model file (invalid JSON), re-downloading: %s", path)
                    path.unlink()
            else:
                continue  # .onnx files are binary; trust their existence
        url = f"{base_url}/{voice_id}{suffix}"
        log.info("Downloading TTS model file: %s", url)
        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()
        with open(path, "wb") as f:
            for chunk in response.iter_content(chunk_size=65536):
                f.write(chunk)
        log.info("Saved: %s", path)

    return onnx_path, json_path


def _get_voice():
    global _voice
    if _voice is None:
        from piper.voice import PiperVoice
        onnx_path, json_path = _ensure_model()
        log.info("Loading TTS voice: %s", config.TTS_VOICE)
        _voice = PiperVoice.load(
            str(onnx_path),
            config_path=str(json_path),
            use_cuda=False,
        )
        log.info("TTS voice loaded")
    return _voice


def voice_friendly(text: str) -> str:
    """
    Convert a formatted response to concise spoken prose.

    The bulleted entity format (- **name** / value) is not suitable for TTS.
    This extracts the essential information and forms readable sentences.
    For plain text responses (confirmations, clarifications) it just strips
    any residual markdown.
    """
    import re

    if not text or not text.strip():
        return ""

    # Entity list: detect the bulleted format produced by search/list tools
    if "- **name**" in text and "- **content**" in text:
        return _entity_list_to_speech(text)

    # Plain text — strip markdown formatting
    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', text)   # **bold**
    cleaned = re.sub(r'`([^`]+)`', r'\1', cleaned)     # `code`
    cleaned = re.sub(r'^-+ *', '', cleaned, flags=re.MULTILINE)  # bullet dashes
    cleaned = re.sub(r'^#+\s*', '', cleaned, flags=re.MULTILINE)  # headings
    cleaned = re.sub(r'\n{3,}', '\n', cleaned)
    return cleaned.strip()


def _entity_list_to_speech(text: str) -> str:
    """Extract names and content from bulleted entity blocks for spoken output."""
    import re

    count_match = re.search(r'Found (\d+)', text)
    total = int(count_match.group(1)) if count_match else 0

    # Extract (name, content) from each --- separated block
    blocks = re.split(r'\n---\n', text)
    entities = []
    for block in blocks:
        name_m = re.search(r'-\s+\*\*name\*\*\s*\n\s+(.+)', block)
        content_m = re.search(r'-\s+\*\*content\*\*\s*\n\s+(.+)', block)
        if name_m and content_m:
            entities.append((name_m.group(1).strip(), content_m.group(1).strip()))

    if not entities:
        return re.sub(r'\*\*|`|\n-+\s*', '', text).strip()

    # Speak up to 2 results, note if there are more
    spoken = [content for _, content in entities[:2]]
    result = ". ".join(spoken)
    remaining = total - 2 if total > 2 else len(entities) - 2
    if remaining > 0:
        result += f". And {remaining} more result{'s' if remaining > 1 else ''}."

    return result


def synthesize(text: str) -> tuple[int, np.ndarray] | None:
    """
    Synthesize text to audio.

    Args:
        text: Text to speak.

    Returns:
        (sample_rate, audio_array) suitable for Gradio's Audio component,
        or None if TTS is disabled or synthesis fails.
    """
    if not config.TTS_ENABLED or not text.strip():
        return None

    try:
        voice = _get_voice()

        # voice.synthesize(text) yields AudioChunk objects with
        # .audio_int16_bytes, .sample_rate, .sample_width, .sample_channels
        chunks = list(voice.synthesize(text))
        if not chunks:
            log.warning("TTS produced no audio for: %s", text[:60])
            return None

        sample_rate = chunks[0].sample_rate
        audio = np.frombuffer(
            b"".join(c.audio_int16_bytes for c in chunks),
            dtype=np.int16,
        )
        log.info("TTS synthesized %d samples at %dHz", len(audio), sample_rate)
        return sample_rate, audio

    except Exception as e:
        log.error("TTS synthesis failed: %s", e)
        return None
