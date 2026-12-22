"""Input validation and safe filename utilities."""

from __future__ import annotations

import re
import unicodedata
from typing import Tuple
from urllib.parse import parse_qs, quote, urlparse

ALLOWED_YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
    }
)

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
FORMAT_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")
EXT_RE = re.compile(r"^[a-z0-9]{1,8}$")
INVALID_FILENAME_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
WHITESPACE_RE = re.compile(r"\s+")

WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)

MAX_URL_LENGTH = 2048
MAX_FILENAME_STEM_LENGTH = 120


def validate_and_normalize_youtube_url(raw_url: str) -> Tuple[str, str]:
    """Validate that a URL points to a supported YouTube video and return (canonical_url, video_id).

    Normalizing to a canonical watch URL prevents SSRF and strips unexpected query parameters.
    """
    if not isinstance(raw_url, str):
        raise ValueError("Please enter a valid YouTube URL.")

    url = raw_url.strip()
    if not url:
        raise ValueError("Please enter a YouTube URL.")

    if len(url) > MAX_URL_LENGTH:
        raise ValueError("The URL is too long. Please paste a valid YouTube video link.")

    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ValueError("The URL contains invalid characters.")

    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https YouTube URLs are supported.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Invalid URL format.")

    if parsed.port is not None and parsed.port not in {80, 443}:
        raise ValueError("Invalid URL port.")

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if hostname not in ALLOWED_YOUTUBE_HOSTS:
        raise ValueError("Only public YouTube video links are currently supported.")

    video_id = _extract_video_id(hostname, parsed.path, parsed.query)
    if not video_id or not VIDEO_ID_RE.match(video_id):
        raise ValueError("Please provide a link to a specific YouTube video (watch, Shorts, or youtu.be).")

    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    return canonical_url, video_id


def _extract_video_id(hostname: str, path: str, query: str) -> str | None:
    segments = [segment for segment in path.split("/") if segment]

    if hostname == "youtu.be":
        return segments[0] if len(segments) >= 1 else None

    if path == "/watch" or (len(segments) == 1 and segments[0] == "watch"):
        params = parse_qs(query, keep_blank_values=False)
        values = params.get("v")
        return values[0] if values else None

    if len(segments) >= 2 and segments[0] in {"shorts", "embed", "live"}:
        return segments[1]

    return None


def validate_format_id(format_id: str) -> str:
    """Validate format ID syntax before matching it against real yt-dlp formats."""
    if not isinstance(format_id, str):
        raise ValueError("Invalid format selection.")
    cleaned = format_id.strip()
    if not cleaned or not FORMAT_ID_RE.match(cleaned):
        raise ValueError("Invalid format ID.")
    return cleaned


def sanitize_filename(title: str | None, ext: str) -> str:
    """Produce a safe cross-platform download filename without path traversal characters."""
    safe_ext = (ext or "bin").lower().lstrip(".")
    if not EXT_RE.match(safe_ext):
        safe_ext = "bin"

    normalized = unicodedata.normalize("NFC", title or "downify_media")
    cleaned = INVALID_FILENAME_CHARS_RE.sub("", normalized)
    cleaned = WHITESPACE_RE.sub(" ", cleaned).strip(" .")

    if not cleaned:
        cleaned = "downify_media"

    if len(cleaned) > MAX_FILENAME_STEM_LENGTH:
        cleaned = cleaned[:MAX_FILENAME_STEM_LENGTH].strip(" .")

    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    return f"{cleaned}.{safe_ext}"


def build_content_disposition(filename: str) -> str:
    """Build an RFC 5987 Content-Disposition attachment header safe for ASCII and Unicode names."""
    ascii_fallback = (
        unicodedata.normalize("NFKD", filename)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    ascii_fallback = ascii_fallback.replace('"', "").replace("\\", "").strip()
    if not ascii_fallback or ascii_fallback.startswith("."):
        ext = filename.rsplit(".", 1)[-1] if "." in filename else "bin"
        ascii_fallback = f"downify_media.{ext}"

    encoded_utf8 = quote(filename, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded_utf8}'
