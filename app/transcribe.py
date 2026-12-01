import wave

import numpy as np

from . import config


def read_slice(wav_path, start_ms: int, end_ms: int, rate: int = 16000) -> np.ndarray:
    with wave.open(str(wav_path)) as w:
        w.setpos(int(start_ms * rate / 1000))
        data = w.readframes(max(0, int((end_ms - start_ms) * rate / 1000)))
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def is_cached(model_name: str) -> bool:
    """True when faster-whisper already has a finished model on disk."""
    return any(_repo_dir(model_name).glob("snapshots/*/model.bin"))


def _repo_dir(model_name: str):
    from faster_whisper.utils import _MODELS  # private but pinned in requirements

    repo = _MODELS.get(model_name, model_name)
    return config.MODEL_DIR / ("models--" + repo.replace("/", "--"))


def model_cache_bytes(model_name: str) -> int:
    folder = _repo_dir(model_name)
    if not folder.exists():
        return 0
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def model_cache_percent(model_name: str) -> int:
    """Rough download progress from cache size; never exact, good enough for UI."""
    from .hardware import REQUIRED_BYTES

    required = REQUIRED_BYTES.get(model_name, 2000) * 1024 * 1024
    return min(99, int(model_cache_bytes(model_name) / required * 100))


class Transcriber:
    def __init__(self, model_name: str, device: str = "cpu", compute_type: str = "int8",
                 threads: int = 3, beam: int = 1, batch: int = 0):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type
        self.threads = threads
        self.beam = beam
        self.batch = batch
        self._model = None

    def load(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_name,
                device=self.device,
                compute_type=self.compute_type,
                cpu_threads=self.threads,
                download_root=str(config.MODEL_DIR),
            )
        return self._model

    def transcribe_chunk(self, wav_path, start_ms: int, end_ms: int,
                         lang_mode: str = "auto", hotwords: str = "",
                         prompt: str = "") -> list[tuple[int, int, str, str, int]]:
        audio = read_slice(wav_path, start_ms, end_ms)
        if audio.size == 0 or float(np.abs(audio).max()) < 1e-4:
            return []

        options = dict(
            language=None if lang_mode == "auto" else lang_mode,
            beam_size=self.beam,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
            condition_on_previous_text=False,
            temperature=0.0,
            no_speech_threshold=0.6,
            compression_ratio_threshold=2.4,
            log_prob_threshold=-1.0,
        )
        if hotwords:
            options["hotwords"] = hotwords
        if prompt:
            options["initial_prompt"] = prompt

        try:
            raw, info = self.load().transcribe(audio, **options)
        except TypeError:
            options.pop("hotwords", None)
            raw, info = self.load().transcribe(audio, **options)

        out = []
        previous, repeats = "", 0
        for seg in raw:
            text = seg.text.strip()
            if not text:
                continue
            repeats = repeats + 1 if text == previous else 1
            previous = text
            if repeats >= 3:
                continue
            flagged = int(seg.avg_logprob < -1.0 or seg.compression_ratio > 2.4)
            out.append((
                start_ms + int(seg.start * 1000),
                start_ms + int(seg.end * 1000),
                text,
                getattr(seg, "language", None) or info.language,
                flagged,
            ))
        return out
