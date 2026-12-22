# Contributing to Downify

## General
- Keep changes focused and easy to review.
- Follow existing React and Python conventions.
- Avoid adding dependencies for functionality that can be implemented simply with the current stack.
- Update documentation (`README.md`, `ARCHITECTURE.md`, `CHANGELOG.md`) when behavior, setup, or API contracts change.

## Frontend
- Use reusable components where they improve clarity.
- Keep all API URLs in `frontend/src/config/api.js` using `VITE_API_BASE_URL` and keep network logic inside `frontend/src/services/`.
- Provide accessible labels and keyboard-friendly controls.
- Handle loading, empty, validation, success, and error states without fake progress.

## Backend
- Validate and normalize input at the API boundary.
- Keep `yt-dlp` and FFmpeg operations inside `backend/services/`, separate from FastAPI route handlers.
- Use isolated per-request temporary directories and safe filenames (`media.%(ext)s`).
- Never return internal paths, secrets, or raw exception tracebacks to clients.

## Verification
Before submitting a change:
1. Run backend unit/API tests (`pytest` in `backend/`).
2. Run the frontend production build (`npm run build` in `frontend/`).
3. Test metadata lookup against a public YouTube video.
4. Test a permitted download (including video merge and MP3 conversion) and confirm the browser receives a file.
5. Verify temporary files in `backend/downloads/` are cleaned up after completion and on error.
