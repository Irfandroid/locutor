import argparse
import sys
import time
import traceback
from pathlib import Path

from . import chunker, config, db, export, media
from .transcribe import Transcriber


def _log(job_id: int, message: str) -> None:
    line = f"[job {job_id}] {message}"
    try:
        print(line, flush=True)
    except (AttributeError, OSError):
        pass  # windowed exe has no stdout
    try:
        log_dir = config.APP_DIR / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / f"worker-{job_id}.log").open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _wav_ready(wav: Path) -> bool:
    return wav.exists() and wav.stat().st_size > 44


def run_job(job_id: int, con=None) -> None:
    config.ensure_dirs()
    own_con = con is None
    con = con or db.connect()
    db.init(con)
    job = db.get_job(con, job_id)
    if job is None:
        raise SystemExit(f"job {job_id} not found")

    wav = config.TMP_DIR / f"job-{job_id}.wav"
    started = time.time()
    try:
        if not _wav_ready(wav):
            db.update_job(con, job_id, status="preparing", started_at=db.now(),
                          heartbeat_at=db.now(), error=None)
            _log(job_id, f"decoding {job['path']}")
            duration = media.normalize(job["path"], wav)
            db.update_job(con, job_id, duration_ms=duration,
                          file_hash=media.quick_hash(job["path"]),
                          stage="audio siap")
            job = db.get_job(con, job_id)

        if db.chunk_counts(con, job_id)[1] == 0 or job["chunker_version"] != chunker.CHUNKER_VERSION:
            _log(job_id, "planning chunks")
            ranges = chunker.plan(wav)
            if not ranges:
                raise ValueError("audio is empty")
            db.save_chunk_plan(con, job_id, ranges, chunker.CHUNKER_VERSION)
            con.execute("DELETE FROM segments WHERE job_id=?", (job_id,))
            con.commit()

        db.update_job(con, job_id, status="transcribing", heartbeat_at=db.now())
        threads = int(db.get_setting(con, "threads") or 3)
        db.update_job(con, job_id, stage="menyiapkan model")
        transcriber = Transcriber(
            job["model"], job["device"], job["compute_type"], threads,
            beam=job["beam"], batch=job["batch"],
        )
        transcriber.load()
        db.update_job(con, job_id, stage="model siap", heartbeat_at=db.now())
        hotwords = ", ".join(db.glossary_terms(con)[:50])[:500]
        done, total = db.chunk_counts(con, job_id)
        _log(job_id, f"transcribing {total} chunks with {job['model']} on {job['device']}")

        while True:
            chunk = db.next_pending_chunk(con, job_id)
            if chunk is None:
                break
            db.update_job(con, job_id, heartbeat_at=db.now())
            _log(job_id, f"chunk {chunk['idx']}: {chunk['start_ms']}-{chunk['end_ms']} ms")
            db.update_job(con, job_id, stage=f"chunk {chunk['idx'] + 1}/{total}")
            try:
                got = transcriber.transcribe_chunk(
                    wav, chunk["start_ms"], chunk["end_ms"],
                    job["lang_mode"], hotwords, job["context_prompt"],
                )
            except Exception:
                if transcriber.device != "cuda":
                    raise
                # GPU failed mid-job (OOM/driver): finish on CPU, say so.
                _log(job_id, "GPU failed, falling back to CPU")
                transcriber = Transcriber(job["model"], "cpu", "int8", threads,
                                          beam=job["beam"], batch=0)
                db.update_job(con, job_id, device="cpu", compute_type="int8",
                              downgraded=1)
                got = transcriber.transcribe_chunk(
                    wav, chunk["start_ms"], chunk["end_ms"],
                    job["lang_mode"], hotwords, job["context_prompt"],
                )
            db.add_segments(con, job_id, chunk["idx"], got)
            db.mark_chunk_done(con, job_id, chunk["idx"])
            db.update_job(con, job_id, heartbeat_at=db.now())

        db.update_job(con, job_id, status="finalizing", heartbeat_at=db.now(),
                      stage="menulis hasil")
        job = db.get_job(con, job_id)
        elapsed = time.time() - started
        rtf = elapsed / (job["duration_ms"] / 1000) if job["duration_ms"] else None
        db.update_job(con, job_id, rtf=rtf)
        job = db.get_job(con, job_id)
        segments = db.segments(con, job_id)
        out_dir = db.get_setting(con, "output_dir") or str(config.DEFAULT_OUTPUT_DIR)
        written = export.write_exports(job, segments, out_dir)
        db.update_job(con, job_id, status="done", finished_at=db.now(),
                      error=None, stage="")
        if rtf:
            db.record_benchmark(con, job["device"], job["model"], job["compute_type"], rtf)
        _log(job_id, f"done, rtf={rtf:.2f} " if rtf else "done ")
        _log(job_id, f"wrote {len(written)} files to {out_dir}")

        if db.get_setting(con, "delete_audio") == "1":
            try:
                Path(job["path"]).unlink(missing_ok=True)
                db.update_job(con, job_id, audio_deleted=1)
            except OSError as exc:
                _log(job_id, f"could not delete source: {exc}")
        wav.unlink(missing_ok=True)
    except Exception as exc:  # noqa: BLE001 - worker must persist any failure
        _log(job_id, "FAILED:\n" + traceback.format_exc())
        db.update_job(con, job_id, status="failed", error=str(exc)[:500],
                      finished_at=db.now(), stage="")
        raise SystemExit(1)
    finally:
        if own_con:
            con.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="locutor-worker")
    parser.add_argument("--job-id", type=int, required=True)
    args = parser.parse_args(argv)
    run_job(args.job_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
