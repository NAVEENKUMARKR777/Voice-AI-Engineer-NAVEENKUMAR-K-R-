"""
Tests for audio utilities.

Run with: pytest tests/test_audio_utils.py
"""

import pytest
from pathlib import Path

import numpy as np

from src.utils.audio_utils import (
    load_audio,
    split_into_chunks,
    get_audio_duration,
)


class TestSplitIntoChunks:
    """Tests for split_into_chunks (no file I/O)."""

    def test_splits_audio_into_fixed_duration(self):
        """Chunks have correct duration and cover the signal."""
        sample_rate = 16000
        duration_sec = 2.0
        audio = np.zeros(int(sample_rate * duration_sec), dtype=np.float32)
        chunk_duration = 0.5
        chunks = list(split_into_chunks(audio, sample_rate, chunk_duration))
        assert len(chunks) == 4
        for i, (chunk, start, end) in enumerate(chunks):
            assert chunk.shape[0] == int(0.5 * sample_rate)
            assert start == i * 0.5
            assert end == (i + 1) * 0.5

    def test_last_chunk_can_be_shorter(self):
        """When duration is not a multiple of chunk_duration, last chunk is shorter."""
        sample_rate = 16000
        audio = np.zeros(sample_rate * 2 + 1000, dtype=np.float32)  # 2s + extra
        chunks = list(split_into_chunks(audio, sample_rate, 1.0))
        assert len(chunks) == 3
        _, _, end0 = chunks[0]
        _, _, end1 = chunks[1]
        _, _, end2 = chunks[2]
        assert end0 == 1.0 and end1 == 2.0
        assert end2 == (2 + 1000 / sample_rate)


class TestLoadAudio:
    """Tests for load_audio (require sample.wav or skip)."""

    @pytest.fixture
    def sample_wav(self):
        path = Path(__file__).resolve().parent.parent / "data" / "samples" / "sample.wav"
        return path if path.exists() else None

    def test_load_audio_returns_float32_mono(self, sample_wav):
        """Loaded audio is float32 and mono at requested sample rate."""
        if sample_wav is None:
            pytest.skip("data/samples/sample.wav not found; run data/samples/create_sample_wav.py")
        audio, sr = load_audio(sample_wav, sample_rate=16000)
        assert audio.dtype == np.float32
        assert audio.ndim == 1
        assert sr == 16000

    def test_get_audio_duration(self, sample_wav):
        """Duration matches expected (5s for created sample)."""
        if sample_wav is None:
            pytest.skip("data/samples/sample.wav not found")
        dur = get_audio_duration(sample_wav)
        assert 4.9 <= dur <= 5.1
