# MyMusic

Aplikasi desktop (PyQt6) untuk mengunduh dan mengonversi metadata playlist, album, dan track Spotify menjadi file audio lokal lengkap dengan cover art dan tag metadata.

> **Catatan:** Proyek ini dibangun untuk tujuan pembelajaran dan penggunaan pribadi pada konten yang Anda miliki izinnya.

## Stack & Fitur Rencana
- **GUI:** Python + PyQt6
- **Metadata:** Spotify Web API resmi (`spotipy`, Client Credentials Flow — gratis)
- **Audio Source:** `yt-dlp` (pencocokan judul, artis, dan durasi)
- **Transcoding:** FFmpeg (`MP3`, `M4A`, `Opus`, `FLAC`, `WAV`)
- **Tagging:** `mutagen` (ID3/MP4/FLAC/Vorbis tags + per-track cover art)

## Roadmap Bertahap
1. **Tahap 1:** Fondasi proyek, Git, virtual environment, konfigurasi & pengecekan FFmpeg.
2. **Tahap 2:** Integrasi Spotify Web API & parser URL/URI (playlist, album, track).
3. **Tahap 3:** Core engine downloader, converter FFmpeg, tagging Mutagen, dan resume manifest.
4. **Tahap 4:** Antarmuka Desktop PyQt6 (queue, progress per track, settings, log).
5. **Tahap 5:** Uji coba end-to-end & build executable (`.exe`).

## Setup Awal
1. Salin `.env.example` menjadi `.env` lalu isi `SPOTIFY_CLIENT_ID` dan `SPOTIFY_CLIENT_SECRET` dari [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. Aktifkan virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
3. Jalankan aplikasi atau pengujian:
   ```powershell
   python main.py
   pytest
   ```

## Build Executable (.exe)
Untuk membangun `dist\MyMusic.exe` (dengan FFmpeg otomatis dibundel jika tersedia di `PATH`):
```powershell
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm MyMusic.spec
```
