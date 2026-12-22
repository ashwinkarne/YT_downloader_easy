# Downify

A simple YouTube media-format downloader interface built with React, Flask, yt-dlp, and FFmpeg.

> Use this application only for videos you own or are authorized to download. Respect YouTube's Terms of Service, copyright, and applicable laws. Do not build features that bypass access controls, DRM, or private/restricted content protections.

## Planned features

- Paste a supported video URL and fetch its metadata.
- Display the title, thumbnail, channel, and duration when available.
- Show formats actually returned by yt-dlp.
- Let the user choose video or audio and an available quality/format.
- Download the generated file through the browser.
- Show clear loading, progress (only when real progress is available), success, and error states.

## Technology

- Frontend: React + Vite
- Backend: Python + Flask
- Media extraction: yt-dlp
- Merging/conversion: FFmpeg

## Repository layout

```text
downify/
├── AGENTS.md
├── README.md
├── ARCHITECTURE.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── .gitignore
├── frontend/
└── backend/
```

The frontend and backend folders may be scaffolded during implementation.

## Local development

### Backend

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Use the API base URL configured for local development (for example, `http://127.0.0.1:5000`). Keep frontend and backend origins in sync with the Flask CORS configuration.

## Dependencies

Install FFmpeg and ensure `ffmpeg` is available on PATH. Install a supported JavaScript runtime for yt-dlp if required by the current yt-dlp version and YouTube extraction flow. Keep yt-dlp updated.

## Configuration

Use environment variables for settings such as the Flask environment, allowed frontend origin, and download/temp directory. Do not commit secrets or machine-specific paths.

## Notes

- Format availability varies by video, account/access conditions, region, and YouTube delivery changes.
- Never invent formats, sizes, resolutions, or progress percentages.
- Clean up temporary files after the browser response has completed, including on errors.
- Do not store downloaded media permanently unless a future feature explicitly requires it and the user is informed.
