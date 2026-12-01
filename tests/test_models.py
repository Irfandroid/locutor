from app import config, hardware
from app.transcribe import is_cached, model_cache_percent


def test_is_cached_reads_hf_cache_layout(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path)
    assert not is_cached("small")
    snapshot = tmp_path / "models--Systran--faster-whisper-small" / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").write_bytes(b"x")
    assert is_cached("small")
    assert not is_cached("distil-large-v3")


def test_cache_percent_is_clamped(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path)
    monkeypatch.setitem(hardware.REQUIRED_BYTES, "small", 1)  # 1 MB target
    snapshot = tmp_path / "models--Systran--faster-whisper-small" / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").write_bytes(b"x" * (2 * 1024 * 1024))
    assert model_cache_percent("small") == 99

