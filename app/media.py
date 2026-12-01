import hashlib
import wave
from pathlib import Path

import av


def probe(path) -> dict:
    with av.open(str(path)) as container:
        streams = [s for s in container.streams if s.type == "audio"]
        if not streams:
            raise ValueError("no audio stream")
        stream = streams[0]
        duration = container.duration / 1_000_000 if container.duration else 0.0
        if not duration and stream.duration and stream.time_base:
            duration = float(stream.duration * stream.time_base)
        return {
            "duration_ms": int(duration * 1000),
            "codec": stream.codec_context.name,
            "sample_rate": stream.rate or 0,
        }


def normalize(src, dst, rate: int = 16000) -> int:
    """Decode any container to 16 kHz mono s16 WAV. Returns duration ms."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(src)) as container:
        stream = next(s for s in container.streams if s.type == "audio")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
        frames = 0
        with wave.open(str(dst), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            for frame in container.decode(stream):
                for converted in resampler.resample(frame):
                    data = converted.to_ndarray().tobytes()
                    out.writeframes(data)
                    frames += len(data) // 2
            for converted in resampler.resample(None):
                data = converted.to_ndarray().tobytes()
                out.writeframes(data)
                frames += len(data) // 2
    return int(frames / rate * 1000)


def quick_hash(path) -> str:
    """Cheap identity: size + first/last 64 KB. Full hash is wasted work here."""
    path = Path(path)
    size = path.stat().st_size
    digest = hashlib.sha256(str(size).encode())
    with path.open("rb") as f:
        digest.update(f.read(65536))
        if size > 65536:
            f.seek(max(0, size - 65536))
            digest.update(f.read(65536))
    return digest.hexdigest()[:32]
