# Downify Architecture

## Overview

Downify uses a clean two-tier architecture with no database or persistent media storage:

- **Frontend (`frontend/`)**: React + Vite SPA hosted on Vercel. Communicates exclusively with the FastAPI backend through the centralized `VITE_API_BASE_URL` configuration in `src/config/api.js`.
- **Backend (`backend/`)**: FastAPI service hosted as a Docker Web Service on Render (with FFmpeg, Deno, and `yt-dlp-ejs` installed).

## High-level request flow

1. User pastes a YouTube video link into the React interface.
2. Frontend validates the URL format locally for fast feedback (`src/utils/formatters.js`).
3. Frontend calls `POST /api/video-info` via `src/services/api.js` using `API_ENDPOINTS.videoInfo`.
4. FastAPI validates and normalizes the URL to `https://www.youtube.com/watch?v=<VIDEO_ID>` (`utils/validators.py`) to block SSRF and unsupported domains.
5. `services/ytdlp_service.py` fetches real metadata and formats via `yt-dlp` inside FastAPI's threadpool (`run_in_threadpool`), skipping DRM-protected, storyboard, and restricted entries.
6. Frontend renders metadata and separates actual **Video** and **Audio** format options into two tabs.
7. User selects a format and output container (`mp4`/`mkv`/`webm`/`original` for video; `original`/`mp3`/`m4a` for audio) and clicks Download.
8. Frontend calls `POST /api/download`.
9. FastAPI creates an isolated temporary directory (`utils/cleanup.py`), **re-fetches** formats from `yt-dlp`, verifies the client's `format_id` and media type, checks duration/size limits, downloads with `yt-dlp`, merges separate streams or converts audio via FFmpeg when requested, and returns a `FileResponse`.
10. A Starlette `BackgroundTask` removes the per-request temporary directory after the response finishes (and on errors). Startup also sweeps any stale `downify_*` directories.
11. Frontend reads the streamed response with `ReadableStream` to display real transfer percentage when `Content-Length` is known (otherwise an honest indeterminate state), then triggers a browser file download via a temporary object URL.

## Module responsibilities

### Frontend (`frontend/src/`)
- `config/api.js`: Single source of truth for `VITE_API_BASE_URL` and endpoint URLs.
- `services/api.js`: Fetch wrappers for `/api/video-info` and `/api/download`, error parsing, streaming download progress tracking, and `triggerBrowserDownload`.
- `utils/formatters.js`: Client-side YouTube URL validation, duration/byte/codec formatting, and RFC 5987 `Content-Disposition` filename parsing.
- `pages/HomePage.jsx`: Coordinates state, disables duplicate requests, manages tabs and selected formats.
- `components/`: Focused, presentational components (`Header`, `UrlForm`, `VideoCard`, `FormatTabs`, `StatusBanner`).

### Backend (`backend/`)
- `app.py`: FastAPI app setup, lifespan cleanup hook, narrow CORS from env config, global exception handler (prevents leaking tracebacks).
- `config.py`: Loads `.env` via `python-dotenv` into an immutable `Settings` dataclass.
- `routes/api.py`: Pydantic request schemas, `/api/health`, `/api/video-info`, `/api/download`.
- `services/ytdlp_service.py`: All `yt-dlp` extraction, format normalization/deduplication, validation against fetched formats, FFmpeg merge/conversion orchestration, and safe error mapping.
- `utils/validators.py`: YouTube host/ID allowlist validation, format ID validation, cross-platform filename sanitization, RFC 5987 header generation.
- `utils/cleanup.py`: Safe creation/deletion of per-request temp directories restricted within `DOWNLOAD_DIR`, plus stale directory purging.

## Security controls

- **SSRF protection:** Only `http`/`https` URLs on allowlisted YouTube hosts with strict 11-character video IDs are accepted, and all URLs are rewritten to canonical `https://www.youtube.com/watch?v=<id>`.
- **Format integrity:** Client `format_id` values must pass regex validation AND exist inside the freshly extracted `yt-dlp` format list with matching media type.
- **Filesystem safety:** `yt-dlp` writes only to `media.%(ext)s` inside a `mkdtemp(prefix="downify_")` directory. Video titles are sanitized only for the HTTP `Content-Disposition` header and never used as filesystem paths.
- **Information hiding:** Internal paths, raw tracebacks, and server configuration are never returned to clients.
- **Access controls:** DRM formats (`has_drm`), private, members-only, age-restricted, and live-stream downloads are refused rather than bypassed.
- **CORS:** Restricted to `FRONTEND_URL` and optional `ALLOWED_ORIGINS`; wildcard `*` origins are stripped.

## Deployment topology

- **Vercel** serves the static Vite build (`frontend/dist`) and injects `VITE_API_BASE_URL` at build time.
- **Render** builds `backend/Dockerfile` (Python 3.12 + FFmpeg + Deno + `yt-dlp[default]` + `yt-dlp-ejs`) and serves FastAPI via Uvicorn on `$PORT`.
- Free-tier constraints (ephemeral disk, 512 MB RAM, cold starts, timeouts) are mitigated by strict duration/filesize limits and immediate per-request cleanup.
