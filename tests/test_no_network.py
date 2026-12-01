import pathlib
import socket

import app
from app import chunker, export
from conftest import write_speechlike_wav

ROOT = pathlib.Path(app.__file__).parent
BANNED = ("import requests", "import httpx", "import urllib", "from urllib",
          "import http.client")


def test_no_network_code_in_app():
    for py in ROOT.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for needle in BANNED:
            assert needle not in text, f"{needle} found in {py}"


def test_local_pipeline_does_not_open_sockets(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise AssertionError("network used")

    monkeypatch.setattr(socket.socket, "connect", boom)
    wav = write_speechlike_wav(tmp_path / "a.wav", seconds=3.0)
    ranges = chunker.plan(wav)
    assert ranges
    job = {"path": str(tmp_path / "a.wav"), "model": "small", "device": "cpu",
           "compute_type": "int8", "duration_ms": 3000, "rtf": None}
    segments = [{"start_ms": 0, "end_ms": 900, "text": "halo", "lang": "id",
                 "edited": 0, "flagged": 0}]
    export.write_exports(job, segments, tmp_path / "out")
    assert (tmp_path / "out" / "a.srt").exists()
