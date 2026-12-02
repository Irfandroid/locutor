# locutor

Transkripsi audio lokal untuk Windows. Drop rekaman meeting/conference, keluar transcript —
tanpa audio yang pernah dikirim ke jaringan.

![Screenshot](docs/screenshot.png)

## Kenapa

- **Lokal**: audio diproses di mesin sendiri. Satu-satunya koneksi keluar adalah unduhan model Whisper.
- **Tahan gangguan**: job dipecah per ≤5 menit, checkpoint di SQLite. Crash, `kill`, atau app ditutup → Resume, bukan mulai dari nol.
- **Jujur soal kecepatan**: RTF (real-time factor) diukur di mesin kamu, bukan tabel marketing.
- **Fleksibel**: model dipilih dari hardware yang benar-benar teruji (CPU ISA, NVIDIA/CUDA), bisa dioverride.

## Fitur

- Import drag & drop: mp3, m4a, wav, flac, ogg, opus, mp4, mkv, mov, webm.
- Antrean persisten, satu job aktif, progress + ETA dari RTF terukur.
- Chunking di titik paling senyap, deteksi bahasa per chunk (ID/EN campur).
- Glossary istilah teknis + context prompt per job.
- Viewer dengan search, edit per segmen (ikut ke export), badge low-confidence.
- Export: `txt`, `clocked.txt`, `srt`, `vtt`, `json`.
- Plugin Obsidian: impor transcript ke `inbox/` sebagai note bertimestamp (manual, tanpa auto-import).
- Tema retro shareware 90-an: satu tema, kontras terjaga, tanpa animasi.
- Mode offline tegas: tidak ada telemetri, tidak ada akun.

## Install

Download `locutor-setup-1.0.0.exe` from [Releases](https://github.com/Irfandroid/locutor/releases) and run it.

- Install **per user** di `%LOCALAPPDATA%\Programs\locutor`, tanpa admin/UAC.
- Start Menu shortcut + uninstaller; desktop shortcut opsional.
- Installer berbahasa Indonesia (bisa diganti English).
- Belum code-signed: SmartScreen akan memperingatkan. Klik **More info → Run anyway** hanya jika kamu percaya sumbernya.

Alternatif portable: unduh zip, ekstrak utuh, jalankan `locutor.exe`.

Model Whisper diunduh sekali saat job pertama (500 MB–1,5 GB) ke `%LOCALAPPDATA%\locutor\models`.
Aplikasi menampilkan peringatan + estimasi ukuran sebelum itu terjadi.

## Jalankan dari source

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app
```

Build exe + installer:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\build-installer.ps1 -Iscc "C:\Program Files\Inno Setup 6\ISCC.exe"
```

`build.ps1` saja menghasilkan folder portable; `build-installer.ps1` menambah
`installer\output\locutor-setup-1.0.0.exe` (butuh Inno Setup 6/7, tidak di-bundle).

## CLI (headless)

```powershell
.\.venv\Scripts\python.exe -m app.cli add "D:\audio\rapat.m4a"
.\.venv\Scripts\python.exe -m app.cli run
.\.venv\Scripts\python.exe -m app.cli list
.\.venv\Scripts\python.exe -m app.cli benchmark tests\fixtures\speech.wav --model small
```

Fixture audio tidak ikut repo (SAPI voice, Windows-only): `tests\fixtures\make_fixtures.ps1`.

## Output

Default `%LOCALAPPDATA%\locutor\exports\<nama>.{txt,clocked.txt,srt,vtt,json}`.
DB, model cache, log worker, dan file sementara ada di `%LOCALAPPDATA%\locutor`.
Set `LOCUTOR_HOME` untuk memindahkan semuanya.

SRT selalu digenerate ulang dari DB, jadi edit manual di UI tidak hilang saat export ulang.

## Obsidian

Transcript bisa diimpor ke vault sebagai note bertimestamp lewat plugin `locutor-notes`
(desktop, manual, tanpa auto-import). Unduh `locutor-obsidian-1.0.0.zip` dari Releases,
pasang ke `.obsidian/plugins/locutor-notes/`, lalu jalankan
`locutor notes: Import transkrip baru` dari Command Palette.

Panduan lengkap, format note, dan troubleshooting: [docs/OBSIDIAN.md](docs/OBSIDIAN.md).

## Model & kecepatan

Preset dipilih otomatis dari probe hardware (`app/hardware.py`):

| Tier | Kriteria | Model |
|---|---|---|
| Minimal | < 4 thread atau RAM < 7.5 GB | `small` |
| Seimbang | ≥ 4 thread, RAM ≥ 7.5 GB | `medium` |
| Kuat (CPU) | ≥ 8 thread, RAM ≥ 16 GB | `large-v3-turbo` |
| GPU CUDA | CTranslate2 melaporkan CUDA | `large-v3-turbo` |

Semua model multilingual. `distil-large-v3` sengaja tidak dipakai: English-only, merusak rekaman ID/EN.

Angka nyata di mesin dev (i5-7300U, 8 GB, tanpa GPU, `int8`, 3 thread):

| Model | Skenario | RTF |
|---|---|---|
| `small` | benchmark 30 s | 0.37x |
| `small` | job 28 s | 0.47x |
| `small` | job 346 s | 0.25x |
| `medium` | benchmark 30 s | 1.21x |
| `medium` | job 28 s | 1.51x |

Artinya 2 jam audio ≈ 30–60 menit (`small`) atau ≈ 3 jam (`medium`). GPU path belum diuji di hardware nyata.

## Privasi

- Tidak ada server, akun, analytics, atau upload audio.
- Kode jaringan diuji: `tests/test_no_network.py` memblokir `socket.connect` dan memastikan pipeline lokal tetap jalan.
- Satu-satunya request keluar: unduh model dari Hugging Face saat model belum ada di cache.

## Arsitektur

Lihat [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

CI: `.github/workflows/ci.yml` (Windows, Python 3.12).

## Batas yang diketahui

- Belum ada diarization (label pembicara), ringkasan otomatis, dan terjemahan.
- Refine pass (transkrip ulang segmen low-confidence dengan model lebih besar) belum ada; segmen ragu hanya ditandai.
- GPU/CUDA path belum diverifikasi di mesin NVIDIA.
- Job pertama setelah install memasukkan waktu unduh model ke RTF job tersebut.
- Exe/installer unsigned; SmartScreen tetap muncul. Tidak ada auto-update.
- Windows x64 saja; tidak ada build ARM64.

## Lisensi

MIT — lihat [LICENSE](LICENSE).
