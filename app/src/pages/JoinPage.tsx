import { messageOf } from '../lib/errors';
import { useEffect, useState } from 'react';
import { ArrowRight, Loader2, Sprout } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { joinClassRequest } from '../lib/api';
import { BrandMark } from '../components/BrandMark';
import { Link, navigate } from '../lib/router';
import {
  clearPendingJoin,
  readPendingJoin,
  rememberJoinToken,
} from '../lib/join';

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
    <div className="auth-page auth-page-single">
      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-brand">
            <span className="brand-mark" aria-hidden="true">
              <BrandMark size={40} />
            </span>
            <span>
              <strong>MySenpai</strong>
              <small>Learn by saying it out loud</small>
            </span>
          </div>

          <h2>Join your class</h2>

          {!user ? (
            <>
              <p className="muted">
                {pendingToken
                  ? 'Your teacher gave you this link. Sign in or make an account to join the class.'
                  : 'Sign in or make an account, then enter the class code your teacher gave you.'}
              </p>
              <div className="join-actions">
                <Link
                  to="/signup"
                  className="button button-primary button-full button-large"
                >
                  Create an account
                  <ArrowRight size={18} aria-hidden="true" />
                </Link>
                <p className="auth-foot">
                  <Link to="/login">I already have an account</Link>
                </p>
              </div>
            </>
          ) : (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void join(
                  pendingToken
                    ? { token: pendingToken }
                    : { code: code.trim() },
                );
              }}
            >
              <p className="muted">
                {pendingToken
                  ? 'This link adds you to your teacher’s class.'
                  : 'Type the class code your teacher gave you.'}
              </p>

              {!pendingToken && (
                <label className="field">
                  <span>Class code</span>
                  <input
                    type="text"
                    value={code}
                    onChange={(event) => setCode(event.target.value)}
                    placeholder="K7M-2QX"
                    autoComplete="off"
                    autoCapitalize="characters"
                    autoCorrect="off"
                    enterKeyHint="go"
                    spellCheck={false}
                    maxLength={20}
                    required
                  />
                </label>
              )}

              {error && (
                <p className="form-error" role="alert">
                  {error}
                </p>
              )}

              <button
                type="submit"
                className="button button-primary button-full button-large"
                disabled={busy}
              >
                {busy ? (
                  <Loader2 size={19} className="spin" />
                ) : (
                  <Sprout size={19} aria-hidden="true" />
                )}
                {busy ? 'Joining…' : 'Join this class'}
              </button>

              <p className="auth-foot">
                <button
                  type="button"
                  className="link-button"
                  onClick={() => {
                    clearPendingJoin();
                    navigate('/', { replace: true });
                  }}
                >
                  Not now
                </button>
              </p>
            </form>
          )}
        </div>
      </section>
    </div>
  );
}
