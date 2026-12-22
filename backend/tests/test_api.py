"""Unit and API tests for the Downify FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import app
from services.ytdlp_service import _build_format_lists, _select_companion_audio
from utils.cleanup import create_request_temp_dir, remove_directory_safely
from utils.validators import (
    build_content_disposition,
    sanitize_filename,
    validate_and_normalize_youtube_url,
    validate_format_id,
)

client = TestClient(app)


class TestUrlValidation:
    @pytest.mark.parametrize(
        "url,expected_id",
        [
            ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://youtube.com/watch?v=dQw4w9WgXcQ&list=PL123&t=42", "dQw4w9WgXcQ"),
            ("https://youtu.be/dQw4w9WgXcQ?si=abc", "dQw4w9WgXcQ"),
            ("https://m.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://www.youtube.com/live/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ],
    )
    def test_valid_youtube_urls(self, url: str, expected_id: str) -> None:
        canonical, video_id = validate_and_normalize_youtube_url(url)
        assert video_id == expected_id
        assert canonical == f"https://www.youtube.com/watch?v={expected_id}"

    @pytest.mark.parametrize(
        "bad_url",
        [
            "",
            "   ",
            "not-a-url",
            "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "http://127.0.0.1:8000/api/health",
            "http://localhost/watch?v=dQw4w9WgXcQ",
            "https://evil.com/watch?v=dQw4w9WgXcQ",
            "https://youtube.com.evil.com/watch?v=dQw4w9WgXcQ",
            "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com:8080/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/playlist?list=PL1234567890",
            "https://www.youtube.com/watch?v=short",
            "https://www.youtube.com/@channel",
        ],
    )
    def test_rejects_invalid_or_ssrf_urls(self, bad_url: str) -> None:
        with pytest.raises(ValueError):
            validate_and_normalize_youtube_url(bad_url)


class TestFilenameAndFormatValidation:
    def test_sanitize_filename_removes_unsafe_chars(self) -> None:
        name = sanitize_filename('../../My: Video* "Title"? <test>', "mp4")
        assert "/" not in name
        assert "\\" not in name
        assert ":" not in name
        assert name.endswith(".mp4")

    def test_sanitize_filename_handles_windows_reserved(self) -> None:
        assert sanitize_filename("CON", "mp3") == "_CON.mp3"

    def test_build_content_disposition_unicode(self) -> None:
        header = build_content_disposition("Café Music 🎵.mp3")
        assert header.startswith('attachment; filename="')
        assert "filename*=UTF-8''" in header

    def test_validate_format_id(self) -> None:
        assert validate_format_id("137") == "137"
        assert validate_format_id("251-drc") == "251-drc"
        with pytest.raises(ValueError):
            validate_format_id("137+140; rm -rf /")
        with pytest.raises(ValueError):
            validate_format_id("")


class TestFormatExtraction:
    def test_separates_video_and_audio_and_skips_drm_and_storyboards(self) -> None:
        raw_formats = [
            {"format_id": "sb0", "ext": "mhtml", "vcodec": "images", "acodec": "none", "protocol": "mhtml"},
            {"format_id": "drm1", "ext": "mp4", "height": 1080, "vcodec": "avc1", "acodec": "none", "has_drm": True},
            {"format_id": "18", "ext": "mp4", "height": 360, "width": 640, "fps": 30, "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "filesize": 5_000_000},
            {"format_id": "137", "ext": "mp4", "height": 1080, "width": 1920, "fps": 30, "vcodec": "avc1.640028", "acodec": "none", "filesize": 25_000_000},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129.0, "filesize": 3_000_000},
            {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "abr": 160.0, "filesize_approx": 3_500_000},
        ]
        video_formats, audio_formats = _build_format_lists(raw_formats)
        assert [f["format_id"] for f in video_formats] == ["137", "18"]
        assert video_formats[0]["has_audio"] is False
        assert video_formats[0]["requires_merge"] is True
        assert video_formats[1]["has_audio"] is True
        assert video_formats[1]["requires_merge"] is False
        assert [f["format_id"] for f in audio_formats] == ["251", "140"]
        assert audio_formats[0]["filesize"] is None
        assert audio_formats[0]["filesize_approx"] == 3_500_000

    def test_prefers_non_drc_audio_format(self) -> None:
        raw_formats = [
            {"format_id": "140-drc", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129.8, "filesize": 300_000},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129.5, "filesize": 300_000},
        ]
        _video_formats, audio_formats = _build_format_lists(raw_formats)
        assert [f["format_id"] for f in audio_formats] == ["140"]

    def test_prefers_original_audio_over_higher_bitrate_dubbed_tracks(self) -> None:
        raw_formats = [
            {
                "format_id": "140-20", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
                "abr": 129.478, "language": "ta", "language_preference": -1, "format_note": "Tamil, medium",
            },
            {
                "format_id": "140-23", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
                "abr": 129.475, "language": "en-US", "language_preference": 10,
                "format_note": "English (US) original (default), medium",
            },
            {
                "format_id": "251-22", "ext": "webm", "vcodec": "none", "acodec": "opus",
                "abr": 134.444, "language": "id", "language_preference": -1, "format_note": "Indonesian, medium",
            },
            {
                "format_id": "251-drc", "ext": "webm", "vcodec": "none", "acodec": "opus",
                "abr": 125.299, "language": "en-US", "language_preference": 10,
                "format_note": "English (US) original (default), medium, DRC",
            },
            {
                "format_id": "251-23", "ext": "webm", "vcodec": "none", "acodec": "opus",
                "abr": 125.304, "language": "en-US", "language_preference": 10,
                "format_note": "English (US) original (default), medium",
            },
        ]
        _video_formats, audio_formats = _build_format_lists(raw_formats, default_language="en-US")
        assert [f["format_id"] for f in audio_formats] == ["140-23", "251-23"]

        companion_mp4 = _select_companion_audio(raw_formats, "mp4", default_language="en-US")
        assert companion_mp4 is not None and companion_mp4["format_id"] == "140-23"

        companion_webm = _select_companion_audio(raw_formats, "webm", default_language="en-US")
        assert companion_webm is not None and companion_webm["format_id"] == "251-23"

    def test_language_agnostic_selects_non_english_original_and_beats_container_preference(self) -> None:
        raw_formats = [
            {
                "format_id": "140-0", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
                "abr": 130.0, "language": "en", "language_preference": -1, "format_note": "English, medium",
            },
            {
                "format_id": "251-1", "ext": "webm", "vcodec": "none", "acodec": "opus",
                "abr": 124.0, "language": "ta", "language_preference": 10, "format_note": "Tamil original (default), medium",
            },
        ]
        companion = _select_companion_audio(raw_formats, "mp4", default_language="ta")
        assert companion is not None and companion["format_id"] == "251-1"

    def test_fallback_when_no_language_metadata_present(self) -> None:
        raw_formats = [
            {"format_id": "139", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.5", "abr": 48.0},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129.0},
        ]
        companion = _select_companion_audio(raw_formats, "mp4", default_language=None)
        assert companion is not None and companion["format_id"] == "140"

    def test_dubbed_note_loses_even_with_matching_language(self) -> None:
        raw_formats = [
            {
                "format_id": "140-0", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
                "abr": 130.0, "language": "en", "language_preference": 10, "format_note": "English (auto-dubbed)",
            },
            {
                "format_id": "140-1", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
                "abr": 128.0, "language": "ja", "language_preference": 5, "format_note": "Japanese original (default)",
            },
        ]
        companion = _select_companion_audio(raw_formats, "mp4", default_language="ja")
        assert companion is not None and companion["format_id"] == "140-1"


class TestCleanupHelper:
    def test_creates_and_removes_temp_dir(self, tmp_path: Path) -> None:
        req_dir = create_request_temp_dir(tmp_path)
        assert req_dir.exists()
        assert req_dir.is_relative_to(tmp_path)
        (req_dir / "media.mp4").write_bytes(b"test")
        remove_directory_safely(req_dir, tmp_path)
        assert not req_dir.exists()


class TestApiRoutes:
    def test_health_endpoint(self) -> None:
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "ffmpeg_available" in data

    def test_video_info_rejects_invalid_url(self) -> None:
        response = client.post("/api/video-info", json={"url": "https://example.com/video"})
        assert response.status_code == 400
        assert "YouTube" in response.json()["detail"]

    def test_video_info_returns_mocked_metadata(self) -> None:
        sample = {
            "id": "dQw4w9WgXcQ",
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "title": "Sample Video",
            "uploader": "Sample Channel",
            "duration": 120,
            "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "is_live": False,
            "ffmpeg_available": True,
            "video_formats": [],
            "audio_formats": [],
        }
        with patch("routes.api.get_video_info", return_value=sample):
            response = client.post(
                "/api/video-info",
                json={"url": "https://youtu.be/dQw4w9WgXcQ"},
            )
        assert response.status_code == 200
        assert response.json()["title"] == "Sample Video"

    def test_download_rejects_invalid_format_id(self) -> None:
        response = client.post(
            "/api/download",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "format_id": "18;echo pwned",
                "media_type": "video",
                "output_format": "mp4",
            },
        )
        assert response.status_code == 400

    def test_download_rejects_invalid_media_type(self) -> None:
        response = client.post(
            "/api/download",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "format_id": "18",
                "media_type": "subtitle",
                "output_format": "mp4",
            },
        )
        assert response.status_code == 422
