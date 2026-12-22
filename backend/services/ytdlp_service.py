"""yt-dlp and FFmpeg media extraction and download service."""

from __future__ import annotations

import logging
import mimetypes
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yt_dlp
from yt_dlp.utils import DownloadError, ExtractorError

from config import settings
from utils.validators import sanitize_filename

logger = logging.getLogger(__name__)

ALLOWED_VIDEO_OUTPUT_FORMATS = frozenset({"original", "mp4", "mkv", "webm"})
ALLOWED_AUDIO_OUTPUT_FORMATS = frozenset({"original", "mp3", "m4a", "webm"})
RESTRICTED_AVAILABILITY = frozenset(
    {"private", "premium_only", "needs_auth", "subscriber_only"}
)
SKIPPED_EXTS = frozenset({"mhtml", "jpg", "jpeg", "png", "webp", "vtt", "srt", "ttml"})
IGNORED_TEMP_SUFFIXES = (".part", ".ytdl", ".temp", ".aria2")

MIME_TYPE_MAP = {
    "mp4": "video/mp4",
    "mkv": "video/x-matroska",
    "webm": "video/webm",
    "mov": "video/quicktime",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "opus": "audio/ogg",
    "ogg": "audio/ogg",
    "wav": "audio/wav",
    "flac": "audio/flac",
}


class MediaServiceError(Exception):
    """Domain error with a safe user-facing message and HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class DownloadResult:
    file_path: Path
    filename: str
    media_type_header: str
    file_size: int
    ext: str


def is_ffmpeg_available() -> bool:
    """Return True when the ffmpeg executable is discoverable on PATH."""
    return shutil.which("ffmpeg") is not None


def _base_ytdlp_options() -> Dict[str, Any]:
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": settings.socket_timeout_seconds,
        "retries": 2,
        "fragment_retries": 2,
        "geo_bypass": False,
        "nocheckcertificate": False,
        "ignoreerrors": False,
    }


def _map_ytdlp_error(exc: Exception) -> MediaServiceError:
    raw = str(exc).lower()
    if any(token in raw for token in ("private video", "this video is private")):
        return MediaServiceError("This video is private and cannot be downloaded.", status_code=403)
    if any(token in raw for token in ("not a bot", "confirm you’re not a bot", "confirm you're not a bot")):
        return MediaServiceError(
            "YouTube temporarily requested verification for this request. Please wait a moment and try again.",
            status_code=429,
        )
    if any(token in raw for token in ("sign in to confirm", "members-only", "join this channel")):
        return MediaServiceError(
            "This video requires authentication or membership and cannot be downloaded.",
            status_code=403,
        )
    if any(token in raw for token in ("drm", "protected")):
        return MediaServiceError("This content is DRM-protected and cannot be downloaded.", status_code=403)
    if any(token in raw for token in ("video unavailable", "not available", "has been removed", "does not exist")):
        return MediaServiceError("This video is unavailable or has been removed.", status_code=404)
    if any(token in raw for token in ("age-restricted", "confirm your age")):
        return MediaServiceError(
            "This video is age-restricted and cannot be accessed without authentication.",
            status_code=403,
        )
    if any(token in raw for token in ("timed out", "timeout", "connection reset", "temporary failure")):
        return MediaServiceError("The upstream video service timed out. Please try again.", status_code=504)
    if "ffmpeg" in raw or "ffprobe" in raw:
        return MediaServiceError(
            "Media processing (FFmpeg) is unavailable or failed to process this format.",
            status_code=500,
        )
    if any(token in raw for token in ("http error 429", "too many requests")):
        return MediaServiceError(
            "Too many requests to the video platform. Please wait a moment and try again.",
            status_code=429,
        )
    return MediaServiceError(
        "Unable to retrieve or process this video. Please verify the URL and try again.",
        status_code=502,
    )


def _fetch_raw_info(url: str) -> Dict[str, Any]:
    options = _base_ytdlp_options()
    options["skip_download"] = True

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except (DownloadError, ExtractorError) as exc:
        logger.warning("yt-dlp metadata extraction error: %s", exc)
        raise _map_ytdlp_error(exc) from exc
    except Exception as exc:
        logger.exception("Unexpected error during metadata extraction.")
        raise MediaServiceError("Failed to fetch video metadata.", status_code=502) from exc

    if not isinstance(info, dict):
        raise MediaServiceError("No video information could be retrieved for this URL.", status_code=404)

    if info.get("_type") in {"playlist", "multi_video"}:
        raise MediaServiceError("Playlists are not supported. Please paste a single video link.", status_code=400)

    availability = (info.get("availability") or "").lower()
    if availability in RESTRICTED_AVAILABILITY:
        raise MediaServiceError(
            "This video is restricted or requires authentication and cannot be downloaded.",
            status_code=403,
        )

    return info


def _clean_codec(codec: Any) -> Optional[str]:
    if not codec or codec == "none":
        return None
    return str(codec)


def _codec_family(codec: Optional[str]) -> str:
    if not codec:
        return "none"
    lower = codec.lower()
    if lower.startswith(("avc1", "h264")):
        return "h264"
    if lower.startswith(("vp9", "vp09")):
        return "vp9"
    if lower.startswith(("av01", "av1")):
        return "av1"
    if lower.startswith(("hev1", "hvc1", "hevc")):
        return "hevc"
    if lower.startswith(("mp4a", "aac")):
        return "aac"
    if lower.startswith("opus"):
        return "opus"
    return lower.split(".")[0]


def _safe_int(value: Any) -> Optional[int]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = int(round(float(value)))
        return num if num > 0 else None
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any, decimals: int = 1) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
        return round(num, decimals) if num > 0 else None
    except (TypeError, ValueError):
        return None


def _is_usable_format(fmt: Dict[str, Any]) -> bool:
    if not isinstance(fmt, dict):
        return False
    if fmt.get("has_drm"):
        return False
    format_id = fmt.get("format_id")
    if not format_id or str(format_id).startswith("sb"):
        return False
    ext = (fmt.get("ext") or "").lower()
    if not ext or ext in SKIPPED_EXTS:
        return False
    protocol = (fmt.get("protocol") or "").lower()
    if protocol in {"mhtml", "f4m"}:
        return False
    return True


def _pick_best_thumbnail(info: Dict[str, Any]) -> Optional[str]:
    thumb = info.get("thumbnail")
    if isinstance(thumb, str) and thumb.startswith(("https://", "http://")):
        return thumb
    thumbnails = info.get("thumbnails")
    if isinstance(thumbnails, list):
        for item in reversed(thumbnails):
            url = item.get("url") if isinstance(item, dict) else None
            if isinstance(url, str) and url.startswith(("https://", "http://")):
                return url
    return None


def _build_video_format_entry(fmt: Dict[str, Any]) -> Dict[str, Any]:
    height = _safe_int(fmt.get("height"))
    width = _safe_int(fmt.get("width"))
    vcodec = _clean_codec(fmt.get("vcodec"))
    acodec = _clean_codec(fmt.get("acodec"))
    has_audio = acodec is not None
    ext = str(fmt.get("ext")).lower()
    fps = _safe_float(fmt.get("fps"), decimals=0)
    if fps is not None and fps.is_integer():
        fps = int(fps)

    entry: Dict[str, Any] = {
        "format_id": str(fmt["format_id"]),
        "media_type": "combined" if has_audio else "video",
        "ext": ext,
        "resolution": f"{height}p" if height else None,
        "height": height,
        "width": width,
        "fps": fps,
        "vcodec": vcodec,
        "acodec": acodec,
        "tbr": _safe_float(fmt.get("tbr"), decimals=1),
        "vbr": _safe_float(fmt.get("vbr"), decimals=1),
        "abr": _safe_float(fmt.get("abr"), decimals=1),
        "filesize": _safe_int(fmt.get("filesize")),
        "filesize_approx": _safe_int(fmt.get("filesize_approx")),
        "has_video": True,
        "has_audio": has_audio,
        "requires_merge": not has_audio,
        "format_note": str(fmt.get("format_note")).strip() if fmt.get("format_note") else None,
        "dynamic_range": str(fmt.get("dynamic_range")).strip()
        if fmt.get("dynamic_range") and str(fmt.get("dynamic_range")).upper() != "SDR"
        else None,
    }
    return entry


def _build_audio_format_entry(fmt: Dict[str, Any]) -> Dict[str, Any]:
    acodec = _clean_codec(fmt.get("acodec"))
    ext = str(fmt.get("ext")).lower()
    entry: Dict[str, Any] = {
        "format_id": str(fmt["format_id"]),
        "media_type": "audio",
        "ext": ext,
        "abr": _safe_float(fmt.get("abr"), decimals=1),
        "tbr": _safe_float(fmt.get("tbr"), decimals=1),
        "asr": _safe_int(fmt.get("asr")),
        "acodec": acodec,
        "filesize": _safe_int(fmt.get("filesize")),
        "filesize_approx": _safe_int(fmt.get("filesize_approx")),
        "has_video": False,
        "has_audio": True,
        "format_note": str(fmt.get("format_note")).strip() if fmt.get("format_note") else None,
    }
    return entry


def _normalize_lang(lang: Any) -> Optional[str]:
    if not lang or not isinstance(lang, str):
        return None
    cleaned = lang.strip().lower().replace("_", "-")
    return cleaned or None


def _audio_track_priority(
    fmt: Dict[str, Any],
    default_language: Optional[str] = None,
) -> Tuple[int, int, int, int]:
    """Rank audio tracks so original/default audio beats dubbed tracks without hardcoding any language."""
    note = str(fmt.get("format_note") or "").lower()
    is_dubbed_or_desc = any(token in note for token in ("dubbed", "descriptive", "audio description"))
    is_not_dubbed = 0 if is_dubbed_or_desc else 1
    is_original_note = 1 if (not is_dubbed_or_desc and ("original" in note or "(default)" in note)) else 0

    raw_pref = fmt.get("language_preference")
    if isinstance(raw_pref, bool) or raw_pref is None:
        lang_pref = -1
    else:
        try:
            lang_pref = int(raw_pref)
        except (TypeError, ValueError):
            lang_pref = -1

    norm_default = _normalize_lang(default_language)
    fmt_lang = _normalize_lang(fmt.get("language"))
    lang_match = 0
    if norm_default and fmt_lang:
        if fmt_lang == norm_default:
            lang_match = 2
        elif fmt_lang.split("-")[0] == norm_default.split("-")[0]:
            lang_match = 1

    return (is_original_note, lang_pref, is_not_dubbed, lang_match)


def _dedupe_and_sort_video_formats(
    entries: List[Dict[str, Any]],
    raw_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    default_language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    best_by_key: Dict[Tuple[Any, ...], Dict[str, Any]] = {}

    for entry in entries:
        key = (
            entry.get("height") or 0,
            entry.get("ext"),
            entry.get("fps") or 0,
            bool(entry.get("has_audio")),
            _codec_family(entry.get("vcodec")),
            entry.get("dynamic_range") or "SDR",
        )
        current = best_by_key.get(key)
        if current is None:
            best_by_key[key] = entry
            continue
        cur_lang_score = (
            _audio_track_priority(raw_by_id.get(current["format_id"], {}), default_language)
            if raw_by_id and current.get("has_audio")
            else (0, -1, 1, 0)
        )
        new_lang_score = (
            _audio_track_priority(raw_by_id.get(entry["format_id"], {}), default_language)
            if raw_by_id and entry.get("has_audio")
            else (0, -1, 1, 0)
        )
        # Prefer original/default audio on combined formats, then more complete metadata / higher bitrate
        cur_score = (cur_lang_score, current.get("filesize") is not None, current.get("tbr") or 0)
        new_score = (new_lang_score, entry.get("filesize") is not None, entry.get("tbr") or 0)
        if new_score > cur_score:
            best_by_key[key] = entry

    ext_rank = {"mp4": 0, "webm": 1, "mkv": 2}
    codec_rank = {"h264": 0, "vp9": 1, "av1": 2, "hevc": 3}

    result = list(best_by_key.values())
    result.sort(
        key=lambda item: (
            -(item.get("height") or 0),
            -(item.get("fps") or 0),
            0 if item.get("has_audio") else 1,
            ext_rank.get(item.get("ext") or "", 9),
            codec_rank.get(_codec_family(item.get("vcodec")), 9),
            -(item.get("tbr") or 0),
        )
    )
    return result


def _dedupe_and_sort_audio_formats(
    entries: List[Dict[str, Any]],
    raw_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    default_language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    best_by_key: Dict[Tuple[Any, ...], Dict[str, Any]] = {}

    for entry in entries:
        bitrate_bucket = int(round((entry.get("abr") or entry.get("tbr") or 0) / 8) * 8)
        key = (
            entry.get("ext"),
            _codec_family(entry.get("acodec")),
            bitrate_bucket,
        )
        current = best_by_key.get(key)
        if current is None:
            best_by_key[key] = entry
            continue
        cur_lang_score = (
            _audio_track_priority(raw_by_id.get(current["format_id"], {}), default_language)
            if raw_by_id
            else (0, -1, 1, 0)
        )
        new_lang_score = (
            _audio_track_priority(raw_by_id.get(entry["format_id"], {}), default_language)
            if raw_by_id
            else (0, -1, 1, 0)
        )
        # Prefer original/default language first, then non-DRC audio, exact filesize, and higher bitrate
        cur_score = (
            cur_lang_score,
            not str(current.get("format_id", "")).endswith("-drc"),
            current.get("filesize") is not None,
            current.get("abr") or current.get("tbr") or 0,
        )
        new_score = (
            new_lang_score,
            not str(entry.get("format_id", "")).endswith("-drc"),
            entry.get("filesize") is not None,
            entry.get("abr") or entry.get("tbr") or 0,
        )
        if new_score > cur_score:
            best_by_key[key] = entry

    result = list(best_by_key.values())
    result.sort(
        key=lambda item: (
            -(item.get("abr") or item.get("tbr") or 0),
            0 if item.get("ext") == "m4a" else 1,
            -(item.get("asr") or 0),
        )
    )
    return result


def _filter_preferred_audio_formats(
    raw_audio_formats: List[Dict[str, Any]],
    default_language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Keep only the original/default language audio formats when multiple languages exist."""
    if len(raw_audio_formats) <= 1:
        return raw_audio_formats

    scored = [(_audio_track_priority(fmt, default_language), fmt) for fmt in raw_audio_formats]
    max_priority = max(priority for priority, _fmt in scored)

    # Check whether metadata actually distinguishes an original/default/matching track.
    has_distinct_priority = any(priority != max_priority for priority, _fmt in scored)
    if not has_distinct_priority:
        return raw_audio_formats

    best_fmt = next(fmt for priority, fmt in scored if priority == max_priority)
    winner_lang = _normalize_lang(best_fmt.get("language"))

    filtered = [
        fmt
        for priority, fmt in scored
        if priority == max_priority
        or (
            winner_lang is not None
            and _normalize_lang(fmt.get("language")) == winner_lang
            and priority[2] == 1  # not dubbed/descriptive
        )
    ]
    return filtered or raw_audio_formats


def _build_format_lists(
    raw_formats: List[Dict[str, Any]],
    default_language: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    video_entries: List[Dict[str, Any]] = []
    raw_audio_formats: List[Dict[str, Any]] = []
    raw_by_id: Dict[str, Dict[str, Any]] = {}

    for fmt in raw_formats:
        if not _is_usable_format(fmt):
            continue
        raw_by_id[str(fmt["format_id"])] = fmt
        vcodec = _clean_codec(fmt.get("vcodec"))
        acodec = _clean_codec(fmt.get("acodec"))

        if vcodec is not None:
            # Skip entries that claim video codec but lack any height/resolution metadata
            if _safe_int(fmt.get("height")) is None:
                continue
            video_entries.append(_build_video_format_entry(fmt))
        elif acodec is not None:
            raw_audio_formats.append(fmt)

    preferred_audio = _filter_preferred_audio_formats(raw_audio_formats, default_language=default_language)
    audio_entries = [_build_audio_format_entry(fmt) for fmt in preferred_audio]

    return (
        _dedupe_and_sort_video_formats(video_entries, raw_by_id=raw_by_id, default_language=default_language),
        _dedupe_and_sort_audio_formats(audio_entries, raw_by_id=raw_by_id, default_language=default_language),
    )


def get_video_info(url: str) -> Dict[str, Any]:
    """Fetch metadata and actual available video/audio format options for a YouTube URL."""
    info = _fetch_raw_info(url)
    raw_formats = info.get("formats") or []
    default_language = _normalize_lang(info.get("language"))
    video_formats, audio_formats = _build_format_lists(raw_formats, default_language=default_language)

    if not video_formats and not audio_formats:
        raise MediaServiceError(
            "No downloadable video or audio formats were found for this link.",
            status_code=404,
        )

    duration = _safe_int(info.get("duration"))
    is_live = bool(info.get("is_live"))

    return {
        "id": info.get("id"),
        "url": url,
        "title": info.get("title") or "Untitled video",
        "uploader": info.get("channel") or info.get("uploader"),
        "duration": duration,
        "thumbnail": _pick_best_thumbnail(info),
        "is_live": is_live,
        "ffmpeg_available": is_ffmpeg_available(),
        "video_formats": video_formats,
        "audio_formats": audio_formats,
    }


def _select_companion_audio(
    raw_formats: List[Dict[str, Any]],
    target_ext: str,
    default_language: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    candidates = [
        fmt
        for fmt in raw_formats
        if _is_usable_format(fmt)
        and _clean_codec(fmt.get("vcodec")) is None
        and _clean_codec(fmt.get("acodec")) is not None
    ]
    if not candidates:
        return None

    def score(fmt: Dict[str, Any]) -> Tuple[Tuple[int, int, int, int], int, int, float]:
        track_priority = _audio_track_priority(fmt, default_language)
        ext = (fmt.get("ext") or "").lower()
        codec_fam = _codec_family(_clean_codec(fmt.get("acodec")))
        compat = 0
        if target_ext == "mp4":
            compat = 3 if ext == "m4a" or codec_fam == "aac" else (1 if ext == "webm" else 0)
        elif target_ext == "webm":
            compat = 3 if ext == "webm" or codec_fam == "opus" else 0
        else:
            compat = 2 if ext in {"m4a", "webm", "opus"} else 1
        non_drc = 0 if str(fmt.get("format_id", "")).endswith("-drc") else 1
        bitrate = float(fmt.get("abr") or fmt.get("tbr") or 0)
        return (track_priority, compat, non_drc, bitrate)

    return max(candidates, key=score)


def _check_limits(info: Dict[str, Any]) -> None:
    if info.get("is_live"):
        raise MediaServiceError("Live streams are not currently supported for download.", status_code=400)

    duration = _safe_int(info.get("duration"))
    if settings.max_duration_seconds > 0 and duration and duration > settings.max_duration_seconds:
        max_mins = settings.max_duration_seconds // 60
        raise MediaServiceError(
            f"This video exceeds the maximum supported duration ({max_mins} minutes).",
            status_code=413,
        )


def _locate_downloaded_file(temp_dir: Path) -> Path:
    candidates = [
        path
        for path in temp_dir.iterdir()
        if path.is_file() and not path.name.lower().endswith(IGNORED_TEMP_SUFFIXES)
    ]
    if not candidates:
        raise MediaServiceError("Download completed, but no output file was produced.", status_code=500)
    # Pick the largest generated file in case any tiny sidecar file existed
    return max(candidates, key=lambda p: p.stat().st_size)


def download_media(
    url: str,
    format_id: str,
    media_type: str,
    output_format: str,
    temp_dir: Path,
) -> DownloadResult:
    """Re-validate the selected format against yt-dlp and download/merge/convert into temp_dir."""
    norm_media_type = media_type.strip().lower()
    norm_output_format = output_format.strip().lower()

    if norm_media_type not in {"video", "audio"}:
        raise MediaServiceError("media_type must be either 'video' or 'audio'.", status_code=400)

    if norm_media_type == "video" and norm_output_format not in ALLOWED_VIDEO_OUTPUT_FORMATS:
        raise MediaServiceError("Unsupported video output format requested.", status_code=400)
    if norm_media_type == "audio" and norm_output_format not in ALLOWED_AUDIO_OUTPUT_FORMATS:
        raise MediaServiceError("Unsupported audio output format requested.", status_code=400)

    info = _fetch_raw_info(url)
    raw_formats = info.get("formats") or []

    selected_fmt = next(
        (
            fmt
            for fmt in raw_formats
            if str(fmt.get("format_id")) == format_id and _is_usable_format(fmt)
        ),
        None,
    )
    if selected_fmt is None:
        raise MediaServiceError(
            "The selected format is no longer available for this video. Please fetch formats again.",
            status_code=400,
        )

    vcodec = _clean_codec(selected_fmt.get("vcodec"))
    acodec = _clean_codec(selected_fmt.get("acodec"))
    selected_ext = str(selected_fmt.get("ext")).lower()

    if norm_media_type == "video" and vcodec is None:
        raise MediaServiceError("Selected format is not a video format.", status_code=400)
    if norm_media_type == "audio" and (acodec is None or vcodec is not None):
        raise MediaServiceError("Selected format is not an audio-only format.", status_code=400)

    ffmpeg_ok = is_ffmpeg_available()
    companion_audio: Optional[Dict[str, Any]] = None
    ydl_opts = _base_ytdlp_options()
    ydl_opts["outtmpl"] = str(temp_dir / "media.%(ext)s")
    ydl_opts["overwrites"] = True
    ydl_opts["postprocessors"] = []

    if norm_media_type == "video":
        has_audio = acodec is not None
        if norm_output_format == "original":
            target_ext = selected_ext if has_audio else (selected_ext if selected_ext in {"mp4", "webm", "mkv"} else "mp4")
        else:
            target_ext = norm_output_format

        if not has_audio:
            default_language = _normalize_lang(info.get("language"))
            companion_audio = _select_companion_audio(raw_formats, target_ext, default_language=default_language)
            if companion_audio is not None:
                if not ffmpeg_ok:
                    raise MediaServiceError(
                        "Merging this video with audio requires FFmpeg on the server. "
                        "Please install FFmpeg or choose a combined format with audio included.",
                        status_code=500,
                    )
                companion_id = str(companion_audio["format_id"])
                ydl_opts["format"] = f"{format_id}+{companion_id}"
                # Ensure safe container for merging incompatible codecs (e.g. vp9 + m4a -> mkv)
                companion_ext = str(companion_audio.get("ext")).lower()
                if target_ext == "webm" and companion_ext != "webm":
                    target_ext = "mkv"
                ydl_opts["merge_output_format"] = target_ext
            else:
                ydl_opts["format"] = format_id
        else:
            ydl_opts["format"] = format_id
            if target_ext != selected_ext:
                if not ffmpeg_ok:
                    raise MediaServiceError(
                        "Converting to the requested container requires FFmpeg on the server.",
                        status_code=500,
                    )
                ydl_opts["postprocessors"].append(
                    {
                        "key": "FFmpegVideoRemuxer",
                        "preferedformat": target_ext,
                    }
                )
    else:
        ydl_opts["format"] = format_id
        if norm_output_format == "mp3":
            if not ffmpeg_ok:
                raise MediaServiceError(
                    "MP3 conversion requires FFmpeg on the server. "
                    "Please install FFmpeg or download the original audio format.",
                    status_code=500,
                )
            ydl_opts["postprocessors"].append(
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": settings.default_mp3_bitrate,
                }
            )
        elif norm_output_format == "m4a" and selected_ext != "m4a":
            if not ffmpeg_ok:
                raise MediaServiceError(
                    "M4A conversion requires FFmpeg on the server.",
                    status_code=500,
                )
            ydl_opts["postprocessors"].append(
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "m4a",
                }
            )
        elif norm_output_format == "webm" and selected_ext != "webm":
            raise MediaServiceError(
                "Choose the original audio format or MP3 conversion for this stream.",
                status_code=400,
            )

    _check_limits(info)

    try:
        # Reuse the already-fetched info dict so yt-dlp does not hit YouTube a second time
        info_for_download = dict(info)
        info_for_download.pop("requested_formats", None)
        info_for_download.pop("requested_downloads", None)
        info_for_download.pop("format_id", None)
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.process_ie_result(info_for_download, download=True)
    except MediaServiceError:
        raise
    except (DownloadError, ExtractorError) as exc:
        logger.warning("yt-dlp download failed: %s", exc)
        raise _map_ytdlp_error(exc) from exc
    except Exception as exc:
        logger.exception("Unexpected error during media download.")
        raise MediaServiceError("Failed to download the selected media.", status_code=502) from exc

    output_file = _locate_downloaded_file(temp_dir)
    file_size = output_file.stat().st_size

    if file_size <= 0:
        raise MediaServiceError("The downloaded file was empty. Please try another format.", status_code=502)

    final_ext = output_file.suffix.lower().lstrip(".") or "bin"
    safe_filename = sanitize_filename(info.get("title"), final_ext)
    media_type_header = (
        MIME_TYPE_MAP.get(final_ext)
        or mimetypes.guess_type(safe_filename)[0]
        or "application/octet-stream"
    )

    return DownloadResult(
        file_path=output_file,
        filename=safe_filename,
        media_type_header=media_type_header,
        file_size=file_size,
        ext=final_ext,
    )
