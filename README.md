<div align="center">

<img src="./assets/app.png" alt="MyMusic Logo" width="96" />

<h1>MyMusic</h1>

<p><strong>Desktop Spotify Playlist, Album &amp; Track Downloader + Audio Converter</strong><br/>
Built with Python, PyQt6, Spotipy, yt-dlp, FFmpeg, and Mutagen.</p>

<img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" />
<img alt="PyQt6" src="https://img.shields.io/badge/GUI-PyQt6-41CD52?style=flat-square&logo=qt&logoColor=white" />
<img alt="Platform Windows" src="https://img.shields.io/badge/platform-Windows-0078D4?style=flat-square&logo=windows&logoColor=white" />
<a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-1DB954?style=flat-square" /></a>

</div>

---

> [!NOTE]
> **Educational & Personal Use:** MyMusic is designed for learning software architecture and managing personal audio backups or permitted content. Always respect copyright laws and platform terms in your jurisdiction.

## Overview

**MyMusic** is a modern dark-themed desktop application for fetching Spotify playlist, album, and track metadata and saving matched local audio files with embedded artwork and metadata tags.

<!-- Add your own screenshots in docs/screenshots/ and uncomment below:
<div align="center">
  <img src="./docs/screenshots/preview.png" alt="MyMusic Preview UI" width="820" />
</div>
-->

## Features

- **Preview Before Downloading** — Inspect tracklist, total duration, cover art, and adaptive color-tinted preview card before downloading any audio.
- **Spotify Web API + Smart Fallback** — Uses official Spotify Web API credentials (`Client Credentials Flow`) for tracks, albums, and playlists, with automatic fallback to Spotify public embed pages when playlist endpoints require user OAuth.
- **Per-Track Cover Art & Metadata Enrichment** — Automatically resolves each playlist song's own album name, release year, and cover artwork during download while keeping preview instant.
- **5 Output Formats** — `MP3`, `M4A (AAC)`, `Opus`, `FLAC`, and `WAV`, with configurable bitrate (`128`–`320 kbps`) and sample rate (`44.1` / `48 kHz`).
- **Accurate Audio Matching** — Matches YouTube candidates via `yt-dlp` using title, artist, duration tolerance, and remix/sped-up filtering (with optional closest-duration fallback).
- **Parallel Downloads & Resume** — Concurrent worker threads with cooperative **Stop**, link queuing, and a per-folder JSON manifest (`.mymusic_manifest.json`) to skip already downloaded tracks.
- **Flexible File Naming & UI Scaling** — `Title - Artist`, `Artist - Title`, or `Title` with optional `01.` track-number prefix, live filename preview, Unicode-safe sanitization, and `75%`–`200%` UI scaling.

## Architecture

```text
Spotify URL / URI
   ├──► Spotify Web API (spotipy) + Embed Fallback ──► Collection & Track Metadata
   │
   └──► Parallel Workers (DownloadManager)
           ├──► yt-dlp (title / artist / duration match) ──► Source Audio
           ├──► FFmpeg (transcode to MP3 / M4A / Opus / FLAC / WAV)
           ├──► Per-Track Enrichment (album, year, cover art)
           └──► Mutagen (ID3v2.3 / MP4 / FLAC / Opus / WAVE tags + artwork)
```

## Getting Started

### Prerequisites

- **Python 3.10+**
- **FFmpeg** available on `PATH` (automatically bundled when building the standalone `.exe`)
- Free **Spotify Developer** credentials from the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)

### Run from Source

```powershell
git clone <your-private-repo-url>
cd MyMusic

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Configure your Spotify API credentials using **either** option:
1. Copy `.env.example` to `.env` and fill in `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`, **or**
2. Launch the app and save them in the **Settings** tab (stored locally in `%APPDATA%\MyMusic\settings.json`).

Launch the desktop app:

```powershell
python main.py
```

## Build Standalone Executable (`.exe`)

Build a single portable Windows executable with FFmpeg and application icons bundled inside:

```powershell
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm MyMusic.spec
```

The output binary is generated at `dist\MyMusic.exe`.

## Android App (`android/`)

A standalone Android app built with **Kotlin**, **Jetpack Compose**, **youtubedl-android (`yt-dlp` + `FFmpeg` + `QuickJS`)**, and **MediaStore** (`Music/MyMusic/`) lives in `android/`.

```powershell
cd android
.\gradlew.bat testDebugUnitTest assembleDebug
```

The debug APK is generated at `android\app\build\outputs\apk\debug\app-debug.apk`.

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Project Structure

```text
MyMusic/
├── assets/                  # App icons (SVG, PNG, multi-size ICO)
├── scripts/
│   └── generate_icon.py     # Reproducible vector/raster icon generator
├── src/mymusic/
│   ├── gui/                 # PyQt6 UI, custom widgets, QSS theme, workers
│   ├── audio_engine.py      # yt-dlp matching, FFmpeg transcoding, parallel runner
│   ├── config.py            # Settings persistence, env & bundled asset helpers
│   ├── manifest.py          # Per-folder resume manifest
│   ├── models.py            # Normalized metadata dataclasses
│   ├── naming.py            # Filename templates and OS-safe sanitization
│   ├── spotify_client.py    # URL parser, Spotify Web API, Embed fallback & enricher
│   └── tagger.py            # Mutagen tagging & artwork embedding for 5 formats
├── tests/                   # Unit, integration, and offscreen PyQt6 GUI tests
├── main.py                  # Application launcher
├── MyMusic.spec             # PyInstaller build specification
└── pyproject.toml           # Project and pytest configuration
```

## License

Licensed under the [MIT License](LICENSE).
