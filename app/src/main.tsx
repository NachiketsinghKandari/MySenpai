import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
import './learn.css';
import './mobile.css';
import './install.css';
import './student-mobile.css';
import './recite-mobile.css';
import './teacher-mobile.css';
import './student-ink.css';
import './recite-ink.css';

const root = document.getElementById('root');
if (!root) throw new Error('Root element is missing');

createRoot(root).render(<App />);

if ('serviceWorker' in navigator) {
  if (import.meta.env.PROD) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js').catch(() => {
        // Offline support is an enhancement; the app still works without it.
      });
    });
  } else {
    // A stale production worker must not serve a dev session.
    void navigator.serviceWorker
      .getRegistrations()
      .then((registrations) => Promise.all(registrations.map((entry) => entry.unregister())))
      .catch(() => undefined);
  }
}
