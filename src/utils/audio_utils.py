"""
Audio Utility Functions

Helper functions for audio processing.
Supports WAV and common formats via pydub for conversion.
"""

from pathlib import Path
from typing import Iterator, Tuple, Union

import numpy as np
import soundfile as sf


def load_audio(
    audio_path: Union[str, Path],
    sample_rate: int = 16000,
) -> Tuple[np.ndarray, int]:
    """
    Load an audio file and return as numpy array (mono, float32).

    Args:
        audio_path: Path to the audio file (WAV, FLAC, OGG via soundfile; MP3, M4A via pydub)
        sample_rate: Target sample rate (default: 16000 for Whisper)

    Returns:
        Tuple of (audio_data, sample_rate)
    """
    path = Path(audio_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    # Try soundfile first (wav, flac, ogg)
    try:
        audio, sr = sf.read(path, dtype="float32")
    except Exception:
        # Fallback: use pydub for mp3, m4a, etc. then convert to wav-like
        try:
            from pydub import AudioSegment
            segment = AudioSegment.from_file(str(path))
            segment = segment.set_channels(1).set_frame_rate(sample_rate)
            samples = np.array(segment.get_array_of_samples(), dtype=np.float32) / 32768.0
            return samples, sample_rate
        except Exception as e:
            raise ValueError(f"Could not load audio: {path}. {e}") from e

    # Mono: take first channel if stereo
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    if sr != sample_rate:
        audio = _resample(audio, sr, sample_rate)
        sr = sample_rate

    return audio.astype(np.float32), sr


def _resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Resample audio using linear interpolation."""
    if orig_sr == target_sr:
        return audio
    duration = len(audio) / orig_sr
    target_len = int(duration * target_sr)
    indices = np.linspace(0, len(audio) - 1, target_len, dtype=np.float32)
    return np.interp(indices, np.arange(len(audio)), audio).astype(np.float32)


def split_into_chunks(
    audio: np.ndarray,
    sample_rate: int,
    chunk_duration: float,
) -> Iterator[Tuple[np.ndarray, float, float]]:
    """
    Split audio into chunks of specified duration.

    Args:
        audio: Audio data as numpy array (float32)
        sample_rate: Sample rate of the audio
        chunk_duration: Duration of each chunk in seconds

    Yields:
        Tuple of (audio_chunk, start_time, end_time)
    """
    chunk_samples = int(chunk_duration * sample_rate)
    if chunk_samples <= 0:
        raise ValueError("chunk_duration must be positive")

    total_samples = len(audio)
    i = 0

    while i < total_samples:
        chunk = audio[i : i + chunk_samples]
        start_time = i / sample_rate
        end_time = min((i + len(chunk)) / sample_rate, total_samples / sample_rate)
        if len(chunk) > 0:
            yield chunk, start_time, end_time
        i += chunk_samples


def get_audio_duration(audio_path: Union[str, Path]) -> float:
    """
    Get the duration of an audio file in seconds.

    Args:
        audio_path: Path to the audio file

    Returns:
        Duration in seconds
    """
    path = Path(audio_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    try:
        info = sf.info(path)
        return info.duration
    except Exception:
        try:
            from pydub import AudioSegment
            segment = AudioSegment.from_file(str(path))
            return len(segment) / 1000.0
        except Exception as e:
            raise ValueError(f"Could not get duration for {path}: {e}") from e


def convert_audio_format(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    output_format: str = "wav",
) -> Path:
    """
    Convert audio file to a different format (e.g. mp3/m4a -> wav).

    Args:
        input_path: Path to input audio file
        output_path: Path for output file
        output_format: Target format (default: wav)

    Returns:
        Path to the converted file
    """
    from pydub import AudioSegment

    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    audio = AudioSegment.from_file(str(input_path))
    audio.export(str(output_path), format=output_format)
    return output_path
