# Architecture

Windows-only desktop transcription. Python 3.12, PySide6, faster-whisper (CTranslate2), PyAV, SQLite.

## Constraints that shaped it

| Constraint | Consequence |
|---|---|
| Target laptop: i5-7300U (2c/4t), 8 GB RAM, no CUDA, ~8 GB free disk | CPU `int8`, `small`/`medium` only, DSLR-sized models ruled out |
| Audio must never leave the machine | No cloud API path at all; download is the only network code |
| 2-hour files, single user | One job at a time, chunked checkpoints, persistent queue |
| Mixed Indonesian/English tech speech | Multilingual models only; `distil-*` models rejected (English-only) |

## Components

```
launcher.py                  frozen/source entry point: UI, --worker, --selftest
app/
  config.py                  paths under %LOCALAPPDATA%\locutor, defaults
  db.py                      schema, migrations, all queries
  hardware.py                probe CPU/RAM/GPU/CUDA -> preset
  media.py                   PyAV probe/decode -> 16 kHz mono WAV, quick hash
  chunker.py                 silence-snapped chunk plan (deterministic)
  transcribe.py              faster-whisper wrapper, per-chunk language detect
  export.py                  txt / clocked.txt / srt / vtt / json from DB rows
  worker.py                  job runner subprocess
  cli.py                     add / run / list / benchmark
  ui/main.py                 Qt window, queue, transcript, settings
  ui/theme.py                single retro stylesheet + palette
installer/locutor.iss        per-user Inno Setup script
build.ps1                    PyInstaller one-folder build
build-installer.ps1          build.ps1 + Inno Setup
obsidian-plugin/             desktop Obsidian plugin (TypeScript, esbuild)
```

No plugin system, no service layer, no ORM. SQLite + plain functions.

## Job lifecycle

```
queued → preparing → transcribing → finalizing → done
   ↑          │            │             │
   └── retry ─┴─ failed ◄───┴── canceled ◄┘
```

- **preparing**: decode to `tmp/job-<id>.wav`, record duration + quick hash, build chunk plan.
- **transcribing**: loop `next_pending_chunk`; one transaction per chunk: replace that chunk's segments + mark done + heartbeat.
- **finalizing**: compute RTF, write exports, mark done, delete temp WAV, optionally delete source.
- Failure persists `error`, keeps the WAV so retry skips decoding.
- Orphan recovery: startup marks `preparing/transcribing/finalizing` with heartbeat older than 60 s as `failed`; UI shows Retry.

Worker runs as a subprocess. Cancel = kill the process; crash isolation; Qt loop never runs inference.

## Chunking and resume

`chunker.py` computes an RMS envelope per 20 ms frame, then picks the quietest frame within ±20 s of each 5-minute target. Chunks never overlap, so no duplicated text. Tail must be ≥30 s, otherwise it merges into the previous chunk.

The plan is persisted before transcription, so resume does not recompute VAD and does not depend on library versions (`chunker_version` invalidates old plans).

Segments are keyed by `(job_id, chunk_idx)`; re-running a chunk replaces its rows. A crash between insert and `mark_chunk_done` cannot duplicate text.

## Data model

```sql
jobs(id, path, file_hash, duration_ms, model, device, compute_type, preset,
     beam, batch, lang_mode, context_prompt, status, stage, rtf,
     chunker_version, heartbeat_at, downgraded, error, created_at,
     started_at, finished_at, audio_deleted)
chunks(job_id, idx, start_ms, end_ms, status)          -- status: pending|done
segments(job_id, idx, chunk_idx, start_ms, end_ms, text, lang, edited, flagged)
settings(key, value)
glossary(term)
benchmarks(device, model, compute_type, rtf, created_at)
```

`segments` is the source of truth. Export always regenerates from it, so manual edits survive.

## Language and quality

- `language=None` per chunk → Whisper detects per call; language stored per segment. Lock `id`/`en` optionally when a recording is single-language.
- `beam_size=1` on CPU (speed), `5` on GPU; `condition_on_previous_text=False` to stop repetition loops; `temperature=0`.
- Glossary (≤50 terms, ≤500 chars) passed as `hotwords`; per-job context prompt passed as `initial_prompt`.
- Segments with `avg_logprob < -1.0` or `compression_ratio > 2.4` are stored with `flagged=1` and shown with a tooltip.
- Three identical consecutive segment texts are dropped as hallucination.

## Hardware policy

`probe()` uses real checks: `ctranslate2.get_supported_compute_types("cpu"/"cuda")`, `nvidia-smi`, `GlobalMemoryStatusEx`, disk free. GPU is used only when CTranslate2 reports CUDA; Intel/AMD iGPUs stay on CPU (CTranslate2 has no Vulkan/DirectML path).

Policy table lives in `hardware.choose_preset`; unit tests pin every branch with fake profiles.

Runtime GPU failure (OOM/driver) mid-job downgrades to CPU, records `downgraded=1`, retries the failing chunk once, and the job continues.

## Export

`write_exports` writes five files next to the configured output dir. SRT/VTT timestamps are `HH:MM:SS,mmm` derived from segment start/end. JSON carries job metadata + segments for scripting.

## Obsidian plugin

`exports/*.json` is the integration contract: `app`, `schema: locutor.transcript.v1`,
`file_hash`, `created_at`, `audio_path`, `segments[]`. The plugin (`obsidian-plugin/`)
reads that folder with Node `fs` (desktop only), renders Markdown, and writes through the
Obsidian vault API. Dedupe keys on `file_hash|file|duration|segment count`; an existing note
is never overwritten. `render.ts` and `importer.ts` are Obsidian-free and unit-tested;
`main.ts` is the thin wiring layer.

## Packaging

PyInstaller one-folder (`build.ps1`), ~350 MB, custom icon + version metadata. Windowed,
so there is no stdout: worker logs to `%LOCALAPPDATA%\locutor\logs\worker-<id>.log`.

`installer/locutor.iss` wraps the folder in a per-user Inno Setup installer
(`{localappdata}\Programs\locutor`, Start Menu, optional desktop shortcut, uninstaller,
Indonesian + English wizard). `PrivilegesRequired=lowest` means no UAC prompt.
Unsigned: SmartScreen warns; there is no certificate, so this is documented, not hidden.

Frozen UI spawns `locutor.exe --worker --job-id N`; source UI spawns `python -m app.worker`.
`--selftest` builds the window offscreen and writes a marker file — used to smoke-test the build.

## Decisions

| Decision | Reason | Trade-off |
|---|---|---|
| faster-whisper/CTranslate2 | CPU-only, int8, AVX2 | No Vulkan/AMD GPU path |
| `medium` default on 8 GB CPU | "Kubernetes" correct where `small` said "Kubernets"; RTF 1.5x acceptable | ~3h for a 2h file |
| SQLite queue | crash-safe resume with zero infra | single machine only |
| Subprocess worker | kill/cancel and crash isolation | spawn overhead, IPC via DB |
| No diarization | `pyannote` + torch needs ~2 GB RAM/disk on an 8 GB/7.5 GB-free machine | no speaker labels in v1 |
| No cloud fallback | user requirement: local | bad audio stays bad |

## Testing

- Unit: chunker boundaries, export formats (>1 h timestamps), DB resume/idempotency/migration, hardware policy branches, model-cache detection.
- Integration: worker failure path, finalize path without model, no-network guard.
- Manual/recorded: real jobs, kill-and-resume via exe, UI selftest, native window launch.

Not tested: CUDA path on real NVIDIA hardware, installer, code signing, long multi-hour sessions beyond 6 minutes of audio.
