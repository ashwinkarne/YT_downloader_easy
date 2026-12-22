import { formatBytes } from '../utils/formatters';

export default function StatusBanner({ downloadProgress, successMessage, errorMessage }) {
  if (downloadProgress) {
    const isPreparing = downloadProgress.phase === 'preparing';
    const hasExactPercent =
      typeof downloadProgress.percent === 'number' && Number.isFinite(downloadProgress.percent);
    const receivedText = formatBytes(downloadProgress.receivedBytes);
    const totalText = formatBytes(downloadProgress.totalBytes);

    return (
      <div className="status-banner status-info" role="status" aria-live="polite">
        <div className="status-row">
          <span className="status-text">
            {isPreparing
              ? 'Preparing and processing your media on the server...'
              : hasExactPercent
                ? `Downloading to your browser... ${downloadProgress.percent}%`
                : 'Downloading to your browser...'}
          </span>
          {!isPreparing && receivedText && (
            <span className="status-meta">
              {totalText ? `${receivedText} / ${totalText}` : receivedText}
            </span>
          )}
        </div>
        <div className="progress-track" aria-hidden="true">
          {hasExactPercent ? (
            <div
              className="progress-fill"
              style={{ width: `${downloadProgress.percent}%` }}
            />
          ) : (
            <div className="progress-fill is-indeterminate" />
          )}
        </div>
      </div>
    );
  }

  if (errorMessage) {
    return (
      <div className="status-banner status-error" role="alert">
        <p className="status-text">{errorMessage}</p>
      </div>
    );
  }

  if (successMessage) {
    return (
      <div className="status-banner status-success" role="status" aria-live="polite">
        <p className="status-text">{successMessage}</p>
      </div>
    );
  }

  return null;
}
