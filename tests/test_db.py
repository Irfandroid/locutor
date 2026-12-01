import time

from app import db


def make_job(con, tmp_path):
    return db.add_job(con, tmp_path / "a.wav", 1000, "small", "cpu", "int8", "cpu-small")


def test_resume_picks_unfinished_chunk(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    job_id = make_job(con, tmp_path)
    db.save_chunk_plan(con, job_id, [(0, 1000), (1000, 2000), (2000, 3000)], 1)
    db.mark_chunk_done(con, job_id, 0)
    db.mark_chunk_done(con, job_id, 1)
    chunk = db.next_pending_chunk(con, job_id)
    assert chunk["idx"] == 2
    assert db.chunk_counts(con, job_id) == (2, 3)


def test_fail_orphans_only_stale(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    stale = make_job(con, tmp_path)
    fresh = make_job(con, tmp_path)
    db.update_job(con, stale, status="transcribing", heartbeat_at=int(time.time()) - 600)
    db.update_job(con, fresh, status="transcribing", heartbeat_at=db.now())
    assert db.fail_orphans(con, stale_s=60) == 1
    assert db.get_job(con, stale)["status"] == "failed"
    assert db.get_job(con, fresh)["status"] == "transcribing"


def test_remaining_ms_counts_pending_only(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    job_id = make_job(con, tmp_path)
    db.save_chunk_plan(con, job_id, [(0, 1000), (1000, 3000)], 1)
    db.mark_chunk_done(con, job_id, 0)
    assert db.remaining_ms(con, job_id) == 2000


def test_init_migrates_old_segments_table(tmp_path):
    con = db.connect(tmp_path / "old.db")
    con.execute(
        "CREATE TABLE segments (job_id INTEGER, idx INTEGER, start_ms INTEGER,"
        " end_ms INTEGER, text TEXT, lang TEXT, edited INTEGER, flagged INTEGER,"
        " PRIMARY KEY(job_id, idx))"
    )
    con.commit()
    db.init(con)
    cols = {row["name"] for row in con.execute("PRAGMA table_info(segments)")}
    assert "chunk_idx" in cols


def test_add_segments_replaces_same_chunk(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    job_id = make_job(con, tmp_path)
    db.add_segments(con, job_id, 0, [(0, 900, "halo", "id", 0)])
    db.add_segments(con, job_id, 0, [(0, 900, "halo lagi", "id", 0)])
    rows = db.segments(con, job_id)
    assert len(rows) == 1
    assert rows[0]["text"] == "halo lagi"


def test_glossary_roundtrip(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    db.set_glossary(con, ["Kubernetes", " deploy ", ""])
    assert db.glossary_terms(con) == ["Kubernetes", "deploy"]


def test_settings_defaults(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.init(con)
    assert db.get_setting(con, "language") == "auto"
    db.set_setting(con, "language", "id")
    assert db.get_setting(con, "language") == "id"
