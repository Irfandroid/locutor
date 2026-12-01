from app import config
from app.transcribe import is_cached


def test_is_cached_reads_hf_cache_layout(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path)
    assert not is_cached("small")
    snapshot = tmp_path / "models--Systran--faster-whisper-small" / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").write_bytes(b"x")
    assert is_cached("small")
    assert not is_cached("distil-large-v3")
