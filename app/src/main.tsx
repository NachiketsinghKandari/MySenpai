import { createRoot } from 'react-dom/client';
import { inject as injectVercelAnalytics } from '@vercel/analytics';
import { injectSpeedInsights } from '@vercel/speed-insights';
import App from './App';
import { API_BASE } from './lib/api';
import { initPerf } from './lib/perf';
import './styles.css';
import './learn.css';
import './mobile.css';
import './install.css';
import './student-mobile.css';
import './recite-mobile.css';
import './teacher-mobile.css';

const root = document.getElementById('root');
if (!root) throw new Error('Root element is missing');

initPerf({ apiBase: API_BASE, appVersion: __APP_VERSION__ });

// Open the connection to the API origin now — DNS, TCP, and TLS — so the
// first request after mount does not pay the whole handshake serially.
// On a slow mobile link that first handshake is the visible stall behind
// the sign-in screen. Same-origin builds (Docker/nginx) have nothing to warm.
function warmApiConnection(): void {
  let origin: string;
  try {
    origin = new URL(API_BASE, window.location.origin).origin;
  } catch {
    return;
  }
  if (origin === window.location.origin) return;
  const link = document.createElement('link');
  link.rel = 'preconnect';
  link.href = origin;
  link.crossOrigin = 'anonymous';
  document.head.appendChild(link);
}
warmApiConnection();

// Vercel's managed RUM. Dashboard features must be enabled once per project;
// set VITE_VERCEL_ANALYTICS=0 to keep a preview quiet without a code change.
if (import.meta.env.PROD && import.meta.env.VITE_VERCEL_ANALYTICS !== '0') {
  injectVercelAnalytics();
  injectSpeedInsights();
}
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
