import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const appVersion = (
  process.env.VERCEL_GIT_COMMIT_SHA ||
  process.env.VITE_APP_VERSION ||
  'dev'
).slice(0, 12);

export default defineConfig({
  // Stamped at build time so browser samples can be matched to a deployment.
  define: { __APP_VERSION__: JSON.stringify(appVersion) },
  plugins: [react()],
  server: {
    port: 5173,
    // Allow a tunnel (ngrok, Cloudflare Tunnel) to reach the dev server.
    host: true,
    // Vite rejects unknown Host headers. Allow the tunnel suffixes without
    // opening the dev server to every hostname.
    allowedHosts: [
      '.ngrok-free.dev',
      '.ngrok-free.app',
      '.emergentagent.com',
      '.emergentcf.cloud',
    ],
    // Same-origin in development: a tunnel to 5173 also reaches the API and
    // the recitation socket, so a demo needs only one public URL. The target
    // is overridable for hosts where 8010 is taken.
    proxy: {
      '/api': {
        target: process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      '/ws': {
        target: process.env.VITE_PROXY_TARGET_WS || process.env.VITE_PROXY_TARGET || 'ws://127.0.0.1:8010',
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
