"""Background worker thread for fetching Spotify metadata and running downloads."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QThread, pyqtSignal

from mymusic.audio_engine import DownloadManager, DownloadSummary, TrackResult
from mymusic.config import AppConfig, load_spotify_credentials
from mymusic.models import CollectionMetadata
from mymusic.spotify_client import SpotifyMetadataClient


class DownloadWorker(QThread):
    """Execute metadata fetch and parallel track downloads off the UI thread."""

    collection_loaded = pyqtSignal(object)
    track_updated = pyqtSignal(object)
    log_message = pyqtSignal(str)
    finished_summary = pyqtSignal(object)
    failed_error = pyqtSignal(str)

    def __init__(
        self,
        url_or_uri: str,
        config: AppConfig,
        *,
        client_factory: Callable[[AppConfig], SpotifyMetadataClient] | None = None,
        manager_factory: Callable[[AppConfig], DownloadManager] | None = None,
    ) -> None:
        super().__init__()
        self.url_or_uri = url_or_uri
        self.config = config
        self.cancel_event = threading.Event()
        self._client_factory = client_factory
        self._manager_factory = manager_factory

    def request_stop(self) -> None:
        """Signal the download manager to stop cooperatively."""
        self.cancel_event.set()
        self.log_message.emit("Menghentikan proses unduhan...")

    def run(self) -> None:
        try:
            self.log_message.emit(f"Mengambil metadata: {self.url_or_uri}")
            if self._client_factory is not None:
                sp_client = self._client_factory(self.config)
            else:
                cid, secret = load_spotify_credentials(config=self.config)
                sp_client = SpotifyMetadataClient(client_id=cid, client_secret=secret)

            collection: CollectionMetadata = sp_client.fetch(self.url_or_uri)
            self.collection_loaded.emit(collection)
            self.log_message.emit(
                f"Ditemukan {len(collection.tracks)} lagu dari '{collection.name}' ({collection.kind})."
            )

            if self.cancel_event.is_set():
                self.finished_summary.emit(
                    DownloadSummary(
                        collection_name=collection.name,
                        output_dir=Path(self.config.output_dir),
                        total=len(collection.tracks),
                        cancelled=len(collection.tracks),
                    )
                )
                return

            manager = (
                self._manager_factory(self.config)
                if self._manager_factory is not None
                else DownloadManager(self.config)
            )
            summary = manager.download_collection(
                collection,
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
