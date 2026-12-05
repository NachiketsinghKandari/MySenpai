import { API_BASE_MISSING } from '../lib/api';

/**
 * A misconfigured deploy should say so. Without this, a frontend built without
 * VITE_API_BASE calls /api on its own host, gets 404s, and the screen just
 * looks empty. It renders nothing in a correctly configured build.
 */
export function ConfigNotice() {
  if (!API_BASE_MISSING) return null;
  return (
    <div className="config-notice" role="status">
      <span>
        API address not configured. Set <code>VITE_API_BASE</code> to the API server URL for
        Production and Preview, then redeploy.
      </span>
    </div>
  );
}
