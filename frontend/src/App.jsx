import Header from './components/Header';
import HomePage from './pages/HomePage';

export default function App() {
  return (
    <div className="app-shell">
      <Header />
      <HomePage />
      <footer className="site-footer">
        <div className="container footer-inner">
          <p>
            Downify — Only download content you own or have permission to save. Respect copyright
            and platform Terms of Service.
          </p>
        </div>
      </footer>
    </div>
  );
}
