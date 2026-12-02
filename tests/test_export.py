import json

from app import export

JOB = {"path": r"C:\audio\rapat q4.m4a", "model": "small", "device": "cpu",
       "compute_type": "int8", "duration_ms": 3_730_000, "rtf": 2.5}
SEGMENTS = [
    {"start_ms": 3_120, "end_ms": 7_480, "text": "Oke kita mulai.", "lang": "id",
     "edited": 0, "flagged": 0},
    {"start_ms": 3_725_000, "end_ms": 3_730_000, "text": "Selesai.", "lang": "en",
     "edited": 0, "flagged": 1},
]


def test_srt_timestamps():
    text = export.render_srt(SEGMENTS)
    assert "00:00:03,120 --> 00:00:07,480" in text
    assert "01:02:05,000 --> 01:02:10,000" in text


def test_vtt_header_and_clock():
    text = export.render_vtt(SEGMENTS)
    assert text.startswith("WEBVTT\n\n")
    assert "00:00:03.120 --> 00:00:07.480" in text


def test_exports_written(tmp_path):
    paths = export.write_exports(JOB, SEGMENTS, tmp_path)
    names = {p.name for p in paths}
    assert names == {"rapat q4.txt", "rapat q4.clocked.txt", "rapat q4.srt",
                     "rapat q4.vtt", "rapat q4.json"}
    assert "Oke kita mulai." in (tmp_path / "rapat q4.txt").read_text(encoding="utf-8")


def test_json_carries_import_metadata():
    payload = json.loads(export.render_json(JOB, SEGMENTS))
    assert payload["app"] == "locutor"
    assert payload["schema"] == "locutor.transcript.v1"
    assert payload["audio_path"] == JOB["path"]
    assert payload["segments"][0]["text"] == "Oke kita mulai."


def test_clocked_text():
    assert export.render_clocked(SEGMENTS).startswith("[00:00:03] Oke kita mulai.")
