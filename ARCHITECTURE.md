# Downify Architecture

## High-level flow

1. The user pastes a video URL into the React interface.
2. React sends the URL to Flask's metadata endpoint.
3. Flask validates the request and uses yt-dlp to retrieve metadata and available formats.
4. React displays the returned metadata and format choices.
5. The user selects an available format.
6. React sends the URL and selected format information to Flask.
7. Flask validates the selection, downloads the media with yt-dlp, and uses FFmpeg when merging or conversion is required.
8. Flask streams/returns the resulting file as an attachment.
9. Temporary artifacts are removed after the response lifecycle completes.

## Components

### Frontend
- URL input and validation feedback.
- Video metadata display.
- Video/audio format selector.
- Download action and honest progress/loading state.
- API client module for Flask requests.

### Backend
- Flask application and API routes.
- Request validation.
- yt-dlp service for metadata and extraction.
- FFmpeg integration through yt-dlp post-processing or a controlled subprocess where needed.
- Temporary-file management and download response handling.

## API contract (initial proposal)

### `POST /api/video-info`

Request:

```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID"
}
```

Response should include:
- `title`
- `thumbnail` (when available)
- `uploader` or channel name (when available)
- `duration` (when available)
- `formats`: an array of actual available format options

Each format should expose only available, useful fields, such as:
- `format_id`
- `media_type` (`video`, `audio`, or `combined`)
- `ext`
- `resolution` / `height`
- `fps`
- `abr` / `tbr`
- `filesize` or `filesize_approx`
- `has_audio` / `has_video` when reliably known

### `POST /api/download`

Request should identify:
- URL
- selected format ID or a safe format selector
- media type
- requested output container/codec when supported

Response:
- A file attachment with a safe filename and correct content type.
- A clear JSON error response if the download cannot be completed before the response begins.

The backend must re-fetch or otherwise validate the selected format against the URL. Never assume a client-provided format ID is valid.

## Operational considerations

- Format availability is dynamic and may change.
- Video and audio may be separate streams and require merging.
- FFmpeg must be installed and discoverable by the backend process.
- yt-dlp may require a supported JavaScript runtime and its EJS components, depending on the current extractor requirements.
- Large files and slow networks require sensible timeouts and resource limits.
- Temporary files must be isolated per request and cleaned up after success, failure, or client disconnect where possible.
- For production, consider a job/queue architecture only if real usage requires it; do not add it prematurely.
