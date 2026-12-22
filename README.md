# Downify

A minimal, production-ready web application for inspecting available YouTube media formats and downloading videos or audio you own or are authorized to save.

Built with **React + Vite**, **FastAPI**, **yt-dlp**, and **FFmpeg**. No database, user accounts, authentication, or permanent media storage required.

> Use Downify only for content you own or have permission to download. Respect YouTube's Terms of Service, copyright, and applicable laws. Do not bypass DRM, paywalls, authentication, or private/restricted content protections.

## Features

- Clean, minimal, responsive white UI designed for desktop and mobile.
- Paste a YouTube video link (watch, Shorts, live, embed, or `youtu.be`) with client- and server-side validation.
- Fetches real video metadata (thumbnail, title, channel name, duration) via `yt-dlp`.
- Separate **Video** and **Audio** format tabs showing only formats actually returned by `yt-dlp` (resolution, container, codec, FPS, bitrate, approximate/exact file size, and audio inclusion status).
- Automatically merges separate video + audio streams using **FFmpeg**.
- Supports **MP3** (and M4A) audio conversion via **FFmpeg**, or direct download in the original container.
- Honest progress reporting: indeterminate status while preparing on the server, and real transfer percentage once streaming bytes with a known `Content-Length`.
- Isolated per-request temporary directories cleaned up after each response and on failure.
- Centralized frontend API configuration (`frontend/src/config/api.js`) powered by `VITE_API_BASE_URL`.

## Technology Stack

- **Frontend:** React 18, Vite 6, plain CSS, Fetch API
- **Backend:** Python 3.12+ (compatible with 3.14), FastAPI, Uvicorn, Pydantic, `python-dotenv`
- **Media extraction:** `yt-dlp` Python API + `yt-dlp-ejs`
- **Merging / conversion:** FFmpeg + Deno JavaScript runtime (for `yt-dlp` EJS extraction)
- **Deployment:** Vercel (frontend) & Render (backend via Docker)
- **Database:** None

## Project Structure

```text
downify/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── FormatTabs.jsx
│   │   │   ├── Header.jsx
│   │   │   ├── StatusBanner.jsx
│   │   │   ├── UrlForm.jsx
│   │   │   └── VideoCard.jsx
│   │   ├── config/
│   │   │   └── api.js
│   │   ├── pages/
│   │   │   └── HomePage.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── utils/
│   │   │   └── formatters.js
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── .env.example
│   ├── .gitignore
│   ├── index.html
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
├── backend/
│   ├── routes/
│   │   └── api.py
│   ├── services/
│   │   └── ytdlp_service.py
│   ├── tests/
│   │   └── test_api.py
│   ├── utils/
│   │   ├── cleanup.py
│   │   └── validators.py
│   ├── .env.example
│   ├── app.py
│   ├── config.py
│   ├── Dockerfile
│   └── requirements.txt
├── AGENTS.md
├── ARCHITECTURE.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── README.md
├── render.yaml
└── .gitignore
```

## Prerequisites

1. **Python 3.11+**
2. **Node.js 20+** and **npm**
3. **FFmpeg** installed and available on your `PATH` (required for merging video+audio streams and MP3/M4A conversion)
4. **Deno** (or another JS runtime supported by `yt-dlp`) installed and available on your `PATH` if required by current YouTube extraction / `yt-dlp-ejs`

Verify tools on Windows PowerShell:

```powershell
python --version
node --version
npm --version
ffmpeg -version
deno --version
```

## Local Development Setup (Windows PowerShell)

### 1. Backend (FastAPI)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

> If `py` is not recognized on your machine, call your installed `python.exe` directly (for example: `python -m venv .venv`).

The backend runs at `http://localhost:8000` (health check: `http://localhost:8000/api/health`).

### 2. Frontend (React + Vite)

Open a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The frontend runs at `http://localhost:5173`.

### 3. Run Tests & Production Build

Backend unit/API tests:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
```

Frontend production build:

```powershell
cd frontend
npm run build
```

## Environment Variables

Never commit real `.env` files. Both `frontend/.env` and `backend/.env` are excluded by `.gitignore`.

### Frontend (`frontend/.env`)

| Variable | Example | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Base URL of the FastAPI backend (no trailing slash). Public client-side variable — never put secrets here. |

All frontend requests read this value through `frontend/src/config/api.js`. To point to a deployed Render backend, update only `VITE_API_BASE_URL` in your Vercel environment variables and redeploy.

### Backend (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `development` or `production` (disables `/docs` in production). |
| `FRONTEND_URL` | `http://localhost:5173` | Primary allowed CORS origin (your Vercel URL in production). |
| `ALLOWED_ORIGINS` | `""` | Optional comma-separated list of extra allowed origins. |
| `DOWNLOAD_DIR` | `downloads` | Root directory for per-request temporary folders. |
| `MAX_DURATION_SECONDS` | `7200` | Maximum video duration permitted for download (`0` disables). |
| `SOCKET_TIMEOUT_SECONDS` | `30` | `yt-dlp` socket timeout in seconds. |
| `DEFAULT_MP3_BITRATE` | `192` | Target bitrate (`128`, `192`, `256`, `320`) for MP3 conversion. |

## API Reference

### `GET /api/health`

Returns server status and whether FFmpeg is detected on `PATH`.

```json
{
  "status": "ok",
  "environment": "development",
  "ffmpeg_available": true
}
```

### `POST /api/video-info`

Request:

```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID"
}
```

Response (`200 OK`):

```json
{
  "id": "VIDEO_ID",
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "title": "Example Video",
  "uploader": "Example Channel",
  "duration": 212,
  "thumbnail": "https://i.ytimg.com/vi/VIDEO_ID/maxresdefault.jpg",
  "is_live": false,
  "ffmpeg_available": true,
  "video_formats": [
    {
      "format_id": "137",
      "media_type": "video",
      "ext": "mp4",
      "resolution": "1080p",
      "height": 1080,
      "width": 1920,
      "fps": 30,
      "vcodec": "avc1.640028",
      "acodec": null,
      "tbr": 2400.5,
      "vbr": 2400.5,
      "abr": null,
      "filesize": 64000000,
      "filesize_approx": null,
      "has_video": true,
      "has_audio": false,
      "requires_merge": true,
      "format_note": "1080p",
      "dynamic_range": null
    }
  ],
  "audio_formats": [
    {
      "format_id": "140",
      "media_type": "audio",
      "ext": "m4a",
      "abr": 129.5,
      "tbr": 129.5,
      "asr": 44100,
      "acodec": "mp4a.40.2",
      "filesize": 3400000,
      "filesize_approx": null,
      "has_video": false,
      "has_audio": true,
      "format_note": "medium"
    }
  ]
}
```

### `POST /api/download`

Request:

```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "format_id": "137",
  "media_type": "video",
  "output_format": "mp4"
}
```

- `media_type`: `"video"` or `"audio"`
- `output_format`:
  - Video: `"mp4"`, `"mkv"`, `"webm"`, or `"original"`
  - Audio: `"original"`, `"mp3"`, or `"m4a"` (when converting from another container)

Response (`200 OK`): binary file stream with `Content-Disposition: attachment; filename="..."; filename*=UTF-8''...`, `Content-Length`, and `X-Content-Type-Options: nosniff`. Errors before streaming return JSON `{ "detail": "..." }` with an appropriate HTTP status code (`400`, `403`, `404`, `413`, `422`, `429`, `500`, `502`, `504`).

## Deployment

### Frontend — Vercel

1. Import the repository into Vercel.
2. Set **Root Directory** to `frontend`.
3. Confirm settings (also defined in `frontend/vercel.json`):
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add environment variable:
   - `VITE_API_BASE_URL` = `https://your-backend.onrender.com` (no trailing slash)
5. Deploy.

### Backend — Render (Docker)

Because Render's default Python runtime does **not** include FFmpeg or Deno, this repository provides `backend/Dockerfile` and a root `render.yaml` Blueprint. The Docker image installs:

- Python 3.12 slim
- `ffmpeg`
- `deno` (JavaScript runtime for `yt-dlp` EJS)
- `yt-dlp[default]`, `yt-dlp-ejs`, and all dependencies from `backend/requirements.txt`

To deploy on Render:

1. Create a **New Web Service** from this repository (or use **Blueprint** to read `render.yaml`).
2. Select **Docker** runtime with **Root Directory** `backend`.
3. Health Check Path: `/api/health`.
4. Set environment variables in the Render dashboard:
   - `ENVIRONMENT=production`
   - `FRONTEND_URL=https://your-frontend.vercel.app`
   - `DOWNLOAD_DIR=/tmp/downify_downloads`
   - `MAX_DURATION_SECONDS=3600`
5. Deploy. The container runs `uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}`.

#### Important Render Free-Tier Limitations

- Free-tier instances sleep after inactivity, so the first request can take 30–60+ seconds to wake up.
- Ephemeral disk, RAM (512 MB), and request timeouts limit large downloads and heavy FFmpeg merges/conversions. Keep `MAX_DURATION_SECONDS` conservative on the free tier (`render.yaml` defaults to 60 min).
- Keep `yt-dlp` and `yt-dlp-ejs` updated regularly, as YouTube delivery formats change over time.
- Shared cloud IP addresses may occasionally encounter rate limits or bot checks from YouTube; Downify does not bypass authentication or access controls.
