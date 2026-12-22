const ALLOWED_YOUTUBE_HOSTS = new Set([
  'youtube.com',
  'www.youtube.com',
  'm.youtube.com',
  'music.youtube.com',
  'youtu.be',
]);

const VIDEO_ID_RE = /^[A-Za-z0-9_-]{11}$/;

/**
 * Validate a YouTube URL on the client for fast feedback.
 * The backend performs authoritative validation and normalization.
 */
export function validateYouTubeUrl(input) {
  const trimmed = (input || '').trim();
  if (!trimmed) {
    return 'Please paste a YouTube video URL.';
  }

  let parsed;
  try {
    parsed = new URL(trimmed);
  } catch {
    return 'Please enter a valid URL starting with https:// or http://.';
  }

  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    return 'Only http and https YouTube URLs are supported.';
  }

  const hostname = parsed.hostname.toLowerCase().replace(/\.$/, '');
  if (!ALLOWED_YOUTUBE_HOSTS.has(hostname)) {
    return 'Only public YouTube video links are currently supported.';
  }

  const segments = parsed.pathname.split('/').filter(Boolean);
  let videoId = null;

  if (hostname === 'youtu.be') {
    videoId = segments[0] || null;
  } else if (parsed.pathname === '/watch' || (segments.length === 1 && segments[0] === 'watch')) {
    videoId = parsed.searchParams.get('v');
  } else if (segments.length >= 2 && ['shorts', 'embed', 'live'].includes(segments[0])) {
    videoId = segments[1];
  }

  if (!videoId || !VIDEO_ID_RE.test(videoId)) {
    return 'Please provide a link to a specific YouTube video (watch, Shorts, or youtu.be).';
  }

  return null;
}

export function formatDuration(totalSeconds) {
  if (typeof totalSeconds !== 'number' || !Number.isFinite(totalSeconds) || totalSeconds <= 0) {
    return null;
  }
  const seconds = Math.floor(totalSeconds);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;

  const pad = (n) => String(n).padStart(2, '0');
  return hours > 0 ? `${hours}:${pad(minutes)}:${pad(secs)}` : `${minutes}:${pad(secs)}`;
}

export function formatBytes(bytes) {
  if (typeof bytes !== 'number' || !Number.isFinite(bytes) || bytes <= 0) {
    return null;
  }
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes;
  let unitIndex = 0;

  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }

  const decimals = unitIndex >= 2 ? 1 : 0;
  return `${value.toFixed(decimals)} ${units[unitIndex]}`;
}

export function formatFileSizeDisplay(format) {
  if (format?.filesize) {
    return formatBytes(format.filesize);
  }
  if (format?.filesize_approx) {
    const approx = formatBytes(format.filesize_approx);
    return approx ? `~${approx}` : null;
  }
  return null;
}

export function formatCodecLabel(codec) {
  if (!codec || codec === 'none') return null;
  const lower = codec.toLowerCase();
  if (lower.startsWith('avc1') || lower.startsWith('h264')) return 'H.264';
  if (lower.startsWith('vp9') || lower.startsWith('vp09')) return 'VP9';
  if (lower.startsWith('av01') || lower.startsWith('av1')) return 'AV1';
  if (lower.startsWith('hev1') || lower.startsWith('hvc1') || lower.startsWith('hevc')) return 'H.265';
  if (lower.startsWith('mp4a') || lower.startsWith('aac')) return 'AAC';
  if (lower.startsWith('opus')) return 'Opus';
  return codec.split('.')[0].toUpperCase();
}

export function parseContentDispositionFilename(headerValue) {
  if (!headerValue) return null;

  // Prefer RFC 5987 UTF-8 filename* when provided
  const utf8Match = headerValue.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
  if (utf8Match && utf8Match[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim().replace(/^"|"$/g, ''));
    } catch {
      // Fall through to standard filename parameter
    }
  }

  const quotedMatch = headerValue.match(/filename\s*=\s*"([^"]+)"/i);
  if (quotedMatch && quotedMatch[1]) {
    return quotedMatch[1].trim();
  }

  const plainMatch = headerValue.match(/filename\s*=\s*([^;]+)/i);
  if (plainMatch && plainMatch[1]) {
    return plainMatch[1].trim();
  }

  return null;
}
