"""Application configuration, defaults, and environment checks."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from dotenv import load_dotenv

SUPPORTED_FORMATS = ("mp3", "m4a", "opus", "flac", "wav")
SUPPORTED_BITRATES = (128, 192, 256, 320)
SUPPORTED_SAMPLE_RATES = (44100, 48000)
FILENAME_TEMPLATES = ("song_artist", "artist_song", "song_only")


def default_download_dir() -> str:
    """Return the user's Music/MyMusic directory path."""
    return str(Path.home() / "Music" / "MyMusic")


def default_config_path() -> Path:
    """Return the platform-appropriate user config file path."""
    appdata = os.getenv("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / "MyMusic" / "settings.json"


@dataclass
class AppConfig:
    """Persistent user preferences for MyMusic."""

    output_dir: str = ""
    audio_format: str = "mp3"
    bitrate_kbps: int = 320
    sample_rate: int = 44100
    filename_template: str = "song_artist"
    include_track_number: bool = True
    max_workers: int = 4
    use_closest_match: bool = False
    ui_scale_percent: int = 100
    youtube_cookies_path: str = ""

    def __post_init__(self) -> None:
        if not self.output_dir:
            self.output_dir = default_download_dir()
        if self.audio_format not in SUPPORTED_FORMATS:
            self.audio_format = "mp3"
        if self.bitrate_kbps not in SUPPORTED_BITRATES:
            self.bitrate_kbps = 320
        if self.sample_rate not in SUPPORTED_SAMPLE_RATES:
            self.sample_rate = 44100
        if self.filename_template not in FILENAME_TEMPLATES:
            self.filename_template = "song_artist"
        self.max_workers = max(1, min(8, int(self.max_workers)))
        self.ui_scale_percent = max(75, min(200, int(self.ui_scale_percent)))


def load_config(config_path: Path | None = None) -> AppConfig:
    """Load settings from JSON, falling back to defaults when missing or invalid."""
    path = config_path or default_config_path()
    if not path.exists():
        return AppConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppConfig()
        valid_fields = {k: v for k, v in raw.items() if k in AppConfig.__dataclass_fields__}
        return AppConfig(**valid_fields)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return AppConfig()


def save_config(config: AppConfig, config_path: Path | None = None) -> Path:
    """Persist settings to JSON and return the written path."""
    path = config_path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(config), indent=2), encoding="utf-8")
    return path


def load_spotify_credentials(env_file: Path | None = None) -> tuple[str, str]:
    """Load Spotify Client ID and Client Secret from environment or .env file."""
    if env_file is not None:
        load_dotenv(dotenv_path=env_file, override=False)
    else:
        load_dotenv(override=False)
    client_id = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
    return client_id, client_secret


def find_ffmpeg() -> str | None:
    """Locate the ffmpeg executable on PATH."""
    return shutil.which("ffmpeg")
