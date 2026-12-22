import { useRef, useState } from 'react';
import FormatTabs from '../components/FormatTabs';
import StatusBanner from '../components/StatusBanner';
import UrlForm from '../components/UrlForm';
import VideoCard from '../components/VideoCard';
import { downloadMediaFile, fetchVideoInfo, triggerBrowserDownload } from '../services/api';
import { validateYouTubeUrl } from '../utils/formatters';

function getDefaultVideoFormatId(formats, ffmpegAvailable) {
  if (!formats || formats.length === 0) return '';
  if (!ffmpegAvailable) {
    const combined = formats.find((f) => f.has_audio);
    if (combined) return combined.format_id;
  }
  const preferredMp4 = formats.find((f) => f.ext === 'mp4' && f.height && f.height <= 1080);
  return preferredMp4 ? preferredMp4.format_id : formats[0].format_id;
}

function getDefaultAudioFormatId(formats) {
  if (!formats || formats.length === 0) return '';
  return formats[0].format_id;
}

export default function HomePage() {
  const [url, setUrl] = useState('');
  const [validationError, setValidationError] = useState(null);
  const [isFetching, setIsFetching] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [videoInfo, setVideoInfo] = useState(null);
  const [activeTab, setActiveTab] = useState('video');
  const [selectedVideoId, setSelectedVideoId] = useState('');
  const [selectedAudioId, setSelectedAudioId] = useState('');
  const [videoOutputFormat, setVideoOutputFormat] = useState('mp4');
  const [audioOutputFormat, setAudioOutputFormat] = useState('original');
  const [downloadProgress, setDownloadProgress] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);

  const activeRequestRef = useRef(null);
  const isBusy = isFetching || isDownloading;

  const handleUrlChange = (nextUrl) => {
    setUrl(nextUrl);
    if (validationError) {
      setValidationError(null);
    }
    if (errorMessage) {
      setErrorMessage(null);
    }
  };

  const handleFetchVideo = async (event) => {
    event.preventDefault();
    if (isBusy) return;

    const clientError = validateYouTubeUrl(url);
    if (clientError) {
      setValidationError(clientError);
      return;
    }

    setValidationError(null);
    setErrorMessage(null);
    setSuccessMessage(null);
    setDownloadProgress(null);
    setIsFetching(true);

    const controller = new AbortController();
    activeRequestRef.current = controller;

    try {
      const data = await fetchVideoInfo(url.trim(), { signal: controller.signal });
      setVideoInfo(data);

      const videoList = data.video_formats || [];
      const audioList = data.audio_formats || [];
      setSelectedVideoId(getDefaultVideoFormatId(videoList, Boolean(data.ffmpeg_available)));
      setSelectedAudioId(getDefaultAudioFormatId(audioList));
      setVideoOutputFormat('mp4');
      setAudioOutputFormat('original');

      if (videoList.length === 0 && audioList.length > 0) {
        setActiveTab('audio');
      } else {
        setActiveTab('video');
      }
    } catch (err) {
      if (err?.name !== 'AbortError') {
        setVideoInfo(null);
        setErrorMessage(err?.message || 'Unable to fetch video information.');
      }
    } finally {
      activeRequestRef.current = null;
      setIsFetching(false);
    }
  };

  const handleTabChange = (nextTab) => {
    setActiveTab(nextTab);
    setErrorMessage(null);
    setSuccessMessage(null);
  };

  const handleSelectFormat = (formatId) => {
    if (activeTab === 'video') {
      setSelectedVideoId(formatId);
    } else {
      setSelectedAudioId(formatId);
      const chosen = (videoInfo?.audio_formats || []).find((f) => f.format_id === formatId);
      setAudioOutputFormat((prev) => {
        if (prev === 'mp3') return 'mp3';
        if (prev === 'm4a' && chosen?.ext === 'm4a') return 'original';
        return prev;
      });
    }
    setErrorMessage(null);
    setSuccessMessage(null);
  };

  const handleDownload = async () => {
    if (!videoInfo || isBusy) return;

    const selectedFormatId = activeTab === 'video' ? selectedVideoId : selectedAudioId;
    if (!selectedFormatId) {
      setErrorMessage('Please select a format before downloading.');
      return;
    }

    const outputFormat = activeTab === 'video' ? videoOutputFormat : audioOutputFormat;

    setErrorMessage(null);
    setSuccessMessage(null);
    setIsDownloading(true);

    const controller = new AbortController();
    activeRequestRef.current = controller;

    try {
      const { blob, filename } = await downloadMediaFile(
        {
          url: videoInfo.url,
          formatId: selectedFormatId,
          mediaType: activeTab,
          outputFormat,
        },
        {
          signal: controller.signal,
          onProgress: (progress) => setDownloadProgress(progress),
        }
      );

      triggerBrowserDownload(blob, filename);
      setSuccessMessage(`Download started: ${filename}`);
    } catch (err) {
      if (err?.name !== 'AbortError') {
        setErrorMessage(err?.message || 'Download failed. Please try another format.');
      }
    } finally {
      activeRequestRef.current = null;
      setDownloadProgress(null);
      setIsDownloading(false);
    }
  };

  return (
    <main className="main-content">
      <div className="container content-stack">
        <section className="hero">
          <h1 className="hero-title">Download Videos &amp; Audio</h1>
          <p className="hero-subtitle">Paste a link, choose your format, and download.</p>
          <UrlForm
            url={url}
            onUrlChange={handleUrlChange}
            onSubmit={handleFetchVideo}
            isLoading={isFetching}
            isBusy={isBusy}
            validationError={validationError}
          />
        </section>

        <StatusBanner
          downloadProgress={downloadProgress}
          successMessage={successMessage}
          errorMessage={errorMessage}
        />

        {videoInfo && (
          <div className="results-stack">
            <VideoCard video={videoInfo} />
            <FormatTabs
              activeTab={activeTab}
              onTabChange={handleTabChange}
              videoFormats={videoInfo.video_formats || []}
              audioFormats={videoInfo.audio_formats || []}
              selectedFormatId={activeTab === 'video' ? selectedVideoId : selectedAudioId}
              onSelectFormat={handleSelectFormat}
              videoOutputFormat={videoOutputFormat}
              onVideoOutputFormatChange={setVideoOutputFormat}
              audioOutputFormat={audioOutputFormat}
              onAudioOutputFormatChange={setAudioOutputFormat}
              ffmpegAvailable={Boolean(videoInfo.ffmpeg_available)}
              isLive={Boolean(videoInfo.is_live)}
              isDownloading={isDownloading}
              onDownload={handleDownload}
            />
          </div>
        )}

        <section id="how-it-works" className="info-section" aria-label="How Downify works">
          <h2 className="info-heading">How it works</h2>
          <ol className="steps-list">
            <li>
              <strong>Paste a link</strong> — Enter any public YouTube watch, Shorts, or youtu.be
              video URL.
            </li>
            <li>
              <strong>Choose a format</strong> — Review the actual video and audio streams
              available for that link.
            </li>
            <li>
              <strong>Download</strong> — Separate streams are merged and MP3 conversions run
              automatically through FFmpeg before saving to your device.
            </li>
          </ol>
        </section>
      </div>
    </main>
  );
}
