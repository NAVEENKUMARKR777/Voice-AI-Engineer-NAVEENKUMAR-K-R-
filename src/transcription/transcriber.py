"""
Streaming Transcription Module

Chunk-based audio-to-text using faster-whisper or openai-whisper (or mock when not installed).
Hallucination filter replaces mixed-script/nonsense output with "(unclear or inaudible)".
Designed so the same pipeline can later support live audio via process_audio_stream.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterator, Any
import asyncio

from src.utils.audio_utils import load_audio, split_into_chunks


def _is_likely_hallucination(text: str) -> bool:
    """Detect Whisper hallucination (mixed scripts, nonsense phrases). Replace with (unclear)."""
    if not text or len(text) < 15:
        return False
    # Mixed scripts (e.g. Latin + Cyrillic/Greek/Hebrew) often indicate hallucination
    non_ascii = re.sub(r"[\x00-\x7F]", "", text)
    if len(non_ascii) > len(text) * 0.12:
        return True
    # Known Whisper hallucination fragments
    lower = text.lower()
    if "peanuts provide" in lower or "thermologies" in lower or "thank you for watching" in lower:
        return True
    return False


@dataclass
class TranscriptChunk:
    """Represents a chunk of transcribed audio."""

    text: str
    start_time: float  # seconds
    end_time: float  # seconds
    confidence: float = 1.0
    speaker: str | None = None


def _transcribe_faster_whisper(model: Any, audio_chunk: "np.ndarray", _sr: int) -> str:
    """Run faster_whisper transcribe in a thread (CPU-bound). Audio: float32, 16kHz mono."""
    segments, _info = model.transcribe(audio_chunk, language=None, vad_filter=True)
    return " ".join(s.text for s in segments).strip()


def _transcribe_openai_whisper(model: Any, audio_chunk: "np.ndarray", _sr: int) -> str:
    """Run openai-whisper transcribe in a thread. Audio: float32, 16kHz mono."""
    import whisper
    result = model.transcribe(audio_chunk, fp16=False, language=None)
    return (result.get("text") or "").strip()


class StreamingTranscriber:
    """
    Streaming audio transcription by processing fixed-duration chunks.

    Uses faster-whisper when available (Python 3.10+), then openai-whisper, then mock.
    """

    def __init__(self, model_name: str = "base"):
        """
        Initialize the transcriber.

        Args:
            model_name: Whisper model size (tiny, base, small, medium, large-v3, etc.)
        """
        self.model_name = model_name
        self.model = None
        self._transcribe_sync = None  # _transcribe_faster_whisper or _transcribe_openai_whisper

        # Prefer faster-whisper (works on Python 3.14, no numba)
        try:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(model_name, device="cpu", compute_type="int8")
            self._transcribe_sync = _transcribe_faster_whisper
        except ImportError:
            pass
        except Exception:
            pass

        # Fallback: openai-whisper (requires Python <3.10 for numba)
        if self._transcribe_sync is None:
            try:
                import whisper
                self.model = whisper.load_model(model_name)
                self._transcribe_sync = _transcribe_openai_whisper
            except ImportError:
                pass
            except Exception:
                pass

    async def process_audio(
        self,
        audio_path: Path | str,
        chunk_duration: float = 5.0,
    ) -> AsyncIterator[TranscriptChunk]:
        """
        Process an audio file in chunks and yield transcribed text.

        Args:
            audio_path: Path to the audio file
            chunk_duration: Duration of each chunk in seconds

        Yields:
            TranscriptChunk objects with transcribed text and metadata
        """
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        audio, sample_rate = load_audio(path, sample_rate=16000)
        loop = asyncio.get_event_loop()

        for audio_chunk, start_time, end_time in split_into_chunks(
            audio, sample_rate, chunk_duration
        ):
            if self._transcribe_sync is not None and self.model is not None:
                text = await loop.run_in_executor(
                    None,
                    self._transcribe_sync,
                    self.model,
                    audio_chunk,
                    sample_rate,
                )
                if _is_likely_hallucination(text):
                    text = "(unclear or inaudible)"
            else:
                # Mock: no Whisper; yield placeholder so pipeline still runs
                text = f"[Chunk {start_time:.0f}s-{end_time:.0f}s] (Install whisper for real transcription: uv sync --extra whisper)"

            yield TranscriptChunk(
                text=text or "(silence or inaudible)",
                start_time=start_time,
                end_time=end_time,
            )

    async def process_audio_stream(
        self,
        audio_stream: AsyncIterator[bytes],
    ) -> AsyncIterator[TranscriptChunk]:
        """
        Process a live audio stream (for real-time applications).

        For true live calls: buffer incoming bytes into fixed-duration chunks,
        then run the same chunk-based Whisper path. Not implemented here;
        would require a buffer that emits chunks by time/duration.
        """
        raise NotImplementedError(
            "Live audio streaming: buffer stream into chunk_duration-sized "
            "segments and call transcribe on each; implement when integrating "
            "with WebRTC/RTMP or similar."
        )
