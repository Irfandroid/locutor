import argparse
import sys
import time
from pathlib import Path

from . import config, db, hardware, media
from .transcribe import Transcriber, is_cached
from .worker import run_job


def _add(con, files, model_override=None, lang="auto", context=""):
    profile = hardware.probe()
    preset = hardware.choose_preset(profile)
    print(hardware.describe(profile))
    print(f"preset: {preset['tier']} -> {preset['model']} ({preset['device']}/{preset['compute_type']})")
    model = model_override or preset["model"]
    if not is_cached(model) and not hardware.disk_ok(profile, model):
        print(f"refusing: disk too small to download model {model}", file=sys.stderr)
        return
    for name in files:
        path = Path(name).expanduser()
        if not path.is_file():
            print(f"skip (not a file): {path}", file=sys.stderr)
            continue
        info = media.probe(path)
        job_id = db.add_job(
            con, path, info["duration_ms"], model, preset["device"],
            preset["compute_type"], preset["preset"], preset["beam"],
            preset["batch"], lang, context,
        )
        print(f"queued #{job_id} {path.name} ({info['duration_ms'] / 1000:.0f}s)")


def _benchmark(con, path, seconds, model):
    profile = hardware.probe()
    preset = hardware.choose_preset(profile)
    wav = config.TMP_DIR / "benchmark.wav"
    config.ensure_dirs()
    duration = media.normalize(path, wav)
    end = min(duration, seconds * 1000)
    transcriber = Transcriber(model, preset["device"], preset["compute_type"],
                              preset["threads"], beam=1)
    transcriber.load()  # keep model download/load out of the RTF measurement
    started = time.time()
    segments = transcriber.transcribe_chunk(wav, 0, end, "auto")
    elapsed = time.time() - started
    rtf = elapsed / (end / 1000)
    db.record_benchmark(con, preset["device"], model, preset["compute_type"], rtf)
    print(f"model={model} device={preset['device']} audio={end / 1000:.1f}s "
          f"elapsed={elapsed:.1f}s rtf={rtf:.2f}x")
    for seg in segments[:3]:
        print(f"  {seg[2]}")


def main(argv=None) -> int:
    config.ensure_dirs()
    con = db.connect()
    db.init(con)
    db.fail_orphans(con)

    parser = argparse.ArgumentParser(prog="locutor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("add", help="queue files")
    add.add_argument("files", nargs="+")
    add.add_argument("--model")
    add.add_argument("--lang", default="auto", choices=["auto", "id", "en"])
    add.add_argument("--context", default="")

    sub.add_parser("run", help="transcribe queued jobs one by one")
    sub.add_parser("list", help="show jobs")

    bench = sub.add_parser("benchmark", help="measure RTF on the first N seconds")
    bench.add_argument("file")
    bench.add_argument("--seconds", type=int, default=60)
    bench.add_argument("--model", default="small")

    args = parser.parse_args(argv)

    if args.cmd == "add":
        _add(con, args.files, args.model, args.lang, args.context)
    elif args.cmd == "run":
        while True:
            job = db.next_queued(con)
            if job is None:
                break
            print(f"--- job #{job['id']} {Path(job['path']).name}")
            try:
                run_job(job["id"], con)
            except SystemExit:
                print("job failed, continuing", file=sys.stderr)
    elif args.cmd == "list":
        for job in db.list_jobs(con):
            rtf = f"{job['rtf']:.2f}x" if job["rtf"] else "-"
            print(f"#{job['id']:<3} {job['status']:<10} {Path(job['path']).name:<40} "
                  f"{job['duration_ms'] / 1000:>7.0f}s {job['model']:<18} rtf={rtf}")
    elif args.cmd == "benchmark":
        _benchmark(con, args.file, args.seconds, args.model)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
