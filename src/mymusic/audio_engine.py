"""Audio search, matching, yt-dlp download, FFmpeg transcoding, and parallel orchestration."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal, Sequence

import yt_dlp

from mymusic.config import AppConfig, find_ffmpeg
from mymusic.manifest import DownloadManifest
from mymusic.models import CollectionMetadata, TrackMetadata
from mymusic.naming import build_track_filename, resolve_collection_dir
from mymusic.tagger import download_cover_bytes, tag_audio_file

TrackStatus = Literal[
    "queued",
    "downloading",
    "converting",
    "tagging",
    "done",
    "skipped",
    "failed",
    "cancelled",
]

_DURATION_TOLERANCE_SEC = 30.0
_UNWANTED_KEYWORDS = (
    "remix",
    "nightcore",
    "sped up",
    "speed up",
    "slowed",
    "reverb",
    "8d",
    "karaoke",
    "instrumental",
    "cover",
    "live",
    "reaction",
)
_CLEAN_TEXT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")


class AudioMatchError(RuntimeError):
    """Raised when no acceptable YouTube audio match is found."""


class AudioDownloadError(RuntimeError):
    """Raised when downloading or transcoding audio fails."""


@dataclass
class TrackResult:
    """Execution result for a single track download."""

    index: int
    track: TrackMetadata
    status: TrackStatus
    output_path: Path | None = None
    error: str = ""


@dataclass
class DownloadSummary:
    """Aggregate summary of a collection download run."""

    collection_name: str
    output_dir: Path
    total: int
    completed: int = 0
    skipped: int = 0
    failed: int = 0
    cancelled: int = 0
    results: list[TrackResult] = field(default_factory=list)


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    lowered = stripped.lower()
    no_punct = _CLEAN_TEXT_RE.sub(" ", lowered)
    return _WHITESPACE_RE.sub(" ", no_punct).strip()


def _strip_feat_suffix(title: str) -> str:
    cleaned = re.sub(r"\((?:feat\.|ft\.|with)[^)]*\)", "", title, flags=re.IGNORECASE)
    cleaned = re.sub(r"\[(?:feat\.|ft\.|with)[^\]]*\]", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _significant_tokens(text: str) -> set[str]:
    norm = _normalize_text(text)
    return {tok for tok in norm.split() if len(tok) >= 2}


def select_best_candidate(
    entries: list[dict[str, Any]],
    track: TrackMetadata,
    *,
    use_closest_match: bool = False,
) -> dict[str, Any]:
    """Select the best YouTube search candidate matching title, artist, and duration."""
    valid_entries = [e for e in entries if isinstance(e, dict) and (e.get("webpage_url") or e.get("url"))]
    if not valid_entries:
        raise AudioMatchError(f"Tidak ada hasil pencarian untuk '{track.title} - {track.primary_artist}'.")

    track_title_norm = _normalize_text(_strip_feat_suffix(track.title))
    title_tokens = _significant_tokens(_strip_feat_suffix(track.title))
    artist_tokens = _significant_tokens(track.primary_artist)
    track_dur = track.duration_seconds

    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in valid_entries:
        entry_title = str(entry.get("title") or "")
        uploader = str(entry.get("uploader") or entry.get("channel") or "")
        entry_title_norm = _normalize_text(entry_title)
        combined_norm = _normalize_text(f"{entry_title} {uploader}")

        title_match = bool(track_title_norm and track_title_norm in entry_title_norm)
        if not title_match and title_tokens:
            overlap = len(title_tokens & _significant_tokens(entry_title)) / len(title_tokens)
            title_match = overlap >= 0.6

        artist_match = any(tok in combined_norm for tok in artist_tokens) if artist_tokens else True

        raw_dur = entry.get("duration")
        dur_diff = abs(float(raw_dur) - track_dur) if raw_dur and track_dur > 0 else 0.0
        duration_ok = (raw_dur is None or track_dur <= 0 or dur_diff <= _DURATION_TOLERANCE_SEC)

        if not (title_match and artist_match and duration_ok):
            continue

        penalty = 0.0
        for kw in _UNWANTED_KEYWORDS:
            if kw in entry_title_norm and kw not in track_title_norm:
                penalty += 25.0
        if "official audio" in entry_title_norm or "topic" in uploader.lower():
            penalty -= 5.0

        score = dur_diff + penalty
        scored.append((score, entry))

    if scored:
        scored.sort(key=lambda item: item[0])
        return scored[0][1]

    if use_closest_match:
        with_dur = [
            (abs(float(e.get("duration") or track_dur) - track_dur), e)
            for e in valid_entries
        ]
        with_dur.sort(key=lambda item: item[0])
        return with_dur[0][1]

    raise AudioMatchError(
        f"Tidak ditemukan video YouTube yang cocok untuk '{track.title} - {track.primary_artist}'."
    )


def build_ffmpeg_command(
    ffmpeg_path: str,
    input_path: Path,
    output_path: Path,
    config: AppConfig,
) -> list[str]:
    """Construct the FFmpeg transcoding command for the configured format and quality."""
    cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_path), "-vn"]

    fmt = config.audio_format
    # libopus only supports 8000, 12000, 16000, 24000, 48000 Hz.
    sample_rate = 48000 if fmt == "opus" else config.sample_rate
    cmd.extend(["-ar", str(sample_rate)])

    if fmt == "mp3":
        cmd.extend(["-c:a", "libmp3lame", "-b:a", f"{config.bitrate_kbps}k"])
    elif fmt == "m4a":
        cmd.extend(["-c:a", "aac", "-b:a", f"{config.bitrate_kbps}k", "-movflags", "+faststart"])
    elif fmt == "opus":
        cmd.extend(["-c:a", "libopus", "-b:a", f"{config.bitrate_kbps}k"])
    elif fmt == "flac":
        cmd.extend(["-c:a", "flac"])
    elif fmt == "wav":
        cmd.extend(["-c:a", "pcm_s16le"])
    else:
        raise ValueError(f"Format audio tidak didukung: {fmt}")

    cmd.append(str(output_path))
    return cmd


class YtDlpAudioProvider:
    """Search and download source audio from YouTube using yt-dlp."""

    def __init__(self, cookies_path: str = "") -> None:
        self.cookies_path = cookies_path.strip()

    def _base_opts(self) -> dict[str, Any]:
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "nocheckcertificate": False,
            "retries": 3,
            "fragment_retries": 3,
            "extractor_retries": 2,
        }
        js_runtimes: dict[str, dict[str, str]] = {}
        for rt in ("deno", "node"):
            rt_path = shutil.which(rt)
            if rt_path:
                js_runtimes[rt] = {"path": rt_path}
        if js_runtimes:
            opts["js_runtimes"] = js_runtimes
        if self.cookies_path and Path(self.cookies_path).is_file():
            opts["cookiefile"] = self.cookies_path
        return opts

    def search_and_download(
        self,
        track: TrackMetadata,
        temp_dir: Path,
        *,
        use_closest_match: bool = False,
    ) -> Path:
        query = f"ytsearch5:{track.title} {track.primary_artist} audio"
        search_opts = {**self._base_opts(), "extract_flat": False, "skip_download": True}
        with yt_dlp.YoutubeDL(search_opts) as ydl:
            info = ydl.extract_info(query, download=False)

        entries = (info or {}).get("entries") or []
        chosen = select_best_candidate(
            entries,
            track,
            use_closest_match=use_closest_match,
        )
        video_url = chosen.get("webpage_url") or chosen.get("url")
        if not video_url:
            raise AudioMatchError("URL hasil pencarian YouTube tidak valid.")

        out_tpl = str(temp_dir / "source.%(ext)s")
        attempts = [
            {},
            {"extractor_args": {"youtube": {"player_client": ["android_vr", "ios", "tv"]}}},
        ]
        last_exc: Exception | None = None
        for extra_opts in attempts:
            for partial in temp_dir.glob("source.*"):
                partial.unlink(missing_ok=True)
            dl_opts = {
                **self._base_opts(),
                "format": "bestaudio/best",
                "outtmpl": out_tpl,
                **extra_opts,
            }
            try:
                with yt_dlp.YoutubeDL(dl_opts) as ydl:
                    ydl.download([video_url])
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc

        if last_exc is not None:
            raise last_exc

        downloaded = [
            p
            for p in temp_dir.glob("source.*")
            if p.is_file() and not p.name.endswith((".part", ".ytdl"))
        ]
        if not downloaded:
            raise AudioDownloadError("File audio sumber tidak ditemukan setelah unduhan yt-dlp.")
        return downloaded[0]


StatusCallback = Callable[[TrackResult], None]


class DownloadManager:
    """Orchestrate parallel download, FFmpeg conversion, Mutagen tagging, and resume."""

    def __init__(
        self,
        config: AppConfig,
        *,
        provider: Any = None,
        ffmpeg_path: str | None = None,
        cover_fetcher: Callable[[str | None], bytes | None] = download_cover_bytes,
        track_enricher: Callable[[TrackMetadata], TrackMetadata] | None = None,
    ) -> None:
        self.config = config
        self.provider = provider or YtDlpAudioProvider(cookies_path=config.youtube_cookies_path)
        self.ffmpeg_path = ffmpeg_path or find_ffmpeg()
        self.cover_fetcher = cover_fetcher
        self.track_enricher = track_enricher

    def download_collection(
        self,
        collection: CollectionMetadata,
        *,
        track_indices: Sequence[int] | None = None,
        cancel_event: threading.Event | None = None,
        on_progress: StatusCallback | None = None,
    ) -> DownloadSummary:
        """Download and convert selected (or all) tracks in a collection in parallel."""
        if not self.ffmpeg_path:
            raise AudioDownloadError("FFmpeg tidak ditemukan di PATH sistem.")

        cancel = cancel_event or threading.Event()
        base_dir = Path(self.config.output_dir)
        target_dir = resolve_collection_dir(collection, base_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        manifest = DownloadManifest(target_dir)

        full_total = len(collection.tracks)
        pad_width = max(2, len(str(max(1, full_total))))
        if track_indices is None:
            target_indices = list(range(full_total))
        else:
            seen: set[int] = set()
            target_indices = []
            for i in track_indices:
                if 0 <= i < full_total and i not in seen:
                    seen.add(i)
                    target_indices.append(i)

        summary = DownloadSummary(
            collection_name=collection.name,
            output_dir=target_dir,
            total=len(target_indices),
        )

        if not target_indices:
            return summary

        results: dict[int, TrackResult] = {}
        with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            future_map = {}
            for idx in target_indices:
                track = collection.tracks[idx]
                filename = build_track_filename(track, self.config, pad_width=pad_width)
                dest_path = target_dir / filename
                if manifest.is_completed(track, dest_path):
                    res = TrackResult(index=idx, track=track, status="skipped", output_path=dest_path)
                    results[idx] = res
                    summary.skipped += 1
                    if on_progress:
                        on_progress(res)
                    continue

                queued = TrackResult(index=idx, track=track, status="queued", output_path=dest_path)
                if on_progress:
                    on_progress(queued)
                fut = executor.submit(
                    self._process_single_track,
                    idx,
                    track,
                    dest_path,
                    manifest,
                    cancel,
                    on_progress,
                )
                future_map[fut] = (idx, track, dest_path)

            for fut in as_completed(future_map):
                idx, track, dest_path = future_map[fut]
                try:
                    res = fut.result()
                except Exception as exc:
                    res = TrackResult(
                        index=idx,
                        track=track,
                        status="failed",
                        output_path=dest_path,
                        error=str(exc),
                    )
                    if on_progress:
                        on_progress(res)

                results[idx] = res
                if res.status == "done":
                    summary.completed += 1
                elif res.status == "cancelled":
                    summary.cancelled += 1
                elif res.status == "skipped":
                    summary.skipped += 1
                else:
                    summary.failed += 1

        summary.results = [results[i] for i in target_indices]
        return summary

    def _process_single_track(
        self,
        idx: int,
        track: TrackMetadata,
        dest_path: Path,
        manifest: DownloadManifest,
        cancel: threading.Event,
        on_progress: StatusCallback | None,
    ) -> TrackResult:
        def emit(status: TrackStatus, error: str = "") -> TrackResult:
            res = TrackResult(
                index=idx,
                track=track,
                status=status,
                output_path=dest_path,
                error=error,
            )
            if on_progress:
                on_progress(res)
            return res

        if cancel.is_set():
            return emit("cancelled")

        emit("downloading")
        with tempfile.TemporaryDirectory(prefix="mymusic_") as tmp:
            tmp_dir = Path(tmp)
            source_file = self.provider.search_and_download(
                track,
                tmp_dir,
                use_closest_match=self.config.use_closest_match,
            )
            if cancel.is_set():
                return emit("cancelled")

            emit("converting")
            converted_file = tmp_dir / f"converted.{self.config.audio_format}"
            cmd = build_ffmpeg_command(self.ffmpeg_path, source_file, converted_file, self.config)
            run_kwargs: dict[str, Any] = {"capture_output": True, "text": True}
            if sys.platform == "win32":
                run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            proc = subprocess.run(cmd, **run_kwargs)
            if proc.returncode != 0 or not converted_file.exists():
                err_msg = (proc.stderr or "").strip() or f"FFmpeg gagal dengan kode {proc.returncode}"
                raise AudioDownloadError(err_msg)

            if cancel.is_set():
                return emit("cancelled")

            emit("tagging")
            active_track = track
            if self.track_enricher is not None and track.needs_enrichment:
                try:
                    active_track = self.track_enricher(track)
                except Exception:
                    active_track = track
            cover_bytes = self.cover_fetcher(active_track.cover_url)
            tag_audio_file(converted_file, active_track, cover_bytes)

            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(converted_file), str(dest_path))
            manifest.mark_completed(track, dest_path)

        return emit("done")
