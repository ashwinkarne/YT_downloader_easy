# Contributing to Downify

## General
- Keep changes focused and easy to review.
- Follow the existing React and Python conventions.
- Avoid adding dependencies for functionality that can be implemented simply with the current stack.
- Update documentation when behavior, setup, or API contracts change.

## Frontend
- Use reusable components where they improve clarity.
- Keep API calls in the service layer rather than scattering fetch logic through components.
- Provide accessible labels and keyboard-friendly controls.
- Handle loading, empty, and error states.

## Backend
- Validate and normalize input at the API boundary.
- Keep yt-dlp and FFmpeg operations out of route handlers where practical; put them in service modules.
- Use per-request temporary directories and safe filenames.
- Never return internal paths or raw exception tracebacks to clients.

## Verification
Before submitting a change:
1. Run the frontend build or available tests.
2. Run backend tests or at least verify the Flask app starts.
3. Test metadata lookup.
4. Test a permitted download and confirm the browser receives a file.
5. Verify temporary files are cleaned up.
