# AI Agent Instructions — Downify

## Project goal
Build and maintain Downify, a clean, reliable web application for selecting available YouTube media formats and downloading content the user owns or is authorized to download.

## Stack
- Frontend: React + Vite + CSS (Fetch API).
- Backend: Python + FastAPI + Uvicorn + Pydantic.
- Extraction: `yt-dlp` Python API + `yt-dlp-ejs` (with Deno JS runtime).
- Merge/conversion: FFmpeg.
- Deployment: Vercel (frontend) and Render Docker Web Service (backend).

Do not introduce a database, authentication, accounts, download history, queues, or unrelated features unless the user explicitly requests them.

## Working rules
1. Inspect the existing codebase before editing. Preserve working behavior and existing conventions.
2. Implement end-to-end functionality, not mock buttons or placeholder success states.
3. Keep the UI simple, white, minimal, responsive, accessible, and visually consistent. Avoid excessive gradients, glassmorphism, decorative animation, and unnecessary components.
4. Keep frontend and backend responsibilities separate. The browser must not invoke yt-dlp or FFmpeg directly.
5. Keep all frontend API URLs centralized in `frontend/src/config/api.js` using `import.meta.env.VITE_API_BASE_URL`. Never hardcode backend URLs in components.
6. Validate all incoming URLs, format IDs, media types, and output-format choices on the backend. Restrict URLs to supported public YouTube hosts to prevent SSRF. Never trust client-supplied format IDs without checking them against formats re-fetched for that URL.
7. Use only formats actually returned by `yt-dlp`. Do not fabricate resolutions, bitrates, file sizes, or format availability.
8. Use isolated per-request temporary directories and UUID/fixed base filenames (`media.%(ext)s`). Never use a user-provided title or path directly as a filesystem path.
9. Do not expose server filesystem paths, stack traces, cookies, credentials, or internal configuration to the frontend.
10. Clean temporary files after the response is finished (via `BackgroundTask`) and on failure. Sweep stale directories on startup.
11. Never report fake download progress. Show an honest indeterminate state while preparing/processing on the server, and show a percentage only when streaming real bytes with a known `Content-Length`.
12. Use clear error messages and appropriate HTTP status codes. Log diagnostic details on the server without exposing sensitive details to users.
13. Do not bypass DRM, paywalls, authentication, private-video restrictions, or other access controls. Respect copyright, permissions, and YouTube's Terms of Service.
14. Never commit real `.env` files or secrets. Never place secrets in `VITE_*` variables.
15. Do not add dependencies without a clear reason. Keep dependencies sensibly bounded and update `requirements.txt` or `package.json`.
16. Keep code readable and beginner-friendly. Prefer small functions and descriptive names over clever abstractions.
17. Update `README.md`, `ARCHITECTURE.md`, and `CHANGELOG.md` when setup, APIs, or system design changes.

## API expectations
- `GET /api/health`: return server status and FFmpeg availability.
- `POST /api/video-info`: accept `{ "url" }`; return metadata and actual video/audio format options.
- `POST /api/download`: accept `{ "url", "format_id", "media_type", "output_format" }`; return a file attachment with RFC 5987 `Content-Disposition`.
- Configure CORS narrowly from `FRONTEND_URL` / `ALLOWED_ORIGINS`; never use `*` in production.

## Frontend expectations
- Main screen: Downify header, hero heading (`Download Videos & Audio`), subtitle, URL input, Paste button, and Fetch Video button.
- After lookup: show thumbnail, title, channel, duration, and separate Video / Audio format tabs.
- Show only fields that are available (resolution, container, codec, FPS, bitrate, approximate/exact size, audio inclusion).
- Disable actions while a request is running and prevent duplicate submissions.
- Trigger a real browser file download from the backend response.
- Include loading, empty, validation, success, and failure states.

## Before finishing a task
- Run backend unit/API tests (`pytest`).
- Run frontend production build (`npm run build`).
- Test metadata lookup and authorized download (including merge/MP3) when network access permits.
- Summarize changed files, commands run, test results, and any remaining limitations.
