"""Core data models for Spotify metadata and tracks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ResourceKind = Literal["track", "album", "playlist"]


@dataclass(frozen=True)
class SpotifyResource:
    """Parsed Spotify resource identifier."""

    kind: ResourceKind
    spotify_id: str
    source_url: str


@dataclass(frozen=True)
class TrackMetadata:
    """Normalized metadata for a single Spotify track."""

    spotify_id: str
    title: str
    artists: list[str]
    album: str
    album_artists: list[str]
    release_year: str
    track_number: int
    total_tracks: int
    disc_number: int
    duration_ms: int
    cover_url: str | None = None
    isrc: str | None = None
    needs_enrichment: bool = False

    @property
    def artists_text(self) -> str:
        """Return comma-separated track artists."""
        return ", ".join(self.artists) if self.artists else "Unknown Artist"

    @property
    def primary_artist(self) -> str:
        """Return the first listed artist or a fallback."""
        return self.artists[0] if self.artists else "Unknown Artist"

    @property
    def duration_seconds(self) -> float:
        """Return track duration in seconds."""
        return self.duration_ms / 1000.0


@dataclass(frozen=True)
class CollectionMetadata:
    """Metadata container for a fetched playlist, album, or single track."""

    kind: ResourceKind
    spotify_id: str
    name: str
    owner_or_artist: str
    cover_url: str | None = None
    tracks: list[TrackMetadata] = field(default_factory=list)
