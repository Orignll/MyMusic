"""Per-folder resume manifest for tracking completed track downloads."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from mymusic.models import TrackMetadata

MANIFEST_FILENAME = ".mymusic_manifest.json"


def track_manifest_key(track: TrackMetadata) -> str:
    """Return a stable identifier key for a track."""
    if track.spotify_id:
        return track.spotify_id
    return f"{track.track_number}:{track.title}:{track.artists_text}"


class DownloadManifest:
    """Thread-safe JSON manifest recording successfully downloaded tracks."""

    def __init__(self, target_dir: Path) -> None:
        self.target_dir = target_dir
        self.path = target_dir / MANIFEST_FILENAME
        self._lock = threading.Lock()
        self._completed: dict[str, str] = self._load()

    def _load(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("completed"), dict):
                return {str(k): str(v) for k, v in data["completed"].items()}
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def _save_locked(self) -> None:
        self.target_dir.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "completed": self._completed}
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def is_completed(self, track: TrackMetadata, expected_file: Path) -> bool:
        """Return True if the track file already exists on disk or in manifest."""
        if expected_file.exists() and expected_file.stat().st_size > 0:
            return True
        key = track_manifest_key(track)
        with self._lock:
            recorded_name = self._completed.get(key)
        if not recorded_name:
            return False
        recorded_path = self.target_dir / recorded_name
        return recorded_path.exists() and recorded_path.stat().st_size > 0

    def mark_completed(self, track: TrackMetadata, final_file: Path) -> None:
        """Record a finished track in the manifest and flush to disk."""
        key = track_manifest_key(track)
        with self._lock:
            self._completed[key] = final_file.name
            self._save_locked()
