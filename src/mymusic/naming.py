"""Filename sanitization and track/collection path helpers."""

from __future__ import annotations

import re
from pathlib import Path

from mymusic.config import AppConfig
from mymusic.models import CollectionMetadata, TrackMetadata

_INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")
_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(name: str, max_length: int = 160) -> str:
    """Sanitize a filename or directory name while preserving Unicode characters."""
    cleaned = _INVALID_CHARS_RE.sub("_", (name or "").strip())
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip(" .")
    if not cleaned:
        cleaned = "untitled"
    if cleaned.upper() in _WINDOWS_RESERVED:
        cleaned = f"_{cleaned}"
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .") or "untitled"
    return cleaned


def build_track_filename(
    track: TrackMetadata,
    config: AppConfig,
    pad_width: int = 2,
) -> str:
    """Build the sanitized output filename (with extension) for a track."""
    title = track.title or "Unknown Title"
    artist = track.artists_text

    if config.filename_template == "artist_song":
        stem = f"{artist} - {title}"
    elif config.filename_template == "song_only":
        stem = title
    else:
        stem = f"{title} - {artist}"

    if config.include_track_number:
        prefix = f"{max(1, track.track_number):0{pad_width}d}. "
        stem = f"{prefix}{stem}"

    safe_stem = sanitize_filename(stem)
    return f"{safe_stem}.{config.audio_format}"


def resolve_collection_dir(collection: CollectionMetadata, base_dir: Path) -> Path:
    """Return the target directory for a playlist, album, or single track."""
    if collection.kind == "track":
        return base_dir
    folder_name = sanitize_filename(collection.name or collection.spotify_id)
    return base_dir / folder_name
