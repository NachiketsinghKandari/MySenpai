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
    // Vite rejects unknown Host headers. Allow the ngrok suffixes without
    // opening the dev server to every hostname.
    allowedHosts: ['.ngrok-free.dev', '.ngrok-free.app'],
    // Same-origin in development: a tunnel to 5173 also reaches the API and
    // the recitation socket, so a demo needs only one public URL.
    proxy: {
      '/api': { target: 'http://127.0.0.1:8010', changeOrigin: true },
      '/ws': { target: 'ws://127.0.0.1:8010', ws: true, changeOrigin: true },
    },
  },
});
