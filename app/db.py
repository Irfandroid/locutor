import sqlite3
import time
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL,
  file_hash TEXT DEFAULT '',
  duration_ms INTEGER DEFAULT 0,
  model TEXT NOT NULL,
  device TEXT DEFAULT 'cpu',
  compute_type TEXT DEFAULT 'int8',
  preset TEXT DEFAULT '',
  beam INTEGER DEFAULT 1,
  batch INTEGER DEFAULT 0,
  lang_mode TEXT DEFAULT 'auto',
  context_prompt TEXT DEFAULT '',
  status TEXT NOT NULL,
  stage TEXT DEFAULT '',
  rtf REAL,
  chunker_version INTEGER DEFAULT 1,
  heartbeat_at INTEGER DEFAULT 0,
  downgraded INTEGER DEFAULT 0,
  error TEXT,
  created_at INTEGER NOT NULL,
  started_at INTEGER,
  finished_at INTEGER,
  audio_deleted INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chunks (
  job_id INTEGER NOT NULL,
  idx INTEGER NOT NULL,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  PRIMARY KEY (job_id, idx)
);
CREATE TABLE IF NOT EXISTS segments (
  job_id INTEGER NOT NULL,
  idx INTEGER NOT NULL,
  chunk_idx INTEGER NOT NULL DEFAULT -1,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  text TEXT NOT NULL,
  lang TEXT,
  edited INTEGER DEFAULT 0,
  flagged INTEGER DEFAULT 0,
  PRIMARY KEY (job_id, idx)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS glossary (term TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS benchmarks (
  device TEXT NOT NULL,
  model TEXT NOT NULL,
  compute_type TEXT NOT NULL,
  rtf REAL NOT NULL,
  created_at INTEGER NOT NULL,
  PRIMARY KEY (device, model, compute_type)
);
"""

JOB_FIELDS = {
    "file_hash", "duration_ms", "model", "device", "compute_type", "preset",
    "beam", "batch", "lang_mode", "context_prompt", "status", "stage", "rtf",
    "heartbeat_at",
    "downgraded", "error", "started_at", "finished_at", "audio_deleted",
}


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    return con


def _ensure_column(con: sqlite3.Connection, table: str, column: str, decl: str) -> None:
    cols = {row["name"] for row in con.execute(f"PRAGMA table_info({table})")}
    if column not in cols:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")


def init(con: sqlite3.Connection) -> None:
    con.executescript(SCHEMA)
    # Columns added after the first release; ALTER keeps existing DBs usable.
    _ensure_column(con, "segments", "chunk_idx", "INTEGER NOT NULL DEFAULT -1")
    _ensure_column(con, "jobs", "beam", "INTEGER DEFAULT 1")
    _ensure_column(con, "jobs", "batch", "INTEGER DEFAULT 0")
    _ensure_column(con, "jobs", "stage", "TEXT DEFAULT ''")
    con.commit()


def now() -> int:
    return int(time.time())


def add_job(con, path, duration_ms, model, device, compute_type, preset,
            beam=1, batch=0, lang_mode="auto", context_prompt="") -> int:
    path = Path(path).resolve()
    cur = con.execute(
        "INSERT INTO jobs(path, duration_ms, model, device, compute_type, preset,"
        " beam, batch, lang_mode, context_prompt, status, created_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (str(path), duration_ms, model, device, compute_type, preset,
         beam, batch, lang_mode, context_prompt, "queued", now()),
    )
    con.commit()
    return cur.lastrowid


def get_job(con, job_id: int):
    return con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()


def list_jobs(con, limit: int = 200):
    return con.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def update_job(con, job_id: int, **fields) -> None:
    bad = set(fields) - JOB_FIELDS
    if bad:
        raise ValueError(f"unknown job fields: {bad}")
    sets = ", ".join(f"{k}=?" for k in fields)
    con.execute(f"UPDATE jobs SET {sets} WHERE id=?", (*fields.values(), job_id))
    con.commit()


def next_queued(con):
    return con.execute(
        "SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1"
    ).fetchone()


def fail_orphans(con, stale_s: int = 60) -> int:
    cutoff = now() - stale_s
    cur = con.execute(
        "UPDATE jobs SET status='failed', error='interrupted (app closed or worker died)'"
        " WHERE status IN ('preparing','transcribing','finalizing') AND heartbeat_at < ?",
        (cutoff,),
    )
    con.commit()
    return cur.rowcount


def save_chunk_plan(con, job_id: int, ranges, chunker_version: int) -> None:
    con.execute("DELETE FROM chunks WHERE job_id=?", (job_id,))
    con.executemany(
        "INSERT INTO chunks(job_id, idx, start_ms, end_ms) VALUES (?,?,?,?)",
        [(job_id, i, s, e) for i, (s, e) in enumerate(ranges)],
    )
    con.execute("UPDATE jobs SET chunker_version=? WHERE id=?", (chunker_version, job_id))
    con.commit()


def chunk_counts(con, job_id: int):
    row = con.execute(
        "SELECT COUNT(*) total, SUM(status='done') done FROM chunks WHERE job_id=?",
        (job_id,),
    ).fetchone()
    return row["done"] or 0, row["total"] or 0


def remaining_ms(con, job_id: int) -> int:
    row = con.execute(
        "SELECT COALESCE(SUM(end_ms - start_ms), 0) FROM chunks"
        " WHERE job_id=? AND status='pending'",
        (job_id,),
    ).fetchone()
    return int(row[0])


def next_pending_chunk(con, job_id: int):
    return con.execute(
        "SELECT idx, start_ms, end_ms FROM chunks WHERE job_id=? AND status='pending'"
        " ORDER BY idx LIMIT 1",
        (job_id,),
    ).fetchone()


def mark_chunk_done(con, job_id: int, idx: int) -> None:
    con.execute("UPDATE chunks SET status='done' WHERE job_id=? AND idx=?", (job_id, idx))
    con.commit()


def add_segments(con, job_id: int, chunk_idx: int, segments) -> None:
    """segments: iterable of (start_ms, end_ms, text, lang, flagged).

    Replaces any prior rows for this chunk: a crash between insert and
    mark_chunk_done must not duplicate text on resume.
    """
    con.execute("DELETE FROM segments WHERE job_id=? AND chunk_idx=?",
                (job_id, chunk_idx))
    base = con.execute(
        "SELECT COALESCE(MAX(idx), -1) + 1 FROM segments WHERE job_id=?", (job_id,)
    ).fetchone()[0]
    con.executemany(
        "INSERT OR REPLACE INTO segments(job_id, idx, chunk_idx, start_ms, end_ms,"
        " text, lang, flagged) VALUES (?,?,?,?,?,?,?,?)",
        [(job_id, base + i, chunk_idx, *seg) for i, seg in enumerate(segments)],
    )
    con.commit()


def segments(con, job_id: int):
    return con.execute(
        "SELECT * FROM segments WHERE job_id=? ORDER BY start_ms", (job_id,)
    ).fetchall()


def update_segment_text(con, job_id: int, idx: int, text: str) -> None:
    con.execute(
        "UPDATE segments SET text=?, edited=1 WHERE job_id=? AND idx=?", (text, job_id, idx)
    )
    con.commit()


def get_setting(con, key: str, default: str | None = None) -> str:
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if row:
        return row["value"]
    return config.DEFAULTS.get(key, default if default is not None else "")


def set_setting(con, key: str, value: str) -> None:
    con.execute(
        "INSERT INTO settings(key, value) VALUES (?,?)"
        " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )
    con.commit()


def glossary_terms(con) -> list[str]:
    return [r["term"] for r in con.execute("SELECT term FROM glossary ORDER BY term")]


def set_glossary(con, terms: list[str]) -> None:
    con.execute("DELETE FROM glossary")
    con.executemany(
        "INSERT OR IGNORE INTO glossary(term) VALUES (?)",
        [(t.strip(),) for t in terms if t.strip()],
    )
    con.commit()


def record_benchmark(con, device: str, model: str, compute_type: str, rtf: float) -> None:
    con.execute(
        "INSERT INTO benchmarks(device, model, compute_type, rtf, created_at)"
        " VALUES (?,?,?,?,?) ON CONFLICT(device, model, compute_type)"
        " DO UPDATE SET rtf=excluded.rtf, created_at=excluded.created_at",
        (device, model, compute_type, rtf, now()),
    )
    con.commit()


def median_rtf(con, device: str, model: str, compute_type: str) -> float | None:
    rows = con.execute(
        "SELECT rtf FROM jobs WHERE device=? AND model=? AND compute_type=?"
        " AND rtf IS NOT NULL ORDER BY id DESC LIMIT 3",
        (device, model, compute_type),
    ).fetchall()
    if not rows:
        row = con.execute(
            "SELECT rtf FROM benchmarks WHERE device=? AND model=? AND compute_type=?",
            (device, model, compute_type),
        ).fetchone()
        return row["rtf"] if row else None
    values = sorted(r["rtf"] for r in rows)
    return values[len(values) // 2]
