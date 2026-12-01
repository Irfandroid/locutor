"""Deterministic chunk plan: cut at the quietest 20 ms frame near each target.

Why not Silero VAD here: the plan must be reproducible and cheap to recompute
after a crash, without loading a model. Whisper's own VAD still runs per chunk.
"""
import wave

import numpy as np

CHUNKER_VERSION = 1
FRAME_MS = 20


def rms_envelope(wav_path) -> np.ndarray:
    with wave.open(str(wav_path)) as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("expected 16-bit mono WAV")
        rate = w.getframerate()
        per_frame = int(rate * FRAME_MS / 1000)
        values = []
        while True:
            data = w.readframes(per_frame)
            if not data:
                break
            x = np.frombuffer(data[: len(data) - len(data) % 2], dtype=np.int16)
            values.append(float(np.sqrt(np.mean(x.astype(np.float32) ** 2))) if x.size else 0.0)
    return np.array(values, dtype=np.float32)


def plan(wav_path, max_s: int = 300, min_s: int = 30, search_s: int = 20):
    """Returns [(start_ms, end_ms)] covering the whole file, no overlap."""
    env = rms_envelope(wav_path)
    total_ms = int(len(env) * FRAME_MS)
    if total_ms <= max_s * 1000:
        return [(0, total_ms)] if total_ms else []

    cuts = [0]
    target = max_s * 1000
    while target < total_ms - min_s * 1000:
        lo = max(cuts[-1] + min_s * 1000, target - search_s * 1000)
        hi = min(total_ms, target + search_s * 1000)
        lo_idx, hi_idx = lo // FRAME_MS, max(lo // FRAME_MS + 1, hi // FRAME_MS)
        if lo_idx >= len(env):
            break
        cut = int(np.argmin(env[lo_idx:hi_idx]) + lo_idx) * FRAME_MS
        cut = max(cut, cuts[-1] + min_s * 1000)
        cuts.append(cut)
        target = cut + max_s * 1000
    cuts.append(total_ms)
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]
