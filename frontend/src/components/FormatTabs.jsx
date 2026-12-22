import { formatCodecLabel, formatFileSizeDisplay } from '../utils/formatters';

const VIDEO_OUTPUT_OPTIONS = [
  { value: 'mp4', label: 'MP4' },
  { value: 'mkv', label: 'MKV' },
  { value: 'webm', label: 'WebM' },
  { value: 'original', label: 'Original' },
];

export default function FormatTabs({
  activeTab,
  onTabChange,
  videoFormats,
  audioFormats,
  selectedFormatId,
  onSelectFormat,
  videoOutputFormat,
  onVideoOutputFormatChange,
  audioOutputFormat,
  onAudioOutputFormatChange,
  ffmpegAvailable,
  isLive,
  isDownloading,
  onDownload,
}) {
  const activeFormats = activeTab === 'video' ? videoFormats : audioFormats;
  const selectedFormat = activeFormats.find((f) => f.format_id === selectedFormatId) || null;

  const audioOptions = selectedFormat
    ? [
        {
          value: 'original',
          label: `Original (${selectedFormat.ext.toUpperCase()})`,
        },
        ...(ffmpegAvailable
          ? [
              { value: 'mp3', label: 'MP3 (converted via FFmpeg)' },
              ...(selectedFormat.ext !== 'm4a'
                ? [{ value: 'm4a', label: 'M4A (converted via FFmpeg)' }]
                : []),
            ]
          : []),
      ]
    : [{ value: 'original', label: 'Original' }];

  const needsMissingFfmpeg =
    !ffmpegAvailable &&
    ((activeTab === 'video' && selectedFormat?.requires_merge) ||
      (activeTab === 'audio' && audioOutputFormat === 'mp3'));

  const canDownload = Boolean(selectedFormat) && !isDownloading && !isLive && !needsMissingFfmpeg;

  return (
    <section className="card format-card" aria-label="Format selection">
      <div className="tabs-header" role="tablist" aria-label="Media type">
        <button
          type="button"
          role="tab"
          id="tab-video"
          aria-selected={activeTab === 'video'}
          aria-controls="panel-formats"
          className={`tab-btn ${activeTab === 'video' ? 'is-active' : ''}`}
          onClick={() => onTabChange('video')}
          disabled={isDownloading}
        >
          Video
          <span className="tab-count">{videoFormats.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          id="tab-audio"
          aria-selected={activeTab === 'audio'}
          aria-controls="panel-formats"
          className={`tab-btn ${activeTab === 'audio' ? 'is-active' : ''}`}
          onClick={() => onTabChange('audio')}
          disabled={isDownloading}
        >
          Audio
          <span className="tab-count">{audioFormats.length}</span>
        </button>
      </div>

      <div
        id="panel-formats"
        role="tabpanel"
        aria-labelledby={activeTab === 'video' ? 'tab-video' : 'tab-audio'}
        className="tab-panel"
      >
        {activeFormats.length === 0 ? (
          <p className="empty-state">
            No downloadable {activeTab} formats were returned for this video.
          </p>
        ) : (
          <div className="format-list" role="radiogroup" aria-label={`Available ${activeTab} formats`}>
            {activeFormats.map((fmt) => {
              const isSelected = fmt.format_id === selectedFormatId;
              const sizeText = formatFileSizeDisplay(fmt);
              const codecText =
                activeTab === 'video'
                  ? formatCodecLabel(fmt.vcodec)
                  : formatCodecLabel(fmt.acodec);

              return (
                <label
                  key={fmt.format_id}
                  className={`format-row ${isSelected ? 'is-selected' : ''} ${
                    isDownloading ? 'is-disabled' : ''
                  }`}
                >
                  <input
                    type="radio"
                    name={`format-${activeTab}`}
                    value={fmt.format_id}
                    checked={isSelected}
                    onChange={() => onSelectFormat(fmt.format_id)}
                    disabled={isDownloading}
                    className="format-radio"
                  />

                  <div className="format-primary">
                    {activeTab === 'video' ? (
                      <>
                        <span className="format-title">
                          {fmt.resolution || 'Video'}
                          {fmt.fps ? <span className="format-fps">{fmt.fps} fps</span> : null}
                          {fmt.dynamic_range ? (
                            <span className="badge">{fmt.dynamic_range}</span>
                          ) : null}
                        </span>
                        <span className="format-sub">
                          {fmt.ext.toUpperCase()}
                          {codecText ? ` · ${codecText}` : ''}
                        </span>
                      </>
                    ) : (
                      <>
                        <span className="format-title">
                          {fmt.abr
                            ? `${Math.round(fmt.abr)} kbps`
                            : fmt.tbr
                              ? `${Math.round(fmt.tbr)} kbps`
                              : 'Audio'}
                        </span>
                        <span className="format-sub">
                          {fmt.ext.toUpperCase()}
                          {codecText ? ` · ${codecText}` : ''}
                          {fmt.asr ? ` · ${(fmt.asr / 1000).toFixed(1)} kHz` : ''}
                        </span>
                      </>
                    )}
                  </div>

                  <div className="format-details">
                    {activeTab === 'video' && (
                      <span className={`badge ${fmt.has_audio ? 'badge-ok' : ''}`}>
                        {fmt.has_audio ? 'Audio included' : 'Merges audio'}
                      </span>
                    )}
                    {sizeText && <span className="format-size">{sizeText}</span>}
                  </div>
                </label>
              );
            })}
          </div>
        )}
      </div>

      {!ffmpegAvailable && (
        <p className="field-hint ffmpeg-note" role="note">
          FFmpeg is not detected on the backend server. Separate video-only streams cannot be merged
          and MP3 conversion is disabled.
        </p>
      )}

      {activeFormats.length > 0 && (
        <div className="download-bar">
          <div className="output-select-group">
            <label htmlFor="output-format-select" className="output-label">
              Output format
            </label>
            {activeTab === 'video' ? (
              <select
                id="output-format-select"
                className="output-select"
                value={videoOutputFormat}
                onChange={(e) => onVideoOutputFormatChange(e.target.value)}
                disabled={isDownloading}
              >
                {VIDEO_OUTPUT_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            ) : (
              <select
                id="output-format-select"
                className="output-select"
                value={audioOutputFormat}
                onChange={(e) => onAudioOutputFormatChange(e.target.value)}
                disabled={isDownloading}
              >
                {audioOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            )}
          </div>

          <button
            type="button"
            className="btn btn-primary btn-download"
            onClick={onDownload}
            disabled={!canDownload}
          >
            {isDownloading ? (
              <>
                <span className="spinner" aria-hidden="true" />
                Downloading...
              </>
            ) : (
              `Download ${activeTab === 'video' ? 'Video' : 'Audio'}`
            )}
          </button>
        </div>
      )}
    </section>
  );
}
