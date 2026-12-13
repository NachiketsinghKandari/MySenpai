import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { joinClassRequest } from '../lib/api';
import { BrandMark } from '../components/BrandMark';
import { Link, navigate } from '../lib/router';
import {
  clearPendingJoin,
  readPendingJoin,
  rememberJoinToken,
} from '../lib/join';

// A2 (student-screens.md): back arrow, serif title, one surface card holding
// the code field, one gold join. The field never disappears — a token link
// pre-fills the attempt but the code stays visible and editable.
export function JoinPage({ token }: { token?: string }) {
  const { user } = useAuth();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (token) rememberJoinToken(token);
  }, [token]);

  const pendingToken = token ?? readPendingJoin();

  async function join(payload: { code?: string; token?: string }) {
    setBusy(true);
    setError('');
    try {
      await joinClassRequest(payload);
      clearPendingJoin();
      navigate('/', { replace: true });
    } catch (err) {
      setError(messageOf(err, 'Could not join that class.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="ink-auth-page">
      <Link to="/login" className="ink-link ink-join-back" aria-label="Back to sign in">
        <ArrowLeft size={20} aria-hidden="true" />
      </Link>
      <BrandMark size={28} />
      <h1 className="ink-auth-title ink-join-title">Join your class</h1>
      <p className="ink-auth-sub">Your teacher gives you this code.</p>

      {!user ? (
        <>
          <section className="ink-card ink-auth-card">
            <p className="ink-auth-sub ink-join-note">
              {pendingToken
                ? 'Your teacher gave you this link. Sign in or make an account to join the class.'
                : 'Sign in or make an account, then enter the class code your teacher gave you.'}
            </p>
            <Link to="/signup" className="ink-primary ink-auth-submit">
              Create an account
            </Link>
          </section>
          <Link to="/login" className="ink-link">
            I already have an account
          </Link>
        </>
      ) : (
        <>
          <section className="ink-card ink-auth-card">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                const typed = code.trim();
                void join(
                  typed
                    ? { code: typed }
                    : pendingToken
                      ? { token: pendingToken }
                      : { code: typed },
                );
              }}
            >
              <p className="ink-auth-sub ink-join-note">
                {pendingToken
                  ? 'This link adds you to your teacher’s class.'
                  : 'Type the class code your teacher gave you.'}
              </p>

              {pendingToken && (
                <p className="ink-join-chip">Code from your teacher</p>
              )}

              <label className="field">
                <span>Class code</span>
                <input
                  className="ink-join-code"
                  type="text"
                  value={code}
                  onChange={(event) => setCode(event.target.value)}
                  placeholder="7B-SCI-42"
                  autoComplete="off"
                  autoCapitalize="characters"
                  autoCorrect="off"
                  enterKeyHint="go"
                  spellCheck={false}
                  maxLength={20}
                  disabled={busy}
                  autoFocus
                />
                <small className="field-hint">Six to eight letters and numbers.</small>
              </label>

              {error && (
                <p className="form-error ink-join-error" role="alert">
                  {error}
                </p>
              )}

              <button type="submit" className="ink-primary ink-auth-submit" disabled={busy}>
                {busy ? 'Joining…' : 'Join this class'}
              </button>
            </form>
          </section>
          <button
            type="button"
            className="ink-quiet ink-join-quiet"
            onClick={() => {
              clearPendingJoin();
              navigate('/', { replace: true });
            }}
          >
            Not now
          </button>
        </>
      )}
    </div>
  );
}
