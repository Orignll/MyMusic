"""Background worker threads for Spotify preview and parallel track downloads."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QThread, pyqtSignal

from mymusic.audio_engine import DownloadManager, DownloadSummary, TrackResult
from mymusic.config import AppConfig, load_spotify_credentials
from mymusic.models import CollectionMetadata
from mymusic.spotify_client import SpotifyMetadataClient
from mymusic.tagger import download_cover_bytes


def _build_spotify_client(
    config: AppConfig,
    client_factory: Callable[[AppConfig], SpotifyMetadataClient] | None,
) -> SpotifyMetadataClient:
    if client_factory is not None:
        return client_factory(config)
    cid, secret = load_spotify_credentials(config=config)
    return SpotifyMetadataClient(client_id=cid, client_secret=secret)


def _fetch_collection_cover(
    collection: CollectionMetadata,
    cover_fetcher: Callable[[str | None], bytes | None],
) -> bytes | None:
    cover_url = collection.cover_url
    if not cover_url:
        for track in collection.tracks:
            if track.cover_url:
                cover_url = track.cover_url
                break
    return cover_fetcher(cover_url)


class PreviewWorker(QThread):
    """Fetch Spotify collection metadata and cover artwork without downloading audio."""

    preview_loaded = pyqtSignal(object, object)  # (CollectionMetadata, bytes | None)
    failed_error = pyqtSignal(str)

    def __init__(
        self,
        url_or_uri: str,
        config: AppConfig,
        *,
        client_factory: Callable[[AppConfig], SpotifyMetadataClient] | None = None,
        cover_fetcher: Callable[[str | None], bytes | None] = download_cover_bytes,
    ) -> None:
        super().__init__()
        self.url_or_uri = url_or_uri
        self.config = config
        self._client_factory = client_factory
        self._cover_fetcher = cover_fetcher

    def run(self) -> None:
        try:
            sp_client = _build_spotify_client(self.config, self._client_factory)
            collection = sp_client.fetch(self.url_or_uri)
            cover_bytes = _fetch_collection_cover(collection, self._cover_fetcher)
            self.preview_loaded.emit(collection, cover_bytes)
        except Exception as exc:
            self.failed_error.emit(str(exc))


class DownloadWorker(QThread):
    """Execute metadata fetch and parallel track downloads off the UI thread."""

    collection_loaded = pyqtSignal(object, object)  # (CollectionMetadata, bytes | None)
    track_updated = pyqtSignal(object)
    log_message = pyqtSignal(str)
    finished_summary = pyqtSignal(object)
    failed_error = pyqtSignal(str)

    def __init__(
        self,
        url_or_uri: str,
        config: AppConfig,
        *,
        preloaded_collection: CollectionMetadata | None = None,
        preloaded_cover: bytes | None = None,
        selected_indices: list[int] | None = None,
        client_factory: Callable[[AppConfig], SpotifyMetadataClient] | None = None,
        manager_factory: Callable[[AppConfig], DownloadManager] | None = None,
        cover_fetcher: Callable[[str | None], bytes | None] = download_cover_bytes,
    ) -> None:
        super().__init__()
        self.url_or_uri = url_or_uri
        self.config = config
        self.cancel_event = threading.Event()
        self._preloaded_collection = preloaded_collection
        self._preloaded_cover = preloaded_cover
        self.selected_indices = selected_indices
        self._client_factory = client_factory
        self._manager_factory = manager_factory
        self._cover_fetcher = cover_fetcher

    def request_stop(self) -> None:
        """Signal the download manager to stop cooperatively."""
        self.cancel_event.set()
        self.log_message.emit("Menghentikan proses unduhan...")

    def run(self) -> None:
        try:
            sp_client: SpotifyMetadataClient | None = None
            if self._preloaded_collection is not None:
                collection = self._preloaded_collection
                cover_bytes = self._preloaded_cover
                self.log_message.emit(f"Memulai unduhan dari preview: '{collection.name}'")
            else:
                self.log_message.emit(f"Mengambil metadata: {self.url_or_uri}")
                sp_client = _build_spotify_client(self.config, self._client_factory)
                collection = sp_client.fetch(self.url_or_uri)
                cover_bytes = _fetch_collection_cover(collection, self._cover_fetcher)
                self.log_message.emit(
                    f"Ditemukan {len(collection.tracks)} lagu dari '{collection.name}' ({collection.kind})."
                )

            self.collection_loaded.emit(collection, cover_bytes)

            if self.cancel_event.is_set():
                batch_count = len(self.selected_indices) if self.selected_indices is not None else len(collection.tracks)
                self.finished_summary.emit(
                    DownloadSummary(
                        collection_name=collection.name,
                        output_dir=Path(self.config.output_dir),
                        total=batch_count,
                        cancelled=batch_count,
                    )
                )
                return

            if self._manager_factory is not None:
                manager = self._manager_factory(self.config)
            else:
                if sp_client is None and any(t.needs_enrichment for t in collection.tracks):
                    try:
                        sp_client = _build_spotify_client(self.config, self._client_factory)
                    except Exception:
                        sp_client = None
                enricher = sp_client.enrich_track if sp_client is not None else None
                manager = DownloadManager(self.config, track_enricher=enricher)
            summary = manager.download_collection(
                collection,
                track_indices=self.selected_indices,
                cancel_event=self.cancel_event,
                on_progress=self._on_track_progress,
            )
            self.log_message.emit(
                f"Selesai '{collection.name}': {summary.completed} berhasil, "
                f"{summary.skipped} dilewati, {summary.failed} gagal, {summary.cancelled} dibatalkan."
            )
            self.finished_summary.emit(summary)
        except Exception as exc:
            self.log_message.emit(f"Error: {exc}")
            self.failed_error.emit(str(exc))

    def _on_track_progress(self, result: TrackResult) -> None:
        self.track_updated.emit(result)
        if result.status == "failed" and result.error:
            self.log_message.emit(
                f"[GAGAL] {result.track.title} - {result.track.artists_text}: {result.error}"
            )
        elif result.status == "done":
            self.log_message.emit(f"[OK] {result.track.title} - {result.track.artists_text}")
