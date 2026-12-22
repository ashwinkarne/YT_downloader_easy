# Changelog

All notable project changes should be documented here.

## Unreleased
- Implemented the full **Downify** application:
  - **Backend (FastAPI):** Added `config.py`, `app.py`, `routes/api.py`, `services/ytdlp_service.py`, `utils/validators.py`, and `utils/cleanup.py` with `GET /api/health`, `POST /api/video-info`, and `POST /api/download`.
  - **Security & Reliability:** Strict YouTube URL allowlist & canonicalization (SSRF protection), re-validation of client-supplied format IDs against `yt-dlp`, DRM/private/live rejection, safe filenames (`Content-Disposition` RFC 5987), resource limits, and per-request temp directory cleanup with stale-dir purging.
  - **Media Processing:** Dynamic video/audio format extraction without hardcoded resolutions or IDs, FFmpeg stream merging for video-only formats, container remuxing, and MP3/M4A audio conversion.
  - **Frontend (React + Vite):** Minimal white responsive interface with centralized `VITE_API_BASE_URL` config (`src/config/api.js`), URL input with Paste & Fetch Video controls, video metadata card, Video/Audio format tabs, output format selector, honest download progress/indeterminate states, and real browser file downloads.
  - **Deployment:** Added `backend/Dockerfile` (Python 3.12 + FFmpeg + Deno + `yt-dlp[default]` + `yt-dlp-ejs`), root `render.yaml`, and `frontend/vercel.json`.
  - **Tests & Docs:** Added `backend/tests/test_api.py` and updated `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, and `CONTRIBUTING.md` for FastAPI, Windows setup, and Vercel/Render deployment.
- Initial project documentation and AI-agent guidance.
