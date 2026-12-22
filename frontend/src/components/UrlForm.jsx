import { useState } from 'react';

export default function UrlForm({ url, onUrlChange, onSubmit, isLoading, isBusy, validationError }) {
  const [pasteNotice, setPasteNotice] = useState(null);

  const handlePaste = async () => {
    setPasteNotice(null);
    if (!navigator.clipboard || !navigator.clipboard.readText) {
      setPasteNotice('Clipboard access is unavailable in this browser. Please paste with Ctrl+V.');
      return;
    }
    try {
      const text = await navigator.clipboard.readText();
      if (text && text.trim()) {
        onUrlChange(text.trim());
      } else {
        setPasteNotice('Your clipboard appears to be empty.');
      }
    } catch {
      setPasteNotice('Clipboard permission was denied. Please paste with Ctrl+V.');
    }
  };

  return (
    <form className="url-form" onSubmit={onSubmit} noValidate>
      <label htmlFor="youtube-url-input" className="sr-only">
        YouTube video URL
      </label>
      <div className={`url-input-row ${validationError ? 'has-error' : ''}`}>
        <input
          id="youtube-url-input"
          type="url"
          className="url-input"
          placeholder="https://www.youtube.com/watch?v=..."
          value={url}
          onChange={(e) => {
            setPasteNotice(null);
            onUrlChange(e.target.value);
          }}
          disabled={isBusy}
          autoComplete="off"
          spellCheck="false"
          aria-invalid={Boolean(validationError)}
          aria-describedby={validationError ? 'url-error-text' : undefined}
        />
        <button
          type="button"
          className="btn btn-secondary btn-inline"
          onClick={handlePaste}
          disabled={isBusy}
        >
          Paste
        </button>
        <button
          type="submit"
          className="btn btn-primary btn-fetch"
          disabled={isBusy}
        >
          {isLoading ? (
            <>
              <span className="spinner" aria-hidden="true" />
              Fetching...
            </>
          ) : (
            'Fetch Video'
          )}
        </button>
      </div>
      {validationError && (
        <p id="url-error-text" className="field-error" role="alert">
          {validationError}
        </p>
      )}
      {!validationError && pasteNotice && (
        <p className="field-hint" role="status">
          {pasteNotice}
        </p>
      )}
    </form>
  );
}
