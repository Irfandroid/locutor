import json
from pathlib import Path


def _ts(ms: int, sep: str) -> str:
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def srt_ts(ms: int) -> str:
    return _ts(ms, ",")


def vtt_ts(ms: int) -> str:
    return _ts(ms, ".")


def clock_ts(ms: int) -> str:
    h, rem = divmod(max(0, int(ms)), 3_600_000)
    m, rem = divmod(rem, 60_000)
    s = rem // 1000
    return f"{h:02d}:{m:02d}:{s:02d}"


def render_txt(segments) -> str:
    return "\n".join(seg["text"] for seg in segments) + "\n"


def render_clocked(segments) -> str:
    return "".join(f"[{clock_ts(seg['start_ms'])}] {seg['text']}\n" for seg in segments)


def render_srt(segments) -> str:
    blocks = []
    for i, seg in enumerate(segments, 1):
        blocks.append(f"{i}\n{srt_ts(seg['start_ms'])} --> {srt_ts(seg['end_ms'])}\n{seg['text']}\n")
    return "\n".join(blocks)


def render_vtt(segments) -> str:
    body = "".join(
        f"{vtt_ts(seg['start_ms'])} --> {vtt_ts(seg['end_ms'])}\n{seg['text']}\n\n"
        for seg in segments
    )
    return "WEBVTT\n\n" + body


def _job_value(job, key, default=None):
    try:
        keys = job.keys()
    except AttributeError:
        keys = job
    return job[key] if key in keys else default


def render_json(job, segments) -> str:
    created = _job_value(job, "created_at")
    return json.dumps({
        "app": "locutor",
        "schema": "locutor.transcript.v1",
        "file": job["path"],
        "audio_path": job["path"],
        "file_hash": _job_value(job, "file_hash", ""),
        "created_at": created,
        "model": job["model"],
        "device": job["device"],
        "compute_type": job["compute_type"],
        "duration_ms": job["duration_ms"],
        "rtf": job["rtf"],
        "segments": [
            {"start_ms": s["start_ms"], "end_ms": s["end_ms"], "text": s["text"],
             "lang": s["lang"], "edited": s["edited"], "flagged": s["flagged"]}
            for s in segments
        ],
    }, ensure_ascii=False, indent=2)


def write_exports(job, segments, out_dir) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(job["path"]).stem
    files = {
        f"{stem}.txt": render_txt(segments),
        f"{stem}.clocked.txt": render_clocked(segments),
        f"{stem}.srt": render_srt(segments),
        f"{stem}.vtt": render_vtt(segments),
        f"{stem}.json": render_json(job, segments),
    }
    written = []
    for name, content in files.items():
        path = out_dir / name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
