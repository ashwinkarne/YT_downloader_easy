import API_BASE_URL, { API_ENDPOINTS } from '../config/api';
import { parseContentDispositionFilename } from '../utils/formatters';

function ensureConfigured() {
  if (!API_BASE_URL) {
    throw new Error(
      'API base URL is not configured. Set VITE_API_BASE_URL in frontend/.env and restart the dev server.'
    );
  }
}

async function extractErrorMessage(response, fallback) {
  try {
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      const data = await response.json();
      if (typeof data?.detail === 'string' && data.detail.trim()) {
        return data.detail;
      }
      if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        return data.detail[0].msg;
      }
      if (typeof data?.error === 'string' && data.error.trim()) {
        return data.error;
      }
    }
  } catch {
    // Ignore parse error and return fallback message
  }
  return fallback;
}

/**
 * Fetch metadata and actual available video/audio formats for a YouTube URL.
 */
export async function fetchVideoInfo(url, { signal } = {}) {
  ensureConfigured();

  let response;
  try {
    response = await fetch(API_ENDPOINTS.videoInfo, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ url }),
      signal,
    });
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw err;
    }
    throw new Error('Could not reach the backend server. Make sure the FastAPI server is running.');
  }

  if (!response.ok) {
    const message = await extractErrorMessage(
      response,
      `Failed to fetch video information (HTTP ${response.status}).`
    );
    throw new Error(message);
  }

  return response.json();
}

/**
 * Request a download from the backend and stream it into a Blob while reporting
 * real transfer progress whenever the server provides Content-Length.
 */
export async function downloadMediaFile(
  { url, formatId, mediaType, outputFormat },
  { onProgress, signal } = {}
) {
  ensureConfigured();

  if (typeof onProgress === 'function') {
    onProgress({ phase: 'preparing', receivedBytes: 0, totalBytes: null, percent: null });
  }

  let response;
  try {
    response = await fetch(API_ENDPOINTS.download, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        url,
        format_id: formatId,
        media_type: mediaType,
        output_format: outputFormat,
      }),
      signal,
    });
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw err;
    }
    throw new Error('Connection to the backend failed during download. Please try again.');
  }

  if (!response.ok) {
    const message = await extractErrorMessage(
      response,
      `Download failed (HTTP ${response.status}).`
    );
    throw new Error(message);
  }

  const contentDisposition = response.headers.get('Content-Disposition');
  const filename = parseContentDispositionFilename(contentDisposition) || 'downify_media';
  const contentLengthHeader = response.headers.get('Content-Length');
  const parsedLength = contentLengthHeader ? Number.parseInt(contentLengthHeader, 10) : NaN;
  const totalBytes = Number.isFinite(parsedLength) && parsedLength > 0 ? parsedLength : null;
  const mimeType = response.headers.get('Content-Type') || 'application/octet-stream';

  let blob;
  if (response.body && typeof response.body.getReader === 'function') {
    const reader = response.body.getReader();
    const chunks = [];
    let receivedBytes = 0;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      receivedBytes += value.byteLength;

      if (typeof onProgress === 'function') {
        const percent = totalBytes ? Math.min(100, Math.round((receivedBytes / totalBytes) * 100)) : null;
        onProgress({
          phase: 'downloading',
          receivedBytes,
          totalBytes,
          percent,
        });
      }
    }

    blob = new Blob(chunks, { type: mimeType });
  } else {
    blob = await response.blob();
    if (typeof onProgress === 'function') {
      onProgress({
        phase: 'downloading',
        receivedBytes: blob.size,
        totalBytes: totalBytes || blob.size || null,
        percent: null,
      });
    }
  }

  return { blob, filename, size: blob.size };
}

/**
 * Trigger a real browser file download from a Blob and revoke the temporary object URL.
 */
export function triggerBrowserDownload(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.style.display = 'none';
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  window.setTimeout(() => {
    URL.revokeObjectURL(objectUrl);
  }, 1000);
}
