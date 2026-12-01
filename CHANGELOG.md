# Changelog

## 1.0.0 — 2026-12-01

Rilis publik pertama.

### Aplikasi

- Antrean persisten dengan chunk ≤5 menit, resume setelah crash/kill, deteksi orphan saat start.
- Worker subprocess terpisah: cancel = kill, UI tidak pernah freeze; fallback CPU bila GPU gagal.
- Deteksi bahasa per chunk untuk rekaman Indonesia/Inggris campur.
- Glossary istilah teknis + context prompt per job; segmen low-confidence ditandai.
- Viewer dengan search dan edit per segmen; export `txt`, `clocked.txt`, `srt`, `vtt`, `json`.
- Preset model otomatis dari probe CPU/RAM/GPU/CUDA; model multilingual saja.
- Tema retro shareware 90-an, empty state, drag & drop, ETA dari RTF terukur, tahap job terlihat.
- Dialog kegagalan dengan detail error; retry tanpa mengulang chunk yang sudah selesai.

### Distribusi

- Installer per-user (Inno Setup), tanpa admin, Start Menu + uninstaller, wizard Indonesia/English.
- Ikon dan metadata versi pada exe.
- Build portable zip sebagai alternatif.

### Diketahui belum ada

- Code signing (SmartScreen tetap muncul), auto-update, ARM64.
- Diarization, ringkasan, terjemahan, refine pass.
- Verifikasi GPU CUDA di hardware nyata.
