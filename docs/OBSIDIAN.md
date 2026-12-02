# Obsidian: locutor notes

Plugin Obsidian untuk mengubah transcript locutor menjadi catatan bertimestamp di vault.
Desktop-only (butuh akses folder export), tanpa auto-import: kamu memicu sendiri lewat
Command Palette.

## Instal

1. Unduh `locutor-obsidian-1.0.0.zip` dari [Releases](https://github.com/Irfandroid/locutor/releases).
2. Ekstrak ke `<vault>/.obsidian/plugins/locutor-notes/` sehingga berisi `main.js` dan `manifest.json`.
3. Obsidian → Settings → Community plugins → Refresh → aktifkan **locutor notes**.

## Pakai

1. Jalankan transkripsi di locutor. Hasil JSON ada di `%LOCALAPPDATA%\locutor\exports`.
2. Di Obsidian: `Ctrl+P` → **locutor notes: Import transkrip baru**.
3. Note muncul di `inbox/` dengan nama `speech (transkrip 2026-12-01).md`.

Perintah **Import semua (paksa)** mengabaikan daftar "sudah diimpor", tapi tetap tidak pernah
menimpa note yang sudah ada — bentrok nama akan dilewati.

## Format note

```markdown
---
title: "Rapat Q4 — transkrip"
tags:
  - locutor
  - transcript
date: 2026-12-02
source: "C:/audio/rapat.m4a"
duration: 1h 02m
model: medium
rtf: 1.51
lang: id
locutor_id: "hash|C:/audio/rapat.m4a|3730000|60"
---

# Rapat Q4 — transkrip

**Sumber / Source:** `C:/audio/rapat.m4a` · **Durasi / Duration:** 1h 02m · **Model:** medium · **RTF:** 1.51 · **Bahasa / Language:** id

## Segmen / Segments

- **[00:00:03]** Oke kita mulai.
```

Label sengaja bilingual (Indonesia/Inggris). Frontmatter tidak mengisi `status`/`type`
supaya tidak menabrak kontrak halaman `wiki/`; note ini adalah sumber staging di `inbox/`.

## Pengaturan

| Setting | Default | Catatan |
|---|---|---|
| Folder export locutor | `%LOCALAPPDATA%\locutor\exports` | Boleh diganti kalau folder output locutor dipindah |
| Folder note | `inbox` | Relatif ke root vault |
| Pola nama file | `{name} (transkrip {date})` | Placeholder `{name}`, `{date}` |
| Salin audio ke vault | mati | Menyalin file audio ke folder attachment |
| Folder attachment | `attachments/locutor` | Hanya dipakai saat salin audio aktif |

## Perilaku

- Hanya file JSON dengan `schema: locutor.transcript.v1` yang diproses; file lain diabaikan.
- Dedupe memakai `file_hash` + path + durasi + jumlah segmen; disimpan di data plugin.
- Note yang sudah ada tidak pernah ditimpa atau diduplikasi.
- Audio lokal hanya di-embed kalau opsi salin aktif dan path audio bisa diakses.

## Troubleshooting

| Gejala | Penyebab |
|---|---|
| "Folder export tidak ditemukan" | Path salah atau locutor belum pernah export |
| 0 note dibuat, 0 dilewati | Folder hanya berisi JSON lama tanpa `schema`; buka/export ulang dari locutor versi ini |
| Note dilewati | Nama note sudah ada, atau transcript sudah pernah diimpor |
| Audio tidak muncul | `copyAudio` mati, atau `audio_path` di JSON relatif dan tidak bisa diakses |

## Build dari source

```powershell
cd obsidian-plugin
npm install
npm test
npm run build   # menghasilkan main.js
```

Letakkan `main.js` + `manifest.json` di folder plugin vault seperti langkah instal.
