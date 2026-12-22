import { formatDuration } from '../utils/formatters';

export default function VideoCard({ video }) {
  const durationLabel = formatDuration(video.duration);

  return (
    <section className="card video-card" aria-label="Video details">
      {video.thumbnail && (
        <div className="video-thumb-wrap">
          <img
            src={video.thumbnail}
            alt={`Thumbnail for ${video.title}`}
            className="video-thumb"
            loading="lazy"
          />
          {durationLabel && <span className="duration-badge">{durationLabel}</span>}
        </div>
      )}
      <div className="video-meta">
        <h2 className="video-title">{video.title}</h2>
        <div className="video-meta-row">
          {video.uploader && <span className="meta-item">{video.uploader}</span>}
          {durationLabel && !video.thumbnail && (
            <span className="meta-item">Duration: {durationLabel}</span>
          )}
          {video.is_live && <span className="badge badge-warning">Live Stream</span>}
        </div>
        {video.is_live && (
          <p className="field-hint">
            Live streams cannot be downloaded while broadcasting.
          </p>
        )}
      </div>
    </section>
  );
}
