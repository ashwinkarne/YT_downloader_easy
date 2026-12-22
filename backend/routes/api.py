"""FastAPI route handlers for Downify."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from config import settings
from services.ytdlp_service import MediaServiceError, download_media, get_video_info, is_ffmpeg_available
from utils.cleanup import create_request_temp_dir, remove_directory_safely
from utils.validators import (
    build_content_disposition,
    validate_and_normalize_youtube_url,
    validate_format_id,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["media"])


class VideoInfoRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="Public YouTube video URL")


class DownloadRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="Public YouTube video URL")
    format_id: str = Field(..., min_length=1, max_length=64, description="Actual yt-dlp format ID")
    media_type: Literal["video", "audio"] = Field(..., description="Selected media category")
    output_format: str = Field(
        default="original",
        min_length=1,
        max_length=16,
        description="Requested output format (e.g. original, mp4, mkv, webm, mp3, m4a)",
    )


@router.get("/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "environment": settings.environment,
        "ffmpeg_available": is_ffmpeg_available(),
    }


@router.post("/video-info")
async def video_info_endpoint(payload: VideoInfoRequest) -> dict:
    try:
        canonical_url, _video_id = validate_and_normalize_youtube_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        return await run_in_threadpool(get_video_info, canonical_url)
    except MediaServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/download")
async def download_endpoint(payload: DownloadRequest) -> FileResponse:
    try:
        canonical_url, _video_id = validate_and_normalize_youtube_url(payload.url)
        format_id = validate_format_id(payload.format_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    temp_dir = create_request_temp_dir(settings.download_dir)

    try:
        result = await run_in_threadpool(
            download_media,
            canonical_url,
            format_id,
            payload.media_type,
            payload.output_format,
            temp_dir,
        )
    except MediaServiceError as exc:
        remove_directory_safely(temp_dir, settings.download_dir)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        logger.exception("Unhandled error in download endpoint.")
        remove_directory_safely(temp_dir, settings.download_dir)
        raise HTTPException(status_code=500, detail="An unexpected error occurred while preparing your download.") from exc

    headers = {
        "Content-Disposition": build_content_disposition(result.filename),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }

    return FileResponse(
        path=str(result.file_path),
        media_type=result.media_type_header,
        headers=headers,
        background=BackgroundTask(remove_directory_safely, temp_dir, settings.download_dir),
    )
