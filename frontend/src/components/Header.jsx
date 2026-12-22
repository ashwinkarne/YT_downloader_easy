export default function Header() {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <a href="/" className="brand" aria-label="Downify home">
          <svg
            className="brand-icon"
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 3v12" />
            <path d="m7 10 5 5 5-5" />
            <path d="M5 20h14" />
          </svg>
          <span className="brand-name">Downify</span>
        </a>
        <nav className="header-nav" aria-label="Primary">
          <a href="#how-it-works" className="nav-link">
            How it works
          </a>
        </nav>
      </div>
    </header>
  );
}
