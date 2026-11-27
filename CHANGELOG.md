# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-11-28

### Added
- Spotify URL/URI parser supporting `playlist`, `album`, `track`, `intl-xx`, `/embed/`, and `spotify:` URIs.
- `SpotifyMetadataClient` using Spotify Web API (`spotipy`) with automatic pagination and public Embed fallback for playlists.
- Per-track metadata & album cover art enrichment during playlist downloads.
- Parallel audio engine (`yt-dlp` candidate matching, `FFmpeg` transcoding for MP3, M4A, Opus, FLAC, WAV, and `Mutagen` tag/artwork embedding).
- Per-folder JSON resume manifest and Unicode-safe filename templates.
- Modern dark-themed PyQt6 desktop UI with adaptive color-tinted collection preview card, URL queue, track status pills, collapsible log drawer, and Settings panel.
- Original Vinyl-Note SVG/PNG/ICO app icon set and PyInstaller standalone `.exe` packaging (`MyMusic.spec`).
- Automated test suite covering config, URL parsing, metadata enrichment, naming, tagging across all 5 formats, parallel downloads, and offscreen GUI flows.
