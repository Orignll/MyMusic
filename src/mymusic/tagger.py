"""Audio metadata and cover art tagging via Mutagen."""

from __future__ import annotations

import base64
from pathlib import Path

import requests
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, ID3, TALB, TDRC, TIT2, TPE1, TPE2, TPOS, TRCK, ID3NoHeaderError
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.wave import WAVE

from mymusic.models import TrackMetadata


def download_cover_bytes(cover_url: str | None, timeout: int = 15) -> bytes | None:
    """Download cover artwork bytes, returning None if unavailable."""
    if not cover_url:
        return None
    try:
        resp = requests.get(cover_url, timeout=timeout)
        resp.raise_for_status()
        return resp.content if resp.content else None
    except requests.RequestException:
        return None


def _detect_mime(image_bytes: bytes) -> str:
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return "image/jpeg"


def _apply_id3_tags(tags: ID3, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    tags.delall("TIT2")
    tags.delall("TPE1")
    tags.delall("TALB")
    tags.delall("TPE2")
    tags.delall("TDRC")
    tags.delall("TRCK")
    tags.delall("TPOS")
    tags.delall("APIC")

    tags.add(TIT2(encoding=3, text=track.title))
    tags.add(TPE1(encoding=3, text=track.artists_text))
    tags.add(TALB(encoding=3, text=track.album))
    tags.add(TPE2(encoding=3, text=", ".join(track.album_artists) if track.album_artists else track.artists_text))
    if track.release_year:
        tags.add(TDRC(encoding=3, text=track.release_year))
    tags.add(TRCK(encoding=3, text=f"{track.track_number}/{max(1, track.total_tracks)}"))
    tags.add(TPOS(encoding=3, text=str(max(1, track.disc_number))))

    if cover_bytes:
        tags.add(
            APIC(
                encoding=3,
                mime=_detect_mime(cover_bytes),
                type=3,
                desc="Cover",
                data=cover_bytes,
            )
        )


def _tag_mp3(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    try:
        tags = ID3(str(file_path))
    except ID3NoHeaderError:
        tags = ID3()
    _apply_id3_tags(tags, track, cover_bytes)
    # ID3v2.3 maximizes compatibility with older car stereos and Windows Media Player.
    tags.save(str(file_path), v2_version=3)


def _tag_wav(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    audio = WAVE(str(file_path))
    if audio.tags is None:
        audio.add_tags()
    assert audio.tags is not None
    _apply_id3_tags(audio.tags, track, cover_bytes)
    audio.save()


def _tag_m4a(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    audio = MP4(str(file_path))
    if audio.tags is None:
        audio.add_tags()
    assert audio.tags is not None

    audio.tags["\xa9nam"] = [track.title]
    audio.tags["\xa9ART"] = [track.artists_text]
    audio.tags["\xa9alb"] = [track.album]
    audio.tags["aART"] = [", ".join(track.album_artists) if track.album_artists else track.artists_text]
    if track.release_year:
        audio.tags["\xa9day"] = [track.release_year]
    audio.tags["trkn"] = [(track.track_number, max(1, track.total_tracks))]
    audio.tags["disk"] = [(max(1, track.disc_number), 1)]

    if cover_bytes:
        fmt = (
            MP4Cover.FORMAT_PNG
            if _detect_mime(cover_bytes) == "image/png"
            else MP4Cover.FORMAT_JPEG
        )
        audio.tags["covr"] = [MP4Cover(cover_bytes, imageformat=fmt)]
    audio.save()


def _build_flac_picture(cover_bytes: bytes) -> Picture:
    pic = Picture()
    pic.type = 3
    pic.mime = _detect_mime(cover_bytes)
    pic.desc = "Cover"
    pic.data = cover_bytes
    return pic


def _apply_vorbis_fields(tags, track: TrackMetadata) -> None:
    tags["TITLE"] = [track.title]
    tags["ARTIST"] = [track.artists_text]
    tags["ALBUM"] = [track.album]
    tags["ALBUMARTIST"] = [", ".join(track.album_artists) if track.album_artists else track.artists_text]
    if track.release_year:
        tags["DATE"] = [track.release_year]
    tags["TRACKNUMBER"] = [str(track.track_number)]
    tags["TRACKTOTAL"] = [str(max(1, track.total_tracks))]
    tags["DISCNUMBER"] = [str(max(1, track.disc_number))]


def _tag_flac(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    audio = FLAC(str(file_path))
    _apply_vorbis_fields(audio, track)
    if cover_bytes:
        audio.clear_pictures()
        audio.add_picture(_build_flac_picture(cover_bytes))
    audio.save()


def _tag_opus(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    audio = OggOpus(str(file_path))
    _apply_vorbis_fields(audio, track)
    if cover_bytes:
        pic_data = base64.b64encode(_build_flac_picture(cover_bytes).write()).decode("ascii")
        audio["metadata_block_picture"] = [pic_data]
    audio.save()


_TAGGERS = {
    ".mp3": _tag_mp3,
    ".m4a": _tag_m4a,
    ".flac": _tag_flac,
    ".opus": _tag_opus,
    ".wav": _tag_wav,
}


def tag_audio_file(file_path: Path, track: TrackMetadata, cover_bytes: bytes | None) -> None:
    """Write metadata tags and optional cover art into the target audio file."""
    ext = file_path.suffix.lower()
    handler = _TAGGERS.get(ext)
    if handler is None:
        raise ValueError(f"Format tagger tidak didukung: {ext}")
    handler(file_path, track, cover_bytes)
