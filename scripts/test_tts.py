#!/usr/bin/env python3
"""
TTS smoke test — synthesizes a short phrase and plays it through the speakers.

Usage:
    python scripts/test_tts.py

If you hear "Hello, the tests pass", TTS is working correctly.
Uses macOS afplay (built-in) to play the audio — no extra packages required.
"""

import sys
import subprocess
import tempfile
import wave
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tts import synthesize
import numpy as np


def main():
    text = "Hello, the tests pass."
    print(f"Synthesizing: {text!r}")

    result = synthesize(text)
    if result is None:
        print("ERROR: synthesize() returned None — check that the voice model is downloaded")
        sys.exit(1)

    sample_rate, audio = result
    duration = len(audio) / sample_rate
    print(f"Synthesized {len(audio)} samples at {sample_rate}Hz ({duration:.1f}s)")

    # Write to a temp WAV file and play with afplay (macOS built-in)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        wav_path = f.name

    with wave.open(wav_path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)      # 16-bit
        wav.setframerate(sample_rate)
        wav.writeframes(audio.tobytes())

    print(f"Playing via afplay...")
    subprocess.run(["afplay", wav_path], check=True)
    Path(wav_path).unlink(missing_ok=True)
    print("Done — did you hear it?")


if __name__ == "__main__":
    main()
