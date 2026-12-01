import pytest

from app import config, db
from app.worker import run_job
from conftest import write_speechlike_wav


def test_failed_decode_marks_job_failed(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "TMP_DIR", tmp_path / "tmp")
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    job_id = db.add_job(con, tmp_path / "missing.wav", 0, "small", "cpu", "int8", "cpu-small")
    with pytest.raises(SystemExit):
        run_job(job_id, con)
    job = db.get_job(con, job_id)
    assert job["status"] == "failed"
    assert job["error"]


def test_finalize_with_all_chunks_done(monkeypatch, tmp_path):
    """Resume path: no model needed when every chunk is already done."""
    monkeypatch.setattr(config, "TMP_DIR", tmp_path / "tmp")
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    wav = write_speechlike_wav(tmp_path / "speech.wav", seconds=3.0, silences=())
    job_id = db.add_job(con, wav, 3000, "small", "cpu", "int8", "cpu-small")
    db.save_chunk_plan(con, job_id, [(0, 3000)], 1)
    db.mark_chunk_done(con, job_id, 0)
    db.set_setting(con, "output_dir", str(tmp_path / "out"))

    run_job(job_id, con)

    job = db.get_job(con, job_id)
    assert job["status"] == "done"
    assert job["rtf"] is not None
    assert (tmp_path / "out" / "speech.srt").exists()
    assert not (tmp_path / "tmp" / f"job-{job_id}.wav").exists()
