# AI Agent Instructions — Downify

## Project goal
Build and maintain Downify, a small, reliable web application for selecting available media formats and downloading content the user owns or is authorized to download.

## Stack
- Frontend: React + Vite.
- Backend: Python + Flask.
- Extraction: yt-dlp Python API.
- Merge/conversion: FFmpeg.

Do not introduce a database, authentication, accounts, queues, or unrelated features unless the user explicitly requests them.

## Working rules
1. Inspect the existing codebase before editing. Preserve working behavior and existing conventions.
2. Implement end-to-end functionality, not mock buttons or placeholder success states.
3. Keep the UI simple, responsive, accessible, and visually consistent. Avoid excessive gradients, glassmorphism, decorative animation, and unnecessary components.
4. Keep frontend and backend responsibilities separate. The browser must not invoke yt-dlp or FFmpeg directly.
5. Validate all incoming URLs, format IDs, media types, and output-format choices on the backend. Never trust client-supplied format IDs without checking them against formats fetched for that URL.
6. Use only formats actually returned by yt-dlp. Do not fabricate resolutions, bitrates, file sizes, or format availability.
7. Use safe temporary filenames and directories. Never use a user-provided title or path directly as a filesystem path.
8. Do not expose server filesystem paths, stack traces, cookies, credentials, or internal configuration to the frontend.
9. Clean temporary files after the response is finished and on failure. Handle interrupted downloads and cleanup safely.
10. Do not report fake download progress. If exact progress is unavailable, show an honest indeterminate loading state.
11. Use clear error messages and appropriate HTTP status codes. Log diagnostic details on the server without exposing sensitive details to users.
12. Do not bypass DRM, paywalls, authentication, private-video restrictions, or other access controls. Respect copyright, permissions, and YouTube's Terms of Service.
13. Do not add dependencies without a clear reason. Keep dependencies pinned or bounded sensibly and update the relevant dependency file.
14. Keep code readable and beginner-friendly. Prefer small functions and descriptive names over clever abstractions.
15. Update README.md and ARCHITECTURE.md when setup, APIs, or system design changes.

## API expectations
- `POST /api/video-info`: accept a URL; return available metadata and actual format options.
- `POST /api/download`: accept a URL, a validated format selection, media type, and output format; return a file attachment.
- Keep request and response JSON shapes documented in README.md or ARCHITECTURE.md.
- Configure CORS narrowly for the known frontend origin; do not use unrestricted origins in production.

## Frontend expectations
- Main screen: URL input and Fetch button.
- After lookup: show video metadata and separate Video / Audio format choices.
- Show only fields that are available (quality, container, FPS, bitrate, approximate size, audio presence).
- Disable actions while a request is running and prevent accidental duplicate submissions.
- Trigger a real browser file download from the backend response.
- Include loading, empty, validation, and failure states.

## Before finishing a task
- Run relevant frontend and backend checks when available.
- Test at least one metadata lookup and one authorized download when practical.
- Summarize changed files, commands run, test results, and any remaining limitations.
